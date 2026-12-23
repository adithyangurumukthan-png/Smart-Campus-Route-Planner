# nl_query.py
# Understands plain-English route requests, for example:
#   "library to canteen avoiding stairs"
#   "from the gate to the ECE department at 1 pm using greedy"
#   "visit library, canteen and CSE dept starting from parking"
#
# How it works (no external AI service needed):
#   1. Normalise the text (lower case, remove punctuation, expand "a*").
#   2. Find place names with an alias table and fuzzy matching (difflib),
#      so small typos like "libary" or "canten" still match.
#   3. Use the words around each place ("from", "to", "via", "visit") to
#      decide which is the start, the destination and the stops.
#   4. Spot keywords for the travel mode, algorithm, time of day and day.

import difflib
import re

from graph_data import NODE_NAMES

# Extra ways people refer to each place (the official names are added too).
ALIASES = {
    1: ["entrance", "college entrance", "main gate", "gate", "front gate", "entry"],
    2: ["admin", "admin block", "administrative block", "office", "first year block",
        "main seminar hall", "seminar hall", "principal office"],
    3: ["canteen", "store", "cafeteria", "mess", "food court", "store canteen"],
    4: ["library", "lib", "reading room"],
    5: ["guest house", "guesthouse"],
    6: ["auditorium", "college auditorium", "audi"],
    7: ["civil and eee lab block", "civil eee lab", "civil lab block", "eee lab block 7"],
    8: ["civil", "civil department", "civil dept", "department of civil engineering",
        "civil engineering"],
    9: ["mechanical", "mech", "mechanical department", "mech dept",
        "department of mechanical engineering", "mechanical engineering"],
    10: ["workshop", "mech workshop", "mechanical workshop"],
    11: ["edusat", "edusat theatre", "eee lab", "electrical lab"],
    12: ["ece", "ece dept", "ece department", "electronics", "electronics department",
         "electronics and communication", "department of electronics and communication engineering"],
    13: ["ece lab", "ece lab block", "electronics lab", "electronics lab block"],
    14: ["parking", "bike parking", "two wheeler parking", "vehicle parking"],
    15: ["waiting room", "gents waiting room", "boys waiting room"],
    16: ["security", "security room", "security cabin"],
    17: ["placement", "placement cell", "dean office", "dean", "rest room", "deans office"],
    18: ["biomedical", "bme", "biomedical department", "biomedical engineering"],
    19: ["cse", "cs", "computer science", "cse dept", "cse department", "cs dept",
         "computer science department", "cs ai", "ai department", "csai"],
    20: ["eee", "electrical", "eee dept", "eee department", "electrical department",
         "electrical engineering"],
    21: ["food tech lab", "food technology lab", "food lab"],
    22: ["food technology", "food tech", "food technology department", "food tech dept"],
    23: ["ground", "playground", "play ground", "college play ground", "football ground",
         "sports ground"],
    24: ["mosque", "masjid", "prayer"],
}

PLACE_WORDS = {"department", "dept", "block", "the", "of", "and"}
# words that never start or end a place name (keeps fuzzy matching honest)
EDGE_WORDS = {"to", "from", "via", "the", "and", "at", "on", "by", "of", "a", "in",
              "then", "go", "me", "take", "using", "with", "for", "i", "is"}

MODES = [
    ("wheelchair", r"\b(wheel ?chair|no stairs?|without stairs?|avoid(ing)? (the )?stairs?|"
                   r"accessible|disabled|step free)\b"),
    ("vehicle", r"\b(bike|scooter|vehicle|drive|driving|car|motorcycle|two wheeler|ride)\b"),
    ("high_congestion", r"\b(avoid(ing)? (the )?crowds?|peak (time|hour)|rush( hour)?|"
                        r"high congestion|busy time)\b"),
    ("low_congestion", r"\b(off ?peak|low congestion|quiet time)\b"),
    ("walking", r"\b(walk|walking|on foot)\b"),
]

ALGOS = [
    ("astar", r"\b(a ?star|astar)\b"),
    ("dijkstra", r"\bdijkstra'?s?\b"),
    ("ucs", r"\b(ucs|uniform cost)\b"),
    ("greedy", r"\b(greedy|best first)\b"),
    ("bfs", r"\b(bfs|breadth first)\b"),
    ("dfs", r"\b(dfs|depth first)\b"),
]

DAYS = {"monday": 0, "mon": 0, "tuesday": 1, "tue": 1, "wednesday": 2, "wed": 2,
        "thursday": 3, "thu": 3, "friday": 4, "fri": 4, "saturday": 5, "sat": 5,
        "sunday": 6, "sun": 6}

NAMED_TIMES = {"morning": 9.0, "tea break": 10.75, "lunch": 12.9, "lunch time": 12.9,
               "noon": 12.0, "afternoon": 14.5, "evening": 16.1}


def _normalise(text):
    t = text.lower()
    t = t.replace("a*", "astar").replace("&", " and ")
    t = re.sub(r"[^a-z0-9:' ]+", " ", t)
    return re.sub(r"\s+", " ", t).strip()


def _alias_table():
    table = []
    for node, names in ALIASES.items():
        for name in names + [_normalise(NODE_NAMES[node])]:
            table.append((_normalise(name), node))
    return table


_TABLE = _alias_table()


