def detect_changes(previous: dict, current: dict) -> dict:
    dictionary = {}
    for crn, enrollments in previous.items():
        new_items = {}
        for text, number in enrollments.items():
            new_items[text] = current[crn][text] - number
        dictionary[crn] = new_items

    return dictionary

def filter_alerts(changes: dict) -> dict:
    dictionary = {}
    for crn, enrollments in changes.items():
        new_items = {}
        for text, number in enrollments.items():
            if (text == "Enrollment Seats Available" or text == "Waitlist Seats Available"):
                if (number > 0):
                    new_items[text] = number
        if (len(new_items) != 0):
            dictionary[crn] = new_items

    return dictionary