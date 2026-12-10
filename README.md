# OpsPilot

A small NestJS service that breaks on demand, plus the AWS infrastructure that
watches it. The service exists to produce realistic incidents (latency, 5xx
errors, memory leaks), and the stack turns them into CloudWatch alarms and
structured logs, ready for an investigation agent to consume.

```
target-service/   NestJS app with switchable faults (Docker, port 3000)
infra/            AWS CDK (Python): Fargate + ALB, CloudWatch logs and alarms, SNS
```

## How it fits together

```
           POST /chaos/:fault
                  │
   ALB ──► Fargate task (target-service) ──► CloudWatch Logs  /opspilot/target-service
    │                                        (one JSON line per request)
    └── target group metrics
              │
              ▼
     CloudWatch alarms ──► SNS topic "opspilot-alarms" ──► email (optional)
```

## target-service

| Endpoint             | Purpose                                                        |
| -------------------- | -------------------------------------------------------------- |
| `GET /health`        | Liveness plus `version`, `rssMb`, `heapUsedMb`                 |
| `GET /orders`        | The "business" endpoint; fault behaviour shows up here         |
| `POST /chaos/:fault` | Switch the active fault (needs the `x-chaos-token` header)     |

Faults:

| Fault         | Effect                                                              |
| ------------- | ------------------------------------------------------------------- |
| `none`        | Normal: 50–150 ms responses                                         |
| `latency`     | `/orders` takes an extra 2–5 s                                      |
| `errors`      | 50% of `/orders` calls fail with `DB connection pool exhausted`     |
| `memory-leak` | Holds on to ~5 MB/s until the container is OOM-killed               |

Every request is logged as one JSON line with `requestId`, `route`, `status`,
`durationMs`, `version` and the active `fault`, so logs can be correlated with
alarms.

The chaos endpoint compares the `x-chaos-token` header with the `CHAOS_TOKEN`
environment variable and returns 401 on a mismatch. It fails closed: if
`CHAOS_TOKEN` is not set, every chaos request is rejected.

### Run locally

```bash
cd target-service
docker compose up --build        # 256 MB memory limit, CHAOS_TOKEN=local-dev-token
```

```bash
curl localhost:3000/health
curl -X POST -H 'x-chaos-token: local-dev-token' localhost:3000/chaos/latency
curl localhost:3000/orders
curl -X POST -H 'x-chaos-token: local-dev-token' localhost:3000/chaos/none
```

Without Docker: `npm install && CHAOS_TOKEN=local-dev-token npm run start:dev`.
Tests: `npm test`.

## infra (AWS CDK)

Deploys stack `OpsPilotTarget`:

- VPC with public subnets only, no NAT gateway (keeps the demo cheap)
- ECS Fargate service (0.25 vCPU / 512 MB) behind a public ALB, image built from `target-service/`
- Log group `/opspilot/target-service` (1-week retention)
- SNS topic `opspilot-alarms`, with an optional email subscription
- Alarms, each sending to SNS on both ALARM and OK:

| Alarm                         | Condition                                    |
| ----------------------------- | -------------------------------------------- |
| `opspilot-target-5xx`         | ≥ 10 target 5xx per minute, 2 minutes in a row |
| `opspilot-target-latency-p90` | p90 response time > 1 s for 2 minutes        |
| `opspilot-target-memory`      | Service memory utilization > 80%             |

### Deploy

Prerequisites: AWS credentials, Node (for the CDK CLI), Python 3, Docker.

```bash
cd infra
python3 -m venv .venv && source .venv/bin/activate
pip install -r requirements.txt
npx cdk bootstrap                 # once per account/region
npx cdk deploy -c alertEmail=you@example.com -c appVersion=v1.0.0
```

Both context values are optional (`appVersion` defaults to `v1.0.0`).
Outputs: `Url`, `LogGroupName`, `AlarmTopicArn`.

### Trigger an incident

```bash
source infra/env.sh               # exports URL and TOKEN from the deployed stack
curl -X POST -H "x-chaos-token: $TOKEN" "$URL/chaos/errors"
end=$((SECONDS + 180)); while [ $SECONDS -lt $end ]; do curl -s "$URL/orders" > /dev/null; done
```

The loop sends traffic for 3 minutes. Within that time `opspilot-target-5xx`
goes into ALARM, since it needs two breaching minutes in a row. Reset with
`curl -X POST -H "x-chaos-token: $TOKEN" "$URL/chaos/none"`.

> **Note:** the first synth writes a random chaos token to `infra/.chaos-token`
> (git-ignored, reused on later deploys) and passes it to the container as
> `CHAOS_TOKEN`. It's a plain environment variable, so anyone in the AWS account
> who can read the ECS task definition can see it. That's fine for a demo; use
> Secrets Manager if that matters to you.

### Tear down

```bash
cd infra && npx cdk destroy
```

## Roadmap

The alarm topic is the integration point for the OpsPilot agent: an SQS queue
subscribed to `opspilot-alarms` will feed investigations that read the log
group and metrics above.
