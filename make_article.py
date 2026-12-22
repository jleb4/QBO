"""
Builds the ranking tables and the two charts used in ARTICLE.md.
Run qb_rating.py and validate.py first.

Outputs: RANKINGS.md, out/passer_rating_gap.csv, charts/passer_rating_gap.png, charts/validation.png
"""
import os
import matplotlib
matplotlib.use("Agg")
import matplotlib.pyplot as plt
import pandas as pd
import qb_rating as q

HERE = os.path.dirname(os.path.abspath(__file__))
CHARTS = f"{HERE}/charts"
BLUE, ORANGE, GRAY = "#2a78d6", "#eb6834", "#a3a29c"
SURFACE, INK, INK2, GRID = "#fcfcfb", "#0b0b0b", "#52514e", "#e1e0d9"
plt.rcParams.update({"font.family": "DejaVu Sans", "font.size": 10, "text.color": INK, "axes.labelcolor": INK2,
                     "xtick.color": INK2, "ytick.color": INK, "figure.facecolor": SURFACE,
                     "axes.facecolor": SURFACE, "axes.edgecolor": GRID})


def load():
    t = pd.read_csv(f"{q.OUT}/season_ratings.csv")
    t["pr_pct"] = 100 * (t.passer_rating.rank(method="average") - 0.5) / len(t)   # same 0-100 scale as Rating
    t["rank"] = t.groupby("season").C.rank(ascending=False, method="min").astype(int)
    t["pr_rank"] = t.groupby("season").passer_rating.rank(ascending=False, method="min").astype(int)
    t["overall"] = t.C.rank(ascending=False, method="min").astype(int)
    return t


def yac_share(t):
    """Share of each QB season's passing yards gained after the catch (regular season)."""
    p, _ = q.load()
    p = p[(p.complete_pass == 1) & (p.two_point_attempt != 1)].dropna(subset=["air_yards", "passing_yards"])
    g = p.assign(yac=p.passing_yards - p.air_yards).groupby(["season", "passer_player_id"])[["yac", "passing_yards"]].sum()
    s = (g.yac / g.passing_yards).rename("yac_share").reset_index().rename(columns={"passer_player_id": "qb_id"})
    return t.merge(s, on=["season", "qb_id"], how="left")


def rankings(t):
    out = ["# QBO rankings, 2015-2025", "",
           "All 371 QB seasons with at least 200 dropbacks. **QBO** is a percentile among all of these seasons "
           "(100 = best). Dropbacks count only plays with a win probability between 5% and 95%.", "",
           "Jump to: " + " · ".join(f"[{s}](#{s})" for s in sorted(t.season.unique(), reverse=True)), ""]
    for s in sorted(t.season.unique(), reverse=True):
        out += [f"## {s}", "", "| Rank | QB | Team | QBO | Dropbacks | Passer rating (rank) |", "|---|---|---|---|---|---|"]
        for r in t[t.season == s].sort_values("C", ascending=False).itertuples():
            out.append(f"| {r.rank} | {r.qb} | {r.team} | {r.Rating:.1f} | {r.dropbacks:.0f} | "
                       f"{r.passer_rating:.1f} ({r.pr_rank}) |")
        out.append("")
    with open(f"{HERE}/RANKINGS.md", "w") as f:
        f.write("\n".join(out))


def gap_table(t):
    g = t.groupby("qb_id").agg(qb=("qb", "last"), seasons=("season", "size"), passer_rating_pct=("pr_pct", "mean"),
                               rating_pct=("Rating", "mean"), yac_share=("yac_share", "mean")).reset_index(drop=True)
    g = g[g.seasons >= 5].assign(change=lambda d: d.rating_pct - d.passer_rating_pct).sort_values("change")
    g.round(3).to_csv(f"{q.OUT}/passer_rating_gap.csv", index=False)
    return g


