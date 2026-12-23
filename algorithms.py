# algorithms.py
# Graph construction (utility model) and the search algorithms.

from collections import deque
import heapq
import itertools
import time

import networkx as nx

from graph_data import (EDGES, NODE_NAMES, STAIR_NODES, CROWDED_NODES,
                        ROUGH_EDGES, link_length, straight_line)
from crowd_model import SENSITIVITY, MON, crowd_level


# =========================================================
# TRAVEL PREFERENCES (the agent's utility model)
#
# Every edge cost is a travel time in seconds:
#     cost = distance / speed * multiplier
# The multipliers (all >= 1) make each preference favour different links,
# so the chosen route can change, not only the displayed time.
# =========================================================

# Speeds (m/s):
#   walking    1.34  average pedestrian free-flow speed (1.3-1.4 m/s is the
#                    usual planning value)
#   wheelchair 1.08  measured speed of self-propelled manual wheelchairs
#   vehicle    4.17  15 km/h, a safe two-wheeler speed inside the campus
#                    (assumption: change to the campus speed limit)
# Stairs: climbing is slower than walking on the flat, so a link that uses
# the stairs counts STAIR_SLOWDOWN times longer.
STAIR_SLOWDOWN = 1.4

PREFERENCES = {
    "walking":         {"speed": 1.34, "crowd": 1.0, "rough": 1.0, "stairs": True,  "rough_ok": True},
    "wheelchair":      {"speed": 1.08, "crowd": 1.3, "rough": 2.8, "stairs": False, "rough_ok": True},
    "vehicle":         {"speed": 4.17, "crowd": 1.5, "rough": 1.0, "stairs": False, "rough_ok": False},
    # Off-peak: crowds barely slow you down.
    "low_congestion":  {"speed": 1.34, "crowd": 1.2, "rough": 1.0, "stairs": True,  "rough_ok": True},
    # Peak time (class change, lunch): crowded areas are much slower.
    "high_congestion": {"speed": 1.34, "crowd": 2.5, "rough": 1.0, "stairs": True,  "rough_ok": True},
}


def _is_rough(u, v):
    return (u, v) in ROUGH_EDGES or (v, u) in ROUGH_EDGES


def _is_crowded(u, v):
    return u in CROWDED_NODES or v in CROWDED_NODES


# Preferences whose crowd penalty comes from the time-of-day model.
TIME_AWARE = {"walking", "wheelchair", "vehicle"}


def create_graph(preference="walking", hour=None, day=MON):
    """Build the campus graph with travel-time weights for a preference.

    hour/day (optional): use the time-of-day crowd prediction for walking,
    wheelchair and vehicle. The low/high congestion presets use fixed
    penalties on the usual busy areas and ignore the time.
    """
    if preference not in PREFERENCES:
        preference = "walking"
    p = PREFERENCES[preference]
    time_aware = hour is not None and preference in TIME_AWARE
    G = nx.Graph(preference=preference, hour=hour if time_aware else None, day=day)
    G.add_nodes_from(NODE_NAMES)

    for u, v in EDGES:
        stairs = u in STAIR_NODES or v in STAIR_NODES
        if stairs and not p["stairs"]:
            continue  # stairs not allowed
        rough = _is_rough(u, v)
        if rough and not p["rough_ok"]:
            continue  # not drivable

        dist = link_length(u, v)
        multiplier = 1.0
        if stairs:
            multiplier *= STAIR_SLOWDOWN
        if rough:
            multiplier *= p["rough"]
        if time_aware:
            level = max(crowd_level(u, hour, day), crowd_level(v, hour, day))
            crowd_mult = 1.0 + SENSITIVITY[preference] * level
            crowded = level >= 0.2
        else:
            level = 0.0
            crowded = _is_crowded(u, v)
            crowd_mult = p["crowd"] if crowded else 1.0
        multiplier *= crowd_mult

        G.add_edge(u, v,
                   weight=dist / p["speed"] * multiplier,  # seconds
                   distance=dist,                          # metres
                   crowded=crowded, crowd_level=round(level, 3),
                   crowd_mult=round(crowd_mult, 3),
                   rough=rough, stairs=stairs)
    return G


