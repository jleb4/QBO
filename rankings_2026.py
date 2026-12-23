"""
2026 QBO rankings: one per completed week, plus the season to date. Formula: FORMULA.md.

    python rankings_2026.py            # rebuild 2026/ only if the nflverse data for completed weeks changed
    python rankings_2026.py --force    # rebuild anyway

GitHub runs this every hour (.github/workflows/update-2026.yml) and commits the result when it changes.

2026 never enters the 2015-2025 pool or any fit. It is scored against the published 2015-2025 results: the fitted
numbers in out/fitted_values.json and the ratings in out/season_ratings.csv and out/qb_game_ratings.csv. The
exceptions are the opponent adjustment, the league averages and the share of uncaught throws that were picked,
which are 2026 rates over the completed weeks so far.

Outputs, all in 2026/: README.md (the rankings page), season_to_date.csv, weekly_rankings.csv, source.json
"""
import argparse
import datetime as dt
import hashlib
import io
import json
import os
import urllib.request
from zoneinfo import ZoneInfo

import numpy as np
import pandas as pd

import game_ratings as gr
import qb_rating as q

SEASON = 2026
PAGE = os.path.join(os.path.dirname(os.path.abspath(__file__)), str(SEASON))
SOURCE = f"{PAGE}/source.json"
MIN_LISTED = 100                # season list: 100-199 dropbacks go in the "Not yet qualified" table
RELEASES = "https://github.com/nflverse/nflverse-data/releases/download"
FILES = [f"pbp/play_by_play_{SEASON}.parquet", f"rosters/roster_{SEASON}.parquet",
         f"ftn_charting/ftn_charting_{SEASON}.parquet"]
SCHEDULE = "schedules/games.parquet"

WEEK_COLS = ["week", "rank", "qb", "qb_id", "team", "opp", "dropbacks", "plays", "percentile", "C", "R", "V",
             "CPOE", "TD", "td_raw", "epa_pp"]
SEASON_COLS = ["rank", "qualified", "qb", "qb_id", "team", "games", "dropbacks", "plays", "percentile", "C", "R",
               "V", "cpoe", "td_g", "passer_rating"]


def today():
    return dt.datetime.now(ZoneInfo("America/New_York")).date()


# ---------------------------------------------------------------- data
def fetch(path):
    with urllib.request.urlopen(f"{RELEASES}/{path}", timeout=120) as r:
        return r.read()


def download():
    """Download the three 2026 files and the schedule. Nothing is replaced unless every file arrives intact."""
    blobs = {os.path.basename(p): fetch(p) for p in FILES}
    for b in blobs.values():
        pd.read_parquet(io.BytesIO(b))
    sched = pd.read_parquet(io.BytesIO(fetch(SCHEDULE)))
    os.makedirs(q.DATA, exist_ok=True)
    for name, b in blobs.items():
        tmp = f"{q.DATA}/{name}.tmp"
        with open(tmp, "wb") as f:
            f.write(b)
        os.replace(tmp, f"{q.DATA}/{name}")
    return sched[(sched.season == SEASON) & (sched.game_type == "REG")].reset_index(drop=True)


def completed_weeks(sched):
    """Weeks where every scheduled game is final in the schedule AND complete in the play-by-play.
    Returns (completed weeks, {started but unfinished week: problems})."""
    p = pd.read_parquet(f"{q.DATA}/play_by_play_{SEASON}.parquet",
                        columns=["game_id", "home_score", "away_score", "desc"])
    p["end"] = p.desc.str.contains("END GAME", na=False)
    p = p.groupby("game_id").agg(pbp_home=("home_score", "first"), pbp_away=("away_score", "first"),
                                 end=("end", "any"))
    s = sched.join(p, on="game_id")

    def problem(g):
        if pd.isna(g.home_score) or pd.isna(g.away_score):
            return "not final in the schedule"
        if pd.isna(g.pbp_home):
            return "final, but missing from the play-by-play"
        if not g.end:
            return "final, but the play-by-play stops before the end of the game"
        if (g.home_score, g.away_score) != (g.pbp_home, g.pbp_away):
            return "score differs between the schedule and the play-by-play"
        return None

    s["problem"] = [problem(g) for g in s.itertuples()]
    done, unfinished = [], {}
    for week, g in s.groupby("week"):
        bad = g[g.problem.notna()]
        if bad.empty:
            done.append(int(week))
        elif g.home_score.notna().any() or (g.gameday < today().isoformat()).any():
            unfinished[int(week)] = [f"{r.game_id}: {r.problem}" for r in bad.itertuples()]
    return done, unfinished


