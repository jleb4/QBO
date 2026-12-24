# QBO (QB Only Rating): Final Formula

Final as of Dec 24, 2026.

Revised Dec 24, 2026:
- **CPOE is centered on the season's league average, the same as V and TD/g** (section 4). Counting drops as completions raised the league-average CPOE from about 0-1 before 2022 to about 4-5 after, which gave every QB from 2022 on a small boost. w, the small-sample amounts and the pool were refit.

Revised Dec 22, 2026:
- **Interception luck removed, from 2022 on.** A pass that nobody on the offense caught, and that wasn't a drop, is charged for how risky the throw was, not for whether the defender caught it (section 2). w, the small-sample amounts and the pool were refit.

Revised Dec 20, 2026:
- V is centered on the league average (V − L).
- Dropped passes are no longer charged to the QB, from 2022 on.
- TD/g is rebuilt: air TDs only, same play filter as R, games he really played, opponent-adjusted and season-centered.
- Season ratings get a small-sample adjustment (section 6). Per-game ratings do not.

Change only with the author's sign-off.

**Fitted Dec 24, 2026** (by `qb_rating.py`, on nflverse data through 2025):
- **w ≈ 0.0038** (was 0.0041 before CPOE was centered), fit on 173 QB season pairs.
- **Small-sample adjustment m:** V ≈ 185 plays and TD/g ≈ 17 games (both unchanged), CPOE ≈ 339 attempts. CPOE was 204 before it was centered: the jump in league-average CPOE between seasons had made it look more repeatable than it is.
- **a = 0.8.** The best fit is 0.85, but 0.8 is well within one standard error of it, so 0.8 stays (section 7). The fit is very flat: every a from 0 to 1 falls within one standard error.
- Pool means, standard deviations and percentiles were recomputed over 371 qualifying QB seasons.

**Code.** `qb_rating.py` implements this document. It reads `data/`, writes `out/season_ratings.csv` (every qualifying QB season, adjusted and unadjusted) and `out/fit_summary.txt` (w, m, a). The per-game version is implemented in `game_ratings.py` (writes `out/qb_game_ratings.csv`): 5,891 QB games 2015-2025 have at least 15 dropbacks, 36 of them have no plays in the play set and are left out, so the game pool is 5,855 QB games (median 37 dropbacks).

**Checks run (Dec 24, 2026, with all changes above):**
- **Seasons are comparable across 2022.** The average rating is 49.9 for 2015-2021 and 50.2 for 2022-2025. Before CPOE was centered it was 47.9 and 53.5.
- **All-Pro / Pro Bowl, 2023-2025.** Every first- and second-team AP All-Pro QB ranks in our top 5 (top 7 before the interception-luck rule). 12 of the 18 original Pro Bowl QBs are in our top 10 (13 before the rule). The six outside it: Mahomes 2023 (17th) and Goff 2024 (15th), both on offenses that rely heavily on YAC; Stafford 2023 (12th); and Allen (12th), Herbert (13th) and Darnold (20th) in 2025. "Original" means the rosters as first announced, before replacements.

## Data sources
All data used to compute the rating is free and comes from nflverse. It is saved in `data/`.

| Data | Source | Seasons | Used for |
|---|---|---|---|
| Play-by-play | nflverse play-by-play (nflfastR), `load_pbp()` | 2015-2025 | EPA, air_epa, yac_epa, xyac_epa, wp, cp, cpoe, ep, down, ydstogo, air_yards, yardline_100, interceptions, touchdowns, dropbacks, scrambles, kneels, spikes |
| Rosters | nflverse rosters, `load_rosters()` | 2015-2025 | Who counts as a QB each season (position = QB) |
| Drops and interception-worthy throws | FTN charting via nflverse, `load_ftn_charting()`, fields `is_drop` and `is_interception_worthy`, joined on game and play | **2022-2025 only** | Drop rule and interception-luck rule (section 2) |
| ESPN QBR | nflverse ESPN data, `qbr_season_level` | 2015-2025 | Comparison only. Not part of the rating. |
| Awards | AP and NFL announcements (All-Pro, Pro Bowl) | 2023-2025 | Comparison only |