# =========================================================
# HEURISTIC FOR A* AND GREEDY BEST-FIRST
#
# h(n) = straight-line distance from n to the goal / preference speed.
#
# Every link is at least as long as the straight line between its ends
# (PATH_FACTOR >= 1) and every multiplier is >= 1, so the real travel time
# can never be less than h: h is admissible. Straight-line distance obeys
# the triangle inequality, so h is also consistent and A* is optimal.
# g and h are both in seconds.
# =========================================================

def heuristic(G, node, goal):
    speed = PREFERENCES[G.graph.get("preference", "walking")]["speed"]
    return straight_line(node, goal) / speed


# =========================================================
# SEARCH ALGORITHMS
#
# Every search returns (path, nodes_explored, seconds_taken), where
# nodes_explored = number of nodes taken off the frontier and expanded.
#
# Pass a list as `trace` to record every expansion step for the
# step-by-step animation. Each step is a dict:
#   node      the node expanded at this step
#   g, h, f   path cost so far, heuristic, priority (seconds; None if unused)
#   added     neighbours added to the frontier at this step
#   frontier  nodes waiting in the frontier after this step
# =========================================================

def _record(trace, node, g, h, f, added, frontier):
    if trace is not None:
        trace.append({
            "node": node,
            "g": None if g is None else round(g, 1),
            "h": None if h is None else round(h, 1),
            "f": None if f is None else round(f, 1),
            "added": list(added),
            "frontier": list(dict.fromkeys(frontier)),
        })


def _path_cost(G, path):
    return sum(G[a][b]["weight"] for a, b in zip(path, path[1:]))


def _rebuild(came_from, node):
    path = [node]
    while node in came_from:
        node = came_from[node]
        path.append(node)
    path.reverse()
    return path


def bfs(G, start, goal, trace=None):
    """Breadth-first search: fewest links, ignores travel time."""
    start_time = time.perf_counter()
    queue = deque([(start, [start])])
    visited = {start}
    explored = 0

    while queue:
        node, path = queue.popleft()
        explored += 1
        added = []
        if node != goal:
            for nei in G.neighbors(node):
                if nei not in visited:
                    visited.add(nei)
                    queue.append((nei, path + [nei]))
                    added.append(nei)
        if trace is not None:
            _record(trace, node, _path_cost(G, path), None, None, added,
                    [n for n, _ in queue])
        if node == goal:
            return path, explored, time.perf_counter() - start_time
    return None, explored, time.perf_counter() - start_time


def dfs(G, start, goal, trace=None):
    """Depth-first search: goes as deep as possible first; not optimal."""
    start_time = time.perf_counter()
    stack = [(start, [start])]
    visited = set()
    explored = 0

    while stack:
        node, path = stack.pop()
        if node in visited:
            continue
        visited.add(node)
        explored += 1
        added = []
        if node != goal:
            for nei in reversed(list(G.neighbors(node))):
                if nei not in visited:
                    stack.append((nei, path + [nei]))
                    added.append(nei)
        if trace is not None:
            _record(trace, node, _path_cost(G, path), None, None, added,
                    [n for n, _ in reversed(stack) if n not in visited])
        if node == goal:
            return path, explored, time.perf_counter() - start_time
    return None, explored, time.perf_counter() - start_time


