from fetch import get_all_enrollments
from tracker import detect_changes, filter_alerts
from notify import send_notification, format_alerts
from config import courses, term
import requests
import logging
import time

logging.basicConfig(
    level=logging.INFO,
    format="%(asctime)s | %(levelname)s | %(message)s"
)

def main():
    crns = list(courses.keys())
    previous_snapshot = get_all_enrollments(term, crns)
    send_notification("CourseMay is Online!")


    while True:
        time.sleep(120)
        try:
            current_snapshot = get_all_enrollments(term, crns)

        except requests.exceptions.HTTPError as e:
            logging.error(f"HTTP error: {e.response.status_code}")
            break

        except requests.exceptions.RequestException:
            logging.warning("Network error. Retrying later.")
            continue

        changes = detect_changes(previous_snapshot, current_snapshot)
        filtered_changes = filter_alerts(changes)

        if filtered_changes:
            try:
                send_notification(format_alerts(filtered_changes))

            except requests.exceptions.RequestException:
                logging.warning("Discord notification failed.")
                continue

        previous_snapshot = current_snapshot
        logging.info("Enrollment check completed.")

if __name__ == "__main__":
    try:
        main()
    except KeyboardInterrupt:
        logging.info("CourseMay stopped.")
        send_notification("CourseMay is Stopped.")
