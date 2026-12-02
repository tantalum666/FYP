"""Fictional adults enrolled for the classroom carrier and their issued-ticket bindings."""

import re

from ..store import DomainError


# The first passenger is the published prebook example, also used by older orders.
PASSENGER = {
    "firstName": "John",
    "lastName": "Doe",
    "middleName": "Joshua",
    "passengerType": 0,
    "birthday": "1996-04-28",
    "gender": "M",
    "nationality": "US",
    "documentType": "passport",
    "documentNumber": "123456789",
    "documentIssueCountry": "US",
    "documentExpiry": "2030-04-28",
}
SECOND_ADULT = {
    **PASSENGER,
    "firstName": "Jane",
    "lastName": "Roe",
    "middleName": "Marie",
    "birthday": "1995-07-12",
    "gender": "F",
    "documentNumber": "987654321",
}
FIXTURES = (PASSENGER, SECOND_ADULT)


def travellers(count):
    if type(count) is not int or not 1 <= count <= len(FIXTURES):
        raise DomainError("FLIGHT_NUITEE_TEST_PARTY", 422)
    return [dict(person) for person in FIXTURES[:count]]


def display_name(person):
    return person["firstName"] + " " + person["lastName"]


def identity(person):
    if not isinstance(person, dict):
        raise ValueError("Missing sandbox traveller")
    result = tuple(
        person.get(key) for key in ("firstName", "lastName", "birthday", "documentNumber")
    )
    if not all(isinstance(value, str) and value.strip() for value in result):
        raise ValueError("Incomplete sandbox traveller identity")
    return tuple(value.strip().casefold() for value in result)


def checked_manifest(people, count):
    expected = {identity(person): person for person in travellers(count)}
    if (
        not isinstance(people, list)
        or len(people) != count
        or {identity(p) for p in people} != expected.keys()
    ):
        raise ValueError("Passenger manifest differs from the reviewed sandbox party")
    # Provider ticket indices refer to its own passenger array, which can be reordered.
    return [expected[identity(person)] for person in people]


def assigned_tickets(entries, people):
    issued = [
        entry
        for entry in entries
        if isinstance(entry, dict) and str(entry.get("status", "")).lower() == "issued"
    ]
    if len(issued) < len(people):
        return []
    numbers, recipients = set(), {}
    for ticket in issued:
        index, number = ticket.get("passengerIndex"), ticket.get("ticketNumber")
        if (
            type(index) is not int
            or not 0 <= index < len(people)
            or index in recipients
            or not isinstance(number, str)
            or not re.fullmatch(r"[0-9]{13}", number)
            or number in numbers
            or identity(ticket) != identity(people[index])
        ):
            raise ValueError("Issued tickets do not map uniquely to the reviewed travellers")
        numbers.add(number)
        recipients[index] = {"name": display_name(people[index]), "ticket_number": number}
    return [recipients[index] for index in range(len(people))]