def _best_first(G, start, goal, trace, use_g, use_h, stop_at_goal=True):
    """Shared engine for UCS, Greedy Best-First and A*.

    priority = (g if use_g) + (h if use_h)
      UCS:    g      Greedy: h      A*: g + h
    """
    start_time = time.perf_counter()
    h = (lambda n: heuristic(G, n, goal)) if use_h else (lambda n: 0.0)
    counter = 0
    g_score = {start: 0.0}
    came_from = {}
    frontier = [((g_score[start] if use_g else 0) + h(start), counter, start)]
    closed = set()
    explored = 0

    while frontier:
        f, _, current = heapq.heappop(frontier)
        if current in closed:
            continue
        closed.add(current)
        explored += 1
        added = []

        if not (stop_at_goal and current == goal):
            for nei in G.neighbors(current):
                if nei in closed:
                    continue
                tentative = g_score[current] + G[current][nei]["weight"]
                if tentative < g_score.get(nei, float("inf")):
                    came_from[nei] = current
                    g_score[nei] = tentative
                    counter += 1
                    priority = (tentative if use_g else 0) + h(nei)
                    heapq.heappush(frontier, (priority, counter, nei))
                    added.append(nei)

        if trace is not None:
            _record(trace, current, g_score[current],
                    h(current) if use_h else None, f, added,
                    [n for _, _, n in sorted(frontier) if n not in closed])

        if stop_at_goal and current == goal:
            return _rebuild(came_from, goal), explored, time.perf_counter() - start_time

    if goal in g_score:  # Dijkstra: ran to completion, then read the path
        return _rebuild(came_from, goal), explored, time.perf_counter() - start_time
    return None, explored, time.perf_counter() - start_time


def ucs(G, start, goal, trace=None):
    """Uniform-Cost Search: expands the cheapest path first, stops at the goal.
    Optimal for non-negative costs."""
    return _best_first(G, start, goal, trace, use_g=True, use_h=False)


def dijkstra(G, start, goal, trace=None):
    """Dijkstra's algorithm: finds the fastest route from the start to EVERY
    place (a shortest-path tree), then reads off the route to the goal.
    Optimal, but explores the whole reachable campus."""
    return _best_first(G, start, goal, trace, use_g=True, use_h=False,
                       stop_at_goal=False)


def greedy(G, start, goal, trace=None):
    """Greedy Best-First Search: always expands the node that looks closest
    to the goal (lowest h). Fast, but not guaranteed optimal."""
    return _best_first(G, start, goal, trace, use_g=False, use_h=True)


def astar(G, start, goal, trace=None):
    """A* search: expands the node with the lowest f = g + h. Optimal with an
    admissible heuristic."""
    return _best_first(G, start, goal, trace, use_g=True, use_h=True)


# name -> (function, display name, optimal?, short description)
ALGORITHMS = {
    "astar":    (astar,    "A*",       True,  "Informed · f = g + h"),
    "dijkstra": (dijkstra, "Dijkstra", True,  "Shortest paths to every place"),
    "ucs":      (ucs,      "UCS",      True,  "Uninformed · cheapest first"),
    "greedy":   (greedy,   "Greedy",   False, "Informed · f = h only"),
    "bfs":      (bfs,      "BFS",      False, "Uninformed · fewest links"),
    "dfs":      (dfs,      "DFS",      False, "Uninformed · deepest first"),
}


# =========================================================
# MULTI-STOP PLANNER (a small Travelling Salesman Problem)
# =========================================================

MAX_STOPS = 7   # 7! = 5,040 orders, solved exactly in a few milliseconds


