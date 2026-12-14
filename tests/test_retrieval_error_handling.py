"""Regression tests for issue #6: retriever/ChromaDB errors must not 500 the webhook.

Retrieval runs inline in the request (unlike metrics/diagnosis/Slack, which run
in the background and already catch their own errors), so an unhandled
exception from the vector store used to escape all the way out of the
endpoint instead of degrading gracefully like the other stages.
"""

import json

from sre_copilot.pipeline import AlertPipeline

BROKEN_FINGERPRINT = "a1b2c3d4e5f60718"
HEALTHY_FINGERPRINT = "f60718a1b2c3d4e5"


class ExplodingRetriever:
    """Raises for every alert, like a ChromaDB connection/query failure would."""

    def retrieve(self, alert):
        raise RuntimeError("chromadb: collection query failed")


class FlakyRetriever:
    """Raises only for one fingerprint; the sibling alert's retrieval is healthy."""

    def __init__(self, good) -> None:
        self._good = good

    def retrieve(self, alert):
        if alert.fingerprint == BROKEN_FINGERPRINT:
            raise RuntimeError("chromadb: collection query failed")
        return self._good.retrieve(alert)


async def test_webhook_returns_202_when_retriever_raises(app, client, alertmanager_payload):
    """A vector-store error must degrade gracefully, not fail the whole webhook."""
    app.state.pipeline = AlertPipeline(retriever=ExplodingRetriever())

    resp = await client.post("/api/v1/alerts", json=alertmanager_payload)

    assert resp.status_code == 202
    body = resp.json()
    assert body["received"] == 2
    assert body["detail"]["processing"] == {
        BROKEN_FINGERPRINT: "scheduled",
        HEALTHY_FINGERPRINT: "scheduled",
    }


async def test_webhook_records_retrieval_error_in_the_ack(app, client, alertmanager_payload):
    """The retrieval failure must be recorded in the ack, not silently swallowed."""
    app.state.pipeline = AlertPipeline(retriever=ExplodingRetriever())

    resp = await client.post("/api/v1/alerts", json=alertmanager_payload)

    assert resp.status_code == 202
    detail = resp.json()["detail"]
    # No fabricated runbook hits for an alert whose retrieval failed.
    assert not detail["runbooks"][BROKEN_FINGERPRINT]
    # Something in the ack must say retrieval failed (mirrors metrics.error).
    assert "error" in json.dumps(detail).lower()


async def test_one_alerts_retrieval_failure_does_not_sink_its_sibling(
    app, client, alertmanager_payload
):
    """One bad retrieval must not take down retrieval for the rest of the batch."""
    app.state.pipeline = AlertPipeline(retriever=FlakyRetriever(app.state.retriever))

    resp = await client.post("/api/v1/alerts", json=alertmanager_payload)

    assert resp.status_code == 202
    body = resp.json()
    assert body["fingerprints"] == [BROKEN_FINGERPRINT, HEALTHY_FINGERPRINT]
    runbooks = body["detail"]["runbooks"]
    assert not runbooks[BROKEN_FINGERPRINT]
    assert runbooks[HEALTHY_FINGERPRINT][0]["runbook"] == "crashloopbackoff"
