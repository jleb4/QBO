"""
QBO (QB Only Rating), implemented exactly as written in FORMULA.md (Dec 24, 2026 revision).

Data (nflverse, in ./data):
  play_by_play_{2015..2025}.parquet, roster_{2015..2025}.parquet,
  ftn_charting_{2022..2025}.parquet (drops and interception-worthy throws),
  qbr_season_level.parquet (ESPN QBR, for comparison)

Outputs:
  out/season_ratings.csv   every qualifying QB season with V, CPOE, R, TD/g, C, Rating
  out/fit_summary.txt      fitted w and a
  out/fitted_values.json   every fitted number at full precision, used by rankings_2026.py
"""
import json
import os
import numpy as np
import pandas as pd

DATA = os.path.join(os.path.dirname(os.path.abspath(__file__)), "data")
OUT = os.path.join(os.path.dirname(os.path.abspath(__file__)), "out")
SEASONS = range(2015, 2026)
WP_LO, WP_HI = 0.05, 0.95
MIN_DROPBACKS = 200
DROP_FROM = 2022
W_FIT_SEASONS = range(2018, 2026)
A_DEFAULT = 0.8
A_GRID = np.round(np.arange(0, 1.0001, 0.05), 2)

PBP_COLS = ["season", "season_type", "game_id", "play_id", "week", "posteam", "defteam",
            "home_team", "away_team", "home_score", "away_score", "wp",
            "qb_dropback", "qb_kneel", "qb_spike", "qb_scramble", "rush", "pass_attempt",
            "complete_pass", "sack", "interception", "pass_touchdown", "rush_touchdown",
            "two_point_attempt", "passing_yards", "air_yards", "yardline_100",
            "epa", "air_epa", "yac_epa", "cp", "cpoe", "ep", "down", "ydstogo",
            "passer_player_id", "rusher_player_id", "id", "name"]


# ---------------------------------------------------------------- loading
def load(seasons=SEASONS):
    """Regular-season plays (with FTN drops) and the QB roster set. Defaults to the 2015-2025 pool."""
    pbp = pd.concat([pd.read_parquet(f"{DATA}/play_by_play_{s}.parquet", columns=PBP_COLS)
                     for s in seasons], ignore_index=True)
    pbp = pbp[pbp.season_type == "REG"].copy()

    ftn = pd.concat([pd.read_parquet(f"{DATA}/ftn_charting_{s}.parquet",
                                     columns=["nflverse_game_id", "nflverse_play_id", "is_drop",
                                              "is_interception_worthy"])
                     for s in seasons if s >= DROP_FROM], ignore_index=True)
    ftn = ftn.rename(columns={"nflverse_game_id": "game_id", "nflverse_play_id": "play_id"})
    ftn["play_id"] = ftn.play_id.astype(float)
    ftn = ftn.drop_duplicates(["game_id", "play_id"])
    pbp["play_id"] = pbp.play_id.astype(float)
    pbp = pbp.merge(ftn, on=["game_id", "play_id"], how="left")

    ros = pd.concat([pd.read_parquet(f"{DATA}/roster_{s}.parquet", columns=["season", "position", "gsis_id"])
                     for s in seasons], ignore_index=True)
    qb_roster = set(zip(ros.loc[ros.position == "QB", "season"], ros.loc[ros.position == "QB", "gsis_id"]))
    return pbp, qb_roster


def luck_design(d):
    y, a, g = d.yardline_100 / 50, d.air_yards.fillna(8).clip(-5, 50) / 20, d.ydstogo.clip(upper=25) / 10
    late = (d.down == 4).astype(float)
    return np.column_stack([np.ones(len(d)), d.ep, y, y**2, y**3, a, a**2, a * y, g, g**2, g * y,
                            d.down == 2, d.down == 3, late, late * d.ep, late * y, late * y**2]).astype(float)


def uncaught(df):
    """Passes the luck rule applies to: not caught by the offense, not a drop, not a two-point try."""
    return ((df.pass_attempt == 1) & (df.sack != 1) & (df.complete_pass != 1) & ~df["drop"]
            & (df.two_point_attempt != 1) & df.down.notna() & df.ep.notna())


