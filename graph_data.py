# graph_data.py
# Campus knowledge base: locations, distances (metres), walkable links and
# the per-link attributes the agent uses to score each travel preference.

# Names exactly as on the campus map signboard legend.
NODE_NAMES = {
    1: "College Entrance",
    2: "Administrative Block / First Year Block / Main Seminar Hall",
    3: "Store / Canteen",
    4: "Library",
    5: "Guest House",
    6: "College Auditorium",
    7: "Civil Engineering / Electrical & Electronics Engineering Lab Block",
    8: "Department of Civil Engineering",
    9: "Department of Mechanical Engineering",
    10: "Mechanical Engineering Workshop",
    11: "Edusat Theatre / Electrical & Electronics Engineering Lab Block",
    12: "Department of Electronics & Communication Engineering",
    13: "Electronics & Communication Engineering Lab Block",
    14: "Two Wheeler Parking",
    15: "Gents Waiting Room",
    16: "Security Room",
    17: "Placement Cell / Office of Dean / Rest Room",
    18: "Department of Biomedical Engineering",
    19: "Department of Computer Science Engineering",
    20: "Department of Electrical Engineering",
    21: "Food Technology Lab Block",
    22: "Department of Food Technology",
    23: "College Play Ground",
    24: "Mosque",
    25: "Stair 1",
    26: "Stair 2",
}

# Short labels for the map, where the full name is too long to fit.
SHORT_NAMES = {
    1: "College Entrance",
    2: "Admin / First Year Block",
    3: "Store / Canteen",
    4: "Library",
    5: "Guest House",
    6: "Auditorium",
    7: "Civil & EEE Lab Block",
    8: "Civil Engg Dept",
    9: "Mechanical Engg Dept",
    10: "Mech Workshop",
    11: "Edusat Theatre / EEE Lab",
    12: "ECE Dept",
    13: "ECE Lab Block",
    14: "Two Wheeler Parking",
    15: "Gents Waiting Room",
    16: "Security Room",
    17: "Placement Cell / Dean",
    18: "Biomedical Engg Dept",
    19: "CSE Dept",
    20: "Electrical Engg Dept",
    21: "Food Tech Lab Block",
    22: "Food Technology Dept",
    23: "Play Ground",
    24: "Mosque",
    25: "Stair 1",
    26: "Stair 2",
}

# =========================================================
# BUILDING POSITIONS, MEASURED FROM THE CAMPUS SIGNBOARD
#
# SIGNBOARD_PX: centre of each numbered marker on the signboard photo
# (pics/WhatsApp Image 2026-09-24 ...jpeg, map area cropped and scaled 2x),
# in pixels: x to the right, y downwards.
#
# Scale: the campus outline on the board covers 1,437,500 px^2. The campus
# is 25 acres (101,171 m^2), so 1 px = sqrt(101171 / 1437500) = 0.265 m.
# Check: the play ground comes out about 85 m x 111 m, and the campus about
# 377 m x 348 m, which is realistic.
#
# Stair nodes 25 and 26 are not on the signboard; their positions are
# estimated between the upper and middle rows of buildings.
#
# To make the planner exact, replace COORDS_M with surveyed positions
# (for example from Google Maps or GPS) in metres.
# =========================================================

SIGNBOARD_PX = {
    1: (741, 1177),  2: (754, 578),   3: (1043, 549),  4: (1156, 506),
    5: (1199, 372),  6: (1070, 150),  7: (830, 117),   8: (582, 104),
    9: (343, 128),   10: (1007, 258), 11: (337, 249),  12: (551, 212),
    13: (820, 205),  14: (973, 900),  15: (932, 460),  16: (899, 1180),
    17: (986, 383),  18: (786, 312),  19: (580, 351),  20: (312, 393),
    21: (303, 498),  22: (504, 427),  23: (490, 885),  24: (1084, 1096),
    25: (745, 351),  26: (615, 306),
}

CAMPUS_AREA_M2 = 25 * 4046.86          # 25 acres
SIGNBOARD_CAMPUS_AREA_PX = 1_437_500   # area of the campus outline on the board
METRES_PER_PX = (CAMPUS_AREA_M2 / SIGNBOARD_CAMPUS_AREA_PX) ** 0.5   # ~0.265

# Position of every node in metres: x = east, y = north, origin top-left.
COORDS_M = {n: (round(x * METRES_PER_PX, 1), round(-y * METRES_PER_PX, 1))
            for n, (x, y) in SIGNBOARD_PX.items()}

# Paths are rarely perfectly straight; every link is taken as 10% longer
# than the straight line between its two ends. Set to 1.0 to disable.
PATH_FACTOR = 1.10


def straight_line(a, b):
    """Straight-line distance in metres between two nodes."""
    (x1, y1), (x2, y2) = COORDS_M[a], COORDS_M[b]
    return ((x1 - x2) ** 2 + (y1 - y2) ** 2) ** 0.5


# Straight-line distance matrix (metres), DIST[a-1][b-1]. Symmetric and a
# true metric, so it can be used directly as the A* heuristic.
DIST = [[round(straight_line(a, b), 1) for b in range(1, 27)] for a in range(1, 27)]


EDGES = [
    (1,16), (1,23), (1,24), (1,14), (1,2),
    (16,23), (16,24), (16,14), (16,2),
    (23,14),
    (24,14), (24,2),
    (2,3), (2,15), (2,17), (2,4), (2,14),
    (3,4), (3,15), (3,17),
    (4,5), (4,15),
    (5,6), (5,10),
    (6,7), (6,10), (6,13),
    (7,8), (7,13), (7,10),
    (8,9), (8,12), (8,11), (8,13),
    (9,11), (9,12),
    (10,13),
    (11,12), (11,13),
    (12,13),
    (15,17), (15,18),
    (17,18), (17,19),
    (18,19), (18,20),
    (19,20), (19,22),
    (20,21), (20,22),
    (21,22),
    (22,15),

    # Shortcut path (Stairs)
    (25, 26),
    (25, 15), (25, 17), (25, 18), (25, 19),
    (26, 15), (26, 17), (26, 18), (26, 19), (26, 2),
    (25, 6), (25, 7), (25, 8), (25, 10), (25, 11), (25, 12), (25, 13),
    (26, 6), (26, 7), (26, 8), (26, 10), (26, 11), (26, 12), (26, 13)
]


# =========================================================
# LINK ATTRIBUTES USED BY THE TRAVEL PREFERENCES
# Edit these lists to match the real campus.
# =========================================================

# Stair nodes: blocked for wheelchair and vehicle routes.
STAIR_NODES = {25, 26}

# Busy areas (crowds at class change and lunch). Links touching these nodes
# are slowed down when congestion is high.
CROWDED_NODES = {2, 3, 15, 17}

# Uneven or unpaved paths (across the play ground, narrow lab-block paths).
# Slow for a wheelchair and not drivable by a vehicle.
ROUGH_EDGES = {(1, 23), (16, 23), (7, 13), (8, 12), (9, 11)}


# =========================================================
# MAP POSITIONS for drawing (0..1, y upwards), derived from COORDS_M
# =========================================================

_XS = [x for x, _ in COORDS_M.values()]
_YS = [y for _, y in COORDS_M.values()]
_SPAN = max(max(_XS) - min(_XS), max(_YS) - min(_YS))
POS = {n: (round((x - min(_XS)) / _SPAN, 4), round((y - min(_YS)) / _SPAN, 4))
       for n, (x, y) in COORDS_M.items()}


def link_length(u, v):
    """Walking length of a link in metres (straight line x PATH_FACTOR)."""
    return round(straight_line(u, v) * PATH_FACTOR, 1)
