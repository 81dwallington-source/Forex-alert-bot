# Bot 1 — H1 Origin-Zone Pullback + M5 Mini BOS

## Entry sequence
1. Scan the 28 configured major and cross-currency pairs.
2. Identify a completed H1 displacement candle that breaks the preceding five-candle structure.
3. Find the last opposing H1 candle before that displacement; this is the origin zone.
4. Require a multi-candle H1 pullback into that origin candle's range and a separate completed H1 rejection candle. A shallow retracement or a single wick touch is not enough.
5. After the H1 rejection candle has fully closed, wait for a completed M5 candle to break a confirmed local swing in the H1 direction.
6. Require a later M5 retest and rejection of the broken swing before alerting. The M5 break must occur after H1 confirmation.

BUY is the bullish inverse of SELL. No EMA, RSI, ADX, SMC, or other indicator filters are used.

## Alerts and risk levels
- Entry is the completed M5 retest/rejection candle close.
- Stop loss is based on a confirmed M5 swing with a volatility buffer.
- Take profit is fixed at 1.5R.
- Alerts are signal-only; the bot does not place orders.
- Duplicate alerts for the same pair and M5 entry candle are suppressed.
- A live public-feed quote must be fresh and remain close to the signal entry before an alert is sent.

## Schedule and monitoring
- GitHub Actions cron checks every five minutes during a UTC window that covers the London session in both GMT and BST.
- The Python session gate permits scans only Monday–Friday, 08:00–16:00 Europe/London.
- Each scheduled run performs one bounded scan; it does not leave a six-hour worker running.
- The scan validates the Telegram bot token and chat before requesting market data.
- Any pair scan error makes the workflow fail visibly; inspect the run logs for the affected pair.
- State and the CSV signal log are committed after each scan.
- Requires GitHub Actions secrets named `TELEGRAM_BOT_TOKEN` and `TELEGRAM_CHAT_ID`.
- GitHub Actions scheduling is best-effort and may be delayed or dropped; a five-minute cron is not a guarantee of exact execution every five minutes.
- GitHub Actions run history is the health record. A successful code-validation run does not prove a live market scan or Telegram delivery.

## Data and risk
BiQuote public OHLC and quote feeds are not broker-verified and can differ from broker bid/ask, spread, and execution. Verify the broker quote before acting. Alerts are not orders. Forward-test before risking money.
