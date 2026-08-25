from __future__ import annotations

from dataclasses import dataclass

import db
from fetcher import GTBannerClient, WatchedCourse
from notifier import Notifier, format_change_message


WATCHED_FIELDS = [
    "status",
    "seats_remaining",
    "seats_capacity",
    "wait_remaining",
    "wait_actual",
    "wait_capacity",
]


@dataclass(frozen=True)
class CheckResult:
    checked: int
    alerted: int
    stored: int


def find_changes(previous: dict | None, current: dict) -> list[str]:
    """Return the watched fields whose stored values changed."""
    if previous is None:
        return []

    changes: list[str] = []
    for field in WATCHED_FIELDS:
        if previous.get(field) != current.get(field):
            changes.append(f"{field} {previous.get(field)} -> {current.get(field)}")
    return changes


def status_changed(previous: dict | None, current: dict) -> bool:
    """Only status transitions should trigger recurring alerts."""
    return previous is not None and previous.get("status") != current.get("status")


class CourseTracker:
    def __init__(self, client: GTBannerClient, notifier: Notifier):
        self.client = client
        self.notifier = notifier

    def check_once(
        self,
        watches: list[WatchedCourse],
        notify_on_first_seen: bool = False,
        notify_current: bool = False,
    ) -> CheckResult:
        """Fetch watched sections, alert on relevant changes, and store snapshots."""
        db.init_db()
        checked = 0
        alerted = 0
        stored = 0

        for watch in watches:
            sections = self.client.fetch(watch)
            for section in sections:
                checked += 1
                current = section.to_db_row()
                previous = db.get_section(section.crn)
                changes = find_changes(previous, current)

                should_alert = notify_current or status_changed(previous, current) or (
                    previous is None and notify_on_first_seen
                )
                if should_alert:
                    message = format_change_message(
                        current,
                        previous,
                        changes or ["first observation"],
                        current_snapshot=notify_current and not changes,
                    )
                    self.notifier.send(message)
                    alerted += 1

                db.upsert_section(current)
                stored += 1

        return CheckResult(checked=checked, alerted=alerted, stored=stored)
