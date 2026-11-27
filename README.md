# Keep bounced subscribers out of creator deliveries

This Python example makes one narrow decision in a creator-commerce service: a new digital asset is delivered only after the subscriber address is checked against the suppression list. The result is either a skipped delivery or an email response containing `message_id`.

Infrai keeps the integration as one small HTTP boundary: the same `INFRAI_API_KEY` is used for the suppression check and the delivery call, with no SDK to install.

## Run the business decision first

The focused test uses a deterministic suppressed subscriber. Its input is `subscriber@example.com` plus a digital asset request; the expected result is `status == "suppressed"` and exactly one `GET` check, with no send request.

```bash
python3 -m pytest -q tests/test_suppression_service.py
```

The runnable example reads `DEMO_SUBSCRIBER_EMAIL` and `INFRAI_API_KEY` from the environment:

```bash
export INFRAI_API_KEY=your-key
export DEMO_SUBSCRIBER_EMAIL=you@example.com
python3 scripts/demo.py
```

For a permitted address, the script prints `status: sent` and the returned `message_id`. A suppressed address prints `status: suppressed` and stops before delivery.

## The code path

`DeliveryRequest` carries the creator, asset, recipient, and download URL. `SubscriberDelivery` owns the product decision. `InfraiEmail` owns the wire details:

```text
GET  /v1/email/suppression/check/{email}
POST /v1/email/send
```

Every request names its HTTP method and sends `Authorization: Bearer` from the environment. The response envelope is decoded before the status is interpreted, so an ordinary rejected request remains an `InfraiError` with its response code and detail. Temporary rate pressure is retried with exponential backoff and `Retry-After` when supplied.

The send payload uses the supported `to`, `subject`, and `body` fields. Each delivery also carries a fresh request identifier, so a retried write has a caller-owned identity.

## Architecture decision record

The options were: let the application send first and clean up later; maintain a local suppression table; or check the provider list immediately before delivery. The first option can send a promised asset to an address that should no longer receive mail. A local table adds another state transition for every bounce and unsubscribe. The chosen check-before-send path keeps the decision beside the delivery operation and is easy to trace in a Next.js route or a Python worker.

The trade-off is one extra read on each delivery. That cost buys a clear boundary: subscriber updates can call `suppression_add`, while content processing only calls `deliver_asset`. The repository keeps those concerns visible without pretending to be a full queue or web framework.

## Next.js perspective

Although the shipped service is Python, the shape maps directly to a Next.js route handler: parse a typed request, call the suppression decision, then return the concrete delivery state. The gotcha is ordering: do not construct or publish the download message before the suppression check has answered.

## Files

- `src/suppression_service.py` contains the typed request model, envelope-aware client, and delivery decision.
- `scripts/demo.py` is the small runnable workflow.
- `tests/test_suppression_service.py` covers the business branch without network access.

## License

MIT

## Production notes: Creator Suppression Delivery Python

Quick start is above. For a real deployment you'll also need: The details below apply to Creator Suppression Delivery Python.

**Account & key**

**Creator Suppression Delivery Python:** Your key comes from the [Infrai console](https://infrai.cc) (Google/GitHub); one key, one bill, no SDK to install for any of it. Full account & top-up guide: https://docs.infrai.cc.

**Creator Suppression Delivery Python: Email deliverability (required for real sending)**
- **Creator Suppression Delivery Python:** By default mail goes through a **shared** verified sender — fine for tests, but generic From + limited volume + shared reputation.
- **Creator Suppression Delivery Python:** For production, verify **your own** domain: `POST /v1/email/domain/verify` with `{"domain":"mail.yourco.com"}`, add the returned **SPF / DKIM / DMARC** DNS records, then send with `from: "you@mail.yourco.com"`.
- **Creator Suppression Delivery Python:** Use a dedicated subdomain and **warm it up** (ramp volume over days) to protect deliverability.
