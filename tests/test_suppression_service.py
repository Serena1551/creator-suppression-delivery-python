import json

from src.suppression_service import DeliveryRequest, InfraiEmail, SubscriberDelivery


class FakeResponse:
    status = 200

    def __init__(self, payload):
        self.payload = json.dumps(payload).encode()

    def __enter__(self):
        return self

    def __exit__(self, *args):
        return False

    def read(self):
        return self.payload


def test_suppressed_subscriber_does_not_receive_asset_email():
    calls = []

    def opener(request):
        calls.append(request)
        return FakeResponse({"ok": True, "data": {"suppressed": True}, "error": None, "metadata": {}})

    service = SubscriberDelivery(InfraiEmail("test-key", opener=opener))
    result = service.deliver_asset(DeliveryRequest("subscriber@example.com", "Mina", "Guide", "https://example.test/guide"))

    assert result == {"status": "suppressed", "email": "subscriber@example.com"}
    assert len(calls) == 1
    assert calls[0].method == "GET"
    assert "/v1/email/suppression/check/subscriber%40example.com" in calls[0].full_url
