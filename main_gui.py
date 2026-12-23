# main_gui.py
# Streamlit GUI for Smart Campus Route Planner.
# Run with:  streamlit run main_gui.py

import streamlit as st
import networkx as nx
import matplotlib.pyplot as plt

from algorithms import (ALGORITHMS, MAX_STOPS, create_graph, get_path_distance,
                        get_path_time, describe_route, format_time, plan_tour)
from crowd_model import DAY_NAMES, busiest, describe_level, format_hour
from graph_data import NODE_NAMES, SHORT_NAMES, POS
from nl_query import parse_query

st.set_page_config(page_title="Smart Campus Route Planner", layout="wide")

st.markdown("""
    <style>
    .main-header { font-size: 2.5rem; font-weight: 700; color: #1e3a8a;
                   text-align: center; margin-bottom: 0.2rem; }
    .sub-header { text-align: center; color: #64748b; margin-bottom: 2rem; }
    </style>
""", unsafe_allow_html=True)

st.markdown('<p class="main-header">Smart Campus Route Planner</p>', unsafe_allow_html=True)
st.markdown('<p class="sub-header">TKM Institute of Technology | Micro Project – Introduction to AI</p>', unsafe_allow_html=True)

LOCATIONS = list(range(1, 25))  # named locations (25 and 26 are stair nodes)
PREF_LABELS = {
    "walking": "Minimum Walking Time",
    "wheelchair": "Wheelchair Accessible",
    "vehicle": "Vehicle",
    "low_congestion": "Low Congestion (off-peak)",
    "high_congestion": "High Congestion (peak time)",
}
ALGO_KEYS = list(ALGORITHMS)


def label(x):
    return f"{x}. {NODE_NAMES[x]}"


# ---------- ask in plain English ----------
query = st.text_input("Ask the agent", placeholder="e.g. library to canteen avoiding stairs at 1 pm")
parsed = parse_query(query) if query.strip() else None
if parsed:
    if parsed.get("error"):
        st.warning(parsed["error"])
    else:
        st.caption("Understood: " + " · ".join(parsed["understood"]))


def default(key, fallback):
    if parsed and not parsed.get("error") and parsed.get(key) is not None:
        return parsed[key]
    return fallback


# ---------- sidebar ----------
st.sidebar.header("Route Settings")
source = st.sidebar.selectbox("Source Location", LOCATIONS, format_func=label,
                              index=LOCATIONS.index(default("source", 1)))
destination = st.sidebar.selectbox("Destination Location", LOCATIONS, format_func=label,
                                   index=LOCATIONS.index(default("destination", 12)))
pref_keys = list(PREF_LABELS)
preference = st.sidebar.radio("User Preference", pref_keys, format_func=PREF_LABELS.get,
                              index=pref_keys.index(default("preference", "walking")))
algorithm = st.sidebar.selectbox("Search algorithm", ALGO_KEYS,
                                 format_func=lambda k: ALGORITHMS[k][1],
                                 index=ALGO_KEYS.index(default("algorithm", "astar")))

use_time = st.sidebar.checkbox("Use crowd forecast (time of day)",
                               value=default("hour", None) is not None)
hour, day = None, 0
if use_time:
    hour_default = default("hour", 12.5)
    hour_default = 12.5 if hour_default == "now" else min(18.5, max(7.0, float(hour_default)))
    hour = st.sidebar.slider("Time (hours, 12.5 = 12:30)", 7.0, 18.5, hour_default, step=0.25)
    day = st.sidebar.selectbox("Day", list(range(7)), format_func=lambda d: DAY_NAMES[d],
                               index=int(default("day", 0)))
    top = busiest(hour, day)
    st.sidebar.caption(f"Forecast {DAY_NAMES[day]} {format_hour(hour)}: " +
                       (", ".join(f"{SHORT_NAMES[n]} {describe_level(lv)}" for n, lv in top)
                        or "campus is quiet"))

col1, col2 = st.sidebar.columns(2)
find_btn = col1.button("Find Route", use_container_width=True)
compare_btn = col2.button("Compare All", use_container_width=True)
show_graph_btn = st.sidebar.button("Show Campus Graph", use_container_width=True)

st.sidebar.header("Multi-stop tour")
tour_stops = st.sidebar.multiselect(f"Stops (up to {MAX_STOPS})", LOCATIONS, format_func=label,
                                    default=[s for s in default("stops", []) if s in LOCATIONS][:MAX_STOPS],
                                    max_selections=MAX_STOPS)
