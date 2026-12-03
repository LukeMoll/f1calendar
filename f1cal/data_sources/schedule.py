"""
    Interfacing with https://github.com/sportstimes/f1 (available at https://f1calendar.com/)
"""

import datetime as dt
from calendar import month_abbr as month_abbrs
from operator import attrgetter
from pathlib import Path
import re
from typing import Any, Literal, NamedTuple, Optional

import icalendar
import requests

_ICS_CACHE_DIR = (Path(__file__).parent / "cache").absolute()

_SessionType = Literal["p1", "p2", "p3", "qualifying", "sprint", "gp"]
def _make_url(*sessions : _SessionType):
    """
    Make an ICS url that includes the specified sessions. Defaults to just Grands Prix.
    """
    if len(sessions) == 0:
        sessions = ("gp",)

    return f"https://files-f1.motorsportcalendars.com/f1-calendar_{'_'.join(sessions)}.ics"

def _fetch_ics(*sessions : _SessionType) -> icalendar.Calendar:
    """
        If this ICS is already downloaded, load it from file
        Otherwise, make a web request.

        TODO:
         - Don't return over-qualified .ics files (eg. containing all sessions when only gp is specified) OR
         - Filter returned Calendar to only contain the desired types.
         - Save fetched Calendar to .ics file after request
         - Add way to ignore too-old .ics files.
    """

    if len(sessions) == 0:
        raise ValueError("Must specify at least one session type!")

    for filepath in _ICS_CACHE_DIR.iterdir():
        if filepath.suffix == ".ics" and all(s in filepath.name for s in sessions):
            break
    else:
        url = _make_url(sessions)
        print(f"Falling back to {url}")
        res = requests.get(_make_url(sessions))
        return icalendar.Calendar.from_ical(res.content)

    print(f"Loading ical from {filepath}")
    return icalendar.Calendar.from_ical(filepath, False)

_UTC = dt.timezone.utc
def _now() -> dt.datetime:
    """
    Returns the current dt
    """
    # f1calendar.com returns times in UTC.
    return dt.datetime.now(_UTC)

# Public functions
# These could be methods on an object (that's just downloaded the current season all-session calendar)
# However, since we plan to implement caching anyway, and performance isn't too important, this will
# make development easier in the short-term, without being too difficult to refactor later.

# Seasons
# Functions should operate [by default] on the current F1 season. After the last race of the season, the
# "current" season should be next year's (even before January 1st).

def get_all_grands_prix() -> list[icalendar.Event]:
    cal = _fetch_ics("gp")

    evts: list[icalendar.Event] = []

    for event in cal.events:
        if "Grand Prix" in event.categories:
            evts.append(event)

    return evts
    

def get_remaining_grands_prix(now=_now()) -> list[icalendar.Event]:
    """
        Return all grands prix that haven't finished (reached their scheduled "end" time) yet.
    """

    evts : list[icalendar.Event] = []

    for event in get_all_grands_prix():
        if now < event.DTEND:
            evts.append(event)

    return evts

def get_next_grands_prix(now=_now()) -> Optional[icalendar.Event]:
    """
        Return the earliest Grand Prix that hasn't started:
         - From this season if the season has at least one race left
         - From next season if the calendar is available
         - None if this season has no races remaining and next season's calendar is not available.
    """

    for event in sorted(get_all_grands_prix(), key=attrgetter("DTSTART"), reverse=False):
        if now < event.DTSTART:
            return event

    return None

def get_sessions_for_round(now=_now()) -> Optional[list[icalendar.Event]]:
    """
        If the current week contains a Grands Prix, return a list of all F1 sessions.
        Else, return None.
    """

    cal = _fetch_ics("p1", "p2", "p3", "qualifying", "sprint", "gp")

    # ASSUMPTION: All the sessions in a round are in the same week (bounded at midnight UTC on Monday)
    week_start = dt.datetime.combine(now.date(), dt.time(0, 0, tzinfo=_UTC))    
    # Set weekday=0 (Monday)
    week_start -= dt.timedelta(days=week_start.weekday())
    
    # ASSUMPTION: see above
    week_end = dt.datetime.combine(now.date(), dt.time(23,59,59, tzinfo=_UTC))
    # Set weekday=6 (Sunday)
    week_end += dt.timedelta(days=6-week_end.weekday())

    def _predicate(ev: icalendar.Event) -> bool:
        return week_start < ev.DTSTART < week_end

    evts = list(filter(_predicate, cal.events))

    if len(evts) == 0:
        return None
    else:
        return evts

def is_sprint_round(now=_now()) -> bool:
    sessions = get_sessions_for_round(now)

    if sessions is None: return False

    for sess in sessions:
        if "Sprint" in sess.categories:
            return True
    return False

class _SessionName(NamedTuple):
    session: str
    round: str

def split_session_summary(ev: icalendar.Event) -> _SessionName:
    # Session quantifier is lazy, so that it tries to pick up the first opening bracket.
    pattern = r"F1:\s+(?P<session>.+?)\s+\((?P<round>.+)\)"

    if match := re.match(pattern, ev.summary):
        return _SessionName(session=match.group("session"), round=match.group("round"))
    else:
        raise ValueError(f"Event summary '{ev.summary}' did not match pattern")

if __name__ == "__main__":
    # Print all rounds in a slightly-nice format.

    gp_rounds : dict[Any, list[icalendar.Event]] = {
        gp.summary: get_sessions_for_round(gp.DTSTART) for gp in get_all_grands_prix()
    }

    for sessions in gp_rounds.values():
        print(sessions[0].DTSTART.year, split_session_summary(sessions[0]).round)
        for session in sessions:
            session_s = split_session_summary(session).session
            dt_s = session.DTSTART
            month = month_abbrs[dt_s.month]
            print("", f"{month} {dt_s.day:2}",f"{dt_s.hour:2}:{dt_s.minute:02}Z", session_s)

        print()