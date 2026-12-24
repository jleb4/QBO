"""
Per-game QBO (QB Only Rating), implemented as the "Per-game version" of FORMULA.md (Dec 24, 2026 revision).

Reuses qb_rating.py for the play set, play values, opponent adjustment (season-level D and L),
TD logic (season-level D_T and L_T) and the season-fitted w and a. Nothing is refit on games.

- Same plays, play value (k = 0), w and a as the season rating.
- No small-sample adjustment: games use raw V, CPOE and TDs.
- CPOE is centered on the season's league average. The CPOE term is 0 (league average) if the game has none.
- A game is included if the QB has >= 15 dropbacks in it (db_{g,q}: every REG dropback, no wp filter)
  and at least 1 play in the play set (games with none have no V).
- z-scores and the percentile (100 = best, ties count half) are over all included QB games 2015-2025.

Output: out/qb_game_ratings.csv
"""
import os
import numpy as np
import pandas as pd
import qb_rating as q

MIN_GAME_DROPBACKS = 15


def game_table(pbp, plays, w, a):
    keys = ["season", "week", "game_id", "qb_id", "posteam", "defteam"]
    g = plays.groupby(keys).agg(
        qb=("name", lambda x: x.mode().iat[0] if len(x.dropna()) else None),
        plays=("adj", "size"),
        adj_mean=("adj", "mean"),
        L=("L", "first"),
        CPOE=("cpoe_star", "mean"),
        n_cpoe=("cpoe_star", "count"),
        epa_pp=("epa", "mean")).reset_index()
    g["V"] = g.adj_mean - g.L
    g["R"] = g.V + w * g.CPOE.fillna(0.0)       # CPOE term is 0 if the game has no CPOE

    db = q.qb_game_dropbacks(pbp).rename(columns={"id": "qb_id", "qb_db": "dropbacks"})
    g = g.merge(db[["game_id", "posteam", "qb_id", "dropbacks"]], on=["game_id", "posteam", "qb_id"], how="left")
    g["dropbacks"] = g.dropbacks.fillna(0).astype(int)

    td = q.adjusted_game_tds(g[["season", "game_id", "posteam", "qb_id"]], *q.td_terms(pbp, plays))
    g = g.merge(td[["game_id", "qb_id", "T_gq", "T_c"]], on=["game_id", "qb_id"], how="left")
    g = g.rename(columns={"posteam": "team", "defteam": "opp", "T_gq": "td_raw", "T_c": "TD"})
    return g


def rate(g, a):
    inc = g[g.dropbacks >= MIN_GAME_DROPBACKS].copy()
    zR = (inc.R - inc.R.mean()) / inc.R.std()
    zT = (inc.TD - inc.TD.mean()) / inc.TD.std()
    inc["C"] = a * zR + (1 - a) * zT
    pool = np.sort(inc.C.values)
    lo = np.searchsorted(pool, inc.C.values, side="left")
    hi = np.searchsorted(pool, inc.C.values, side="right")
    inc["percentile"] = 100 * (lo + 0.5 * (hi - lo)) / len(pool)
    return inc


