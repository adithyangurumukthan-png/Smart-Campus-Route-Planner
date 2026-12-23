import base64
import io
import os

from flask import Flask, render_template, request, jsonify
import matplotlib
matplotlib.use('Agg')
import matplotlib.pyplot as plt
import networkx as nx

from algorithms import (ALGORITHMS, PREFERENCES, MAX_STOPS, create_graph,
                        get_path_distance, get_path_time, describe_route,
                        format_time, plan_tour)
from crowd_model import (DAY_NAMES, crowd_levels, busiest, describe_level,
                         format_hour)
from graph_data import (NODE_NAMES, SHORT_NAMES, POS, STAIR_NODES, EDGES,
                        CROWDED_NODES, ROUGH_EDGES)
from nl_query import parse_query

app = Flask(__name__)


# =========================================================
# CAMPUS ROUTE AGENT
#
# Percepts : start, destination, stops, travel mode, time of day, or a
#            sentence typed / spoken by the user
# Actions  : choose a search algorithm, plan a route or a multi-stop tour,
#            explain the decision
# Utility  : minimise predicted travel time for the chosen mode
# =========================================================

ALGORITHM_NAMES = {k: v[1] for k, v in ALGORITHMS.items()}

REASONS = {
    "astar": ("A* expands the place with the lowest f = g + h, where g is the travel time so far "
              "and h is the straight-line distance divided by speed. h never overestimates, so "
              "the route is guaranteed to be the fastest."),
    "dijkstra": ("Dijkstra's algorithm grows a shortest-path tree from the start to every place "
                 "on campus, then reads off the route to the destination. It is optimal but "
                 "explores everything."),
    "ucs": ("Uniform-Cost Search always expands the cheapest path found so far and stops as soon "
            "as the destination is taken off the frontier. It is optimal and needs no heuristic."),
    "greedy": ("Greedy Best-First Search always expands the place that looks closest to the "
               "destination (lowest h). It is fast, but it ignores the cost so far, so the route "
               "can be slower than the best."),
    "bfs": ("BFS explores level by level and finds a path with the fewest links. It ignores "
            "distance and time, so it does not guarantee the fastest route."),
    "dfs": ("DFS explores as deep as possible before backtracking. It may return a long route."),
}


