import secrets
from pathlib import Path

from aws_cdk import (
    CfnOutput,
    Duration,
    RemovalPolicy,
    Stack,
    aws_cloudwatch as cw,
    aws_cloudwatch_actions as cw_actions,
    aws_ec2 as ec2,
    aws_ecr_assets as ecr_assets,
    aws_ecs as ecs,
    aws_ecs_patterns as ecs_patterns,
    aws_elasticloadbalancingv2 as elbv2,
    aws_logs as logs,
    aws_sns as sns,
    aws_sns_subscriptions as subs,
    aws_events as events,
    aws_events_targets as targets,
    aws_sqs as sqs,
)
from constructs import Construct

TOKEN_FILE = Path(__file__).resolve().parents[1] / ".chaos-token"
TARGET_SERVICE_DIR = Path(__file__).resolve().parents[2] / "target-service"

def load_or_create_chaos_token() -> str:
    """Stable across deploys; generated once on first synth."""
    if TOKEN_FILE.exists():
        return TOKEN_FILE.read_text().strip()
    token = secrets.token_hex(16)
    TOKEN_FILE.write_text(token)
    TOKEN_FILE.chmod(0o600)
    return token

class InfraStack(Stack):
    def __init__(self, scope: Construct, construct_id: str, **kwargs) -> None:
        super().__init__(scope, construct_id, **kwargs)

        app_version: str = self.node.try_get_context("appVersion") or "v1.0.0"
        alert_email: str | None = self.node.try_get_context("alertEmail")
        chaos_token = load_or_create_chaos_token()
        # Public subnets only, no NAT gateway. Fine for a demo.
        vpc = ec2.Vpc(
            self,
            "Vpc",
            max_azs=2,
            nat_gateways=0,
            subnet_configuration=[
                ec2.SubnetConfiguration(name="public", subnet_type=ec2.SubnetType.PUBLIC)
            ],
        )
        cluster = ecs.Cluster(self, "Cluster", vpc=vpc)

        # Fixed name: the agent will query this log group by name.
        log_group = logs.LogGroup(
            self,
            "TargetLogs",
            log_group_name="/opspilot/target-service",
            retention=logs.RetentionDays.ONE_WEEK,
            removal_policy=RemovalPolicy.DESTROY,
        )
        
        service = ecs_patterns.ApplicationLoadBalancedFargateService(
            self,
            "Target",
            cluster=cluster,
            cpu=256,
            memory_limit_mib=512,
            desired_count=1,
            assign_public_ip=True,  # needed to pull the image without NAT
            task_subnets=ec2.SubnetSelection(subnet_type=ec2.SubnetType.PUBLIC),
            public_load_balancer=True,
            task_image_options=ecs_patterns.ApplicationLoadBalancedTaskImageOptions(
                image=ecs.ContainerImage.from_asset(
                    str(TARGET_SERVICE_DIR),
                    platform=ecr_assets.Platform.LINUX_AMD64,
                ),
                container_port=3000,
                environment={"APP_VERSION": app_version, "CHAOS_TOKEN": chaos_token},
                log_driver=ecs.LogDrivers.aws_logs(log_group=log_group, stream_prefix="target"),
            ),
        )

        service.target_group.configure_health_check(
            path="/health",
            interval=Duration.seconds(15),
            healthy_threshold_count=2,
        )
        service.target_group.set_attribute("deregistration_delay.timeout_seconds", "10")

        # Alarms → SNS. Email for now; the agent's SQS queue subscribes in step 3.
        topic = sns.Topic(self, "AlarmTopic", topic_name="opspilot-alarms")
        if alert_email:
            topic.add_subscription(subs.EmailSubscription(alert_email))
        notify = cw_actions.SnsAction(topic)

        # Incident inbox for the agent
        dlq = sqs.Queue(self, "IncidentDlq", retention_period=Duration.days(14))
        queue = sqs.Queue(
            self,
            "IncidentQueue",
            visibility_timeout=Duration.minutes(5),  # > max time the agent takes per incident
            retention_period=Duration.days(4),
            dead_letter_queue=sqs.DeadLetterQueue(queue=dlq, max_receive_count=3),
        )

        # Source 1: alarms. raw_message_delivery skips the SNS envelope,
        # so the SQS body is the alarm JSON itself.
        topic.add_subscription(subs.SqsSubscription(queue, raw_message_delivery=True))

        # Source 2: tasks that died on their own (OOM, crash). Normal deploys use
        # a different stopCode, so they don't match.
        events.Rule(
            self,
            "TaskStoppedRule",
            description="Target service task exited unexpectedly",
            event_pattern=events.EventPattern(
                source=["aws.ecs"],
                detail_type=["ECS Task State Change"],
                detail={
                    "clusterArn": [cluster.cluster_arn],
                    "lastStatus": ["STOPPED"],
                    "stopCode": ["EssentialContainerExited"],
                },
            ),
            targets=[targets.SqsQueue(queue)],
        )

        one_min = Duration.minutes(1)
        tg_metrics = service.target_group.metrics

        alarms = [
            cw.Alarm(
                self,
                "High5xx",
                alarm_name="opspilot-target-5xx",
                alarm_description="Target returned >= 10 5xx per minute for 2 minutes",
                metric=tg_metrics.http_code_target(
                    elbv2.HttpCodeTarget.TARGET_5XX_COUNT, period=one_min, statistic="Sum"
                ),
                threshold=10,
                evaluation_periods=2,
                datapoints_to_alarm=2,
                comparison_operator=cw.ComparisonOperator.GREATER_THAN_OR_EQUAL_TO_THRESHOLD,
                treat_missing_data=cw.TreatMissingData.NOT_BREACHING,
            ),
            cw.Alarm(
                self,
                "HighLatency",
                alarm_name="opspilot-target-latency-p90",
                alarm_description="p90 response time above 1s for 2 minutes",
                metric=tg_metrics.target_response_time(period=one_min, statistic="p90"),
                threshold=1,  # seconds
                evaluation_periods=2,
                datapoints_to_alarm=2,
                comparison_operator=cw.ComparisonOperator.GREATER_THAN_THRESHOLD,
                treat_missing_data=cw.TreatMissingData.NOT_BREACHING,
            ),
            cw.Alarm(
                self,
                "HighMemory",
                alarm_name="opspilot-target-memory",
                alarm_description="Service memory utilization above 80%",
                metric=service.service.metric_memory_utilization(
                    period=one_min, statistic="Maximum"
                ),
                threshold=80,
                evaluation_periods=1,
                comparison_operator=cw.ComparisonOperator.GREATER_THAN_THRESHOLD,
                treat_missing_data=cw.TreatMissingData.NOT_BREACHING,
            ),
        ]
        for alarm in alarms:
            alarm.add_alarm_action(notify)
            alarm.add_ok_action(notify)

        CfnOutput(self, "Url", value=f"http://{service.load_balancer.load_balancer_dns_name}")
        CfnOutput(self, "LogGroupName", value=log_group.log_group_name)
        CfnOutput(self, "AlarmTopicArn", value=topic.topic_arn)
        CfnOutput(self, "IncidentQueueUrl", value=queue.queue_url)
        CfnOutput(self, "IncidentDlqUrl", value=dlq.queue_url)