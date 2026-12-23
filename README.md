# Smart Campus Route Planner (TKM Institute of Technology)

A utility-based route-planning agent for the TKM campus (micro project,
Introduction to Artificial Intelligence). It finds the best route between the
24 locations of the campus signboard for five travel preferences, takes the
time of day into account, compares six search algorithms, animates every
search step by step, plans multi-stop trips and understands requests typed or
spoken in plain English.

## Setup

```
python -m venv .venv
.venv\Scripts\activate          # Windows  (macOS/Linux: source .venv/bin/activate)
pip install -r requirements.txt
```

Python 3.9 or later.

## Run

| Interface | Command |
| --- | --- |
| Web app (main) | `python app.py`, then open http://127.0.0.1:5000 |
| Streamlit | `streamlit run main_gui.py` |
| Tkinter desktop | `python smart_campus_route_planner.py` |
| Tests | `python -m pytest -q` (144 tests) |

Set `FLASK_DEBUG=1` to run the web app in debug mode.

## What you can do in the web app

- **Ask the agent**: type (or press the mic and say) things like
  `library to canteen avoiding stairs`, `gate to ECE dept at 1 pm on friday`,
  `visit library, canteen and CSE dept starting from parking and come back`.
  Voice needs Chrome or Edge; the mic button hides itself elsewhere.
- **Route**: pick From / To in the lists or click two points on the map.
- **Multi-stop tour**: add up to 7 stops; the planner tries every order and
  shows the best one, compared with the "nearest stop next" rule.
- **Preference**: Walking, Wheelchair, Vehicle, Off-peak, Peak time.
- **When are you going?**: turn on the crowd forecast and move the time slider;
  busy places glow red on the map and routes avoid them.
- **Algorithm**: A*, Dijkstra, UCS, Greedy, BFS or DFS.
- **Watch the search**: play / step through the search on the map, with g, h, f
  and the frontier at every step.
- **Compare all 6**: every algorithm on the same trip, with Optimal and
  Fastest badges.

## Files

| File | Purpose |
| --- | --- |
| graph_data.py | Signboard names, map labels, positions in metres, 76 links, stairs / unpaved links / busy areas |
| crowd_model.py | Time-of-day crowd prediction (peaks per place and day) |
| algorithms.py | Cost model, heuristic, BFS, DFS, UCS, Dijkstra, Greedy, A*, multi-stop tour planner |
| nl_query.py | Plain-English request parser |
| app.py | Flask web app and the `CampusRouteAgent` |
| templates/index.html | Web UI: interactive map, animation, compare, tour, ask box, voice |
| main_gui.py | Streamlit UI (same core) |
| smart_campus_route_planner.py | Tkinter UI (same core) |
| tests/ | 144 pytest tests |
| report/ | Updated project report (Word and PDF) |

Web API (all JSON): `POST /find_route`, `POST /compare`, `POST /plan_tour`,
`POST /parse`, `GET /crowd?hour=13&day=4`, `GET /graph_image`.

## How the preferences work

Every link cost is a travel time in seconds: `length / speed x multipliers`
(all multipliers are at least 1).

| Preference | Speed (m/s) | Busy areas | Unpaved links | Stairs |
| --- | --- | --- | --- | --- |
| Walking | 1.34 | x1.0 | x1.0 | allowed, x1.4 |
| Wheelchair | 1.08 | x1.3 | x2.8 | not allowed |
| Vehicle | 4.17 (15 km/h, assumed) | x1.5 | not allowed | not allowed |
| Off-peak (low congestion) | 1.34 | x1.2 | x1.0 | allowed, x1.4 |
| Peak time (high congestion) | 1.34 | x2.5 | x1.0 | allowed, x1.4 |

Which links are busy, unpaved or stairs is set in `graph_data.py`
(`CROWDED_NODES`, `ROUGH_EDGES`, `STAIR_NODES`). Edit them to match the campus.

## Crowd forecast (time of day)

`crowd_model.py` predicts how busy each place is from the timetable: arrival
and leaving at the entrance and parking, tea break and lunch at the canteen,
class changes at every department, Friday prayer at the mosque. Each peak is a
bell curve; a place's level is the sum of its peaks (0 = empty, 1 = packed).
With the forecast on, each link is slowed by `1 + k x level` of its busier end
(k = 1.5 walking, 2.0 wheelchair, 1.2 vehicle). Sunday has no crowds. The
Off-peak and Peak-time presets keep their fixed multipliers. Edit
`CROWD_PEAKS` to match real observations.

## The six algorithms

| Algorithm | Picks next | Fastest route guaranteed? |
| --- | --- | --- |
| A* | lowest g + h | yes, with the fewest nodes explored |
| Dijkstra | lowest g, runs over the whole campus | yes |
| UCS | lowest g, stops at the goal | yes |
| Greedy | lowest h | no |
| BFS | fewest links | no |
| DFS | deepest first | no |

`h(n)` = straight-line distance to the goal / speed. Links are never shorter
than the straight line and all multipliers are >= 1, so `h` never
overestimates (admissible) and is consistent. The tests check A*, UCS and
Dijkstra against NetworkX on all 552 pairs, for every preference and several
times of day.

## Distances

Building positions were measured on the campus signboard photo and scaled to
metres using the campus area (25 acres): 1 px on the board = 0.265 m. A link's
length is the straight line between its ends x 1.10. Expect about ±10–15%
error; for exact values, put surveyed coordinates (metres) into `COORDS_M` in
`graph_data.py`. The two stair nodes' positions are estimates.

## Limits

Academic prototype: positions are from the signboard, crowds are predicted,
the vehicle speed is assumed, and only stairs and unpaved paths are modelled
for accessibility. Check accessibility on site before relying on a route.
