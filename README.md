# GT Course Registration Watcher

A small Python watcher for Georgia Tech OSCAR/Banner course availability. It polls configured course sections, stores the latest snapshot in SQLite, and sends an alert when a course status changes, such as when seats open or waitlist spots become available.

## Features

- Watches one exact CRN or every section of a subject/course number.
- Tracks seats, waitlist capacity, waitlist availability, instructor, and status.
- Stores the latest known snapshot in `tracker.db`.
- Sends alerts through either [ntfy](https://ntfy.sh/) or Twilio SMS.
- Supports one-off checks, dry runs, and test messages.

## Project Structure

```text
.
|-- main.py          # CLI entry point and polling loop
|-- fetcher.py       # Georgia Tech Banner client and response normalization
|-- tracker.py       # Change detection, alert decisions, and persistence flow
|-- notifier.py      # ntfy and Twilio notification transports
|-- db.py            # SQLite schema and snapshot storage helpers
|-- test.py          # Unit tests for parsing, change detection, and messages
|-- requirements.txt # Python dependencies
`-- .env.example     # Configuration template
```

## Requirements

- Python 3.12 or newer
- Internet access to Georgia Tech Banner
- One notification backend:
  - ntfy topic, or
  - Twilio SMS credentials

## Setup

Create and activate a virtual environment:

```powershell
python -m venv venv
.\venv\Scripts\Activate.ps1
```

Install dependencies:

```powershell
pip install -r requirements.txt
```

Create your local environment file:

```powershell
Copy-Item .env.example .env
```

Edit `.env` with your courses and notification settings.

## Configuration

### Required

`WATCHED_COURSES` defines what to monitor. Separate items with commas, semicolons, or new lines.

Supported formats:

```text
TERM:CRN
TERM:SUBJECT:COURSE_NUMBER
```

Examples:

```text
WATCHED_COURSES=202608:87086
WATCHED_COURSES=202608:CS:1332,202608:MATH:1554
```

### Polling

```text
CHECK_INTERVAL_SECONDS=300
NOTIFY_ON_FIRST_SEEN=true
SEND_STARTUP_SUMMARY=true
DRY_RUN=false
```

- `CHECK_INTERVAL_SECONDS`: seconds between polling attempts.
- `NOTIFY_ON_FIRST_SEEN`: send an alert when a watched section is first stored.
- `SEND_STARTUP_SUMMARY`: send the current status during the first check after startup.
- `DRY_RUN`: print alerts instead of sending them.

### ntfy Alerts

```text
NOTIFIER=ntfy
NTFY_TOPIC=your-private-topic-name
NTFY_SERVER=https://ntfy.sh
```

Subscribe to the same topic in the ntfy app or web UI to receive alerts.

### Twilio SMS Alerts

```text
NOTIFIER=sms
TWILIO_SID=your_account_sid
TWILIO_AUTH=your_auth_token
TWILIO_SMS_FROM=+15551234567
MY_PHONE_NUMBER=+15557654321
```

For Twilio trial accounts, the app can retry with a configured template:

```text
TWILIO_TRIAL_SMS_TEMPLATE=sms_account_alerts
```

## Usage

Send a test notification:

```powershell
python main.py --test-message
```

Run one check and exit:

```powershell
python main.py --once
```

Run continuously:

```powershell
python main.py
```

Preview alerts without sending:

```powershell
python main.py --once --dry-run
```

## Testing

Run the unit tests:

```powershell
python -m unittest test.py
```

## Data and Generated Files

- `.env` contains local secrets and should not be committed.
- `tracker.db` is the local SQLite snapshot store and can be deleted to reset tracked state.
- `venv/`, `__pycache__/`, and `*.pyc` are generated locally and should stay out of commits.

## Notes

The watcher depends on Georgia Tech Banner endpoints and page structure. If Banner changes its responses, update `fetcher.py` first; it is the only module that should need to know about Banner-specific payloads and HTML snippets.