round_trip = st.sidebar.checkbox("Return to the source",
                                 value=bool(parsed and parsed.get("round_trip")))
tour_btn = st.sidebar.button("Plan best tour", use_container_width=True)


def draw(G, path=None):
    fig, ax = plt.subplots(figsize=(10, 8))
    nx.draw_networkx_edges(G, POS, ax=ax, edge_color="#94a3b8")
    nx.draw_networkx_nodes(G, POS, ax=ax, node_color="#3b82f6", node_size=500)
    if path:
        nx.draw_networkx_edges(G, POS, ax=ax, edgelist=list(zip(path, path[1:])),
                               edge_color="#22c55e", width=4)
        nx.draw_networkx_nodes(G, POS, ax=ax, nodelist=list(dict.fromkeys(path)),
                               node_color="#22c55e", node_size=550)
    nx.draw_networkx_labels(G, POS, ax=ax, font_color="white", font_weight="bold")
    ax.axis("off")
    return fig


G = create_graph(preference, hour, day)

if find_btn or compare_btn:
    if source == destination:
        st.warning("Source and Destination are the same!")
    else:
        if find_btn:
            func, name, optimal, _ = ALGORITHMS[algorithm]
            path, explored, exec_time = func(G, source, destination)
            if path:
                st.success(f"Route found using {name}" + (" (optimal)" if optimal else ""))
                st.markdown(f"**From:** {NODE_NAMES[source]}  \n**To:** {NODE_NAMES[destination]}  \n"
                            f"**Preference:** {PREF_LABELS[preference]}")
                st.markdown("### Path")
                st.write(" → ".join(NODE_NAMES[n] for n in path))
                c1, c2, c3, c4 = st.columns(4)
                c1.metric("Distance", f"{get_path_distance(G, path)} m")
                c2.metric("Travel Time", format_time(get_path_time(G, path)) + " min")
                c3.metric("Nodes Explored", explored)
                c4.metric("Execution Time", f"{exec_time*1000:.3f} ms")
                notes = describe_route(G, path)
                if notes:
                    st.info(notes)
                trace = []
                func(G, source, destination, trace=trace)
                with st.expander(f"Search steps ({len(trace)} expansions)"):
                    for i, s in enumerate(trace, 1):
                        vals = " ".join(f"{k}={s[k]}" for k in ("g", "h", "f") if s[k] is not None)
                        st.write(f"{i}. expand **{SHORT_NAMES[s['node']]}** {vals} · "
                                 f"frontier {len(s['frontier'])}")
                st.pyplot(draw(G, path))
            else:
                st.error("No path found for this preference.")

        if compare_btn:
            st.subheader("Algorithm Comparison")
            cols = st.columns(3)
            for idx, (key, (func, name, optimal, desc)) in enumerate(ALGORITHMS.items()):
                path, explored, t = func(G, source, destination)
                with cols[idx % 3]:
                    st.markdown(f"### {name}")
                    st.caption(desc + (" · optimal" if optimal else " · not optimal"))
                    if path:
                        st.write(" → ".join(SHORT_NAMES[n] for n in path))
                        st.write(f"**Distance:** {get_path_distance(G, path)} m")
                        st.write(f"**Travel Time:** {format_time(get_path_time(G, path))} min")
                    else:
                        st.write("No path")
                    st.write(f"**Explored:** {explored} nodes")
                    st.write(f"**Time:** {t*1000:.3f} ms")

if tour_btn:
    try:
        tour = plan_tour(G, source, tour_stops, source if round_trip else None)
        st.success(f"Best order ({tour['orders_checked']} orders checked in {tour['solve_ms']:.2f} ms)")
        st.write(" → ".join(NODE_NAMES[n] for n in tour["order"]))
        c1, c2, c3 = st.columns(3)
        c1.metric("Total distance", f"{tour['distance']} m")
        c2.metric("Total time", format_time(tour["seconds"]) + " min")
        c3.metric("Nearest-neighbour heuristic", format_time(tour["nearest_neighbour_seconds"]) + " min")
        full = [n for i, leg in enumerate(tour["legs"]) for j, n in enumerate(leg["path"]) if i == 0 or j > 0]
        st.pyplot(draw(G, full))
    except ValueError as exc:
        st.error(str(exc))

if show_graph_btn:
    st.pyplot(draw(create_graph("walking")))
    st.caption(" · ".join(f"{i}. {n}" for i, n in NODE_NAMES.items()))

st.markdown("---")
st.caption("Micro Project – Introduction to Artificial Intelligence | TKM Institute of Technology")
