"""
Tests of the final formula against passer rating and ESPN QBR.

1. Stability: weeks 1-9 vs weeks 10+ of the same season, 2018-2025, at least 100 dropbacks in each half.
   Everything (opponent adjustment, TDs, league averages) is rebuilt inside each half, except the
   interception-luck values, which use full-season pick rates.
2. Prediction: season t rating vs the same QB's season t+1 EPA/play and his team's t+1 win %, t = 2020-2024.
   w, m and the z-score pool use only seasons up to t, so nothing from t+1 leaks in,
   with one exception: the two pick-value regressions behind the interception-luck rule use all
   2015-2025 seasons.
   (The 0.8 / 0.2 weights are fixed. They were chosen with all seasons in view.)

All metrics are compared on the same QBs. Intervals are bootstraps that resample whole QBs, because
the same QB appears in several seasons.

Output: out/validation.csv, out/validation_diffs.csv
"""
import numpy as np
import pandas as pd
import qb_rating as q

HALF_MIN_DB = 100
SPLIT_WEEK = 9
STABILITY_SEASONS = range(2018, 2026)
TEST_SEASONS = range(2020, 2025)
N_BOOT = 2000
KEYS = ["season", "qb_id"]
METRICS = {"rating": "QBO", "passer_rating": "Passer rating", "qbr": "ESPN QBR",
           "epa_pp": "Raw EPA/play (reference)"}


def raw_table(pbp, plays, min_db):
    """Unadjusted V, CPOE and TD/g with their sample sizes. plays must already be opponent-adjusted."""
    t = plays.groupby(KEYS).agg(team=("posteam", lambda x: x.mode().iat[0]),
                                dropbacks=("qb_dropback", "sum"), plays=("adj", "size"),
                                adj_mean=("adj", "mean"), L=("L", "first"), cpoe=("cpoe_star", "mean"),
                                n_cpoe=("cpoe_star", "count"), epa_pp=("epa", "mean")).reset_index()
    t["V"] = t.adj_mean - t.L
    t = t[t.dropbacks >= min_db]
    td, td_games = q.td_per_game(pbp, plays)
    t = t.merge(td[KEYS + ["td_g", "games"]], on=KEYS, how="left").fillna({"td_g": 0, "games": 0})
    t = t.merge(q.passer_rating(pbp), on=KEYS, how="left")
    return t.reset_index(drop=True), td_games


def fit(t, plays, td_games, last):
    """w, m and the z-score pool from seasons up to `last` only."""
    t = t[t.season <= last]
    nxt = t[KEYS + ["V"]].assign(season=lambda d: d.season - 1)
    p = t[t.season >= q.W_FIT_SEASONS[0]].merge(nxt, on=KEYS, suffixes=("", "_next"))
    b = np.linalg.lstsq(np.column_stack([np.ones(len(p)), p.V, p.cpoe]), p.V_next, rcond=None)[0]
    ok = t[KEYS]
    qp, qg = plays.merge(ok, on=KEYS), td_games.merge(ok, on=KEYS)
    m = {"V": q.shrink_k(qp.assign(Vc=qp.adj - qp.L), KEYS, "Vc")[0],
         "cpoe": q.shrink_k(qp, KEYS, "cpoe_star")[0], "td": q.shrink_k(qg, KEYS, "T_c")[0]}
    par = {"w": b[2] / b[1], "m": m}
    R, T = adjusted(t, plays, par)
    par["pool"] = (R.mean(), R.std(), T.mean(), T.std())
    return par


def adjusted(t, plays, par):
    m = par["m"]
    lg = t.season.map(plays.groupby("season").cpoe_star.mean())
    R = q.shrink(t.V, t.plays, m["V"], 0) + par["w"] * q.shrink(t.cpoe, t.n_cpoe, m["cpoe"], lg)
    return R, q.shrink(t.td_g, t.games, m["td"], 0)


def score(t, plays, par):
    R, T = adjusted(t, plays, par)
    muR, sdR, muT, sdT = par["pool"]
    return q.A_DEFAULT * (R - muR) / sdR + (1 - q.A_DEFAULT) * (T - muT) / sdT


def qbr_season():
    d = pd.read_parquet(f"{q.DATA}/qbr_season_level.parquet")
    d = d[(d.season_type == "Regular") & (d.game_week == "Season Total")]
    d = d.sort_values("qb_plays", ascending=False).drop_duplicates(["season", "gsis_id"])
    return d.rename(columns={"gsis_id": "qb_id", "qbr_total": "qbr"})[KEYS + ["qbr"]]


def qbr_half(first):
    """Play-weighted weekly QBR. An approximation: ESPN doesn't publish half-season QBR."""
    d = pd.read_parquet(f"{q.DATA}/qbr_week_level.parquet")
    wk = pd.to_numeric(d.game_week, errors="coerce")
    d = d[(d.season_type == "Regular") & (d.qb_plays > 0) & ((wk <= SPLIT_WEEK) == first) & wk.notna()]
    g = d.assign(x=d.qbr_total * d.qb_plays).groupby(["season", "gsis_id"])
    return (g.x.sum() / g.qb_plays.sum()).rename("qbr").reset_index().rename(columns={"gsis_id": "qb_id"})