**FTN coverage note.** FTN charting starts in 2022, and there is no free drop data before that. So the drop rule applies **only to 2022 and later seasons**. In 2015-2021, a dropped pass is still an incompletion and counts against the QB. Centering on the season's league average (section 4) removes the overall effect, but a QB whose receivers dropped more passes than usual is still charged for them, and one whose receivers dropped fewer still benefits. The interception-luck rule also starts in 2022, for the same reason. In 2015-2021 an interception is charged at its full EPA, return included, and an interceptable throw that the defender dropped costs no more than any other incompletion, so those seasons still carry interception luck. Keep both in mind when comparing seasons across 2022, and when reading w and the composite weights, which are fit on seasons from both sides of 2022.

**License note.** FTN charting data is shared under CC-BY-SA 4.0. Anything published with it needs to credit FTN Data and be shared under the same terms.

## 1. Plays
- Regular season only.
- QB dropbacks (passes, sacks, scrambles) plus designed runs by players rostered as QBs that season.
- Only plays with 0.05 ≤ wp ≤ 0.95 (wp = offense's win probability at the snap).
- Kneels and spikes excluded. Two-point tries included.
- A QB qualifies with at least 200 dropbacks in the season.

## 2. Play value (k = 0)
- Completions: value = EPA − yac_epa + k × xyac_epa, with **k = 0**, so value = EPA − yac_epa (the value at the catch point).
- **Dropped passes (2022 on): valued as if caught at the catch point.** value = air_epa, which is the same catch-point value a completion gets with k = 0. This includes drops that bounce into an interception. In CPOE, the play counts as a completion: cpoe = 100 × (1 − cp). Before 2022, drops are ordinary incompletions (see the FTN coverage note).
- **Other uncaught passes (2022 on): charged for the risk, not the result.** See "Interception luck" below.
- Every other play (runs, sacks, two-point tries, and before 2022 every uncaught pass): value = EPA.

**Interception luck (2022 on).** Whether a risky throw is actually picked depends a lot on the defender's hands. So the QB is charged for how risky the throw was, whether or not it was picked. The rule covers every pass his team didn't catch and that wasn't a drop:

value = p × (expected value if intercepted) + (1 − p) × (value if incomplete)

- **p** = the league-wide share of these throws that were picked that season, worked out separately for throws FTN marks `is_interception_worthy` and for all others, using the section 1 play set:

| Season | p, interception-worthy | p, all others |
|---|---|---|
| 2022 | 0.427 | 0.006 |
| 2023 | 0.521 | 0.007 |
| 2024 | 0.601 | 0.007 |
| 2025 | 0.565 | 0.008 |

- **Expected value if intercepted** = the prediction from a regression of EPA on the situation, fit on the uncaught, non-drop interceptions of 2015-2025 (3,648 plays). It is the average cost of a pick in that situation, so one long return no longer costs the QB extra.
- **Value if incomplete** = the play's own EPA if it fell incomplete. If it was picked, the prediction from the same regression fit on the uncaught, non-drop incompletions of 2015-2025 (53,281 plays).
- **What the regressions use:** expected points before the snap (ep), yard line, air yards, down and yards to go, all from the section 1 play set. The exact terms are in the math section.
- **Unchanged:** completions, drops (including drops that become picks), runs, sacks, two-point tries, CPOE, TD/g, passes with no FTN row (there are none in the 2022-2025 play set), and all play values before 2022.
- **Limits.** "Interception-worthy" is a charter's judgment. About 91% of the actual picks this rule covers are marked that way, so charters may be influenced by seeing the pick. The rule also treats every interception-worthy throw in a season as equally likely to be picked. Some interception luck probably remains.

Here EPA is expected points added on the play, yac_epa is the part of a completion's EPA gained after the catch, xyac_epa is the expected after-catch EPA from that catch spot, and air_epa is the EPA of the throw at the catch point (nflverse gives it for incompletions too: the value the pass would have had if caught). If xyac_epa is missing, it's filled with the season average for that air-yards depth. With k = 0 that fill has no effect.

## 3. Opponent adjustment
adjusted value = value − (D − L)
- D = the defense's average value allowed per play that season, excluding its plays against this QB.
- L = the league-average value per play that season.

## 4. Season score
V = the QB's average adjusted value per play, **minus L** (that season's league average). So 0 = league average in every season, and seasons from different years compare fairly. This removes league-wide changes over time, including any real league-wide improvement in QB play. Ratings are relative to each QB's own season.

