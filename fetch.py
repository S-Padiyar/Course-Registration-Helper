import requests
from bs4 import BeautifulSoup

def get_enrollment(term: str, crn: str, BASE_URL: str) -> dict: 
    params = {
        "term": term,
        "courseReferenceNumber": crn
    }

    response = requests.get(BASE_URL, params=params, timeout=5)
    response.raise_for_status()

    soup = BeautifulSoup(response.content, "html.parser")
    dictionary = {}
    text_array = soup.text.split("\n")
    for text in text_array:
        if (len(text.strip()) == 0):
            continue
        pair = text.split(": ", 1)
        dictionary[pair[0]] = int(pair[1])
    return dictionary

def get_all_enrollments(term: str, crns: list[str], BASE_URL: str) -> dict: 
    dictionary = {}
    for crn in crns:
        dictionary[crn] = get_enrollment(term, crn, BASE_URL)
    return dictionary

