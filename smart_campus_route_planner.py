import tkinter as tk
from tkinter import ttk, messagebox, scrolledtext
import networkx as nx
import matplotlib.pyplot as plt

from algorithms import (ALGORITHMS, create_graph, get_path_distance,
                        get_path_time, describe_route, format_time)
from crowd_model import DAY_NAMES
from graph_data import NODE_NAMES, SHORT_NAMES, POS

LOCATIONS = range(1, 25)  # named locations (25 and 26 are stair nodes)
PREF_OPTIONS = [("Minimum Walking Time", "walking"),
                ("Wheelchair Accessible", "wheelchair"),
                ("Vehicle", "vehicle"),
                ("Low Congestion (off-peak)", "low_congestion"),
                ("High Congestion (peak time)", "high_congestion")]


# ==================== GUI ====================
class CampusRoutePlanner:
    def __init__(self, root):
        self.root = root
        self.root.title("Smart Campus Route Planner | TKM Institute of Technology")
        self.root.geometry("1200x780")
        self.root.configure(bg="#0f172a")

        header = tk.Frame(root, bg="#1e3a8a", height=80)
        header.pack(fill=tk.X)
        tk.Label(header, text="Smart Campus Route Planner", font=("Segoe UI", 24, "bold"),
                 bg="#1e3a8a", fg="white").pack(pady=(12, 0))
        tk.Label(header, text="TKM Institute of Technology  •  Micro Project – Introduction to AI",
                 font=("Segoe UI", 11), bg="#1e3a8a", fg="#93c5fd").pack()

        main = tk.Frame(root, bg="#0f172a")
        main.pack(fill=tk.BOTH, expand=True, padx=15, pady=12)

        left = tk.Frame(main, bg="#1e293b", width=320, relief="flat")
        left.pack(side=tk.LEFT, fill=tk.Y, padx=(0, 12))
        left.pack_propagate(False)

        tk.Label(left, text="  ROUTE SETTINGS", font=("Segoe UI", 13, "bold"),
                 bg="#334155", fg="white", pady=10).pack(fill=tk.X)

        tk.Label(left, text="Source", font=("Segoe UI", 10), bg="#1e293b", fg="#94a3b8").pack(anchor="w", padx=15, pady=(15, 2))
        self.src_var = tk.StringVar()
        src = ttk.Combobox(left, textvariable=self.src_var, state="readonly", width=34, font=("Segoe UI", 10))
        src['values'] = [f"{i}. {NODE_NAMES[i]}" for i in LOCATIONS]
        src.current(0)
        src.pack(padx=15, pady=3)

        tk.Label(left, text="Destination", font=("Segoe UI", 10), bg="#1e293b", fg="#94a3b8").pack(anchor="w", padx=15, pady=(12, 2))
        self.dst_var = tk.StringVar()
        dst = ttk.Combobox(left, textvariable=self.dst_var, state="readonly", width=34, font=("Segoe UI", 10))
        dst['values'] = [f"{i}. {NODE_NAMES[i]}" for i in LOCATIONS]
        dst.current(11)
        dst.pack(padx=15, pady=3)

        tk.Label(left, text="Preference", font=("Segoe UI", 10), bg="#1e293b", fg="#94a3b8").pack(anchor="w", padx=15, pady=(15, 5))
        self.pref = tk.StringVar(value="walking")
        for text, val in PREF_OPTIONS:
            tk.Radiobutton(left, text=text, variable=self.pref, value=val, bg="#1e293b", fg="#e2e8f0",
                           selectcolor="#1e40af", activebackground="#1e293b", font=("Segoe UI", 10)).pack(anchor="w", padx=25)

        tk.Label(left, text="Search algorithm", font=("Segoe UI", 10), bg="#1e293b", fg="#94a3b8").pack(anchor="w", padx=15, pady=(12, 2))
        self.algo_var = tk.StringVar()
        algo = ttk.Combobox(left, textvariable=self.algo_var, state="readonly", width=34, font=("Segoe UI", 10))
        algo['values'] = [f"{v[1]}  ({v[3]})" for v in ALGORITHMS.values()]
        algo.current(0)
        algo.pack(padx=15, pady=3)

        tk.Label(left, text="Time of day for crowd forecast (HH:MM, blank = ignore)", font=("Segoe UI", 9),
                 bg="#1e293b", fg="#94a3b8").pack(anchor="w", padx=15, pady=(12, 2))
        tf = tk.Frame(left, bg="#1e293b")
        tf.pack(fill=tk.X, padx=15)
        self.time_var = tk.StringVar(value="")
        tk.Entry(tf, textvariable=self.time_var, width=8, font=("Segoe UI", 10)).pack(side=tk.LEFT)
        self.day_var = tk.StringVar(value=DAY_NAMES[0])
        day = ttk.Combobox(tf, textvariable=self.day_var, state="readonly", width=12, font=("Segoe UI", 10))
        day['values'] = DAY_NAMES
        day.pack(side=tk.LEFT, padx=8)

        btn_style = {"font": ("Segoe UI", 11, "bold"), "width": 28, "pady": 8, "bd": 0, "cursor": "hand2"}

        tk.Button(left, text="Find Route", command=self.find_route,
                  bg="#2563eb", fg="white", **btn_style).pack(pady=(25, 8), padx=15)
        tk.Button(left, text="Compare all 6 algorithms", command=self.compare,
                  bg="#059669", fg="white", **btn_style).pack(pady=8, padx=15)
        tk.Button(left, text="Show Campus Graph", command=self.show_graph,
                  bg="#7c3aed", fg="white", **btn_style).pack(pady=8, padx=15)

        right = tk.Frame(main, bg="#1e293b")
        right.pack(side=tk.LEFT, fill=tk.BOTH, expand=True)

        tk.Label(right, text="  RESULTS & ANALYSIS", font=("Segoe UI", 13, "bold"),
                 bg="#334155", fg="white", pady=10).pack(fill=tk.X)

        self.output = scrolledtext.ScrolledText(right, font=("Consolas", 11), bg="#0f172a", fg="#e2e8f0",
                                                insertbackground="white", relief="flat", padx=15, pady=12)
        self.output.pack(fill=tk.BOTH, expand=True, padx=8, pady=8)

        self.status = tk.Label(root, text="Ready  •  Select locations and click a button",
                               bg="#1e293b", fg="#94a3b8", anchor="w", padx=15, font=("Segoe UI", 9))
        self.status.pack(fill=tk.X, side=tk.BOTTOM)

    def get_id(self, text):
        return int(text.split('.')[0])

    def algorithm(self):
        keys = list(ALGORITHMS)
        names = [f"{v[1]}  ({v[3]})" for v in ALGORITHMS.values()]
        return keys[names.index(self.algo_var.get())]

    def graph(self):
        """Graph for the chosen preference, with the crowd forecast if a time is given."""
        text = self.time_var.get().strip()
        hour = None
        if text:
            try:
                h, m = (text.split(":") + ["0"])[:2]
                hour = int(h) + int(m) / 60
                if not 0 <= hour < 24:
                    raise ValueError
            except ValueError:
                messagebox.showinfo("Info", "Time must look like 12:30")
                return None
        return create_graph(self.pref.get(), hour, DAY_NAMES.index(self.day_var.get()))

    def find_route(self):
        src, dst = self.get_id(self.src_var.get()), self.get_id(self.dst_var.get())
        if src == dst:
            messagebox.showinfo("Info", "Source and Destination are same!")
            return
        G = self.graph()
        if G is None:
            return
        key = self.algorithm()
        func, algo_name, optimal, _ = ALGORITHMS[key]
        path, explored, t = func(G, src, dst)
        self.output.delete(1.0, tk.END)
        if not path:
            self.output.insert(tk.END, "No path found.\n")
            return
        cost = get_path_distance(G, path)
        self.output.insert(tk.END, "═"*58 + "\n")
        self.output.insert(tk.END, f"          ROUTE  ({algo_name.upper()})\n")
        self.output.insert(tk.END, "═"*58 + "\n\n")
        self.output.insert(tk.END, f"Preference     :  {self.pref.get().upper()}\n")
        self.output.insert(tk.END, f"From           :  {NODE_NAMES[src]}\n")
        self.output.insert(tk.END, f"To             :  {NODE_NAMES[dst]}\n\n")
        self.output.insert(tk.END, "PATH:\n")
        self.output.insert(tk.END, "  " + "  →  ".join(NODE_NAMES[n] for n in path) + "\n\n")
        self.output.insert(tk.END, f"Total Distance :  {cost} meters\n")
        self.output.insert(tk.END, f"Travel Time    :  {format_time(get_path_time(G, path))} min\n")
        self.output.insert(tk.END, f"Nodes Explored :  {explored}\n")
        self.output.insert(tk.END, f"Execution Time :  {t*1000:.3f} ms\n\n")
        self.output.insert(tk.END, "WHY THIS ROUTE?\n")
        self.output.insert(tk.END, f"{algo_name}: {ALGORITHMS[key][3]}. "
                                   f"{'Guaranteed fastest route.' if optimal else 'Not guaranteed to be the fastest route.'}\n")
        notes = describe_route(G, path)
        if notes:
            self.output.insert(tk.END, notes + "\n")
        trace = []
        func(G, src, dst, trace=trace)
        self.output.insert(tk.END, f"\nSEARCH STEPS ({len(trace)} expansions)\n")
        for i, step in enumerate(trace, 1):
            vals = "  ".join(f"{k}={step[k]}" for k in ("g", "h", "f") if step[k] is not None)
            self.output.insert(tk.END, f"  {i:>2}. expand {SHORT_NAMES[step['node']]:<24} {vals}  "
                                       f"frontier={len(step['frontier'])}\n")
        self.status.config(text=f"Route found  •  {cost} m  •  {explored} nodes explored")

    def compare(self):
        src, dst = self.get_id(self.src_var.get()), self.get_id(self.dst_var.get())
        if src == dst:
            messagebox.showinfo("Info", "Source and Destination are same!")
            return
        G = self.graph()
        if G is None:
            return
        results = {}
        for fn, name, _, _ in ALGORITHMS.values():
            path, exp, t = fn(G, src, dst)
            cost = get_path_distance(G, path) if path else None
            results[name] = (path, cost, exp, t)

        self.output.delete(1.0, tk.END)
        self.output.insert(tk.END, "═"*62 + "\n")
        self.output.insert(tk.END, "     ALGORITHM COMPARISON  (all 6 algorithms)\n")
        self.output.insert(tk.END, "═"*62 + "\n\n")
        self.output.insert(tk.END, f"From        : {NODE_NAMES[src]}\n")
        self.output.insert(tk.END, f"To          : {NODE_NAMES[dst]}\n")
        self.output.insert(tk.END, f"Preference  : {self.pref.get()}\n\n")

        for name in results:
            path, cost, exp, t = results[name]
            self.output.insert(tk.END, f"▶ {name}\n")
            if path:
                self.output.insert(tk.END, f"  Path      : {' → '.join(NODE_NAMES[n] for n in path)}\n")
                self.output.insert(tk.END, f"  Distance  : {cost} m\n")
                self.output.insert(tk.END, f"  Travel    : {format_time(get_path_time(G, path))} min\n")
            else:
                self.output.insert(tk.END, "  Path      : Not found\n")
            self.output.insert(tk.END, f"  Explored  : {exp} nodes\n")
            self.output.insert(tk.END, f"  Time      : {t*1000:.3f} ms\n\n")

        self.output.insert(tk.END, "ANALYSIS\n")
        self.output.insert(tk.END, "• BFS explores level by level → good for fewest edges\n")
        self.output.insert(tk.END, "• DFS goes deep first → may find longer routes\n")
        self.output.insert(tk.END, "• UCS and Dijkstra use path cost only → optimal, but explore more\n")
        self.output.insert(tk.END, "• Greedy uses the heuristic only → fast, not always optimal\n")
        self.output.insert(tk.END, "• A* uses cost + heuristic → optimal and explores the fewest places\n")
        self.status.config(text="Comparison completed")

    def show_graph(self):
        G = create_graph("walking")
        plt.figure(figsize=(13, 9), facecolor="#0f172a")
        ax = plt.gca()
        ax.set_facecolor("#0f172a")

        nx.draw_networkx_edges(G, POS, edge_color="#475569", width=2, alpha=0.8)
        nx.draw_networkx_nodes(G, POS, node_color="#3b82f6", node_size=650, edgecolors="white", linewidths=1.5)
        nx.draw_networkx_labels(G, POS, labels={n: str(n) for n in G.nodes()},
                                font_size=9, font_color="white", font_weight="bold")

        plt.title("TKM Campus Graph – Main Pathways", color="white", fontsize=16, pad=15)
        plt.axis("off")
        plt.tight_layout()
        plt.show()

if __name__ == "__main__":
    root = tk.Tk()
    app = CampusRoutePlanner(root)
    root.mainloop()