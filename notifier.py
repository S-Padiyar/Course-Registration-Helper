from __future__ import annotations

import os
from typing import Protocol

import requests
from twilio.base.exceptions import TwilioRestException
from twilio.rest import Client

TRIAL_TEMPLATE_ERROR = 572006
DEFAULT_TRIAL_SMS_TEMPLATE = "sms_account_alerts"


class NotificationError(RuntimeError):
    pass


class Notifier(Protocol):
    """Common interface for alert transports."""

    def send(self, body: str) -> str:
        ...


class NtfyNotifier:
    """Send alerts through an ntfy topic."""

    def __init__(self, dry_run: bool = False):
        self.dry_run = dry_run
        self.server = os.getenv("NTFY_SERVER", "https://ntfy.sh").strip().rstrip("/")
        self.topic = os.getenv("NTFY_TOPIC", "").strip().strip("/")

    def send(self, body: str) -> str:
        if self.dry_run:
            print(f"[dry-run ntfy] {body}")
            return "dry-run"

        if not self.topic:
            raise NotificationError("Missing NTFY_TOPIC env var.")

        response = requests.post(
            f"{self.server}/{self.topic}",
            data=body.encode("utf-8"),
            headers={
                "Title": "GT Course Alert",
                "Priority": "high",
                "Tags": "warning",
            },
            timeout=20,
        )
        response.raise_for_status()
        return "ntfy"


class SmsNotifier:
    """Send alerts by SMS through Twilio."""

    def __init__(self, dry_run: bool = False):
        self.dry_run = dry_run
        self.account_sid = os.getenv("TWILIO_SID", "").strip()
        self.auth_token = os.getenv("TWILIO_AUTH", "").strip()
        self.from_number = self._clean_sms_number(
            os.getenv("TWILIO_SMS_FROM", "").strip()
            or os.getenv("TWILIO_WHATSAPP_FROM", "").strip()
        )
        self.to_number = self._clean_sms_number(
            os.getenv("MY_PHONE_NUMBER", "").strip()
            or os.getenv("MY_WHATSAPP_NUMBER", "").strip()
        )
        self.trial_sms_template = os.getenv(
            "TWILIO_TRIAL_SMS_TEMPLATE",
            DEFAULT_TRIAL_SMS_TEMPLATE,
        ).strip()
        self._client = None

    @staticmethod
    def _clean_sms_number(value: str) -> str:
        return value.removeprefix("whatsapp:").strip()

    def send(self, body: str) -> str:
        if self.dry_run:
            print(f"[dry-run sms] {body}")
            return "dry-run"

        missing = [
            name
            for name, value in [
                ("TWILIO_SID", self.account_sid),
                ("TWILIO_AUTH", self.auth_token),
                ("TWILIO_SMS_FROM", self.from_number),
                ("MY_PHONE_NUMBER", self.to_number),
            ]
            if not value
        ]
        if missing:
            raise NotificationError(
                "Missing SMS/Twilio env vars: " + ", ".join(missing)
            )

        if self._client is None:
            self._client = Client(self.account_sid, self.auth_token)

        try:
            message = self._client.messages.create(
                body=body,
                from_=self.from_number,
                to=self.to_number,
            )
        except TwilioRestException as exc:
            if exc.code != TRIAL_TEMPLATE_ERROR or not self.trial_sms_template:
                raise
            print(
                "Twilio trial accounts only allow predefined SMS templates. "
                f"Retrying with {self.trial_sms_template!r}."
            )
            message = self._client.messages.create(
                body=self.trial_sms_template,
                from_=self.from_number,
                to=self.to_number,
            )
        return message.sid


def build_notifier(dry_run: bool = False) -> Notifier:
    """Create the configured notification transport."""
    name = os.getenv("NOTIFIER", "ntfy").strip().lower()
    if name == "ntfy":
        return NtfyNotifier(dry_run=dry_run)
    if name == "sms":
        return SmsNotifier(dry_run=dry_run)
    raise NotificationError("NOTIFIER must be 'ntfy' or 'sms'.")


def _status_label(status: str) -> str:
    labels = {
        "open": "OPEN - seats available",
        "waitlist_open": "WAITLIST OPEN - join the waitlist",
        "waitlist_full": "FULL - waitlist full",
        "closed": "CLOSED - no seats or waitlist spots",
    }
    return labels.get(status, status.replace("_", " ").title())


def _status_name(status: str | None) -> str:
    if not status:
        return "Unknown"
    return status.replace("_", " ").title()


def _event_label(current: dict, previous: dict | None, current_snapshot: bool) -> str:
    status = current.get("status")
    old_status = previous.get("status") if previous else None

    if current_snapshot:
        return "Current status"
    if previous is None:
        return "Tracking started"
    if status != old_status:
        return f"Status changed: {_status_name(old_status)} -> {_status_name(status)}"
    return "Course numbers changed"


def _counts(row: dict) -> str:
    return (
        f"{_status_label(row['status'])}\n"
        f"Seats: {row['seats_remaining']}/{row['seats_capacity']} open\n"
        f"Waitlist: {row['wait_remaining']}/{row['wait_capacity']} spots open "
        f"({row['wait_actual']} waiting)"
    )


def format_change_message(
    current: dict,
    previous: dict | None,
    changes: list[str],
    current_snapshot: bool = False,
) -> str:
    """Build the concise user-facing alert text for a course snapshot."""
    event = _event_label(current, previous, current_snapshot)
    instructor = current.get("instructor") or "TBA"
    header = (
        f"{event}: {current['course_name']}\n"
        f"CRN: {current['crn']}\n"
        f"Instructor: {instructor}"
    )
    now = f"Now:\n{_counts(current)}"

    if previous is None or current_snapshot:
        return f"{header}\n{now}"

    # Keep notifications short; the raw change list is useful for decision-making,
    # but the alert itself focuses on the course's current actionable state.
    return f"{header}\n{now}"