def fit_luck(df):
    """Expected EPA of a pick and of an incompletion in a given situation, fit on 2015-2025 only."""
    if not set(SEASONS) <= set(df.season):
        raise ValueError("fit_luck needs every 2015-2025 season. To score another season, pass coefs from the pool.")
    u = df[uncaught(df) & df.season.isin(SEASONS)]
    fit = lambda d: np.linalg.lstsq(luck_design(d), d.epa, rcond=None)[0]
    return fit(u[u.interception == 1]), fit(u[u.interception != 1])


def interception_luck(df, coefs=None):
    """Charge uncaught passes (2022 on) for how risky the throw was, not for whether it was picked."""
    b_int, b_inc = coefs if coefs is not None else fit_luck(df)
    u = df[uncaught(df) & (df.season >= DROP_FROM) & df.is_interception_worthy.notna()]
    p = u.interception.groupby([u.season, u.is_interception_worthy.astype(bool)]).transform("mean")
    X = luck_design(u)
    predict = lambda b: np.einsum("ij,j->i", X, b)     # X @ b, without NumPy's false matmul warnings on Macs
    v_inc = np.where(u.interception == 1, predict(b_inc), u.epa)
    value = df.value.copy()
    value.loc[u.index] = p * predict(b_int) + (1 - p) * v_inc
    return value


# ---------------------------------------------------------------- section 1-2: plays and values
def play_set(pbp, qb_roster, luck=None):
    """luck: fit_luck() coefficients from the 2015-2025 pool, needed when pbp is not the whole pool."""
    df = pbp[pbp.wp.between(WP_LO, WP_HI) & (pbp.qb_kneel != 1) & (pbp.qb_spike != 1)
             & pbp.epa.notna()].copy()
    dropback = df.qb_dropback == 1
    rusher_is_qb = pd.Series(list(zip(df.season, df.rusher_player_id)), index=df.index).isin(qb_roster)
    designed = (df.rush == 1) & (df.qb_scramble != 1) & rusher_is_qb
    df = df[dropback | designed].copy()
    df["qb_id"] = np.where(df.qb_dropback == 1, df["id"], df.rusher_player_id)
    df = df[df.qb_id.notna()]

    df["drop"] = (df.season >= DROP_FROM) & (df.is_drop == True) & (df.pass_attempt == 1) & (df.sack != 1)
    comp = df.complete_pass == 1
    df["value"] = np.where(df["drop"], df.air_epa,
                           np.where(comp, df.epa - df.yac_epa.fillna(0), df.epa))
    df["value"] = df.value.fillna(df.epa)       # air_epa missing on a drop -> fall back to EPA
    df["value"] = interception_luck(df, luck)
    df["cpoe_star"] = np.where(df["drop"] & df.cp.notna(), 100 * (1 - df.cp), df.cpoe)

    # QB TDs on the play (two-point tries excluded)
    not2 = df.two_point_attempt != 1
    air_td = (df.pass_touchdown == 1) & (df.air_yards >= df.yardline_100) & not2
    rush_td = (df.rush_touchdown == 1) & (df.rusher_player_id == df.qb_id) & not2
    df["qb_td"] = air_td.astype(int) + rush_td.astype(int)
    return df


# ---------------------------------------------------------------- section 3-4: V and CPOE
def opponent_adjust(df):
    """Adds adj (opponent-adjusted value) and L, and centers cpoe_star on the season's league average."""
    out = []
    for s, g in df.groupby("season"):
        L = g.value.mean()
        d_all = g.groupby("defteam").value.agg(["sum", "count"])
        d_q = g.groupby(["defteam", "qb_id"]).value.agg(["sum", "count"]).reset_index()
        d_q = d_q.join(d_all, on="defteam", rsuffix="_all")
        d_q["D"] = (d_q.sum_all - d_q["sum"]) / (d_q.count_all - d_q["count"])
        g = g.merge(d_q[["defteam", "qb_id", "D"]], on=["defteam", "qb_id"], how="left")
        g["adj"] = g.value - (g.D - L)
        g["L"] = L
        g["cpoe_star"] = g.cpoe_star - g.cpoe_star.mean()     # 0 = league average, as V is after subtracting L
        out.append(g)
    return pd.concat(out, ignore_index=True)


