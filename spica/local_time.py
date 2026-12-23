"""Local clock conversions using the system rules for the requested date."""

from __future__ import annotations

from datetime import date, datetime, time as wall_time, timedelta, tzinfo
import time as _time

_ZERO = timedelta(0)
_SECOND = timedelta(seconds=1)
_EPOCH = datetime(1970, 1, 1)
# What the platform clock refuses: Windows reads no moment before 1970 (a test clock pinned at 0).
_OUT_OF_RANGE = (OSError, OverflowError, ValueError)


def _platform_instant(naive: datetime) -> float:
    """The instant a naive local wall time names, by the system's rules (fold respected)."""
    return naive.timestamp()


def _platform_wall(stamp: int) -> datetime:
    """An instant's naive local wall time, with ``fold`` set on the later of two repeats."""
    return datetime.fromtimestamp(stamp)


def _wall_seconds(wall: datetime) -> int:
    """A wall time counted in seconds as if it were UTC; microseconds dropped."""
    return (wall.replace(tzinfo=None, microsecond=0, fold=0) - _EPOCH) // _SECOND


def _instant(wall: datetime) -> float:
    naive = wall.replace(tzinfo=None, microsecond=0)
    try:
        return _platform_instant(naive)
    except _OUT_OF_RANGE:
        # Outside the platform clock: the wall time at the zone's standard offset.
        return _wall_seconds(naive) + _time.timezone


class _LocalZone(tzinfo):
    """The operating system's local zone; every offset is the system's for that instant."""

    def utcoffset(self, dt):
        if dt is None:
            return timedelta(seconds=_time.localtime().tm_gmtoff)
        return timedelta(seconds=round(_wall_seconds(dt) - _instant(dt)))

    def dst(self, dt):
        # Standard offset of the current rules; any surplus is daylight saving.
        surplus = self.utcoffset(dt) - timedelta(seconds=-_time.timezone)
        return surplus if surplus > _ZERO else _ZERO

    def tzname(self, dt):
        try:
            return (_time.localtime(_instant(dt)) if dt is not None else _time.localtime()).tm_zone
        except _OUT_OF_RANGE:
            return _time.tzname[0]

    def fromutc(self, dt):
        if dt.tzinfo is not self:
            raise ValueError('fromutc: dt.tzinfo is not self')
        stamp = (dt.replace(tzinfo=None) - _EPOCH) // _SECOND
        try:
            wall = _platform_wall(stamp)
        except _OUT_OF_RANGE:
            wall = _EPOCH + timedelta(seconds=stamp - _time.timezone)
        return wall.replace(microsecond=dt.microsecond, tzinfo=self)

    def __reduce__(self):
        # One zone per process: copies and pickles resolve to the module's ``LOCAL``.
        return 'LOCAL'

    def __repr__(self):
        return 'spica.local_time.LOCAL'


LOCAL = _LocalZone()


def now() -> datetime:
    """This moment on the computer's clock."""
    return datetime.fromtimestamp(_time.time(), LOCAL)


def at(timestamp: float) -> datetime:
    """An instant as the computer's local date and time."""
    return datetime.fromtimestamp(timestamp, LOCAL)


def day(timestamp: float) -> date:
    """The computer's local calendar day of an instant."""
    return at(timestamp).date()


def stamp(on: date, clock: wall_time) -> float:
    """The instant a local wall time on a local day names."""
    return datetime.combine(on, clock, LOCAL).timestamp()
