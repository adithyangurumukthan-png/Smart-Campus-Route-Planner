# Changes

## v5 (final, December 2026)

### New features
- **Six search algorithms**: Uniform-Cost Search, Dijkstra and Greedy
  Best-First Search added to BFS, DFS and A*. UCS, Dijkstra, Greedy and A*
  share one engine (`_best_first`) so they differ only in their priority.
- **Compare all 6**: every algorithm on the same trip, drawn on the map in its
  own colour, with Optimal and Fastest badges and a summary.
- **Step-by-step search animation**: every search records a trace (node
  expanded, g, h, f, frontier). The map replays it with play, step, jump and
  speed controls.
- **Time-of-day crowd forecast** (`crowd_model.py`): predicted crowd level per
  place by hour and day (arrival, tea break, lunch, class changes, Friday
  prayer). Routes avoid busy places at that time; heat circles on the map.
  New `GET /crowd` route.
- **Multi-stop tour planner**: best order to visit up to 7 places (tries every
  order exactly), one way or round trip, compared with the nearest-neighbour
  rule. New `POST /plan_tour` route and "Multi-stop tour" tab.
- **Ask the agent** (`nl_query.py`): plain-English requests with fuzzy place
  names, travel mode, algorithm, time and day, and multi-stop trips. Voice
  input through the browser's Web Speech API. New `POST /parse` route.
- **Streamlit and Tkinter apps** updated with the new algorithms, time of day,
  comparison and (Streamlit) the ask box and tour planner.
- **Tests**: 144 tests (was 18), including all-pairs optimality with the crowd
  forecast, trace checks, the tour planner, the parser and the web routes.
- **Report**: `report/Smart_CAMPUS_final_v5.docx` and `.pdf` rewritten to match
  the code; every number in Chapter 9 was re-run with this version.

### Current results (552 pairs per preference)
- A*, UCS and Dijkstra: fastest route for 552 / 552 pairs, every preference.
- Walking: A* explores 7.2 nodes on average, UCS 14.5, Dijkstra 26.
- Greedy / BFS / DFS optimal for 48.4% / 39.9% / 8.0% of walking pairs.
- Compared with walking, A* picks a different route for 292 pairs
  (wheelchair), 318 (vehicle), 56 (off-peak) and 168 (peak time).
  (These replace the v2 figures below, which were measured before the
  distances were taken from the signboard.)

## Earlier versions (December 2026)

### Bugs fixed

1. **A\* was not optimal.** The heuristic was a distance in metres while edge
   costs were times in seconds, so it overestimated. It is now the relaxed-problem
   shortest distance divided by speed (seconds). A\* now matches Dijkstra on all
   552 pairs for all five preferences (before: 73% walking, 57% vehicle).
2. **"Nodes Explored" showed the path length.** The web app and comparison
   now report the real number of nodes expanded.
3. **Preferences did not change the route.** They only divided every edge by the
   same speed. Each preference now weights crowded links, rough (unpaved) links,
   stairs and drivable links differently. Compared with walking, A\* now picks a
   different route for 45 pairs (low congestion), 135 (high congestion), 292
   (wheelchair) and 303 (vehicle).
4. **Travel time** is now the sum of the actual link costs, so penalties show up
   in the time.
5. **"Low congestion" was slower than walking** (1.1 vs 1.3 m/s). Congestion is
   now a per-link multiplier at walking speed: off-peak x1.2, peak time x2.5.
6. **Vehicles could drive across the play ground.** Rough links are blocked for
   vehicles.
7. **Streamlit app crashed on start** (imported a missing `get_path_cost`). Fixed,
   and its preference options now match the web app.
8. **Tkinter app had its own outdated copy** of the data and algorithms (Gate to
   Security was 8 m there, 1 m elsewhere). It now imports the shared modules.
9. **Duplicate links** (2,16) and (2,24) removed: 76 links.
10. **Stair nodes** are no longer offered as source or destination in the web app.
11. **Errors** show in the page instead of a pop-up `alert()`.
12. **Flask debug mode** is off unless `FLASK_DEBUG=1` is set.
13. Node 19 label changed from a staff member's name to "CS Dept / HOD Cabin"
    (the label used in the older Tkinter version).

### Added

- `describe_route()`: the explanation now says what the preference did
  (stairs avoided, crowded links passed, and so on).
- `tests/test_routes.py`: A\* optimality on all pairs, heuristic admissibility
  and consistency, no stairs for wheelchair or vehicle, valid links only.
- `README.md`, `requirements.txt`.

### Not changed (needs checking on campus)

- `CROWDED_NODES` (Admin, Canteen, Gents Waiting Room, Placement) and
  `ROUGH_EDGES` are reasonable guesses taken from the earlier Tkinter version.
- Node names 12, 13 and 20 differ from the campus signboard (ECE Dept, ECE Lab
  Block, EEE Dept). Left as they were.
- The distance matrix is still hand-estimated and slightly asymmetric; this no
  longer affects A\* because the heuristic does not use it directly.

### New web design

- Dark "glass" theme with animated gradient background, Poppins font
  (falls back to the system font when offline).
- Interactive SVG campus map drawn in the browser: hover a point to see its
  name, click points to set start and destination, swap button.
- Routes animate onto the map with a glowing line, a moving traveller dot,
  pulsing start and destination markers, and name labels along the route.
- Stairs, unpaved paths and crowded areas are marked on the map; links a
  preference cannot use fade out (for example stairs for wheelchair).
- Preference picker as icon cards, algorithm picker as a segmented control.
- Result stat cards with count-up numbers and a step-by-step route timeline.
- Compare view draws all three algorithms' routes on the map in their own
  colours, with bar charts for travel time and nodes explored and a
  "Fastest" badge.
- Works on phones (single column layout).
- `/find_route` no longer renders a PNG on every request (faster);
  `/graph_image` still returns the Matplotlib image.

### More accurate distances and times

- The hand-estimated distance matrix is replaced by positions measured from
  the campus signboard, scaled to metres with the campus area (25 acres,
  1 px = 0.265 m). The play ground comes out about 85 m x 111 m, a sanity check.
- Link length = straight line x 1.10 for winding paths. All distances are now
  symmetric and obey the triangle inequality (the old matrix had Entrance Gate to
  Security Room at 1 m; it is now 46 m).
- Speeds from published figures: walking 1.34 m/s, self-propelled wheelchair
  1.08 m/s; vehicle 15 km/h (assumed campus limit). Stairs count 1.4x for walkers.
- A* now uses the classic straight-line-distance heuristic divided by speed,
  which is admissible and consistent (tests check all 552 pairs).
- Values are shown consistently: distance in whole metres, travel time as
  m:ss plus total seconds and the speed used.
- The map on the web page now uses the measured positions, so it matches the
  signboard layout.

### Building names match the campus signboard

- All 24 names in `NODE_NAMES` now match the legend on the campus map
  signboard exactly (for example 12 = Department of Electronics &
  Communication Engineering, 19 = Department of Computer Science Engineering,
  20 = Department of Electrical Engineering).
- `SHORT_NAMES` gives short labels for the map; the full name shows on hover,
  in the dropdowns and in the route timeline.