R = V + w × CPOE
- CPOE = completion % over expected (nflverse), averaged over the QB's attempts, with drops counted as completions from 2022 on (section 2), **minus that season's league average** over all plays with a CPOE. So 0 = league average in every season, the same as V. Without this, 2022 and later seasons would get a boost just because drops can be credited there.
- w = β2 / β1, from fitting next-season V = β0 + β1·V + β2·CPOE on 2018-2025 QB season pairs, where the QB qualifies in both seasons. **w ≈ 0.0038** (refit Dec 24, 2026).
- Refit w whenever k, the play filters, or the play values change.

## 5. Production: QB touchdowns per game (TD/g)
A volume stat built only from touchdowns the QB is responsible for.

**Which touchdowns count (QB TDs).** Only touchdowns on plays in the section 1 play set (regular season, 0.05 ≤ wp ≤ 0.95, no kneels or spikes), with two-point tries excluded:
- **Air passing TDs:** a passing TD counts only if the catch point is in the end zone, meaning air_yards ≥ yardline_100 (the distance to the goal line at the snap). A short pass that the receiver carries in is the receiver's touchdown and doesn't count. If air_yards is missing, the TD doesn't count.
- **Rushing TDs** by the QB on scrambles and designed runs.

**Which games count.** Only games where the QB took at least 50% of his team's regular-season dropbacks in that game (counting every dropback, with no win-probability filter). TDs from games that don't count are left out too. An early injury exit or a mop-up appearance doesn't count as a game.

**Opponent adjustment.** For each counted game:
adjusted TDs = QB TDs − (D_T − L_T)
- D_T = the defense's average QB TDs allowed per team-game that season, excluding its games against this QB.
- L_T = the league-average QB TDs per team-game that season.

**Season value.** TD/g = the average of adjusted TDs over the QB's counted games, **minus L_T**. So 0 = league average in every season, the same as V.

## 6. Small-sample adjustment (season ratings only)
**Season ratings are adjusted for sample size. Per-game ratings are not** (see "Per-game version").

Short seasons are noisy, so before building R and the composite, each season's V, CPOE and TD/g is pulled toward the league average, by an amount that depends only on how much he played:

adjusted = (n × raw + m × league average) ÷ (n + m)

| Stat | n | League average it is pulled toward | m |
|---|---|---|---|
| V | his plays in the play set | 0 (V is already centered) | **≈ 185 plays** |
| CPOE | his pass attempts with a CPOE | 0 (CPOE is already centered) | **≈ 339 attempts** |
| TD/g | his counted games | 0 (TD/g is already centered) | **≈ 17 games** |

- **No bias toward past performance.** The adjustment never uses his previous seasons or games. Two QBs with the same raw numbers and the same playing time always get the same adjusted value. Bad short seasons are pulled up toward average just as much as good ones are pulled down.
- **How m is set (measured, not chosen).** Take every qualifying QB season, split his plays (or counted games for TD/g) into odd and even, and correlate the two halves across all QB seasons. Convert that to a full-season reliability with Spearman-Brown, rel = 2r ÷ (1 + r). Then m = median n × (1 − rel) ÷ rel. Fitted Dec 24, 2026: V r = 0.562 (rel 0.72), CPOE r = 0.369 (rel 0.54), TD/g r = 0.303 (rel 0.47). Re-measure m whenever the play set or play values change.
- **What it does in practice.** A 282-play season keeps about 60% of its raw V, a full 550-play season about 75%. TD/g is much noisier: a 17-game season keeps about 50% of its raw TD/g, a 9-game season about 34%.
- **w is fit on the unadjusted V and CPOE.** The adjustment is applied after w is fit. The composite weight a, the pool means and standard deviations, and the percentiles all use the adjusted values.

## 7. Composite
C = a × z(R) + (1 − a) × z(TD/g), with **a = 0.8**, using the adjusted R and TD/g from section 6. The fit below gives a best a of 0.85. 0.8 is kept because it is well within one standard error of the best (average correlation 0.2801 against 0.2804, standard error 0.072).

z(x) = (x − mean) ÷ standard deviation, both taken over all qualifying QB seasons from 2015 to 2025.

