from __future__ import annotations

import html
import re
import time
from dataclasses import asdict, dataclass, replace
from datetime import datetime, timezone
from typing import Any, Iterable

import requests

BASE_URL = "https://registration.banner.gatech.edu/StudentRegistrationSsb/ssb"
PAGE_SIZE = 500


class CourseFetchError(RuntimeError):
    """Raised when Banner cannot return a usable course result."""

    pass


@dataclass(frozen=True)
class WatchedCourse:
    """A course watch can target either a CRN or every section of a course."""

    term: str
    crn: str | None = None
    subject: str | None = None
    course_number: str | None = None

    @property
    def label(self) -> str:
        if self.crn:
            return f"{self.term}:{self.crn}"
        return f"{self.term}:{self.subject}:{self.course_number}"


@dataclass(frozen=True)
class CourseSection:
    """Normalized section data stored locally and used by notifications."""

    crn: str
    course_name: str
    instructor: str
    term: str
    seats_capacity: int
    seats_actual: int
    seats_remaining: int
    wait_capacity: int
    wait_actual: int
    wait_remaining: int
    status: str
    last_checked: str

    def to_db_row(self) -> dict:
        return asdict(self)


def parse_watchlist(raw: str) -> list[WatchedCourse]:
    """
    Accepts comma/semicolon/newline-separated items:
    - TERM:CRN, for one exact section
    - TERM:SUBJECT:NUMBER, for every matching section
    """
    courses: list[WatchedCourse] = []
    for chunk in re.split(r"[,;\n]+", raw or ""):
        value = chunk.strip()
        if not value:
            continue

        parts = [part.strip() for part in value.split(":") if part.strip()]
        if len(parts) == 2:
            term, crn = parts
            courses.append(WatchedCourse(term=term, crn=crn))
        elif len(parts) == 3:
            term, subject, course_number = parts
            courses.append(
                WatchedCourse(
                    term=term,
                    subject=subject.upper(),
                    course_number=course_number,
                )
            )
        else:
            raise ValueError(
                f"Bad watchlist item '{value}'. Use TERM:CRN or TERM:SUBJECT:NUMBER."
            )
    return courses


def _as_int(value: object, default: int = 0) -> int:
    if value in (None, ""):
        return default
    try:
        return int(float(str(value).strip()))
    except (TypeError, ValueError):
        return default


def _as_bool(value: object) -> bool:
    if isinstance(value, bool):
        return value
    return str(value).strip().lower() in {"true", "t", "yes", "y", "1"}


def _derive_status(seats_remaining: int, wait_capacity: int, wait_remaining: int) -> str:
    if seats_remaining > 0:
        return "open"
    if wait_remaining > 0:
        return "waitlist_open"
    if wait_capacity > 0:
        return "waitlist_full"
    return "closed"


