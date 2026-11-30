# Bot 1 — Free Google Apps Script setup

This runs the existing Bot 1 H1 pullback + M5 mini-BOS signal logic directly in Google Apps Script. It does not place trades.

## 1. Create the Apps Script project
1. Open https://script.google.com/
2. Choose **New project**.
3. Open the repository file [GoogleAppsScript_Bot1.gs](https://github.com/81dwallington-source/Forex-alert-bot/blob/main/bot1/GoogleAppsScript_Bot1.gs).
4. Copy the complete file into the Apps Script editor, replacing the starter function.

## 2. Add Telegram credentials
In Apps Script, open **Project Settings** (gear icon), find **Script Properties**, and add:
- `TELEGRAM_BOT_TOKEN` = the token from BotFather for the Telegram bot already used for Bot 1
- `TELEGRAM_CHAT_ID` = the chat ID that should receive Bot 1 alerts

Do not paste either value into GitHub, this chat, or the source code.

## 3. Authorise and test
1. Select `testBot1Telegram` in the function selector and press **Run**.
2. Approve Google's permissions.
3. Confirm the test message arrives in the intended Telegram chat.

## 4. Install the five-minute trigger
1. Select `installBot1Trigger` and press **Run** once.
2. In Apps Script, open **Triggers** (clock icon).
3. Confirm there is one time-driven trigger for `runBot1`, set to every 5 minutes.

The installer removes any existing trigger for `runBot1` before creating one, preventing duplicate scans.

## Important operating limits
- Google consumer Apps Script currently lists 20,000 URL Fetch calls/day and 90 minutes/day of trigger runtime. The script fetches the 28 M5 feeds on each scan and caches each H1 feed for 55 minutes, keeping the planned normal request volume below the published fetch quota.
- Google time-driven triggers are not a guaranteed exact-to-the-second scheduler. Check the Apps Script **Executions** page to verify the real cadence and failures.
- This script has not been deployed or run inside your Google account. Do not treat Bot 1 as live until the Telegram test succeeds and repeated executions show the expected five-minute cadence.
- Prices come from BiQuote's public feed and are not broker-verified. Alerts are signal-only.
