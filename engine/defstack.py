"""Defense + the offense it faced: a manager started a defense and also started offensive players from the NFL team that defense played that week.
The record is the most points those starters scored together (the defense plus every opposing offensive starter, same manager, same week).

Lineups (every starter and his points, the defense by team code) come from Rumble Central's weekly archive (epa_weekly.json). Which NFL team a player was on, and
who it played, comes from nflverse's weekly player stats (matched by Sleeper's player id, or by name and position when the id is unknown) and its schedule.
Each finished week is worked out once and kept in data/cache/defstack.json; a week is only kept when nflverse already has the stats for at least 90% of its
starters, otherwise it is tried again on the next run."""
import collections, csv, io, json, os, re, time, urllib.request
from load import fetch

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
CACHE = f"{ROOT}/data/cache/defstack.json"
STATS = "https://github.com/nflverse/nflverse-data/releases/download/stats_player/stats_player_week_%d.csv"
GAMES = "https://raw.githubusercontent.com/nflverse/nfldata/master/data/games.csv"
PLAYERS = "https://api.sleeper.app/v1/players/nfl"
CODE = {"LAR": "LA", "JAC": "JAX", "WSH": "WAS"}   # Sleeper / older spellings -> nflverse
isdef = lambda p: not str(p).isdigit()
nn = lambda s: re.sub(r"[^a-z]", "", re.sub(r"\b(jr|sr|ii|iii|iv)\b\.?", "", s.lower()))


def _get(url, tries=4):
    for i in range(tries):
        try:
            req = urllib.request.Request(url, headers={"User-Agent": "dtf-record-book"})
            return urllib.request.urlopen(req, timeout=120).read()
        except Exception:
            if i == tries - 1:
                raise
            time.sleep(3 * (i + 1))


def load_cache():
    try:
        return json.load(open(CACHE))
    except Exception:
        return {"v": 1, "weeks": {}}


def make(d):
    """-> {metric: fn} for engine/run.py (the fn returns the candidate marks)."""
    cache = load_cache()
    G = {(g["season"], g["week"], g["rid"]): g for g in d.games}
    weeks = sorted({(s, w) for (s, w, _) in G if s >= 2021})
    todo = [(s, w) for s, w in weeks if f"{s}-{w}" not in cache["weeks"]]
    if todo:
        try:
            _ingest(d, G, cache, todo)
        except Exception as e:   # no network, or nflverse not ready: keep what is cached
            print("defstack: ingest skipped:", e)

    def cands():
        out = []
        for k, rows in cache["weeks"].items():
            s, w = map(int, k.split("-"))
            for r in rows:
                g = G.get((s, w, r["rid"]))
                if not g:
                    continue
                total = round(r["dp"] + sum(p[2] for p in r["p"]), 2)
                rows_ = [[f'{r["def"]} defense', f'{r["dp"]:.2f} pts']] + [[f'{p[0]} ({p[1]}, {p[3]})', f"{p[2]:.2f} pts"] for p in r["p"]]
                card = {"kind": "facts", "title": f"Defense + the offense it faced · Week {w}, {s}", "blocks": [{"head": g["m"], "chip": None, "rows": rows_ + [["Total", f"{total:.2f} pts"]]}]}
                out.append({"value": total, "holders": [g["m"]], "season": s, "week": w, "rid": r["rid"], "opp_rid": g["opp_rid"], "detail": "", "when": f"Week {w} - {s}",
                            "holder_text": g["m"], "card": card,
                            "display": f'{total:.2f} ({r["def"]} {r["dp"]:.2f} + ' + " + ".join(f"{p[0]} {p[2]:.2f}" for p in r["p"]) + ")"})
        return out
    return {"def_stack": cands}


FORMAT = {"def_stack": lambda v: f"{v:.2f}"}


def _ingest(d, G, cache, todo):
    seasons = sorted({s for s, _ in todo})
    players = json.loads(_get(PLAYERS))
    gsis = {pid: v.get("gsis_id") for pid, v in players.items() if v.get("gsis_id")}
    sched = {}
    for r in csv.DictReader(io.StringIO(_get(GAMES).decode("utf-8"))):
        if r["game_type"] != "REG":
            continue
        k = (int(r["season"]), int(r["week"]))
        sched[k + (r["home_team"],)] = r["away_team"]; sched[k + (r["away_team"],)] = r["home_team"]
    st, byname = {}, collections.defaultdict(list)
    for y in seasons:
        for r in csv.DictReader(io.StringIO(_get(STATS % y).decode("utf-8"))):
            if r["season_type"] != "REG":
                continue
            v = (r["team"], r["opponent_team"]); k = (int(r["season"]), int(r["week"]))
            st[k + (r["player_id"],)] = v
            byname[k + (nn(r["player_display_name"]), r["position"])].append(v)
    epa = {}
    for s, w in todo:
        if s not in epa:
            epa[s] = fetch("sleeperliverumbles", "epa_weekly.json" if s == d.cur else f"seasons/{s}/epa_weekly.json")
        lineups = (epa[s].get("lineups") or {}).get(str(w))
        if not lineups:
            continue
        names = epa[s].get("names") or {}
        rows, seen, hit = [], 0, 0
        for rid, starters in lineups.items():
            defs = [(p, pt) for p, pt in starters if isdef(p)]
            if not defs:
                continue
            dp, dpt = defs[0]; dteam = CODE.get(dp, dp); mine = []
            for p, pt in starters:
                if isdef(p):
                    continue
                nm, pos = names.get(p, ["?", "?"])
                seen += 1
                v = st.get((s, w, gsis.get(p))) if gsis.get(p) else None
                if not v:
                    c = byname.get((s, w, nn(nm), pos))
                    v = c[0] if c and len(set(c)) == 1 else None
                if not v:
                    continue
                hit += 1
                if CODE.get(v[1], v[1]) == dteam:   # his team's opponent that week is the defense's team
                    mine.append([nm, pos, pt, v[0]])
            if mine and sched.get((s, w, dteam)):
                rows.append({"rid": int(rid), "def": dp, "dp": dpt, "p": mine})
        if seen and hit / seen >= 0.9:   # only keep a week once nflverse has (nearly) all of its stats
            cache["weeks"][f"{s}-{w}"] = rows
    os.makedirs(os.path.dirname(CACHE), exist_ok=True)
    json.dump(cache, open(CACHE, "w"), separators=(",", ":"))