def fingerprint(pbp, qb_roster):
    """Changes when anything the ratings use changes: a new week, late charting or a stat correction."""
    p = pbp.sort_values(["game_id", "play_id"]).reset_index(drop=True)
    used = sorted({i for s, i in qb_roster if i is not None} & set(p.rusher_player_id.dropna()))
    text = p.astype(object).where(p.notna(), None).to_csv(index=False) + ",".join(used)
    return hashlib.sha256(text.encode()).hexdigest()


def uncharted_games(pbp):
    """Completed games with no FTN rows yet."""
    db = pbp[pbp.qb_dropback == 1]
    share = db.is_drop.notna().groupby(db.game_id).mean()
    return sorted(share[share == 0].index)


# ---------------------------------------------------------------- scoring against the fixed 2015-2025 pool
def fixed_pool():
    """Every fitted number and pool distribution, as published in out/."""
    with open(f"{q.OUT}/fitted_values.json") as f:
        fit = json.load(f)
    read = lambda name: pd.read_csv(f"{q.OUT}/{name}", float_precision="round_trip")
    season, game = read("season_ratings.csv"), read("qb_game_ratings.csv")
    if not set(season.season) == set(game.season) == set(q.SEASONS):
        raise SystemExit("The pool must be exactly 2015-2025.")
    return {"w": fit["w"], "a": fit["a"], "m": fit["m"], "season": season, "game": game,
            "luck": (np.array(fit["luck_int"]), np.array(fit["luck_inc"]))}


def score(x, td, pool, pool_td, a):
    """C and percentile of x (R and a TD column) against a fixed pool. Ties count half (FORMULA.md section 8)."""
    zR = (x.R - pool.R.mean()) / pool.R.std()       # same order of operations as game_ratings.rate(), so that
    zT = (x[td] - pool[pool_td].mean()) / pool[pool_td].std()      # exact ties with the pool stay exact
    C = a * zR + (1 - a) * zT
    c = np.sort(pool.C.values)
    lo, hi = np.searchsorted(c, C.values, side="left"), np.searchsorted(c, C.values, side="right")
    return x.assign(C=C, percentile=100 * (lo + 0.5 * (hi - lo)) / len(c))


def score_games(pbp, plays, fx):
    """(rated games, all QB games including those under 15 dropbacks)."""
    g_all = gr.game_table(pbp, plays, fx["w"], fx["a"])
    g = score(g_all[g_all.dropbacks >= gr.MIN_GAME_DROPBACKS], "TD", fx["game"], "TD", fx["a"])
    g["rank"] = g.groupby(["season", "week"]).C.rank(ascending=False, method="min").astype(int)
    return g.sort_values(["season", "week", "rank"], ascending=[True, False, True]), g_all


def score_season(pbp, plays, fx):
    """Season-to-date ratings for QBs with at least MIN_LISTED dropbacks (counted in the play set, section 1)."""
    t = q.season_table(plays)
    t = t[t.dropbacks >= MIN_LISTED].reset_index(drop=True)
    t = t.merge(q.td_per_game(pbp, plays)[0], on=["season", "qb_id"], how="left")
    t = t.merge(q.passer_rating(pbp), on=["season", "qb_id"], how="left")
    t[["td_g", "games"]] = t[["td_g", "games"]].fillna(0)       # no counted games: n = 0, so league average
    m, league_cpoe = fx["m"], plays.groupby("season").cpoe_star.mean()
    t["V"] = q.shrink(t.V, t.plays, m["V (plays)"], 0.0)
    t["cpoe"] = q.shrink(t.cpoe, t.n_cpoe, m["CPOE (attempts)"], t.season.map(league_cpoe))
    t["td_g"] = q.shrink(t.td_g, t.games, m["TD/g (games)"], 0.0)
    t["R"] = t.V + fx["w"] * t.cpoe
    t = score(t, "td_g", fx["season"], "td_g", fx["a"])
    t["qualified"] = t.dropbacks >= q.MIN_DROPBACKS
    t["rank"] = t[t.qualified].C.rank(ascending=False, method="min")
    t["pr_rank"] = t[t.qualified].passer_rating.rank(ascending=False, method="min")
    t[["rank", "pr_rank", "games", "dropbacks"]] = t[["rank", "pr_rank", "games", "dropbacks"]].astype("Int64")
    return t.sort_values(["qualified", "C"], ascending=False).reset_index(drop=True)