class GTBannerClient:
    """Client for the Georgia Tech Banner registration search endpoints."""

    def __init__(self, base_url: str = BASE_URL, timeout: int = 20):
        self.base_url = base_url.rstrip("/")
        self.timeout = timeout
        self.unique_session_id = f"12345{int(time.time() * 1000)}"
        self.session = requests.Session()
        self.session.headers.update(
            {
                "Accept": "application/json, text/javascript, */*; q=0.01",
                "User-Agent": "gt-course-watcher/1.0",
                "X-Requested-With": "XMLHttpRequest",
            }
        )

    def _request(self, method: str, url: str, **kwargs: Any) -> requests.Response:
        response = self.session.request(method, url, timeout=self.timeout, **kwargs)
        response.raise_for_status()
        return response

    def _prime_term(self, term: str) -> None:
        # Banner expects a term-selection request before search endpoints return
        # consistent results for a session.
        term_page = self._request(
            "GET",
            f"{self.base_url}/term/termSelection",
            params={"mode": "search"},
        )
        token = self._extract_synchronizer_token(term_page.text)
        headers = {"Content-Type": "application/x-www-form-urlencoded"}
        if token:
            headers["X-Synchronizer-Token"] = token
            self.session.headers["X-Synchronizer-Token"] = token

        response = self._request(
            "POST",
            f"{self.base_url}/term/search",
            params={"mode": "search"},
            data={
                "term": term,
                "studyPath": "",
                "studyPathText": "",
                "startDatepicker": "",
                "endDatepicker": "",
                "uniqueSessionId": self.unique_session_id,
            },
            headers=headers,
        )
        if response.headers.get("content-type", "").startswith("application/json"):
            payload = response.json()
            if payload.get("success") is False:
                raise CourseFetchError(f"GT Banner rejected term {term}: {payload}")

    @staticmethod
    def _extract_synchronizer_token(page_text: str) -> str | None:
        match = re.search(
            r'<meta\s+name=["\']synchronizerToken["\']\s+content=["\']([^"\']+)["\']',
            page_text,
            re.IGNORECASE,
        )
        return match.group(1) if match else None

    def fetch(self, watch: WatchedCourse) -> list[CourseSection]:
        """Fetch and normalize all sections matching one watch entry."""
        self._prime_term(watch.term)
        rows = self._search_rows(watch)

        if watch.crn:
            rows = [
                row
                for row in rows
                if str(row.get("courseReferenceNumber", "")).strip() == watch.crn
            ]
            if not rows:
                # Exact CRN searches can disappear from the grid while the
                # enrollment endpoint still has counts, so fall back to it.
                return [self._fetch_crn_enrollment(watch.term, watch.crn)]

        if not rows:
            raise CourseFetchError(f"No GT section matched {watch.label}.")

        sections = [self._row_to_section(watch.term, row) for row in rows]
        if watch.crn:
            return [self._enrich_section(section) for section in sections]
        return sections

    def fetch_many(self, watches: Iterable[WatchedCourse]) -> list[CourseSection]:
        sections: list[CourseSection] = []
        for watch in watches:
            sections.extend(self.fetch(watch))
        return sections

    def _search_rows(self, watch: WatchedCourse) -> list[dict[str, Any]]:
        params = {
            "txt_term": watch.term,
            "startDatepicker": "",
            "endDatepicker": "",
            "uniqueSessionId": self.unique_session_id,
            "pageOffset": 0,
            "pageMaxSize": PAGE_SIZE,
            "sortColumn": "subjectDescription",
            "sortDirection": "asc",
        }
        if watch.crn:
            params["txt_keywordexact"] = watch.crn
        else:
            params["txt_subject"] = watch.subject
            params["txt_courseNumber"] = watch.course_number

        response = self._request(
            "GET",
            f"{self.base_url}/searchResults/searchResults",
            params=params,
        )
        payload = response.json()
        if payload.get("success") is False:
            raise CourseFetchError(f"GT Banner search failed for {watch.label}: {payload}")
        return payload.get("data") or []

    def _row_to_section(self, term: str, row: dict[str, Any]) -> CourseSection:
        seats_actual = _as_int(row.get("enrollment"))
        seats_capacity = _as_int(row.get("maximumEnrollment"))
        seats_remaining = _as_int(
            row.get("seatsAvailable"),
            max(seats_capacity - seats_actual, 0),
        )
        wait_actual = _as_int(row.get("waitCount"))
        wait_capacity = _as_int(row.get("waitCapacity"))
        wait_remaining = _as_int(
            row.get("waitAvailable"),
            max(wait_capacity - wait_actual, 0),
        )

        if not _as_bool(row.get("openSection")) and seats_remaining > 0:
            seats_remaining = 0

        subject_course = row.get("subjectCourse") or " ".join(
            str(part)
            for part in [row.get("subject"), row.get("courseNumber")]
            if part
        )
        title = html.unescape(str(row.get("courseTitle") or "")).strip()
        section = str(row.get("sequenceNumber") or "").strip()
        bits = [str(subject_course).strip()]
        if section:
            bits.append(f"section {section}")
        if title:
            bits.append(title)

        return CourseSection(
            crn=str(row.get("courseReferenceNumber", "")).strip(),
            course_name=" - ".join(bits),
            instructor=self._extract_instructor(row),
            term=term,
            seats_capacity=seats_capacity,
            seats_actual=seats_actual,
            seats_remaining=seats_remaining,
            wait_capacity=wait_capacity,
            wait_actual=wait_actual,
            wait_remaining=wait_remaining,
            status=_derive_status(seats_remaining, wait_capacity, wait_remaining),
            last_checked=datetime.now(timezone.utc).isoformat(timespec="seconds"),
        )

    @staticmethod
    def _extract_instructor(row: dict) -> str:
        faculty = row.get("faculty") or row.get("facultyList") or []
        names: list[str] = []

        if isinstance(faculty, list):
            for item in faculty:
                if isinstance(item, dict):
                    name = (
                        item.get("displayName")
                        or item.get("name")
                        or item.get("instructorName")
                    )
                    if name:
                        names.append(str(name).strip())
                elif item:
                    names.append(str(item).strip())
        elif isinstance(faculty, str):
            names.append(faculty.strip())

        for key in ["instructor", "instructorName", "facultyName"]:
            value = row.get(key)
            if value:
                names.append(str(value).strip())

        unique_names = []
        for name in names:
            if name and name not in unique_names:
                unique_names.append(name)

        return ", ".join(unique_names) if unique_names else "TBA"

    def _fetch_crn_enrollment(self, term: str, crn: str) -> CourseSection:
        response = self._request(
            "POST",
            f"{self.base_url}/searchResults/getEnrollmentInfo",
            data={"term": term, "courseReferenceNumber": crn},
            headers={"Content-Type": "application/x-www-form-urlencoded"},
        )
        text = response.text
        seats_actual = self._extract_enrollment_number(text, "Enrollment Actual")
        seats_capacity = self._extract_enrollment_number(text, "Enrollment Maximum")
        seats_remaining = self._extract_enrollment_number(
            text,
            "Enrollment Seats Available",
            max(seats_capacity - seats_actual, 0),
        )
        wait_capacity = self._extract_enrollment_number(text, "Waitlist Capacity")
        wait_actual = self._extract_enrollment_number(text, "Waitlist Actual")
        wait_remaining = self._extract_enrollment_number(
            text,
            "Waitlist Seats Available",
            max(wait_capacity - wait_actual, 0),
        )

        course_name, instructor = self._fetch_crn_metadata(term, crn)

        return CourseSection(
            crn=crn,
            course_name=course_name or f"CRN {crn}",
            instructor=instructor or "TBA",
            term=term,
            seats_capacity=seats_capacity,
            seats_actual=seats_actual,
            seats_remaining=seats_remaining,
            wait_capacity=wait_capacity,
            wait_actual=wait_actual,
            wait_remaining=wait_remaining,
            status=_derive_status(seats_remaining, wait_capacity, wait_remaining),
            last_checked=datetime.now(timezone.utc).isoformat(timespec="seconds"),
        )

    def _enrich_section(self, section: CourseSection) -> CourseSection:
        if section.instructor != "TBA" and not section.course_name.startswith("CRN "):
            return section

        course_name, instructor = self._fetch_crn_metadata(section.term, section.crn)
        return replace(
            section,
            course_name=course_name or section.course_name,
            instructor=instructor or section.instructor,
        )

    def _fetch_crn_metadata(self, term: str, crn: str) -> tuple[str | None, str | None]:
        course_name = self._fetch_class_name(term, crn)
        instructor = self._fetch_instructor(term, crn)
        return course_name, instructor

    def _fetch_class_name(self, term: str, crn: str) -> str | None:
        response = self._request(
            "POST",
            f"{self.base_url}/searchResults/getClassDetails",
            data={"term": term, "courseReferenceNumber": crn},
            headers={"Content-Type": "application/x-www-form-urlencoded"},
        )
        text = response.text
        subject = self._extract_html_id(text, "subject")
        course_number = self._extract_html_id(text, "courseDisplay")
        section = self._extract_html_id(text, "sectionNumber")
        title = self._extract_html_id(text, "courseTitle")

        bits = [" ".join(part for part in [subject, course_number] if part).strip()]
        if section:
            bits.append(f"section {section}")
        if title:
            bits.append(title)

        bits = [bit for bit in bits if bit]
        return " - ".join(bits) if bits else None

    def _fetch_instructor(self, term: str, crn: str) -> str | None:
        response = self._request(
            "GET",
            f"{self.base_url}/searchResults/getFacultyMeetingTimes",
            params={"term": term, "courseReferenceNumber": crn},
        )
        payload = response.json()
        names: list[str] = []
        for item in payload.get("fmt") or []:
            for faculty in item.get("faculty") or []:
                name = faculty.get("displayName") if isinstance(faculty, dict) else None
                if name and name not in names:
                    names.append(str(name).strip())
        return ", ".join(names) if names else None

    @staticmethod
    def _extract_html_id(text: str, element_id: str) -> str | None:
        match = re.search(
            rf'id=["\']{re.escape(element_id)}["\'][^>]*>(.*?)</span>',
            text,
            re.IGNORECASE | re.DOTALL,
        )
        if not match:
            return None
        value = re.sub(r"<[^>]+>", "", match.group(1))
        value = html.unescape(value).strip()
        return value or None

    @staticmethod
    def _extract_enrollment_number(text: str, label: str, default: int = 0) -> int:
        escaped = re.escape(label)
        match = re.search(
            rf"{escaped}:\s*</span>\s*<span[^>]*>\s*([0-9]+)",
            text,
            re.IGNORECASE,
        )
        return _as_int(match.group(1), default) if match else default