def plan_tour(G, start, stops, end=None):
    """Best order to visit every place in `stops`, starting at `start`.

    end: where to finish (None = finish at the last stop; equal to start
    for a round trip). Returns a dict with the exact optimum (brute force
    over every order) and the greedy nearest-neighbour order for comparison.
    """
    stops = [s for s in dict.fromkeys(stops) if s != start and s != end]
    if not stops:
        raise ValueError("Add at least one stop.")
    if len(stops) > MAX_STOPS:
        raise ValueError(f"At most {MAX_STOPS} stops.")

    t0 = time.perf_counter()
    points = [start] + stops + ([end] if end is not None else [])
    cost, paths = {}, {}
    for a in points:
        lengths, routes = nx.single_source_dijkstra(G, a, weight="weight")
        for b in points:
            if b == a:
                continue
            if b not in lengths:
                raise ValueError(f"{NODE_NAMES[b]} cannot be reached from "
                                 f"{NODE_NAMES[a]} with this preference.")
            cost[a, b], paths[a, b] = lengths[b], routes[b]

    def tour_cost(order):
        seq = [start] + list(order) + ([end] if end is not None else [])
        return sum(cost[x, y] for x, y in zip(seq, seq[1:]))

    # exact: try every order
    best_order, best_cost, checked = None, float("inf"), 0
    for order in itertools.permutations(stops):
        checked += 1
        c = tour_cost(order)
        if c < best_cost:
            best_order, best_cost = order, c

    # heuristic: always go to the nearest unvisited stop
    nn_order, here, left = [], start, set(stops)
    while left:
        nxt = min(left, key=lambda s: (cost[here, s], s))
        nn_order.append(nxt)
        left.remove(nxt)
        here = nxt

    def legs_for(order):
        seq = [start] + list(order) + ([end] if end is not None else [])
        legs = []
        for x, y in zip(seq, seq[1:]):
            p = paths[x, y]
            legs.append({"from": x, "to": y, "path": p,
                         "seconds": _path_cost(G, p),
                         "distance": get_path_distance(G, p)})
        return seq, legs

    seq, legs = legs_for(best_order)
    nn_seq, _ = legs_for(nn_order)
    return {
        "order": seq,
        "legs": legs,
        "seconds": best_cost,
        "distance": sum(l["distance"] for l in legs),
        "orders_checked": checked,
        "nearest_neighbour_order": nn_seq,
        "nearest_neighbour_seconds": tour_cost(nn_order),
        "solve_ms": (time.perf_counter() - t0) * 1000,
    }


# =========================================================
# HELPERS
# =========================================================

def get_path_distance(G, path):
    """Total length of a path in metres, to the nearest metre."""
    if not path or len(path) < 2:
        return 0
    return round(sum(G[path[i]][path[i + 1]]["distance"] for i in range(len(path) - 1)))


def get_path_time(G, path):
    """Total travel time of a path in seconds (the cost A* minimises)."""
    if not path or len(path) < 2:
        return 0
    return _path_cost(G, path)


def describe_route(G, path):
    """Plain-language notes on how the preference shaped this route."""
    edges = list(zip(path[:-1], path[1:]))
    pref = G.graph.get("preference", "walking")
    p = PREFERENCES[pref]
    notes = []
    if not p["stairs"]:
        notes.append("Stairs are avoided.")
    elif any(G[u][v]["stairs"] for u, v in edges):
        notes.append("Uses the stair shortcut.")
    if not p["rough_ok"]:
        notes.append("Unpaved paths are avoided.")
    elif p["rough"] > 1.0 and any(G[u][v]["rough"] for u, v in edges):
        notes.append(f"Includes an unpaved path, counted {p['rough']}x slower.")
    if G.graph.get("hour") is not None:
        busy = [(u, v) for u, v in edges if G[u][v]["crowd_level"] >= 0.2]
        if busy:
            worst = max(busy, key=lambda e: G[e[0]][e[1]]["crowd_level"])
            notes.append(f"Predicted crowds on {len(busy)} link(s) at this time; "
                         f"the busiest is slowed {G[worst[0]][worst[1]]['crowd_mult']:.1f}x.")
        else:
            notes.append("No predicted crowds on this route at this time.")
    elif p["crowd"] > 1.0:
        crowded = sum(1 for u, v in edges if G[u][v]["crowded"])
        if crowded:
            notes.append(f"Passes {crowded} link(s) through crowded areas, "
                         f"counted {p['crowd']}x slower.")
        else:
            notes.append("Avoids the crowded areas.")
    return " ".join(notes)


def format_time(seconds):
    """Travel time as m:ss, e.g. 2:05 for 125 seconds."""
    total = int(round(seconds))
    minutes, secs = divmod(total, 60)
    return f"{minutes}:{secs:02d}"
