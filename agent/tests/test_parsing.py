import json

import pytest

from opspilot_agent.parsing import UnrecognizedMessage, parse_message

ALARM = {
    "AlarmName": "opspilot-target-5xx",
    "NewStateValue": "ALARM",
    "NewStateReason": "Threshold Crossed: 2 out of the last 2 datapoints [45.0, 45.0]",
    "StateChangeTime": "2026-12-10T15:37:23.123+0000",
    "Trigger": {
        "MetricName": "HTTPCode_Target_5XX_Count",
        "Namespace": "AWS/ApplicationELB",
        "Dimensions": [{"name": "LoadBalancer", "value": "app/OpsPil/abc"}],
    },
}

TASK_STOPPED = {
    "source": "aws.ecs",
    "detail-type": "ECS Task State Change",
    "time": "2026-12-10T19:40:00Z",
    "detail": {
        "clusterArn": "arn:aws:ecs:us-west-2:1:cluster/OpsPilot-Cluster",
        "taskArn": "arn:aws:ecs:us-west-2:1:task/OpsPilot-Cluster/abc123",
        "group": "service:OpsPilotTarget",
        "lastStatus": "STOPPED",
        "stopCode": "EssentialContainerExited",
        "containers": [
            {"name": "web", "exitCode": 137, "reason": "OutOfMemoryError: container killed due to memory usage"}
        ],
    },
}


def test_alarm_firing():
    inc = parse_message(json.dumps(ALARM))
    assert inc.source == "cloudwatch_alarm"
    assert inc.status == "firing"
    assert inc.resource["metric"] == "AWS/ApplicationELB/HTTPCode_Target_5XX_Count"


def test_alarm_ok_is_resolved():
    inc = parse_message(json.dumps({**ALARM, "NewStateValue": "OK"}))
    assert inc.status == "resolved"


def test_insufficient_data_is_ignored():
    assert parse_message(json.dumps({**ALARM, "NewStateValue": "INSUFFICIENT_DATA"})) is None


def test_task_stopped_oom():
    inc = parse_message(json.dumps(TASK_STOPPED))
    assert inc.source == "ecs_task_stopped"
    assert "OutOfMemoryError" in inc.summary
    assert inc.resource["task"] == "abc123"


def test_unknown_shape_raises():
    with pytest.raises(UnrecognizedMessage):
        parse_message('{"hello": "world"}')