# ---------------------------------------------------------------- section 5: TD/g
def qb_game_dropbacks(pbp):
    """db_{g,q} and db_{g,team}: every REG dropback, no win-probability filter."""
    db = pbp[pbp.qb_dropback == 1]
    team_db = db.groupby(["season", "game_id", "posteam"]).size().rename("team_db")
    qb_db = db.groupby(["season", "game_id", "posteam", "id"]).size().rename("qb_db").reset_index()
    return qb_db.join(team_db, on=["season", "game_id", "posteam"])


def td_terms(pbp, plays):
    """Season-level TD opponent-adjustment terms: team-games tg (with defteam, pts, T_go), L_T per season,
    D_T per (season, defteam, qb_id), and T_{g,q} per (game_id, qb_id)."""
    reg = pbp
    # all team-games and the defense faced
    games = reg.groupby("game_id").agg(season=("season", "first"), home=("home_team", "first"),
                                       away=("away_team", "first"), hs=("home_score", "first"),
                                       as_=("away_score", "first")).reset_index()
    tg = pd.concat([games.assign(posteam=games.home, defteam=games.away, pts=games.hs),
                    games.assign(posteam=games.away, defteam=games.home, pts=games.as_)])
    tg = tg[["season", "game_id", "posteam", "defteam", "pts"]]

    # T_{g,o}: QB TDs by each offense in each game (all its QBs, filtered plays)
    t_go = plays.groupby(["game_id", "posteam"]).qb_td.sum().rename("T_go")
    tg = tg.join(t_go, on=["game_id", "posteam"]).fillna({"T_go": 0})
    LT = tg.groupby("season").T_go.mean().rename("LT")

    # which QBs played (had a play in the set) for each team-game
    qb_in = plays[["season", "game_id", "posteam", "qb_id"]].drop_duplicates()
    qb_in = qb_in.merge(tg[["game_id", "posteam", "defteam", "T_go"]], on=["game_id", "posteam"])
    d_all = tg.groupby(["season", "defteam"]).T_go.agg(["sum", "count"])
    d_q = qb_in.groupby(["season", "defteam", "qb_id"]).T_go.agg(["sum", "count"]).reset_index()
    d_q = d_q.join(d_all, on=["season", "defteam"], rsuffix="_all")
    d_q["DT"] = (d_q.sum_all - d_q["sum"]) / (d_q.count_all - d_q["count"])

    t_gq = plays.groupby(["game_id", "qb_id"]).qb_td.sum().rename("T_gq")
    return tg, LT, d_q, t_gq


def adjusted_game_tds(qb_games, tg, LT, d_q, t_gq):
    """T~_{g,q} - L^T_s for each (season, game_id, posteam, qb_id) row, with season-level D_T and L_T."""
    c = qb_games.merge(tg[["game_id", "posteam", "defteam", "pts"]], on=["game_id", "posteam"])
    c = c.join(t_gq, on=["game_id", "qb_id"]).fillna({"T_gq": 0})
    c = c.merge(d_q[["season", "defteam", "qb_id", "DT"]], on=["season", "defteam", "qb_id"], how="left")
    c = c.join(LT, on="season")
    c["DT"] = c.DT.fillna(c.LT)                 # QB never had a play vs this defense -> no adjustment
    c["T_adj"] = c.T_gq - (c.DT - c.LT)
    c["T_c"] = c.T_adj - c.LT                   # centered adjusted TDs for the game
    return c


def td_per_game(pbp, plays):
    # counted games: QB took >= 50% of team dropbacks (all REG plays)
    qb_db = qb_game_dropbacks(pbp)
    counted = qb_db[qb_db.qb_db / qb_db.team_db >= 0.5].rename(columns={"id": "qb_id"})
    c = adjusted_game_tds(counted, *td_terms(pbp, plays))
    season_td = c.groupby(["season", "qb_id"]).agg(td_g=("T_c", "mean"),
                                                     games=("game_id", "nunique"),
                                                     team_ppg=("pts", "mean")).reset_index()
    return season_td[["season", "qb_id", "td_g", "games", "team_ppg"]], c[["season", "qb_id", "game_id", "T_c"]]


# ---------------------------------------------------------------- small-sample adjustment (seasons only)
def shrink_k(units, keys, col):
    """k = how many league-average units to blend in, from split-half reliability.
    units: one row per play (or game) of qualifying QB seasons. Odd/even split, Spearman-Brown to full
    season, k = median n * (1 - reliability) / reliability."""
    u = units.dropna(subset=[col]).copy()
    u["half"] = u.groupby(keys).cumcount() % 2
    h = u.groupby(keys + ["half"])[col].mean().unstack().dropna()
    r = np.corrcoef(h[0], h[1])[0, 1]
    rel = 2 * r / (1 + r)
    n = u.groupby(keys).size().median()
    return n * (1 - rel) / rel, r, rel, n


