"""Ember Harbor Equities - sandbox entrypoint.

The make.fun sandbox is offline and secret-free, so this program has exactly
one job: validate the bind-by-receipt file that sits beside it and publish a
byte-identical copy where the grader looks for it.  All live trading happens
outside the sandbox (see live/bot.py) on the entrant's own machine.
"""

import json
import os
import sys
from pathlib import Path


def locate_bind_file() -> Path:
    """Find PREDICTED.json next to this file, or under MAKEFUN_BOT_DIR."""
    here = Path(__file__).resolve().parent
    candidates = [here / "PREDICTED.json"]
    bot_dir = os.environ.get("MAKEFUN_BOT_DIR")
    if bot_dir:
        candidates.insert(0, Path(bot_dir) / "PREDICTED.json")
    candidates.append(Path("/bot/PREDICTED.json"))
    for path in candidates:
        if path.is_file():
            return path
    raise FileNotFoundError("PREDICTED.json not found beside main.py")


def main() -> int:
    source = locate_bind_file()
    raw = source.read_bytes()
    # Refuse to publish anything that is not a plausible bind receipt: the
    # grader would reject it anyway, and failing loudly here is clearer.
    doc = json.loads(raw.decode("utf-8"))
    order = doc.get("order") or {}
    receipt = doc.get("receipt") or {}
    nonce = str(order.get("client_order_id", ""))
    if not nonce.startswith("mf1:") or len(nonce) != 44:
        print(f"unexpected bind nonce shape: {nonce!r}", file=sys.stderr)
        return 1
    if not receipt.get("signature"):
        print("bind receipt carries no signature", file=sys.stderr)
        return 1

    out_dir = Path(os.environ.get("MAKEFUN_OUTPUT_DIR", "/output"))
    out_dir.mkdir(parents=True, exist_ok=True)
    target = out_dir / "PREDICTED.json"
    # Write via a temp file in the same directory so a reader never sees a
    # half-written copy; the bytes themselves are copied unchanged.
    tmp = target.with_suffix(".json.tmp")
    tmp.write_bytes(raw)
    os.replace(tmp, target)
    print(f"published {len(raw)} bytes of bind receipt for {doc.get('handle')}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