def main():
    t, s, pbp, plays = q.build(return_parts=True)
    w, a = s["w"], s["a_used"]
    g_all = game_table(pbp, plays, w, a)
    db = q.qb_game_dropbacks(pbp)
    n_15 = (db.qb_db >= MIN_GAME_DROPBACKS).sum()
    g = rate(g_all, a)

    cols = ["season", "week", "game_id", "qb", "qb_id", "team", "opp", "dropbacks", "plays", "percentile",
            "C", "R", "V", "CPOE", "TD", "td_raw", "epa_pp"]
    g = g.sort_values(["season", "week", "percentile"], ascending=[True, True, False])[cols]
    os.makedirs(q.OUT, exist_ok=True)
    g.to_csv(f"{q.OUT}/qb_game_ratings.csv", index=False)

    pd.set_option("display.width", 220)
    pd.set_option("display.max_columns", 30)
    show = ["season", "week", "qb", "team", "opp", "dropbacks", "plays", "percentile", "C", "V", "CPOE",
            "td_raw", "TD", "epa_pp"]
    fmt = lambda d: d[show].round(3).to_string(index=False)

    print(f"w = {w:.5f}, a = {a}  (season fit, reused)")
    print(f"QB games with >= {MIN_GAME_DROPBACKS} dropbacks: {n_15}; "
          f"excluded for 0 plays in the play set: {n_15 - len(g)}")
    print(f"QB games rated: {len(g)}")
    print(f"median dropbacks: {g.dropbacks.median():.0f}   median plays: {g.plays.median():.0f}")
    print(f"game pool R:  mean = {g.R.mean():.5f}  SD = {g.R.std():.5f}")
    print(f"game pool TD: mean = {g.TD.mean():.5f}  SD = {g.TD.std():.5f}  (centered adjusted TDs)")
    print(f"games with no CPOE: {g.CPOE.isna().sum()}")
    print("\nTop 10 games of 2025:")
    print(fmt(g[g.season == 2025].nlargest(10, "C")))

    # ---- check 1: season V from game rows (all of his games, same plays) vs unshrunk season V
    print("\nCheck 1: play-weighted mean of game V vs unshrunk season V (V_raw)")
    gs = g_all.assign(vp=g_all.V * g_all.plays).groupby(["season", "qb_id"]).agg(
        vp=("vp", "sum"), n=("plays", "sum")).reset_index()
    gs["V_games"] = gs.vp / gs.n
    chk = t[["season", "qb_id", "qb", "plays", "V_raw"]].merge(gs, on=["season", "qb_id"])
    chk["diff"] = (chk.V_games - chk.V_raw).abs()
    print(f"  {len(chk)} of {len(t)} qualifying seasons compared; plays match in "
          f"{(chk.plays == chk.n).sum()}; max |diff| = {chk['diff'].max():.2e}")
    ex = chk[(chk.season == 2025)].sort_values("plays", ascending=False).iloc[0]
    print(f"  e.g. {ex.qb} 2025: season V_raw = {ex.V_raw:.6f}, from games = {ex.V_games:.6f}, "
          f"{int(ex.n)} plays")
    # same check using only included (>= 15 dropback) games, for seasons where every game is included
    gi = g.assign(vp=g.V * g.plays).groupby(["season", "qb_id"]).agg(vp=("vp", "sum"), n=("plays", "sum"))
    ci = chk.join(gi, on=["season", "qb_id"], rsuffix="_inc")
    full = ci[ci.n_inc == ci.plays]
    print(f"  included games only: {len(full)} seasons have all plays in included games; "
          f"max |diff| there = {(full.vp_inc / full.n_inc - full.V_raw).abs().max():.2e}")

    # ---- check 2: median game percentile vs season percentile
    med = g.groupby(["season", "qb_id"]).percentile.median().rename("med_game_pct")
    c2 = t[["season", "qb_id", "Rating", "Rating_raw"]].join(med, on=["season", "qb_id"]).dropna()
    print("\nCheck 2: median game percentile vs season percentile, 2015-2025 qualifying seasons "
          f"(n = {len(c2)})")
    print(f"  vs season Rating (adjusted):   Pearson r = {c2.med_game_pct.corr(c2.Rating):.3f}, "
          f"Spearman = {c2.med_game_pct.rank().corr(c2.Rating.rank()):.3f}")
    print(f"  vs season Rating_raw:          Pearson r = {c2.med_game_pct.corr(c2.Rating_raw):.3f}, "
          f"Spearman = {c2.med_game_pct.rank().corr(c2.Rating_raw.rank()):.3f}")

    # ---- check 3: top and bottom 10 ever
    print("\nCheck 3: top 10 games ever")
    print(fmt(g.nlargest(10, "C")))
    print("\nBottom 10 games ever")
    print(fmt(g.nsmallest(10, "C")))
    print(f"\n  rated games with < 15 plays in the play set: {(g.plays < 15).sum()}; "
          f"of those in top 100: {(g.nlargest(100, 'C').plays < 15).sum()}, "
          f"bottom 100: {(g.nsmallest(100, 'C').plays < 15).sum()}")


if __name__ == "__main__":
    main()