**How a is fitted**
- **Target:** the QB's team points per game in his counted games the *next* season. Next season is used because same-season TDs are part of same-season points.
- **Data:** QB season pairs from 2015-2025 where he qualifies in both seasons.
- **Search:** a = 0, 0.05, 0.10, …, 1.
- **Scoring:** leave-one-season-out cross-validation. Fit on every season but one, test on the one left out, repeat for each season, and average the correlation between C and the target.
- **Pick:** the a with the best average correlation. Also report the range of a that scores within one standard error of the best. If 0.8 is in that range, keep 0.8.
- R and TD/g are correlated, so a is not "the share of the rating from efficiency." It is only the weight on the z-scores.

## 8. Reported rating: percentile
**Rating = the percentile of C among all qualifying QB seasons from 2015 to 2025** (100 = best). Always report the percentile. A season outside 2015-2025 (for example 2014) is scored against the same pool means, standard deviations and percentiles, so the pool doesn't change.

## Per-game version
The same steps for one game, using the season's D, L, D_T, L_T and p, and the same w and a. TD/g is that game's adjusted QB TDs minus L_T, and CPOE is that game's average minus the season's league average. A game is included if the QB has at least 15 dropbacks (counting every dropback, as in section 5) and at least 1 play in the section 1 play set (a game with none has no V), and the z-scores and percentile are taken over all such QB games from 2015 to 2025.

**No small-sample adjustment for games.** Per-game ratings use the raw game values, not the section 6 adjustment. A single game has so few plays (about 35) that the adjustment would keep only about 16% of what happened, so every game would look close to average, and the rating would mostly reward volume (more plays) instead of quality. The per-game rating describes what happened in that game, so it is left unadjusted. Always show the dropback count next to it. Because of this, a season rating is not the average of its game ratings.

## Deliberately not included
- No down weighting and no clutch weighting.
- No small-sample adjustment for per-game ratings (seasons are adjusted, section 6).
- No YAC credit to the QB (k = 0), in both play value and TDs.
- No penalty for dropped passes (2022 on).
- No direct charge for interception outcomes (2022 on). An uncaught pass is charged for its risk of being picked, not for whether it was (section 2).
- No air yards per attempt. It was tested: it measures throwing style, not quality, and it made prediction worse.

---

## Mathematical definition

**Notation.** s = season, q = quarterback, p = play, g = game, d(p) = defense on play p, q(p) = QB on play p. 𝟙[·] is an indicator (1 if true, 0 if false). Sets are written with | · | for their size.

**Play set.** For season s:

```math
\mathcal{P}_s=\Big\{p:\ \text{REG}_p\ \wedge\ 0.05\le wp_p\le 0.95\ \wedge\ \neg\text{kneel}_p\ \wedge\ \neg\text{spike}_p\ \wedge\ \big(\text{dropback}_p\ \vee\ (\text{rush}_p\wedge\neg\text{scramble}_p\wedge \text{rusher}_p\in\mathcal{Q}^{\text{roster}}_s)\big)\Big\}
```

```math
\mathcal{P}_{s,q}=\{p\in\mathcal{P}_s: q(p)=q\},\qquad \text{QB } q \text{ qualifies in } s \iff \sum_{p\in\mathcal{P}_{s,q}}\text{dropback}_p\ \ge 200
```

**Play value** (k = 0), with c_p = 𝟙[pass completed], r_p = 𝟙[pass dropped (FTN is_drop) and s ≥ 2022], and u_p = 𝟙[pass attempt, not a sack, not completed, not dropped, not a two-point try, has an FTN row, and s ≥ 2022]:

```math
v_p=\begin{cases}
\text{airEPA}_p & r_p=1\\[2pt]
\pi_p\,\widehat{\text{INT}}_p+(1-\pi_p)\,\text{INC}_p & u_p=1\\[2pt]
\text{EPA}_p-c_p\,\text{yacEPA}_p+k\,c_p\,\text{xyacEPA}_p & r_p=u_p=0
\end{cases}
\qquad k=0\ \Rightarrow\ v_p=\text{EPA}_p-c_p\,\text{yacEPA}_p\ \text{ when } r_p=u_p=0
```

**Interception luck.** i_p = 𝟙[pass intercepted] and f_p = 𝟙[FTN is_interception_worthy]. π_p is the "p" of section 2: the share picked among that season's uncaught passes with the same f.

```math
\pi_p=\frac{\sum_{p'\in\mathcal{P}_s}u_{p'}\,i_{p'}\,\mathbb{1}[f_{p'}=f_p]}{\sum_{p'\in\mathcal{P}_s}u_{p'}\,\mathbb{1}[f_{p'}=f_p]}
```

