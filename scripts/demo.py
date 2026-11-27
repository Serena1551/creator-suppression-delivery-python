import json
import os
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))

from src.suppression_service import DeliveryRequest, build_service


def main() -> None:
    recipient = os.environ.get("DEMO_SUBSCRIBER_EMAIL")
    if not recipient:
        raise SystemExit("DEMO_SUBSCRIBER_EMAIL is required")
    result = build_service().deliver_asset(
        DeliveryRequest(recipient, "Mina", "Creator Toolkit", "https://downloads.example.test/toolkit")
    )
    print(json.dumps(result, indent=2))


if __name__ == "__main__":
    main()