def shrink(x, n, k, target):
    return (n * x + k * target) / (n + k)


# ---------------------------------------------------------------- passer rating (for comparison)
def passer_rating(pbp):
    p = pbp[(pbp.pass_attempt == 1) & (pbp.sack != 1) & (pbp.two_point_attempt != 1)]
    g = p.groupby(["season", "passer_player_id"]).agg(att=("pass_attempt", "size"),
                                                      cmp=("complete_pass", "sum"),
                                                      yds=("passing_yards", "sum"),
                                                      td=("pass_touchdown", "sum"),
                                                      ints=("interception", "sum")).reset_index()
    clip = lambda x: x.clip(0, 2.375)
    a = clip((g.cmp / g.att - 0.3) * 5)
    b = clip((g.yds / g.att - 3) * 0.25)
    c = clip(g.td / g.att * 20)
    d = clip(2.375 - g.ints / g.att * 25)
    g["passer_rating"] = (a + b + c + d) / 6 * 100
    return g.rename(columns={"passer_player_id": "qb_id"})[["season", "qb_id", "passer_rating"]]


# ---------------------------------------------------------------- build
def season_table(plays):
    """One row per QB season with the unadjusted V and CPOE, both centered on the season (no dropback minimum applied)."""
    t = plays.groupby(["season", "qb_id"]).agg(
        qb=("name", lambda x: x.mode().iat[0] if len(x.dropna()) else None),
        team=("posteam", lambda x: x.mode().iat[0]),
        dropbacks=("qb_dropback", "sum"),
        plays=("adj", "size"),
        adj_mean=("adj", "mean"),
        L=("L", "first"),
        cpoe=("cpoe_star", "mean"),
        n_cpoe=("cpoe_star", "count"),
        drops_credited=("drop", "sum")).reset_index()
    t["V"] = t.adj_mean - t.L
    return t


