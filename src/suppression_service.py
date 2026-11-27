"""Creator subscriber delivery decisions backed by Infrai email."""

from __future__ import annotations

import json
import os
import time
import uuid
from dataclasses import dataclass
from typing import Any
from urllib.error import HTTPError, URLError
from urllib.parse import quote
from urllib.request import Request, urlopen


class InfraiError(RuntimeError):
    """A business response from the Infrai envelope."""

    def __init__(self, code: str, detail: Any, status: int):
        super().__init__(f"{code}: {detail}")
        self.code = code
        self.detail = detail
        self.status = status


@dataclass(frozen=True)
class DeliveryRequest:
    subscriber_email: str
    creator_name: str
    asset_name: str
    download_url: str


class InfraiEmail:
    """Small typed boundary for the email capabilities used by this service."""

    def __init__(self, api_key: str, opener=urlopen, sleep=time.sleep):
        self.api_key = api_key
        self.opener = opener
        self.sleep = sleep

    def _request(
        self,
        method: str,
        path: str,
        payload: dict[str, Any] | None = None,
        extra_headers: dict[str, str] | None = None,
    ) -> dict[str, Any]:
        body = None if payload is None else json.dumps(payload).encode("utf-8")
        headers = {"Authorization": f"Bearer {self.api_key}", "Content-Type": "application/json"}
        headers.update(extra_headers or {})
        for attempt in range(3):
            request = Request(f"https://api.infrai.cc{path}", data=body, headers=headers, method=method)
            try:
                with self.opener(request) as response:
                    status = response.status
                    envelope = json.loads(response.read().decode("utf-8"))
            except HTTPError as error:
                status = error.code
                retry_after = error.headers.get("Retry-After")
                envelope = json.loads(error.read().decode("utf-8"))
                if status == 429 and attempt < 2:
                    self.sleep(float(retry_after) if retry_after else 2**attempt)
                    continue
                if status >= 500:
                    raise InfraiError("HTTP_ERROR", envelope, status) from error
            except URLError as error:
                if attempt < 2:
                    self.sleep(2**attempt)
                    continue
                raise InfraiError("TRANSPORT_ERROR", str(error.reason), 0) from error

            if not envelope.get("ok"):
                error = envelope.get("error") or {"code": "REQUEST_REJECTED"}
                raise InfraiError(str(error.get("code", "REQUEST_REJECTED")), error, status)
            return envelope
        raise InfraiError("TRANSPORT_ERROR", "request attempts exhausted", 0)

    def suppression_check(self, email: str) -> dict[str, Any]:
        return self._request("GET", f"/v1/email/suppression/check/{quote(email, safe='')}")

    def suppression_add(self, email: str) -> dict[str, Any]:
        return self._request("POST", "/v1/email/suppression/add", {"email": email})

    def send(self, to: str, subject: str, body: str, request_id: str) -> dict[str, Any]:
        return self._request(
            "POST",
            "/v1/email/send",
            {"to": to, "subject": subject, "body": body},
            {"Idempotency-Key": request_id},
        )


class SubscriberDelivery:
    def __init__(self, email: InfraiEmail):
        self.email = email

    def deliver_asset(self, request: DeliveryRequest) -> dict[str, Any]:
        check = self.email.suppression_check(request.subscriber_email)
        suppressed = bool(check.get("data", {}).get("suppressed", False))
        if suppressed:
            return {"status": "suppressed", "email": request.subscriber_email}

        message = (
            f"Hi from {request.creator_name}. Your digital asset, {request.asset_name}, "
            f"is ready: {request.download_url}"
        )
        sent = self.email.send(
            request.subscriber_email,
            f"Your {request.asset_name} download",
            message,
            request_id=str(uuid.uuid4()),
        )
        return {"status": "sent", "email": request.subscriber_email, "message_id": sent["data"]["message_id"]}


def build_service() -> SubscriberDelivery:
    key = os.environ.get("INFRAI_API_KEY")
    if not key:
        raise RuntimeError("INFRAI_API_KEY is required")
    return SubscriberDelivery(InfraiEmail(key))


# The public calling vocabulary mirrors the capability names: infrai.email.suppression.check.
infrai = type("InfraiNamespace", (), {"email": type("EmailNamespace", (), {"suppression": type("SuppressionNamespace", (), {"check": "email.suppression.check", "add": "email.suppression.add"})(), "send": "email.send"})()})()
