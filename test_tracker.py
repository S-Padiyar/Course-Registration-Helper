from tracker import detect_changes

previous = {
    "31306": {
        "Enrollment Actual": 100,
        "Enrollment Maximum": 100,
        "Enrollment Seats Available": 0
    }
}

current = {
    "31306": {
        "Enrollment Actual": 98,
        "Enrollment Maximum": 105,
        "Enrollment Seats Available": 7
    }
}

expected = {
    "31306": {
        "Enrollment Actual": -2,
        "Enrollment Maximum": 5,
        "Enrollment Seats Available": 7
    }
}

assert detect_changes(previous, current) == expected

print("Test passed!")