# ---------------------------------------------------------------- checks: any failure stops the update
def check(g, g_all, t, plays, sched, weeks, published):
    def need(ok, message):
        if not ok:
            raise SystemExit(f"CHECK FAILED, nothing published: {message}")

    need(set(published) <= set(weeks), f"published weeks {published} are no longer all complete ({weeks})")
    need(not g_all.duplicated(["game_id", "qb_id"]).any(), "duplicate QB-game rows")
    need(g.percentile.between(0, 100).all() and t.percentile.between(0, 100).all(), "a rating is missing")
    games = set(sched[sched.week.isin(weeks)].game_id)
    need(set(g_all.game_id) == games, f"games without any QB: {sorted(games - set(g_all.game_id))}")
    rated = g.groupby("week").game_id.nunique() / sched[sched.week.isin(weeks)].groupby("week").size()
    need((rated > 0.9).all(), "a week has too few rated games")
    s = q.season_table(plays).set_index("qb_id").V      # play-weighted game V must equal the season V
    v = g_all.assign(vp=g_all.V * g_all.plays).groupby("qb_id")[["vp", "plays"]].sum()
    need(len(v) == len(s) and (v.vp / v.plays - s).abs().max() < 1e-9, "game and season values disagree")


# ---------------------------------------------------------------- output
def md_table(header, rows):
    line = lambda cells: "| " + " | ".join(str(c) for c in cells) + " |"
    return "\n".join([line(header), line(["---"] * len(header))] + [line(r) for r in rows])


def game_name(game_id):
    _, week, away, home = game_id.split("_")
    return f"{away} at {home} (Week {int(week)})"


def week_table(g, w):
    return md_table(["Rank", "QB", "Team", "Opponent", "QBO", "Dropbacks"],
                    [(r.rank, r.qb, r.team, r.opp, f"{r.percentile:.1f}", r.dropbacks)
                     for r in g[g.week == w].itertuples()])


