from __future__ import annotations

import argparse
import os
import sys
import time
from dataclasses import dataclass

from dotenv import load_dotenv

from fetcher import CourseFetchError, GTBannerClient, WatchedCourse, parse_watchlist
from notifier import build_notifier
from tracker import CourseTracker


@dataclass(frozen=True)
class AppConfig:
    watches: list[WatchedCourse]
    interval_seconds: int
    dry_run: bool
    notify_on_first_seen: bool
    send_startup_summary: bool


def env_bool(name: str, default: bool = False) -> bool:
    """Read common truthy/falsey environment values."""
    value = os.getenv(name)
    if value is None:
        return default
    return value.strip().lower() in {"1", "true", "yes", "y", "on"}


def build_parser() -> argparse.ArgumentParser:
    parser = argparse.ArgumentParser(
        description="Watch Georgia Tech OSCAR course seats/waitlists and send alerts."
    )
    parser.add_argument(
        "--once",
        action="store_true",
        help="Check once, then exit.",
    )
    parser.add_argument(
        "--test-message",
        action="store_true",
        help="Send a test alert and exit.",
    )
    parser.add_argument(
        "--dry-run",
        action="store_true",
        help="Print alerts instead of sending them.",
    )
    return parser


def load_config(dry_run: bool) -> AppConfig:
    """Load runtime settings from CLI flags and environment variables."""
    return AppConfig(
        watches=parse_watchlist(os.getenv("WATCHED_COURSES", "")),
        interval_seconds=int(os.getenv("CHECK_INTERVAL_SECONDS", "300")),
        dry_run=dry_run,
        notify_on_first_seen=env_bool("NOTIFY_ON_FIRST_SEEN", True),
        send_startup_summary=env_bool("SEND_STARTUP_SUMMARY", True),
    )


def main() -> int:
    load_dotenv()
    args = build_parser().parse_args()
    dry_run = args.dry_run or env_bool("DRY_RUN", False)

    notifier = build_notifier(dry_run=dry_run)

    if args.test_message:
        sid = notifier.send("GT course watcher test message. Alerts are wired up.")
        print(f"Test message sent: {sid}")
        return 0

    config = load_config(dry_run)

    if not config.watches:
        print(
            "Set WATCHED_COURSES in .env first. Example: WATCHED_COURSES=202608:87086"
        )
        return 2

    tracker = CourseTracker(GTBannerClient(), notifier)
    first_check = True

    try:
        while True:
            try:
                result = tracker.check_once(
                    config.watches,
                    notify_on_first_seen=config.notify_on_first_seen,
                    notify_current=config.send_startup_summary and first_check,
                )
                first_check = False
                print(
                    f"Checked {result.checked} section(s), "
                    f"sent {result.alerted} alert(s), stored {result.stored} snapshot(s)."
                )
            except CourseFetchError as exc:
                print(f"GT Banner fetch failed: {exc}", file=sys.stderr)
            except Exception as exc:
                print(f"Watcher failed: {exc}", file=sys.stderr)
                if args.once:
                    return 1

            if args.once:
                return 0

            time.sleep(config.interval_seconds)
    except KeyboardInterrupt:
        print("\nWatcher stopped.")
        return 0


if __name__ == "__main__":
    raise SystemExit(main())
