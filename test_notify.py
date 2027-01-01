from notify import format_alerts
from notify import send_notification

alerts = {
    "31306": {
        "Enrollment Seats Available": 2,
        "Waitlist Seats Available": 1
    },
    "21207": {
        "Waitlist Seats Available": 3
    }
}

expected = (
    "**Course Availability Update**\n"
    "\n**CRN: 31306**\n"
    "- Regular Seats: +2\n"
    "- Waitlist Spots: +1\n"
    "\n**CRN: 21207**\n"
    "- Waitlist Spots: +3"
)

send_notification(format_alerts(alerts))