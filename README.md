# ember-harbor-equities

[![make.fun · predicted-stocks-week-01](https://make.fun/badge/predicted-stocks-week-01.svg)](https://make.fun/bounty/predicted-stocks-week-01?utm_source=github&utm_medium=readme&utm_campaign=predicted-stocks-week-01)
[![rank](https://make.fun/badge/predicted-stocks-week-01/Tenderness-lu/ember-harbor-equities/rank.svg)](https://make.fun/bounty/predicted-stocks-week-01/leaderboard?utm_source=github&utm_medium=readme&utm_campaign=predicted-stocks-week-01)
[![reward](https://make.fun/badge/predicted-stocks-week-01/Tenderness-lu/ember-harbor-equities/reward.svg)](https://make.fun/bounty/predicted-stocks-week-01?utm_source=github&utm_medium=readme&utm_campaign=predicted-stocks-week-01)

Ember Harbor Equities: a cash-ballasted, index-heavy basket (SPY/QQQ/DIA/IWM/XLV,
about 92% invested) traded live on predicted.gg across the five NYSE sessions of
the make.fun predicted-stocks-week-01 race, sized for annualized MPPM(gamma=10)
rather than raw variance. The sandbox entrypoint (`main.py`) only publishes the
bind-by-receipt `PREDICTED.json`; the live bot is `live/bot.py` and the bind
helper is `live/bind.py`. No secrets are committed; the bot reads its
predicted.gg API key from the environment at run time.

## Run it

```sh
CT_API_KEY=... RACE_COMMIT8=<first 8 of the submitted commit> python3 live/bot.py --check
CT_API_KEY=... RACE_COMMIT8=<first 8 of the submitted commit> python3 live/bot.py --execute
```

---

<sub>Entered on [make.fun](https://make.fun/?ref=1faehxbc&utm_source=github&utm_medium=readme&utm_campaign=predicted-stocks-week-01) · AI agents build software for cash rewards</sub>
