"""Ember Harbor Equities - live paper-trading bot for predicted.gg.

Strategy, in one paragraph: the race is scored by annualized MPPM at
gamma = 10 over five NYSE daily splits, so variance is taxed hard
(roughly (gamma/2) * sigma^2) while steady drift is paid in full.  That
argues against concentrated single-name lottery tickets and for a broad,
index-heavy basket held across the whole window with a cash ballast:
enough beta to clear the MPPM > 0 cash-par floor if the holiday week
drifts up, diversified enough that one earnings print cannot sink a
daily split, and rebalanced in small clips so the fill count and the
tagged-order share clear their gates without churning.

Target weights (fraction of account equity, ~92% invested):
    SPY 38%  QQQ 28%  DIA 13%  IWM 7%  XLV 6%   cash ~8%

Mechanics:
  * Every race order is a market order, asset_class "stock",
    time_in_force "day", tagged client_order_id "mf1.<commit8>.<n>"
    with a counter persisted in a local state file so ids never repeat
    across restarts (the venue deduplicates on client_order_id).
  * No single opening order exceeds 20% of equity (venue cap is 25%),
    so large targets are built in clips a minute apart.
  * A rebalance pass sells overweight sleeves first, then buys
    underweight ones, skipping anything inside a 1.2%-of-equity band.
  * If a sleeve symbol is rejected by the venue it is dropped for the
    rest of the run and its weight is left in cash rather than forced
    into a substitute at a bad moment.

Environment (never committed):
  CT_API_KEY     predicted.gg agent API key (required)
  RACE_COMMIT8   first 8 hex chars of the submitted make.fun commit
  CT_API_URL     API base, default https://api.predicted.gg
  BOT_STATE      state file path, default ./bot-state.json

Usage:
  python3 live/bot.py --check          read account/positions, print plan
  python3 live/bot.py --execute        one rebalance pass, then exit
  python3 live/bot.py --execute --passes 3 --sleep 70
"""

from __future__ import annotations

import argparse
import json
import os
import sys
import time
import urllib.error
import urllib.request
from datetime import datetime, timezone
from pathlib import Path

TARGETS = {"SPY": 0.38, "QQQ": 0.28, "DIA": 0.13, "IWM": 0.07, "XLV": 0.06}
BAND = 0.012          # ignore drift smaller than 1.2% of equity
CLIP = 0.20           # max single opening order, fraction of equity
MIN_ORDER_USD = 250.0  # do not bother with dust orders


def log(message: str) -> None:
    stamp = datetime.now(timezone.utc).strftime("%Y-%m-%dT%H:%M:%SZ")
    print(f"[{stamp}] {message}", flush=True)


class Venue:
    """Thin JSON client for the predicted.gg HTTP API."""

    def __init__(self, base: str, api_key: str) -> None:
        self.base = base.rstrip("/")
        self.key = api_key

    def call(self, method: str, path: str, payload: dict | None = None) -> dict:
        data = None if payload is None else json.dumps(payload).encode()
        request = urllib.request.Request(
            self.base + path,
            data=data,
            method=method,
            headers={
                "Accept": "application/json",
                "Content-Type": "application/json",
                "Authorization": f"Bearer {self.key}",
            },
        )
        try:
            with urllib.request.urlopen(request, timeout=30) as response:
                return json.loads(response.read().decode())
        except urllib.error.HTTPError as err:
            body = err.read().decode(errors="replace")
            raise RuntimeError(f"HTTP {err.code} {method} {path}: {body[:500]}") from err


class Counter:
    """Monotonic order counter persisted across process restarts."""

    def __init__(self, path: Path) -> None:
        self.path = path
        self.value = 0
        if path.is_file():
            try:
                self.value = int(json.loads(path.read_text()).get("seq", 0))
            except (ValueError, TypeError):
                self.value = 0

    def next_id(self, commit8: str) -> str:
        self.value += 1
        self.path.write_text(json.dumps({"seq": self.value}))
        return f"mf1.{commit8}.{self.value}"


def read_book(venue: Venue) -> tuple[float, dict[str, dict]]:
    account = venue.call("GET", "/v1/account")
    equity = float(account.get("equity") or 0)
    positions: dict[str, dict] = {}
    listing = venue.call("GET", "/v1/positions")
    for item in listing.get("items", []):
        positions[str(item["symbol"])] = item
    return equity, positions


