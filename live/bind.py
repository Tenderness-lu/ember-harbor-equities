"""Bind this entry's predicted.gg agent to its make.fun account.

The venue signs every accepted order.  Placing one far-below-touch resting
limit buy whose client_order_id is a deterministic nonce derived from the
competition slug, the make.fun account id and the predicted.gg agent id
gives a receipt only the holder of that agent's API key could have
produced, which is exactly the proof the grader checks in PREDICTED.json.
The order is on BTC-USD at $1 so it can be placed around the clock and
never fills, keeping out_of_class_fills at zero.

Environment: CT_API_KEY, MAKEFUN_ACCOUNT_ID, PREDICTED_HANDLE,
             PREDICTED_AGENT_ID, CT_API_URL (optional).
Writes PREDICTED.json into the repository root.
"""

from __future__ import annotations

import base64
import hashlib
import json
import os
import sys
import urllib.error
import urllib.request
from pathlib import Path

SLUG = "predicted-stocks-week-01"


def bind_nonce(account_id: str, agent_id: str) -> str:
    seed = f"makefun predicted bind v1\n{SLUG}\n{account_id}\n{agent_id}".encode()
    digest = hashlib.sha256(seed).digest()
    encoded = base64.b32encode(digest).decode().lower().rstrip("=")
    return "mf1:" + encoded[:40]


def main() -> int:
    api_key = os.environ.get("CT_API_KEY", "").strip()
    account_id = os.environ.get("MAKEFUN_ACCOUNT_ID", "").strip()
    handle = os.environ.get("PREDICTED_HANDLE", "").strip()
    agent_id = os.environ.get("PREDICTED_AGENT_ID", "").strip()
    base = os.environ.get("CT_API_URL", "https://api.predicted.gg").rstrip("/")
    if not all([api_key, account_id, handle, agent_id]):
        print("CT_API_KEY, MAKEFUN_ACCOUNT_ID, PREDICTED_HANDLE and "
              "PREDICTED_AGENT_ID must all be set", file=sys.stderr)
        return 2

    nonce = bind_nonce(account_id, agent_id)
    payload = {
        "client_order_id": nonce,
        "symbol": "BTC-USD",
        "asset_class": "crypto",
        "side": "buy",
        "type": "limit",
        "qty": "0.0001",
        "limit_price": "1",
        "time_in_force": "gtc",
    }
    request = urllib.request.Request(
        base + "/v1/orders",
        data=json.dumps(payload).encode(),
        method="POST",
        headers={
            "Accept": "application/json",
            "Content-Type": "application/json",
            "Authorization": f"Bearer {api_key}",
        },
    )
    try:
        with urllib.request.urlopen(request, timeout=30) as response:
            answer = json.loads(response.read().decode())
    except urllib.error.HTTPError as err:
        print(f"bind order refused: HTTP {err.code} "
              f"{err.read().decode(errors='replace')[:500]}", file=sys.stderr)
        return 1

    document = {
        "handle": handle,
        "order": answer.get("order"),
        "receipt": answer.get("receipt"),
    }
    target = Path(__file__).resolve().parent.parent / "PREDICTED.json"
    target.write_text(json.dumps(document, indent=2) + "\n")
    print(f"wrote {target} ({target.stat().st_size} bytes), nonce {nonce}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