def gap_chart(g):
    d = pd.concat([g.head(6), g.tail(6)]).reset_index(drop=True)
    y = [i + (0.7 if i >= 6 else 0) for i in range(len(d))]
    fig, ax = plt.subplots(figsize=(8, 5.6), dpi=200)
    ax.hlines(y, d.passer_rating_pct, d.rating_pct, color=GRID, lw=3, zorder=1)
    ax.scatter(d.passer_rating_pct, y, s=70, color=ORANGE, edgecolor=SURFACE, lw=1.5, zorder=3, label="Passer rating")
    ax.scatter(d.rating_pct, y, s=70, color=BLUE, edgecolor=SURFACE, lw=1.5, zorder=3, label="QBO")
    for yi, r in zip(y, d.itertuples()):
        right = max(r.passer_rating_pct, r.rating_pct)
        ax.text(right + 2, yi, f"{r.change:+.0f}", va="center", color=INK2, fontsize=9)
    ax.set_yticks(y, d.qb)
    ax.invert_yaxis()
    ax.set_xlim(0, 100)
    ax.set_xlabel("Average season percentile, 2015-2025 (100 = best)")
    ax.xaxis.grid(True, color=GRID, lw=0.8)
    ax.set_axisbelow(True)
    ax.tick_params(length=0)
    for s in ax.spines.values():
        s.set_visible(False)
    fig.suptitle("Who falls and who rises under QBO compared with passer rating", x=0.02, ha="left", fontweight="bold", fontsize=13)
    fig.text(0.02, 0.905, "The 6 biggest drops and 6 biggest gains among QBs with 5+ qualifying seasons", color=INK2)
    fig.legend(*ax.get_legend_handles_labels(), loc="upper left", bbox_to_anchor=(0.01, 0.9), ncol=2, frameon=False)
    fig.subplots_adjust(left=0.17, right=0.97, top=0.82, bottom=0.1)
    fig.savefig(f"{CHARTS}/passer_rating_gap.png")


def validation_chart():
    v = pd.read_csv(f"{q.OUT}/validation.csv")
    fig, axes = plt.subplots(1, 3, figsize=(9, 3.4), dpi=200, sharex=True, sharey=True)
    for ax, (name, d) in zip(axes, v.groupby("test", sort=False)):
        for i, r in enumerate(d.itertuples()):
            c = BLUE if r.metric == "QBO" else GRAY
            ax.hlines(i, r.r - 1.645 * r.se, r.r + 1.645 * r.se, color=c, lw=2)
            ax.scatter(r.r, i, s=60, color=c, edgecolor=SURFACE, lw=1.5, zorder=3)
            ax.text(r.r, i - 0.22, f"{r.r:.2f}", ha="center", color=INK2, fontsize=9)
        ax.set_title(f"{name}\n(n = {d.n.iat[0]})", fontsize=10, loc="left")
        ax.set_yticks(range(len(d)), [m.replace(" (reference)", "") for m in d.metric])
        ax.set_xlim(0, 0.7)
        ax.xaxis.grid(True, color=GRID, lw=0.8)
        ax.set_axisbelow(True)
        ax.tick_params(length=0)
        for s in ax.spines.values():
            s.set_visible(False)
    axes[0].set_ylim(3.5, -0.6)
    fig.suptitle("Ahead of passer rating, about even with ESPN QBR, and the ranges overlap", x=0.01, ha="left",
                 fontweight="bold", fontsize=12)
    fig.supxlabel("Correlation (higher is better). Lines show approximate 90% ranges.", fontsize=9, color=INK2)
    fig.subplots_adjust(left=0.13, right=0.985, top=0.75, bottom=0.17, wspace=0.08)
    fig.savefig(f"{CHARTS}/validation.png")


if __name__ == "__main__":
    os.makedirs(CHARTS, exist_ok=True)
    t = yac_share(load())
    rankings(t)
    g = gap_table(t)
    gap_chart(g)
    validation_chart()
    t["yac_rank"] = t.groupby("season").yac_share.rank(ascending=False, method="min")
    show = ["season", "qb", "team", "Rating", "rank", "passer_rating", "pr_rank", "yac_share", "yac_rank"]
    print(g.round(2).to_string(index=False))
    print(t[t.qb.isin(["J.Goff", "J.Winston"])].sort_values(["qb", "season"])[show].round(3).to_string(index=False))
    print("average YAC share:", round(t.yac_share.mean(), 3), " corr(change, YAC share):", round(g.change.corr(g.yac_share), 2), len(g))
    print(t.nsmallest(20, "overall")[["overall", "season", "qb", "team", "Rating", "pr_rank"]].round(1).to_string(index=False))