def win_pct(pbp):
    g = pbp.groupby("game_id").agg(season=("season", "first"), h=("home_team", "first"), a=("away_team", "first"),
                                   hs=("home_score", "first"), as_=("away_score", "first"))
    margin = g.hs - g.as_
    r = pd.concat([pd.DataFrame({"season": g.season, "team": g.h, "win": (np.sign(margin) + 1) / 2}),
                   pd.DataFrame({"season": g.season, "team": g.a, "win": (1 - np.sign(margin)) / 2})])
    return r.groupby(["season", "team"]).win.mean().rename("next_win").reset_index()


def stability(pbp, base, par):
    halves = []
    for first in (True, False):
        pb, bs = pbp[(pbp.week <= SPLIT_WEEK) == first], base[(base.week <= SPLIT_WEEK) == first]
        pl = q.opponent_adjust(bs)
        t, _ = raw_table(pb, pl, HALF_MIN_DB)
        t["rating"] = score(t, pl, par)
        halves.append(t.merge(qbr_half(first), on=KEYS)[KEYS + list(METRICS)])
    d = halves[0].merge(halves[1], on=KEYS, suffixes=("_1", "_2")).dropna()
    return d[d.season.isin(STABILITY_SEASONS)].reset_index(drop=True)


def prediction(pbp, plays, t, td_games):
    rows = []
    for s in TEST_SEASONS:
        par = fit(t, plays, td_games, s)
        cur = t[t.season == s].copy()
        cur["rating"] = score(cur, plays, par)
        rows.append(cur)
    cur = pd.concat(rows).merge(qbr_season(), on=KEYS)
    nxt = t[KEYS + ["team", "epa_pp"]].merge(win_pct(pbp), on=["season", "team"])
    nxt = nxt.assign(season=nxt.season - 1).rename(columns={"epa_pp": "next_epa"})
    return cur.merge(nxt[KEYS + ["next_epa", "next_win"]], on=KEYS).dropna(
        subset=list(METRICS)).reset_index(drop=True)


def boot_rows(ids, rng):
    groups = [np.flatnonzero(ids == i) for i in np.unique(ids)]
    return [np.concatenate([groups[j] for j in rng.integers(0, len(groups), len(groups))]) for _ in range(N_BOOT)]


def main():
    rng = np.random.default_rng(0)
    pbp, qb_roster = q.load()
    base = q.play_set(pbp, qb_roster)
    plays = q.opponent_adjust(base)
    t, td_games = raw_table(pbp, plays, q.MIN_DROPBACKS)
    full = fit(t, plays, td_games, 2025)

    # sanity: this file must rebuild the published ratings exactly
    pub = pd.read_csv(f"{q.OUT}/season_ratings.csv")[KEYS + ["C"]]
    chk = t.assign(c=score(t, plays, full)).merge(pub, on=KEYS)
    assert len(chk) == len(pub) and np.allclose(chk.c, chk.C), "validate.py does not match qb_rating.py"

    stab, pred = stability(pbp, base, full), prediction(pbp, plays, t, td_games)
    tests = {"Same-season stability": (stab, lambda m: (f"{m}_1", f"{m}_2")),
             "Next-season EPA/play": (pred, lambda m: (m, "next_epa")),
             "Next-season team win %": (pred, lambda m: (m, "next_win"))}
    res, diffs = [], []
    for name, (d, cols) in tests.items():
        boots = boot_rows(d.qb_id.values, rng)
        r, b = {}, {}
        for m in METRICS:
            x, y = (d[c].to_numpy(float) for c in cols(m))
            r[m] = np.corrcoef(x, y)[0, 1]
            b[m] = np.array([np.corrcoef(x[i], y[i])[0, 1] for i in boots])
            res.append({"test": name, "metric": METRICS[m], "r": r[m], "se": b[m].std(), "n": len(d),
                        "qbs": d.qb_id.nunique()})
        for m in ("passer_rating", "qbr", "epa_pp"):
            lo, hi = np.percentile(b["rating"] - b[m], [5, 95])
            diffs.append({"test": name, "comparison": f"QBO minus {METRICS[m]}",
                          "diff": r["rating"] - r[m], "lo90": lo, "hi90": hi})
    res, diffs = pd.DataFrame(res).round(3), pd.DataFrame(diffs).round(3)
    res.to_csv(f"{q.OUT}/validation.csv", index=False)
    diffs.to_csv(f"{q.OUT}/validation_diffs.csv", index=False)
    print(res.to_string(index=False), "\n\n", diffs.to_string(index=False))


if __name__ == "__main__":
    main()
