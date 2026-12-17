"""Scan Bot 1 every five minutes during the London forex session only."""
from __future__ import annotations

import time
from datetime import datetime, time as clock_time, timedelta, timezone
from zoneinfo import ZoneInfo

from live_bot import scan

INTERVAL_SECONDS = 5 * 60
LONDON = ZoneInfo("Europe/London")


def main() -> None:
    now_utc = datetime.now(timezone.utc)
    now_london = datetime.now(LONDON)

    # GitHub schedules at 07:00 and 11:00 UTC. These map to the 08:00
    # and 12:00 London blocks in both GMT and BST.
    morning_block = now_utc.hour < 9
    start_hour, end_hour = (8, 12) if morning_block else (12, 16)
    session_start = datetime.combine(now_london.date(), clock_time(start_hour), tzinfo=LONDON)
    session_end = datetime.combine(now_london.date(), clock_time(end_hour), tzinfo=LONDON)

    # Wait for the relevant London block if Actions starts a little early.
    while datetime.now(LONDON) < session_start:
        time.sleep(min(60, max(1, (session_start - datetime.now(LONDON)).total_seconds())))

    if datetime.now(LONDON) >= session_end:
        print("Bot 1: scheduled London block has already ended; no out-of-session scan.", flush=True)
        return

    cycles = 0
    while datetime.now(LONDON) < session_end:
        cycle_started = time.monotonic()
        scan()
        cycles += 1
        delay = cycle_started + INTERVAL_SECONDS - time.monotonic()
        remaining = (session_end - datetime.now(LONDON)).total_seconds()
        if delay > 0 and remaining > delay:
            time.sleep(delay)

    print(
        f"Bot 1 London block ended after {cycles} five-minute scan cycles "
        f"({start_hour:02d}:00–{end_hour:02d}:00 Europe/London).",
        flush=True,
    )


if __name__ == "__main__":
    main()