def _find_places(words):
    """Find place mentions: list of (start_index, end_index, node)."""
    found, used = [], set()
    for size in range(6, 0, -1):                     # longest phrases first
        for i in range(len(words) - size + 1):
            if any(j in used for j in range(i, i + size)):
                continue
            phrase = " ".join(words[i:i + size])
            if size == 1 and phrase in PLACE_WORDS:
                continue
            node = None
            for alias, n in _TABLE:
                if phrase == alias:
                    node = n
                    break
            edge_word = words[i] in EDGE_WORDS or words[i + size - 1] in EDGE_WORDS
            if node is None and len(phrase) >= 5 and not edge_word:   # fuzzy match for typos
                best = difflib.get_close_matches(phrase, [a for a, _ in _TABLE], n=1, cutoff=0.86)
                if best:
                    node = dict(_TABLE)[best[0]]
            if node is not None:
                found.append((i, i + size, node))
                used.update(range(i, i + size))
    return sorted(found)


def _find_time(t):
    m = re.search(r"\b(?:at|by|around)?\s*(\d{1,2})(?::(\d{2}))?\s*(am|pm)\b", t) or \
        re.search(r"\b(?:at|by|around)\s+(\d{1,2}):(\d{2})()\b", t)
    if m:
        h, mins, ampm = int(m.group(1)), int(m.group(2) or 0), m.group(3)
        if ampm == "pm" and h < 12:
            h += 12
        if ampm == "am" and h == 12:
            h = 0
        if not ampm and h < 7:          # "at 2:30" during college means afternoon
            h += 12
        if 0 <= h < 24 and 0 <= mins < 60:
            return h + mins / 60, m.group(0).strip()
    for name, hour in sorted(NAMED_TIMES.items(), key=lambda kv: -len(kv[0])):
        if re.search(rf"\b{name}\b", t):
            return hour, name
    if re.search(r"\bnow\b", t):
        return "now", "now"
    return None, None


def parse_query(text):
    """Turn a sentence into a route request. Returns a dict with source,
    destination, stops, preference, algorithm, hour, day and a list of
    'understood' notes (and 'error' when no place could be found)."""
    t = _normalise(text)
    words = t.split()
    result = {"text": text, "source": None, "destination": None, "stops": [],
              "preference": None, "algorithm": None, "hour": None, "day": None,
              "understood": []}

    for pref, pattern in MODES:
        if re.search(pattern, t):
            result["preference"] = pref
            result["understood"].append(f"mode: {pref.replace('_', ' ')}")
            break
    for algo, pattern in ALGOS:
        if re.search(pattern, t):
            result["algorithm"] = algo
            result["understood"].append(f"algorithm: {algo}")
            break
    hour, said = _find_time(t)
    if hour is not None:
        result["hour"] = hour
        result["understood"].append(f"time: {said}")
    for w in words:
        if w in DAYS:
            result["day"] = DAYS[w]
            result["understood"].append(f"day: {w}")
            break

    places = _find_places(words)
    if not places:
        result["error"] = ("I couldn't find a campus place in that. Try something like "
                           "'library to canteen avoiding stairs'.")
        return result

    def role(i):
        """Role suggested by the words just before a place mention."""
        before = [w for w in words[max(0, i - 3):i] if w not in ("the", "a", "my")][-2:]
        if any(w in ("from", "start", "starting", "leaving", "leave") for w in before):
            return "source"
        if any(w in ("to", "towards", "reach", "till", "until") for w in before):
            return "destination"
        if any(w in ("via", "through", "visit", "visiting", "and", "then", "also") for w in before):
            return "stop"
        return None

    tagged = [(role(i), node, i) for i, _, node in places]
    nodes = [n for _, n, _ in tagged]
    sources = [n for r, n, _ in tagged if r == "source"]
    dests = [n for r, n, _ in tagged if r == "destination"]
    multi = bool(re.search(r"\b(visit|visiting|via|through|stops?|tour|round trip)\b", t)) \
        or len(dict.fromkeys(nodes)) >= 3

    if not multi:
        source = sources[0] if sources else None
        dest = dests[-1] if dests else None
        free = [n for n in nodes if n not in (source, dest)]
        if source is None and dest is None:
            if len(free) >= 2:
                source, dest = free[0], free[-1]
            else:
                dest = free[0] if free else None
        elif source is None:
            source = free[0] if free else None
        elif dest is None:
            dest = free[-1] if free else None
        result["source"], result["destination"] = source, dest
    else:
        starts_with_visit = bool(re.match(r"(please )?(i want to )?(visit|go to|tour)\b", t))
        source = sources[0] if sources else (None if starts_with_visit else nodes[0])
        dest = dests[-1] if dests else None
        if re.search(r"\b(back to (the )?start|return(ing)?( back)?( to start)?|round trip|come back)\b", t):
            dest = source
            result["round_trip"] = True
        result["source"], result["destination"] = source, dest
        result["stops"] = [n for n in dict.fromkeys(nodes) if n not in (source, dest)]
        if result["stops"]:
            result["understood"].append("multi-stop trip")

    for key in ("source", "destination"):
        if result[key] is not None:
            result["understood"].append(f"{key}: {NODE_NAMES[result[key]]}")
    for s in result["stops"]:
        result["understood"].append(f"stop: {NODE_NAMES[s]}")
    return result