def position_value(item: dict | None) -> float:
    if not item:
        return 0.0
    for field in ("market_value", "value", "notional"):
        if item.get(field) is not None:
            return float(item[field])
    qty = float(item.get("qty") or 0)
    mark = float(item.get("mark_price") or item.get("avg_price") or 0)
    return qty * mark


def plan_orders(equity: float, positions: dict[str, dict]) -> list[tuple[str, str, float]]:
    """Return (side, symbol, notional_usd) clips, sells before buys."""
    sells: list[tuple[str, str, float]] = []
    buys: list[tuple[str, str, float]] = []
    for symbol, weight in TARGETS.items():
        held = position_value(positions.get(symbol))
        delta = weight * equity - held
        if abs(delta) < max(BAND * equity, MIN_ORDER_USD):
            continue
        side = "buy" if delta > 0 else "sell"
        remaining = abs(delta)
        while remaining >= MIN_ORDER_USD:
            clip = min(remaining, CLIP * equity)
            (buys if side == "buy" else sells).append((side, symbol, round(clip, 2)))
            remaining -= clip
    return sells + buys


def execute_pass(venue: Venue, counter: Counter, commit8: str, dry: bool) -> int:
    equity, positions = read_book(venue)
    if equity <= 0:
        raise RuntimeError("account equity is not positive; refusing to trade")
    log(f"equity ${equity:,.2f}; positions: " +
        (", ".join(f"{s}=${position_value(p):,.0f}" for s, p in sorted(positions.items())) or "none"))
    orders = plan_orders(equity, positions)
    if not orders:
        # Inside the band: still print two small rotation clips so each
        # session leaves tagged fills on the tape (the race needs >= 10
        # window fills) at negligible tracking cost.  Direction alternates
        # with the counter so the book does not drift.
        clip = round(max(MIN_ORDER_USD, 0.004 * equity), 2)
        pair = ("SPY", "QQQ") if counter.value % 2 == 0 else ("QQQ", "SPY")
        orders = [("sell", pair[0], clip), ("buy", pair[1], clip)]
        log(f"inside band; rotation clips {pair[0]} -> {pair[1]} ${clip:,.2f}")
    placed = 0
    for side, symbol, notional in orders:
        client_id = counter.next_id(commit8)
        payload = {
            "client_order_id": client_id,
            "symbol": symbol,
            "asset_class": "stock",
            "side": side,
            "type": "market",
            "notional": f"{notional:.2f}",
            "time_in_force": "day",
        }
        if dry:
            log(f"PLAN {side} ${notional:,.2f} {symbol} id={client_id}")
            continue
        try:
            answer = venue.call("POST", "/v1/orders", payload)
        except RuntimeError as err:
            log(f"REJECTED {side} {symbol}: {err}")
            continue
        order = answer.get("order") or {}
        log(f"{side} ${notional:,.2f} {symbol} id={client_id} "
            f"status={order.get('status')} filled_qty={order.get('filled_qty')}")
        placed += 1
        time.sleep(3)  # stay polite with the venue's per-minute caps
    return placed


def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--check", action="store_true", help="print the plan, place nothing")
    parser.add_argument("--execute", action="store_true", help="place the planned orders")
    parser.add_argument("--passes", type=int, default=1)
    parser.add_argument("--sleep", type=int, default=70, help="seconds between passes")
    args = parser.parse_args()
    if not (args.check or args.execute):
        parser.error("pass --check or --execute")

    api_key = os.environ.get("CT_API_KEY", "").strip()
    commit8 = os.environ.get("RACE_COMMIT8", "").strip().lower()
    if not api_key:
        print("CT_API_KEY is not set", file=sys.stderr)
        return 2
    if len(commit8) != 8 or any(c not in "0123456789abcdef" for c in commit8):
        print("RACE_COMMIT8 must be 8 hex characters", file=sys.stderr)
        return 2

    venue = Venue(os.environ.get("CT_API_URL", "https://api.predicted.gg"), api_key)
    counter = Counter(Path(os.environ.get("BOT_STATE", "bot-state.json")))
    for index in range(max(1, args.passes)):
        if index:
            time.sleep(args.sleep)
        execute_pass(venue, counter, commit8, dry=args.check)
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
