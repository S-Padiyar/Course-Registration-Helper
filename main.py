import requests
from bs4 import BeautifulSoup

from fetch import get_enrollment, get_all_enrollments
from tracker import detect_changes

BASE_URL = "https://registration.banner.gatech.edu/StudentRegistrationSsb/ssb/searchResults/getEnrollmentInfo"

term = "202702"
crns = ["31306", "21207"]

data = get_all_enrollments(term, crns, BASE_URL);
print(data)