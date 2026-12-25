# Ember Harbor Equities — Strategy

## Objective

Ember Harbor Equities is a deliberately conservative paper-trading strategy
built for a one-week live US equities window. The ranking metric is
annualized MPPM with gamma = 10, so the goal is not maximum return but a
smooth, positive equity path: at that risk aversion, one deep drawdown day
is punished far more than a modest gain is rewarded. Every choice below
follows from that asymmetry — hold broad market beta, keep volatility low,
and avoid single-name or timing bets that could produce a large down day.

## Scoring window

The evaluation spans five NYSE trading days, sliced day by day for the MPPM
calculation. Dec 23 and Dec 24 were missed before the agent went live, so
those two slices are flat days with no exposure and no return contribution.
The live sessions are Dec 28, Dec 29, and Dec 30. With two of five slices
already flat, the remaining three days carry the whole result, which argues
even more strongly against concentrated bets: there is no time to recover
from a bad day before the window closes.

## Portfolio construction

The target is 92% in a diversified index basket plus an 8% cash buffer:

- SPY 38% — core large-cap US equity beta.
- QQQ 28% — growth and technology tilt, the main return engine.
- DIA 13% — blue-chip ballast that dampens QQQ volatility.
- IWM 7% — small-cap exposure for breadth.
- XLV 6% — defensive health care, low correlation under stress.
- Cash 8% — dry powder for rebalancing and a floor under risk.

No single ETF dominates; growth, value, small-cap, and defensive exposures
offset each other, and the cash buffer trims portfolio volatility roughly
in proportion to its size.

## Order discipline

- Each order is capped at 20% of current equity, so building or unwinding
  a position takes several fills and no single print can swing the book.
- Every order carries a tagged client_order_id, mf1.<commit8>.<n>, tying
  each fill to the exact strategy commit and keeping the tagged ratio 100%.
- The strategy targets at least 10 fills across the window, which staged
  entry across five ETFs naturally provides.
- Rebalancing uses a 1.2% band: trade back toward target only when a weight
  drifts more than 1.2 percentage points, avoiding churn from noise.

## Risk and stop logic

Risk control is structural, not predictive: diversification, the cash
buffer, the per-order cap, and the rebalance band bound the worst plausible
day. If equity falls sharply intraday, the bot stops adding exposure and
lets cash absorb the move instead of averaging down. It never uses
leverage, never shorts, and never trades outside regular NYSE hours. If
data or connectivity looks unreliable, the default is to do nothing — under
MPPM with gamma = 10, a flat day is far cheaper than a panicked one.
