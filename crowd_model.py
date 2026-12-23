# crowd_model.py
# Time-of-day crowd prediction for the campus.
#
# Each busy place has a few "peaks" in the day (arrival, tea break, lunch,
# class change, leaving). A peak is a bell curve:
#
#     level(t) = height * exp(-((t - centre) / width)^2 / 2)
#
# The predicted crowd level of a place is the sum of its peaks, capped at 1
# (0 = empty, 1 = packed). Times are hours as decimals: 12.5 = 12:30.
#
# This is a rule-based model built from the college timetable (classes
# 9:00-16:00, tea break about 10:45, lunch 12:30-13:30, longer Friday lunch
# for prayer). Edit CROWD_PEAKS to match real observations.

import math

MON, TUE, WED, THU, FRI, SAT, SUN = range(7)
DAY_NAMES = ["Monday", "Tuesday", "Wednesday", "Thursday", "Friday",
             "Saturday", "Sunday"]
WORKING_DAYS = {MON, TUE, WED, THU, FRI, SAT}

# Class changes happen at these times in every department block.
_CLASS_CHANGES = [10.0, 11.0, 12.5, 13.5, 14.5, 15.5]
_DEPARTMENTS = [8, 9, 12, 18, 19, 20, 22]

# node: list of (centre hour, width in hours, height 0..1, days or None)
# days=None means every working day.
CROWD_PEAKS = {
    1:  [(8.85, 0.25, 0.9, None), (16.1, 0.25, 0.9, None)],        # College Entrance
    16: [(8.85, 0.25, 0.6, None), (16.1, 0.25, 0.6, None)],        # Security Room
    14: [(8.80, 0.30, 0.7, None), (16.1, 0.30, 0.8, None)],        # Two Wheeler Parking
    2:  [(9.00, 0.30, 0.7, None), (12.6, 0.50, 0.4, None),
         (16.0, 0.30, 0.6, None)],                                  # Admin / First Year Block
    3:  [(10.75, 0.20, 0.8, None), (12.9, 0.45, 1.0, None),
         (15.5, 0.30, 0.4, None)],                                  # Store / Canteen
    15: [(12.9, 0.50, 0.6, None)],                                  # Gents Waiting Room
    17: [(11.0, 1.50, 0.4, None)],                                  # Placement Cell / Dean
    4:  [(12.9, 0.60, 0.5, None), (15.0, 0.80, 0.4, None)],        # Library
    24: [(13.0, 0.50, 1.0, {FRI}), (13.0, 0.30, 0.4, {MON, TUE, WED, THU, SAT})],  # Mosque
}
for _n in _DEPARTMENTS:
    CROWD_PEAKS.setdefault(_n, []).extend(
        (t, 0.12, 0.35, None) for t in _CLASS_CHANGES)

# How much a fully packed place slows each kind of traveller:
#     multiplier = 1 + SENSITIVITY * level
SENSITIVITY = {"walking": 1.5, "wheelchair": 2.0, "vehicle": 1.2}


def crowd_level(node, hour, day=MON):
    """Predicted crowd level (0..1) at a place at a given time and day."""
    if hour is None or day not in WORKING_DAYS:
        return 0.0
    total = 0.0
    for centre, width, height, days in CROWD_PEAKS.get(node, []):
        if days is not None and day not in days:
            continue
        total += height * math.exp(-0.5 * ((hour - centre) / width) ** 2)
    if total < 0.01:          # ignore the far tails of the bell curves
        return 0.0
    return min(1.0, total)


def crowd_levels(hour, day=MON, nodes=None):
    """Crowd level for many places at once: {node: level}."""
    nodes = nodes if nodes is not None else CROWD_PEAKS.keys()
    return {n: round(crowd_level(n, hour, day), 3) for n in nodes}


def busiest(hour, day=MON, top=3):
    """The most crowded places at a given time, busiest first."""
    levels = crowd_levels(hour, day)
    ranked = sorted(levels.items(), key=lambda kv: -kv[1])
    return [(n, lvl) for n, lvl in ranked[:top] if lvl >= 0.2]


def describe_level(level):
    if level >= 0.7:
        return "very busy"
    if level >= 0.4:
        return "busy"
    if level >= 0.2:
        return "a little busy"
    return "quiet"


def format_hour(hour):
    """12.5 -> '12:30'."""
    total = int(round(hour * 60))
    return f"{total // 60:02d}:{total % 60:02d}"
