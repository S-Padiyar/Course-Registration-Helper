from unittest.mock import patch
from main import main

previous = {
    "31306": {
        "Enrollment Seats Available": 0,
        "Waitlist Seats Available": 0
    }
}

current = {
    "31306": {
        "Enrollment Seats Available": 2,
        "Waitlist Seats Available": 1
    }
}

with patch("main.get_all_enrollments",
           side_effect=[previous, current, KeyboardInterrupt]):

    with patch("main.time.sleep"):
        try:
            main()
        except KeyboardInterrupt:
            print("Simulation completed!")