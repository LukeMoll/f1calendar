"""
    Interfacing with https://github.com/sportstimes/f1 (available at https://f1calendar.com/)
"""

from typing import Literal

import icalendar

import requests

__all__ = ["get_next_grand_prix", "get_all_upcoming_grands_prix"]

_Sessions_t = Literal["p1", "p2", "p3", "qualifying", "sprint", "gp"]
def _make_url(*sessions : _Sessions_t):
    """
    Make an ICS url that includes the specified sessions. Defaults to just Grands Prix.
    """
    if len(sessions) == 0:
        sessions = ("gp",)

    return f"https://files-f1.motorsportcalendars.com/f1-calendar_{'_'.join(sessions)}.ics"


# TODO: add cached ICS from filesystem.

def fetch_ics() -> icalendar.Calendar:
    # Fetch the URL
    res = requests.get(_make_url("gp"))
    # Decode the ICS

    # TODO: check response code?
    # otherwise throw an exception so the caller can say "data unavailable" or something

    ics = icalendar.Calendar.from_ical(res.content)

    return ics


def get_next_grand_prix() -> icalendar.Event:
    ics = fetch_ics()  # TODO: use cached ICS or pass by parameter.

    # TODO: this isn't correct; need to filter only events in the future(ish)
    all_events = sorted(ics.events, key=lambda ev: ev.DTSTART)
    nextgp = next(iter(all_events))

    return nextgp

    # Find the next Event that isn't in the past
    # Depending on how convenient the `icalendar` object is to work with, we could define a new object
    # to deal with F1 events.


def get_all_upcoming_grands_prix():
    ...
    # Probably need to define some logic for whether we're interested in this season or next season
    # For now, can return all the Events between now and the end of the calendar year.
