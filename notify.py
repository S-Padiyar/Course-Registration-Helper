import os
import requests
from dotenv import load_dotenv
from config import courses

load_dotenv()

WEBHOOK_URL = os.getenv("WEBHOOK_URL")

def send_notification(message: str) -> None:
    payload = {
        "content": message,
        "username": "CourseMay"
    }

    response = requests.post(WEBHOOK_URL, json=payload, timeout=5)
    response.raise_for_status()

def format_alerts(alerts: dict) -> str:
    text = ["**Course Availability Update**"]

    for crn, enrollments in alerts.items():
        text.append(f"\n**{courses[crn]}** (CRN: {crn})")

        for field, number in enrollments.items():
            if field == "Enrollment Seats Available":
                text.append(f"- Regular Seats: +{number}")
            elif field == "Waitlist Seats Available":
                text.append(f"- Waitlist Spots: +{number}")

    return "\n".join(text)
