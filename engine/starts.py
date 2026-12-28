"""Most starts of one player by one manager, for each position (QB, RB, WR, TE, K and DEF), with the number of different seasons the starts span.
Starters come from Rumble Central's weekly archive (epa_weekly.json: every starter and his points; a defense is its team code), 2021 on, for finished weeks.
A defense counts by team (the 49ers defense in any year is the same defense), a player by his Sleeper id."""
import collections
from load import fetch

POS = {"QB": "Quarterback", "RB": "Running Back", "WR": "Wide Receiver", "TE": "Tight End", "K": "Kicker", "DEF": "Defense"}
CODE = {"LAR": "LA", "JAC": "JAX", "WSH": "WAS"}
FIRST = 2021


def short(name, pos):
    """The holder line's label: a player's last name ('Love'), a defense's nickname ('Steelers', the last word of its name)."""
    parts = str(name).replace(".", ". ").split()
    if pos == "DEF":
        return parts[-1] if parts else name
    suf = {"Jr.", "Sr.", "II", "III", "IV"}
    last = [x for x in parts[1:] if x not in suf]
    return " ".join(last) or (parts[-1] if parts else name)


def make(d):
    G = {(g["season"], g["week"], g["rid"]): g for g in d.games}
    seasons = sorted({s for (s, _, _) in G if s >= FIRST})
    tally = collections.defaultdict(lambda: {"n": 0, "by": collections.Counter(), "name": "", "pos": ""})   # (manager, pos, id) -> counts
    for s in seasons:
        try:
            epa = fetch("sleeperliverumbles", "epa_weekly.json" if s == d.cur else f"seasons/{s}/epa_weekly.json")
        except Exception:
            continue
        names = epa.get("names") or {}
        for wk, rosters in (epa.get("lineups") or {}).items():
            for rid, starters in rosters.items():
                g = G.get((s, int(wk), int(rid)))
                if not g:
                    continue
                for pid, _pts in starters:
                    if str(pid).isdigit():
                        nm, pos = (names.get(pid) or ["?", "?"])[:2]
                        key = pid
                    else:
                        pos, key = "DEF", CODE.get(pid, pid); nm = (names.get(pid) or [pid])[0]
                    if pos not in POS:
                        continue
                    t = tally[(g["m"], pos, key)]
                    t["n"] += 1; t["by"][s] += 1; t["name"] = nm; t["pos"] = pos

    def cands(pos):
        out = []
        for (m, p, key), t in tally.items():
            if p != pos or t["n"] < 2:
                continue
            ys = sorted(t["by"]); k = len(ys)
            card = {"kind": "facts", "title": f'{t["name"]} · started by {m}', "blocks": [{"head": m, "chip": None, "rows": [[str(y), f'{t["by"][y]} starts'] for y in ys] + [["Total", f'{t["n"]} starts over {k} season{"s" if k != 1 else ""}']]}]}
            out.append({"value": t["n"], "holders": [f'{m} \u2014 {short(t["name"], p)}'], "season": ys[-1], "week": None, "rid": None, "opp_rid": None, "detail": "", "when": f"{ys[0]}–{ys[-1]}" if k > 1 else str(ys[0]),
                        "holder_text": f'{m} \u2014 {short(t["name"], p)}', "card": card, "display": f'{t["n"]} ({k} yr{"s" if k != 1 else ""})'})
        return out
    tot = collections.defaultdict(lambda: {"n": 0, "pts": 0.0, "by": collections.defaultdict(lambda: [0, 0.0])})   # (manager, pos) -> every start at the position, by season
    for s in seasons:
        try:
            epa = fetch("sleeperliverumbles", "epa_weekly.json" if s == d.cur else f"seasons/{s}/epa_weekly.json")
        except Exception:
            continue
        names = epa.get("names") or {}
        for wk, rosters in (epa.get("lineups") or {}).items():
            for rid, starters in rosters.items():
                g = G.get((s, int(wk), int(rid)))
                if not g:
                    continue
                for pid, pts in starters:
                    pos = "DEF" if not str(pid).isdigit() else (names.get(pid) or ["?", "?"])[1]
                    if pos not in POS:
                        continue
                    t = tot[(g["m"], pos)]; t["n"] += 1; t["pts"] += pts; t["by"][s][0] += 1; t["by"][s][1] += pts

    def pts_cands(pos):
        """Career points from a manager's starts at one position (every player he started there), with the points per start beside it."""
        out = []
        for (m, p), t in tot.items():
            if p != pos or t["n"] < 10:
                continue
            ys = sorted(t["by"]); k = len(ys); per = t["pts"] / t["n"]
            card = {"kind": "facts", "title": f'{m} \u00b7 {POS[p]} starts', "blocks": [{"head": m, "chip": None, "rows": [[str(y), f'{t["by"][y][0]} starts \u00b7 {t["by"][y][1]:,.1f} pts \u00b7 {t["by"][y][1] / t["by"][y][0]:.2f}/start'] for y in ys] + [["Career", f'{t["n"]} starts \u00b7 {t["pts"]:,.1f} pts \u00b7 {per:.2f}/start']]}]}
            out.append({"value": round(t["pts"], 1), "holders": [m], "season": ys[-1], "week": None, "rid": None, "opp_rid": None, "detail": "", "when": f"{ys[0]}\u2013{ys[-1]}" if k > 1 else str(ys[0]),
                        "holder_text": m, "card": card, "display": f'{t["pts"]:,.0f} pts ({t["n"]} starts, {per:.2f}/start)'})
        return out
    def ppst_cands(pos):
        """Career points per start at one position (every player he started there), for a manager with at least 50 starts there."""
        out = []
        for (m, p), t in tot.items():
            if p != pos or t["n"] < 50:
                continue
            ys = sorted(t["by"]); k = len(ys); per = t["pts"] / t["n"]
            card = {"kind": "facts", "title": f'{m} \u00b7 {POS[p]} starts', "blocks": [{"head": m, "chip": None, "rows": [[str(y), f'{t["by"][y][0]} starts \u00b7 {t["by"][y][1]:,.1f} pts \u00b7 {t["by"][y][1] / t["by"][y][0]:.2f}/start'] for y in ys] + [["Career", f'{t["n"]} starts \u00b7 {t["pts"]:,.1f} pts \u00b7 {per:.2f}/start']]}]}
            out.append({"value": round(per, 3), "holders": [m], "season": ys[-1], "week": None, "rid": None, "opp_rid": None, "detail": "", "when": f"{ys[0]}\u2013{ys[-1]}" if k > 1 else str(ys[0]),
                        "holder_text": m, "card": card, "display": f'{per:.2f}/start ({t["n"]} starts, {t["pts"]:,.0f} pts)'})
        return out
    res = {f"starts_{p.lower()}": (lambda pp: (lambda: cands(pp)))(p) for p in POS}
    res.update({f"ppst_{p.lower()}": (lambda pp: (lambda: ppst_cands(pp)))(p) for p in POS})
    res.update({f"startpts_{p.lower()}": (lambda pp: (lambda: pts_cands(pp)))(p) for p in POS})
    return res


FORMAT = {f"starts_{p.lower()}": (lambda v: f"{v:.0f} starts") for p in POS}
FORMAT.update({f"startpts_{p.lower()}": (lambda v: f"{v:,.0f} pts") for p in POS})
FORMAT.update({f"ppst_{p.lower()}": (lambda v: f"{v:.2f}/start") for p in POS})