def build(return_parts=False):
    """Season ratings. With return_parts=True also returns (pbp, plays) for reuse by game_ratings.py."""
    pbp, qb_roster = load()
    plays = opponent_adjust(play_set(pbp, qb_roster))

    t = season_table(plays)
    t = t[t.dropbacks >= MIN_DROPBACKS].reset_index(drop=True)

    # w: next-season V on V and CPOE, 2018-2025 pairs
    nxt = t[["season", "qb_id", "V"]].assign(season=lambda x: x.season - 1)
    pairs = t.merge(nxt, on=["season", "qb_id"], suffixes=("", "_next"))
    pairs = pairs[pairs.season.isin(W_FIT_SEASONS) & (pairs.season + 1).isin(W_FIT_SEASONS)].dropna(
        subset=["V", "cpoe", "V_next"])
    X = np.column_stack([np.ones(len(pairs)), pairs.V, pairs.cpoe])
    beta, *_ = np.linalg.lstsq(X, pairs.V_next, rcond=None)
    w = beta[2] / beta[1]
    t["R_raw"] = t.V + w * t.cpoe

    td_season, td_games = td_per_game(pbp, plays)
    t = t.merge(td_season, on=["season", "qb_id"], how="left")
    t = t.merge(passer_rating(pbp), on=["season", "qb_id"], how="left")

    # small-sample adjustment (seasons only): pull toward league average by sample size
    keys = ["season", "qb_id"]
    q_keys = set(zip(t.season, t.qb_id))
    qp = plays[[k in q_keys for k in zip(plays.season, plays.qb_id)]]
    qg = td_games[[k in q_keys for k in zip(td_games.season, td_games.qb_id)]]
    kV = shrink_k(qp.assign(Vc=qp.adj - qp.L), keys, "Vc")
    kC = shrink_k(qp, keys, "cpoe_star")
    kT = shrink_k(qg, keys, "T_c")
    t["V_raw"], t["cpoe_raw"], t["td_g_raw"] = t.V, t.cpoe, t.td_g
    t["V"] = shrink(t.V_raw, t.plays, kV[0], 0.0)
    t["cpoe"] = shrink(t.cpoe_raw, t.n_cpoe, kC[0], 0.0)
    t["td_g"] = shrink(t.td_g_raw, t.games, kT[0], 0.0)
    t["R"] = t.V + w * t.cpoe

    # unadjusted composite and rating, kept for comparison
    zRr = (t.R_raw - t.R_raw.mean()) / t.R_raw.std()
    zTr = (t.td_g_raw - t.td_g_raw.mean()) / t.td_g_raw.std()
    t["C_raw"] = A_DEFAULT * zRr + (1 - A_DEFAULT) * zTr
    pool_raw = t.C_raw.values
    t["Rating_raw"] = [100 * ((pool_raw < c).sum() + 0.5 * (pool_raw == c).sum()) / len(pool_raw)
                       for c in t.C_raw]

    zR = (t.R - t.R.mean()) / t.R.std()
    zT = (t.td_g - t.td_g.mean()) / t.td_g.std()

    # a: leave-one-season-out, target = next-season team PPG in counted games
    nx = t[["season", "qb_id", "team_ppg"]].assign(season=lambda x: x.season - 1).rename(
        columns={"team_ppg": "ppg_next"})
    tp = t.merge(nx, on=["season", "qb_id"])
    cv = {}
    for a in A_GRID:
        rs = []
        for h in sorted(tp.season.unique()):
            pool = t[t.season != h]
            muR, sdR, muT, sdT = pool.R.mean(), pool.R.std(), pool.td_g.mean(), pool.td_g.std()
            th = tp[tp.season == h]
            C = a * (th.R - muR) / sdR + (1 - a) * (th.td_g - muT) / sdT
            rs.append(np.corrcoef(C, th.ppg_next)[0, 1])
        cv[a] = (np.mean(rs), np.std(rs, ddof=1) / np.sqrt(len(rs)))
    best_a = max(cv, key=lambda k: cv[k][0])
    best, se = cv[best_a]
    in_range = [a for a in A_GRID if cv[a][0] >= best - se]
    a_used = A_DEFAULT if A_DEFAULT in in_range else best_a

    t["C"] = a_used * zR + (1 - a_used) * zT
    pool = t.C.values
    t["Rating"] = [100 * ((pool < c).sum() + 0.5 * (pool == c).sum()) / len(pool) for c in t.C]

    summary = {"k": {"V (plays)": kV, "CPOE (attempts)": kC, "TD/g (games)": kT},
               "w": w, "beta": beta, "n_w_pairs": len(pairs), "cv": cv, "best_a": best_a,
               "a_range": (min(in_range), max(in_range)), "a_used": a_used, "n_a_pairs": len(tp),
               "n_pool": len(t)}
    if return_parts:
        return t, summary, pbp, plays
    return t, summary


if __name__ == "__main__":
    os.makedirs(OUT, exist_ok=True)
    t, s, _, plays = build(return_parts=True)
    luck_int, luck_inc = fit_luck(plays)
    with open(f"{OUT}/fitted_values.json", "w") as f:
        json.dump({"w": float(s["w"]), "a": float(s["a_used"]),
                   "m": {name: float(v[0]) for name, v in s["k"].items()},
                   "luck_int": luck_int.tolist(), "luck_inc": luck_inc.tolist()}, f, indent=1)
        f.write("\n")
    t.to_csv(f"{OUT}/season_ratings.csv", index=False)
    with open(f"{OUT}/fit_summary.txt", "w") as f:
        for name, (k, r, rel, n) in s["k"].items():
            f.write(f"k {name} = {k:.1f}  (split-half r = {r:.3f}, full-season reliability = {rel:.3f}, "
                    f"median n = {n:.0f})\n")
        f.write(f"w = {s['w']:.5f}  (beta = {np.round(s['beta'], 5).tolist()}, {s['n_w_pairs']} pairs)\n")
        f.write(f"a: best = {s['best_a']}, within 1 SE = {s['a_range']}, used = {s['a_used']} "
                f"({s['n_a_pairs']} pairs)\n")
        for a, (m, se) in s["cv"].items():
            f.write(f"  a={a:.2f}  CV r={m:.4f}  se={se:.4f}\n")
        f.write(f"pool size = {s['n_pool']} qualifying QB seasons\n")
    print(open(f"{OUT}/fit_summary.txt").read())