def page(g, t, weeks, uncharted, pool_size):
    last = max(weeks)
    earlier = sorted(set(weeks) - {last}, reverse=True)
    row = lambda r: (r.qb, r.team, f"{r.percentile:.1f}", r.dropbacks, r.games)
    head = ["QB", "Team", "QBO", "Dropbacks", "Games"]
    yes, no = t[t.qualified], t[~t.qualified]

    md = [f"# {SEASON} QBO rankings",
          f"**Through Week {last}. Updated {today():%B} {today().day}, {today().year}.** This page updates itself "
          "after each week, once nflverse has posted every game.",
          "Jump to: [Season to date](#season-to-date) · " + f"[Week {last}](#week-{last})"
          + (" · [Earlier weeks](#earlier-weeks)" if earlier else "")
          + " · [2015-2025 rankings](../RANKINGS.md)"]
    if uncharted:
        md.append(f"**Not final yet:** FTN hasn't charted {', '.join(map(game_name, uncharted))}. Until it does, "
                  "dropped passes there still count against the QB, and interceptions are charged by their result.")
    md += ["## Season to date",
           "**QBO** is a percentile: where the season so far falls among the "
           f"{pool_size} qualifying QB seasons from 2015 to 2025 (100 = best). It is adjusted for sample size, and "
           "it isn't an average of the weekly ratings.",
           md_table(["Rank", *head, "Passer rating (rank)"],
                    [(r.rank, *row(r), f"{r.passer_rating:.1f} ({r.pr_rank})") for r in yes.itertuples()])
           if len(yes) else f"No QB has {q.MIN_DROPBACKS} dropbacks yet.",
           f"Ranked QBs have at least {q.MIN_DROPBACKS} dropbacks. Dropbacks count only plays with a win probability "
           "between 5% and 95%, so they are lower than official totals. Games are those where the QB took at least "
           "half of his team's dropbacks."]
    if len(no):
        md += ["### Not yet qualified", f"{MIN_LISTED} to {q.MIN_DROPBACKS - 1} dropbacks. Not ranked.",
               md_table([*head, "Passer rating"], [(*row(r), f"{r.passer_rating:.1f}") for r in no.itertuples()])]
    md += [f"## Week {last}",
           "For single games, **QBO** is a percentile among all rated QB games from 2015 to 2025 (100 = best). A QB "
           f"needs at least {gr.MIN_GAME_DROPBACKS} dropbacks in the game. Games aren't adjusted for sample size.",
           week_table(g, last)]
    if earlier:
        md += ["## Earlier weeks",
               "These can shift slightly with each update, because the opponent adjustment and league averages use "
               "every completed week so far."]
        for w in earlier:
            md += [f"<details>\n<summary><b>Week {w}</b></summary>", week_table(g, w), "</details>"]
    md += ["---", "Full numbers: [season_to_date.csv](season_to_date.csv) and "
           "[weekly_rankings.csv](weekly_rankings.csv). How it works: [the formula](../FORMULA.md).",
           "Play-by-play, rosters and schedule: [nflverse](https://github.com/nflverse). Drops and "
           "interception-worthy throws: **FTN Data** via nflverse. Shared under "
           "[CC BY-SA 4.0](https://creativecommons.org/licenses/by-sa/4.0/)."]
    return "\n\n".join(md) + "\n"


def undated(text):
    return [line for line in text.splitlines() if "Updated " not in line]


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--force", action="store_true", help="rebuild even if the data hasn't changed")
    force = ap.parse_args().force

    published = {"fingerprint": None, "weeks": []}
    if os.path.exists(SOURCE):
        with open(SOURCE) as f:
            published = json.load(f)

    sched = download()
    weeks, unfinished = completed_weeks(sched)
    for w, why in unfinished.items():
        print(f"Week {w} isn't complete yet: {'; '.join(why)}")
    if not weeks:
        print(f"No completed {SEASON} weeks yet.")
        return
    pbp, qb_roster = q.load([SEASON])
    pbp = pbp[pbp.week.isin(weeks)].copy()
    mark = fingerprint(pbp, qb_roster)
    if mark == published["fingerprint"] and not force:
        print(f"Nothing new. Rankings already cover {len(weeks)} completed weeks.")
        return

    fx = fixed_pool()
    plays = q.opponent_adjust(q.play_set(pbp, qb_roster, fx["luck"]))
    if plays.adj.isna().any():
        print("Too early to rate: a defense has faced only one QB so far.")
        return
    g, g_all = score_games(pbp, plays, fx)
    t = score_season(pbp, plays, fx)
    check(g, g_all, t, plays, sched, weeks, published["weeks"])

    uncharted = uncharted_games(pbp)
    new = page(g, t, weeks, uncharted, len(fx["season"]))
    os.makedirs(PAGE, exist_ok=True)
    if os.path.exists(f"{PAGE}/README.md") and not force:
        with open(f"{PAGE}/README.md") as f:
            if undated(f.read()) == undated(new):
                print("The data changed slightly, but no published number did.")
                return
    g[WEEK_COLS].to_csv(f"{PAGE}/weekly_rankings.csv", index=False)
    t[SEASON_COLS].to_csv(f"{PAGE}/season_to_date.csv", index=False)
    with open(f"{PAGE}/README.md", "w") as f:
        f.write(new)
    with open(SOURCE, "w") as f:
        json.dump({"weeks": weeks, "not_charted_yet": uncharted, "fingerprint": mark}, f, indent=1)
        f.write("\n")
    print(f"Rankings rebuilt through week {max(weeks)}: {len(g)} QB games, {int(t.qualified.sum())} ranked QBs. "
          f"Not charted yet: {', '.join(uncharted) or 'none'}")


if __name__ == "__main__":
    main()
