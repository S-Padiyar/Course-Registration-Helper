import os
import requests

WEBHOOK_URL = "https://discord.com/api/webhooks/1570184420227551335/NQICtIaYS9JRKYENZ4_Eun_Xw1ccBA-vCgAtVszm0eYK17qIrM_-Fxq2GdRd7aNAxH-Q"

def send_notification(message: str) -> None:
    payload = {
        "content": message,
        "username": "CourseMay"
    }

    response = requests.post(WEBHOOK_URL, json=payload, timeout=5)
    response.raise_for_status()

send_notification("GT Course Tracker is Online!")