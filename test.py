import unittest

from fetcher import parse_watchlist
from notifier import format_change_message
from tracker import find_changes


class WatchlistTests(unittest.TestCase):
    def test_parse_crn_watch(self):
        watches = parse_watchlist("202608:87086")
        self.assertEqual(len(watches), 1)
        self.assertEqual(watches[0].term, "202608")
        self.assertEqual(watches[0].crn, "87086")

    def test_parse_course_watch(self):
        watches = parse_watchlist("202608:cs:1332")
        self.assertEqual(watches[0].subject, "CS")
        self.assertEqual(watches[0].course_number, "1332")


class ChangeTests(unittest.TestCase):
    def test_detects_opening(self):
        previous = {
            "status": "closed",
            "seats_remaining": 0,
            "seats_capacity": 100,
            "wait_remaining": 0,
            "wait_actual": 5,
            "wait_capacity": 5,
        }
        current = {
            "status": "open",
            "seats_remaining": 1,
            "seats_capacity": 100,
            "wait_remaining": 0,
            "wait_actual": 5,
            "wait_capacity": 5,
        }
        changes = find_changes(previous, current)
        self.assertIn("status closed -> open", changes)
        self.assertIn("seats_remaining 0 -> 1", changes)

    def test_message_names_opening_and_instructor(self):
        previous = {
            "course_name": "CS 1332 - section A - Data Structures",
            "crn": "87086",
            "instructor": "Ada Lovelace",
            "status": "closed",
            "seats_remaining": 0,
            "seats_capacity": 100,
            "wait_remaining": 0,
            "wait_actual": 5,
            "wait_capacity": 5,
        }
        current = dict(previous)
        current["status"] = "open"
        current["seats_remaining"] = 1

        message = format_change_message(
            current,
            previous,
            ["status closed -> open", "seats_remaining 0 -> 1"],
        )
        self.assertIn("Course opened", message)
        self.assertIn("Instructor: Ada Lovelace", message)
        self.assertIn("OPEN - seats available", message)


if __name__ == "__main__":
    unittest.main()
