import logging
import os
import signal
from typing import Any

import boto3

from .models import Incident
from .parsing import UnrecognizedMessage, parse_message

log = logging.getLogger("opspilot.worker")


class Worker:
    def __init__(self, queue_url: str, sqs_client: Any) -> None:
        self.queue_url = queue_url
        self.sqs = sqs_client
        self.seen: set[str] = set()  # in-memory for now; DynamoDB conditional put later
        self.running = True

    def stop(self, *_: Any) -> None:
        log.info("shutdown requested, finishing current poll")
        self.running = False

    def run(self) -> None:
        log.info("polling %s", self.queue_url)
        while self.running:
            resp = self.sqs.receive_message(
                QueueUrl=self.queue_url,
                MaxNumberOfMessages=10,
                WaitTimeSeconds=20,  # long polling: fewer empty calls, lower cost
                AttributeNames=["ApproximateReceiveCount"],
            )
            for msg in resp.get("Messages", []):
                self._process(msg)

    def _process(self, msg: dict[str, Any]) -> None:
        attempt = msg.get("Attributes", {}).get("ApproximateReceiveCount", "?")
        try:
            incident = parse_message(msg["Body"])
        except UnrecognizedMessage as e:
            log.warning("unrecognized message (attempt %s), leaving for DLQ: %s", attempt, e)
            return

        if incident is None:
            log.info("ignorable message, deleting")
            self._delete(msg)
            return
        if incident.dedupe_key in self.seen:
            log.info("duplicate %s, deleting", incident.dedupe_key)
            self._delete(msg)
            return

        try:
            self.handle(incident)
        except Exception:
            log.exception("handler failed for %s (attempt %s), will retry", incident.dedupe_key, attempt)
            return  # not deleted → reappears after visibility timeout

        self.seen.add(incident.dedupe_key)
        self._delete(msg)

    def handle(self, incident: Incident) -> None:
        # Step 3: show what the agent will receive. Step 4 plugs LangGraph in here.
        print(incident.model_dump_json(indent=2, exclude={"raw"}))

    def _delete(self, msg: dict[str, Any]) -> None:
        self.sqs.delete_message(QueueUrl=self.queue_url, ReceiptHandle=msg["ReceiptHandle"])


def main() -> None:
    logging.basicConfig(level=logging.INFO, format="%(asctime)s %(levelname)s %(name)s %(message)s")
    sqs = boto3.client("sqs", region_name=os.environ.get("AWS_REGION", "us-west-2"))
    worker = Worker(os.environ["QUEUE_URL"], sqs)
    signal.signal(signal.SIGINT, worker.stop)
    signal.signal(signal.SIGTERM, worker.stop)
    worker.run()


if __name__ == "__main__":
    main()