The two expected values come from OLS regressions of EPA on the situation x_p. Let 𝒰 be the uncaught, non-drop passes of 2015-2025 in the play set (u_p without the FTN and s ≥ 2022 conditions; before 2022, drops can't be identified and stay in):

```math
\hat\gamma^{\text{int}}=\arg\min_{\gamma}\sum_{p\in\mathcal{U},\ i_p=1}\big(\text{EPA}_p-\mathbf{x}_p^{\top}\gamma\big)^2,\qquad
\hat\gamma^{\text{inc}}=\arg\min_{\gamma}\sum_{p\in\mathcal{U},\ i_p=0}\big(\text{EPA}_p-\mathbf{x}_p^{\top}\gamma\big)^2
```

```math
\widehat{\text{INT}}_p=\mathbf{x}_p^{\top}\hat\gamma^{\text{int}},\qquad
\text{INC}_p=\begin{cases}\text{EPA}_p & i_p=0\\ \mathbf{x}_p^{\top}\hat\gamma^{\text{inc}} & i_p=1\end{cases}
```

The situation uses e = ep, h = yardline_100 ÷ 50, b = air_yards ÷ 20 (air_yards limited to −5 to 50, and set to 8 if missing), ℓ = ydstogo ÷ 10 (ydstogo capped at 25), and δ_j = 𝟙[down = j]:

```math
\mathbf{x}_p=\big(1,\ e,\ h,\ h^2,\ h^3,\ b,\ b^2,\ bh,\ \ell,\ \ell^2,\ \ell h,\ \delta_2,\ \delta_3,\ \delta_4,\ \delta_4 e,\ \delta_4 h,\ \delta_4 h^2\big)
```

**Opponent adjustment.** League average, and the defense average leaving out this QB:

```math
L_s=\frac{1}{|\mathcal{P}_s|}\sum_{p\in\mathcal{P}_s}v_p,\qquad
D_{s,d,-q}=\frac{\sum_{p\in\mathcal{P}_s}v_p\,\mathbb{1}[d(p)=d,\ q(p)\ne q]}{\sum_{p\in\mathcal{P}_s}\mathbb{1}[d(p)=d,\ q(p)\ne q]}
```

```math
\tilde v_p=v_p-\big(D_{s,\,d(p),\,-q(p)}-L_s\big)
```

**Season value and accuracy.** 𝒜 is the set of the QB's plays that have a CPOE (pass attempts), with CPOE in percentage points and cp the nflverse completion probability:

```math
V_{s,q}=\frac{1}{|\mathcal{P}_{s,q}|}\sum_{p\in\mathcal{P}_{s,q}}\tilde v_p\ -\ L_s,\qquad
\text{cpoe}^{*}_p=\begin{cases}100\,(1-\text{cp}_p) & r_p=1\\ \text{cpoe}_p & r_p=0\end{cases},\qquad
\text{CPOE}_{s,q}=\frac{1}{|\mathcal{A}_{s,q}|}\sum_{p\in\mathcal{A}_{s,q}}\text{cpoe}^{*}_p\ -\ \bar C_s
```

Here C̄_s is the league average: the mean of cpoe* over all plays in 𝒫_s that have a CPOE.

**CPOE weight.** OLS over all pairs (s, q) with s, s+1 ∈ {2018, …, 2025} where q qualifies in both seasons:

```math
V_{s+1,q}=\beta_0+\beta_1V_{s,q}+\beta_2\,\text{CPOE}_{s,q}+\varepsilon_{s,q},\qquad w=\frac{\hat\beta_2}{\hat\beta_1}\approx 0.0038
```

**Score.** Built from the small-sample-adjusted values V̄ and C̄POE, defined under "Small-sample adjustment" below (w is fit on the unadjusted V and CPOE above):

```math
R_{s,q}=\bar V_{s,q}+w\cdot\overline{\text{CPOE}}_{s,q}
```

**QB touchdowns on a play.** Two-point tries excluded, y_p = yardline_100 at the snap:

```math
t_p=\mathbb{1}\big[\text{passTD}_p\wedge \text{airYards}_p\ge y_p\big]+\mathbb{1}\big[\text{rushTD}_p\big],\qquad p\in\mathcal{P}_s,\ \neg\text{twoPoint}_p
```

**Counted games.** db_{g,q} is the QB's dropbacks in game g and db_{g,team} is his team's, both over all regular-season plays:

```math
\mathcal{G}_{s,q}=\Big\{g:\ \frac{db_{g,q}}{db_{g,\text{team}(q)}}\ge 0.5\Big\},\qquad
T_{g,q}=\sum_{p\in\mathcal{P}_{s,q},\ p\in g} t_p
```

**TD opponent adjustment.** 𝒯_s is the set of team-games in season s, T_{g,o} is the QB TDs by offense o in game g (summed over its QBs), and d(g,o) is the defense it faced:

```math
L^T_s=\frac{1}{|\mathcal{T}_s|}\sum_{(g,o)\in\mathcal{T}_s}T_{g,o},\qquad
D^T_{s,d,-q}=\text{mean}\big\{T_{g,o}:\ (g,o)\in\mathcal{T}_s,\ d(g,o)=d,\ q\notin\text{QBs}(g,o)\big\}
```

```math
\widetilde T_{g,q}=T_{g,q}-\big(D^T_{s,\,d(g),\,-q}-L^T_s\big),\qquad
\text{TD/g}_{s,q}=\frac{1}{|\mathcal{G}_{s,q}|}\sum_{g\in\mathcal{G}_{s,q}}\widetilde T_{g,q}\ -\ L^T_s
```

**Small-sample adjustment (seasons only).** With n^V = |𝒫_{s,q}|, n^C = |𝒜_{s,q}| and n^T = |𝒢_{s,q}|:

```math
\bar V_{s,q}=\frac{n^V V_{s,q}}{n^V+m_V},\qquad
\overline{\text{CPOE}}_{s,q}=\frac{n^C\,\text{CPOE}_{s,q}}{n^C+m_C},\qquad
\overline{\text{TD/g}}_{s,q}=\frac{n^T\,\text{TD/g}_{s,q}}{n^T+m_T}
```

Each m comes from split-half reliability over qualifying QB seasons. r_X is the correlation between a QB season's odd-numbered and even-numbered plays (games for TD/g), and ñ_X is the median n:

```math
\text{rel}_X=\frac{2r_X}{1+r_X},\qquad m_X=\tilde n_X\,\frac{1-\text{rel}_X}{\text{rel}_X},\qquad m_V\approx 185,\ m_C\approx 339,\ m_T\approx 17
```

**Composite.** 𝒬 is the set of all qualifying (s, q) with s ∈ {2015, …, 2025}, N = |𝒬|. μ and σ are the mean and standard deviation over 𝒬:

```math
C_{s,q}=a\,\frac{R_{s,q}-\mu_R}{\sigma_R}+(1-a)\,\frac{\overline{\text{TD/g}}_{s,q}-\mu_{\overline{\text{TD/g}}}}{\sigma_{\overline{\text{TD/g}}}},\qquad a=0.8
```

**Fitting a.** P_{s+1,q} is the team's points per game in the QB's counted games in season s+1, and ρ is the Pearson correlation. For each a ∈ {0, 0.05, …, 1} and each held-out season h, the pool μ and σ are computed without season h:

```math
\text{CV}(a)=\frac{1}{H}\sum_{h}\rho\big(C^{(-h)}_{h,q}(a),\ P_{h+1,q}\big),\qquad \hat a=\arg\max_a \text{CV}(a)
```

**Reported rating.** Ties count half:

```math
\text{Rating}_{s,q}=100\cdot\frac{\big|\{(s',q')\in\mathcal{Q}:C_{s',q'}\lt C_{s,q}\}\big|+\tfrac12\,\big|\{(s',q')\in\mathcal{Q}:C_{s',q'}=C_{s,q}\}\big|}{N}
```

**Per game.** Replace 𝒫_{s,q} with the QB's plays in game g, and TD/g with T̃_{g,q} − L^T_s. D, L, C̄, D^T, L^T and π stay season-level, w and a are unchanged, and the CPOE term is 0 if the game has no CPOE. The small-sample adjustment is not applied: games use the unadjusted V, CPOE and TDs. A game is included if db_{g,q} ≥ 15 and the QB has at least one play in 𝒫_s in game g. μ, σ and the percentile are taken over all included QB games from 2015 to 2025.
