# Forex Alert Bot — Bot 1 only

This repository has one active runner: the GitHub Actions workflow for Bot 1. The Google Apps Script file under `bot1/` is an alternative reference implementation only; it is not used by GitHub Actions. Do not install a separate Apps Script trigger if you want only the GitHub runner.

## Strategy
- H1: identify a strong completed displacement candle and its last opposing origin candle.
- H1: require a multi-candle pullback into the actual origin-candle range and a separate completed rejection candle.
- M5: only after H1 confirmation, require a mini break of structure in the H1 direction.
- Entry: a later M5 retest and rejection of the broken swing.
- BUY and SELL logic are mirrored.
- 28 major and cross-currency FX pairs.
- No EMA, RSI, ADX, SMC, or extra indicator filters.

## Operation
- GitHub Actions is scheduled every five minutes across the UTC window needed for the London session in GMT and BST.
- The Python session gate allows market scans only Monday–Friday, 08:00–16:00 Europe/London.
- Telegram credentials are stored as GitHub Actions secrets named `TELEGRAM_BOT_TOKEN` and `TELEGRAM_CHAT_ID`.
- The scanner checks the Telegram bot and chat before requesting market data.
- Each alert includes entry, structural stop loss, and a 1.5R take profit. The bot sends alerts only; it never places orders.
- Duplicate alerts for the same pair and M5 entry candle are suppressed. Scan state and the signal log are stored in `bot1/state.json` and `bot1/signals.csv`.
- Any market-data or logging failure is shown as a failed workflow run. A normal final price-distance rejection is logged as a filtered setup, not a scanner failure.
- GitHub Actions scheduling is best-effort and is not guaranteed to execute at an exact five-minute interval.

## Data and risk
BiQuote public OHLC and quote data are not broker-verified and can differ from broker bid/ask, spread, and execution. Verify the broker quote before acting. Forward-test before risking money.