class CampusRouteAgent:
    def __init__(self):
        self.name = "Smart Campus Route Planner Agent"
        self.search_algorithms = {k: v[0] for k, v in ALGORITHMS.items()}

    # ---------- perception ----------
    def normalize_preference(self, preference):
        preference = str(preference or "walking").lower().strip()
        aliases = {
            "shortest": "walking",
            "shortest_distance": "walking",
            "time": "walking",
            "minimum_time": "walking",
            "congestion": "high_congestion",
        }
        return aliases.get(preference, preference)

    def read_time(self, hour, day):
        """hour: None/'' (ignore time) or a number of hours, e.g. 12.5.
        day: 0 = Monday ... 6 = Sunday."""
        if hour in (None, "", "none"):
            hour = None
        else:
            try:
                hour = float(hour)
            except (TypeError, ValueError):
                return None, None, "Invalid time of day."
            if not 0 <= hour < 24:
                return None, None, "Time of day must be between 00:00 and 23:59."
        try:
            day = int(day) if day not in (None, "") else 0
        except (TypeError, ValueError):
            return None, None, "Invalid day."
        if not 0 <= day <= 6:
            return None, None, "Invalid day."
        return hour, day, None

    def read_place(self, value, label):
        try:
            node = int(value)
        except (TypeError, ValueError):
            return None, f"Invalid {label}."
        if node not in NODE_NAMES:
            return None, f"Selected {label} does not exist."
        return node, None

    def validate(self, source, destination, preference):
        source, err = self.read_place(source, "source")
        if err:
            return None, "Invalid source or destination." if "Invalid" in err else "Selected campus location does not exist."
        destination, err = self.read_place(destination, "destination")
        if err:
            return None, "Invalid source or destination." if "Invalid" in err else "Selected campus location does not exist."
        if source == destination:
            return None, "Source and Destination are the same."
        preference = self.normalize_preference(preference)
        if preference not in PREFERENCES:
            return None, "Invalid travel preference."
        return (source, destination, preference), None

    def select_algorithm(self, preference):
        # A* is the default: optimal, and explores the fewest places of the
        # optimal algorithms thanks to its admissible heuristic.
        return "astar"

    # ---------- acting ----------
    def run(self, G, algorithm, source, destination, with_trace=False):
        func = self.search_algorithms[algorithm]
        path, explored, exec_time = func(G, source, destination)
        if not path:
            return None
        seconds = get_path_time(G, path)
        result = {
            "path_ids": path,
            "path": [NODE_NAMES[n] for n in path],
            "distance": get_path_distance(G, path),
            "travel_time": format_time(seconds),
            "travel_seconds": round(seconds, 1),
            "speed_kmh": round(PREFERENCES[G.graph["preference"]]["speed"] * 3.6, 1),
            "nodes_explored": explored,
            "exec_time_ms": round(exec_time * 1000, 3),
            "optimal_algorithm": ALGORITHMS[algorithm][2],
        }
        if with_trace:
            trace = []
            func(G, source, destination, trace=trace)
            result["trace"] = trace
        return result

    def time_note(self, G):
        hour, day = G.graph.get("hour"), G.graph.get("day", 0)
        if hour is None:
            return None
        top = busiest(hour, day)
        when = f"{DAY_NAMES[day]} {format_hour(hour)}"
        if not top:
            return f"Crowd forecast for {when}: campus is quiet."
        parts = [f"{SHORT_NAMES[n]} ({describe_level(l)})" for n, l in top]
        return f"Crowd forecast for {when}: " + ", ".join(parts) + "."

    def find_route(self, source, destination, preference="walking",
                   algorithm=None, hour=None, day=0):
        checked, error = self.validate(source, destination, preference)
        if error:
            return {"error": error}
        source, destination, preference = checked
        hour, day, error = self.read_time(hour, day)
        if error:
            return {"error": error}

        algorithm = str(algorithm or self.select_algorithm(preference)).lower().strip()
        if algorithm not in self.search_algorithms:
            return {"error": "Invalid algorithm. Choose A*, Dijkstra, UCS, Greedy, BFS or DFS."}

        G = create_graph(preference, hour, day)
        result = self.run(G, algorithm, source, destination, with_trace=True)
        if result is None:
            return {"error": "No path found for this preference."}

        notes = describe_route(G, result["path_ids"])
        forecast = self.time_note(G)
        result.update({
            "agent": self.name,
            "algorithm": ALGORITHM_NAMES[algorithm],
            "algorithm_key": algorithm,
            "reason": REASONS[algorithm] + (" " + notes if notes else ""),
            "forecast": forecast,
            "graph_preference": preference,
        })
        return result

    def compare(self, source, destination, preference="walking", hour=None, day=0):
        checked, error = self.validate(source, destination, preference)
        if error:
            return {"error": error}
        source, destination, preference = checked
        hour, day, error = self.read_time(hour, day)
        if error:
            return {"error": error}

        G = create_graph(preference, hour, day)
        return {ALGORITHM_NAMES[key]: self.run(G, key, source, destination)
                for key in ALGORITHMS}

    def plan_tour(self, start, stops, end=None, preference="walking", hour=None, day=0):
        start, err = self.read_place(start, "start")
        if err:
            return {"error": err}
        if not isinstance(stops, list) or not stops:
            return {"error": "Add at least one stop."}
        clean = []
        for s in stops:
            node, err = self.read_place(s, "stop")
            if err:
                return {"error": err}
            clean.append(node)
        if end in (None, "", "none"):
            end = None
        elif end == "start":
            end = start
        else:
            end, err = self.read_place(end, "end")
            if err:
                return {"error": err}
        preference = self.normalize_preference(preference)
        if preference not in PREFERENCES:
            return {"error": "Invalid travel preference."}
        hour, day, error = self.read_time(hour, day)
        if error:
            return {"error": error}

        G = create_graph(preference, hour, day)
        try:
            tour = plan_tour(G, start, clean, end)
        except ValueError as exc:
            return {"error": str(exc)}
        saving = tour["nearest_neighbour_seconds"] - tour["seconds"]
        tour.update({
            "order_names": [NODE_NAMES[n] for n in tour["order"]],
            "travel_time": format_time(tour["seconds"]),
            "nearest_neighbour_time": format_time(tour["nearest_neighbour_seconds"]),
            "saving_seconds": round(saving, 1),
            "solve_ms": round(tour["solve_ms"], 2),
            "seconds": round(tour["seconds"], 1),
            "nearest_neighbour_seconds": round(tour["nearest_neighbour_seconds"], 1),
            "forecast": self.time_note(G),
        })
        for leg in tour["legs"]:
            leg["seconds"] = round(leg["seconds"], 1)
            leg["travel_time"] = format_time(leg["seconds"])
        return tour


agent = CampusRouteAgent()


# =========================================================
# ROUTES
# =========================================================

@app.route('/')
def home():
    # Stair nodes are waypoints, not places people choose to go.
    locations = {k: v for k, v in NODE_NAMES.items() if k not in STAIR_NODES}
    return render_template('index.html', nodes=locations, all_nodes=NODE_NAMES,
                           campus=campus_json(), max_stops=MAX_STOPS,
                           algorithms=ALGORITHMS)


def campus_json():
    """Node positions and links for the interactive map in the browser."""
    nodes = {n: {"name": NODE_NAMES[n], "short": SHORT_NAMES[n], "x": POS[n][0], "y": POS[n][1],
                 "stairs": n in STAIR_NODES, "crowded": n in CROWDED_NODES}
             for n in NODE_NAMES}
    rough = {tuple(sorted(e)) for e in ROUGH_EDGES}
    seen, edges = set(), []
    for u, v in EDGES:
        key = tuple(sorted((u, v)))
        if key in seen:
            continue
        seen.add(key)
        edges.append({"u": u, "v": v,
                      "stairs": u in STAIR_NODES or v in STAIR_NODES,
                      "rough": key in rough})
    return {"nodes": nodes, "edges": edges}


