"""Keep Bot 1 scanning on one Actions runner instead of relying on every cron tick."""
from __future__ import annotations
import time
from live_bot import scan

INTERVAL_SECONDS = 5 * 60
RUN_SECONDS = 345 * 60  # 5h45m; leave a buffer before the next 6-hour schedule.

def main() -> None:
    started = time.monotonic()
    cycles = 0
    while time.monotonic() - started < RUN_SECONDS:
        cycle_started = time.monotonic()
        scan()
        cycles += 1
        delay = cycle_started + INTERVAL_SECONDS - time.monotonic()
        remaining = RUN_SECONDS - (time.monotonic() - started)
        if delay > 0 and remaining > delay:
            time.sleep(delay)
    print(f"Bot 1 continuous session ended after {cycles} scan cycles.", flush=True)

if __name__ == "__main__":
    main()