def _json_or_400(result):
    if isinstance(result, dict) and 'error' in result:
        return jsonify(result), 400
    return jsonify(result)


@app.route('/find_route', methods=['POST'])
def find_route():
    data = request.get_json(silent=True) or {}
    result = agent.find_route(
        source=data.get('source'),
        destination=data.get('destination'),
        preference=data.get('preference', 'walking'),
        algorithm=data.get('algorithm', 'astar'),
        hour=data.get('hour'),
        day=data.get('day', 0),
    )
    for key in ('graph_preference', 'agent'):
        result.pop(key, None)
    return _json_or_400(result)


@app.route('/compare', methods=['POST'])
def compare():
    data = request.get_json(silent=True) or {}
    return _json_or_400(agent.compare(
        source=data.get('source'),
        destination=data.get('destination'),
        preference=data.get('preference', 'walking'),
        hour=data.get('hour'),
        day=data.get('day', 0),
    ))


@app.route('/plan_tour', methods=['POST'])
def plan_tour_route():
    data = request.get_json(silent=True) or {}
    return _json_or_400(agent.plan_tour(
        start=data.get('start'),
        stops=data.get('stops'),
        end=data.get('end'),
        preference=data.get('preference', 'walking'),
        hour=data.get('hour'),
        day=data.get('day', 0),
    ))


@app.route('/parse', methods=['POST'])
def parse():
    data = request.get_json(silent=True) or {}
    text = str(data.get('text', '')).strip()[:300]
    if not text:
        return jsonify({'error': 'Type where you want to go.'}), 400
    return _json_or_400(parse_query(text))


@app.route('/crowd')
def crowd():
    hour, day, error = agent.read_time(request.args.get('hour'), request.args.get('day', 0))
    if error or hour is None:
        return jsonify({'error': error or 'Give an hour.'}), 400
    levels = crowd_levels(hour, day, nodes=list(NODE_NAMES))
    return jsonify({
        'levels': levels,
        'busiest': [{'node': n, 'name': NODE_NAMES[n], 'level': round(l, 2),
                     'label': describe_level(l)} for n, l in busiest(hour, day, top=4)],
        'when': f"{DAY_NAMES[day]} {format_hour(hour)}",
    })


@app.route('/graph_image')
def graph_image():
    return jsonify({'image': generate_path_image(create_graph("walking"))})


# =========================================================
# DRAW CAMPUS GRAPH AND SELECTED ROUTE
# =========================================================

def generate_path_image(G, path=None, source=None, destination=None):
    fig = plt.figure(figsize=(12, 9), facecolor='#0f172a')
    ax = fig.gca()
    ax.set_facecolor('#0f172a')

    nx.draw_networkx_edges(G, POS, ax=ax, edge_color='#475569',
                           width=1.8, alpha=0.5)
    nx.draw_networkx_nodes(G, POS, ax=ax, node_color='#1e40af',
                           node_size=550, edgecolors='white', linewidths=1.3)

    if path and len(path) > 1:
        path_edges = list(zip(path[:-1], path[1:]))
        nx.draw_networkx_edges(G, POS, ax=ax, edgelist=path_edges,
                               edge_color='#22c55e', width=5.0)
        nx.draw_networkx_nodes(G, POS, ax=ax, nodelist=path,
                               node_color='#22c55e', node_size=620,
                               edgecolors='white', linewidths=1.5)
        if source is not None:
            nx.draw_networkx_nodes(G, POS, ax=ax, nodelist=[source],
                                   node_color='#ef4444', node_size=850,
                                   edgecolors='white', linewidths=2.5)
        if destination is not None:
            nx.draw_networkx_nodes(G, POS, ax=ax, nodelist=[destination],
                                   node_color='#eab308', node_size=850,
                                   edgecolors='white', linewidths=2.5)

    nx.draw_networkx_labels(G, POS, ax=ax,
                            labels={n: str(n) for n in G.nodes()},
                            font_size=9, font_color='white', font_weight='bold')

    ax.set_title("TKM Campus Route Map\n"
                 "Red = Start  |  Yellow = Destination  |  Green = Path",
                 color='white', fontsize=14, pad=15)
    ax.axis('off')
    fig.tight_layout()

    buf = io.BytesIO()
    fig.savefig(buf, format='png', facecolor='#0f172a',
                bbox_inches='tight', dpi=140)
    plt.close(fig)
    return base64.b64encode(buf.getvalue()).decode('utf-8')


if __name__ == '__main__':
    # Debug mode only when FLASK_DEBUG=1 is set.
    app.run(debug=os.environ.get("FLASK_DEBUG") == "1", port=5000)
