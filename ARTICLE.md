# QBO: a quarterback rating that stops at the catch

A quarterback throws a screen pass two yards downfield and the receiver runs 60 yards for a touchdown. Passer rating gives the quarterback the full 62 yards and the score. **QBO, short for QB Only Rating,** gives him credit for the play's value at the moment of the catch, and nothing after it.

It covers every regular season from 2015 to 2025, uses only free public data, and all of the code is in this repository.

## How it works

1. **Start with expected points added (EPA).** Every play is worth however much it changed the points the offense could expect to score.
2. **Stop at the catch.** On completions, the value gained after the catch is removed.
3. **Don't punish drops.** From 2022 on, a dropped pass counts as if it had been caught. No free drop data exists before that.
4. **Take the luck out of interceptions.** From 2022 on, a pass that nobody on the offense caught, and that wasn't a drop, is charged for how risky the throw was, not for whether the defender caught it. A dangerous throw costs about the same whether it was picked or fell to the ground.
5. **Adjust for the defense.** Each play is compared with what that defense usually allowed that season.
6. **Add accuracy.** A small bonus or penalty for completion percentage over expected.
7. **Add touchdowns.** These are 20% of the rating. A passing touchdown counts only if the ball was caught in the end zone. The quarterback's own rushing touchdowns count too.
8. **Pull short seasons toward average.** A quarterback with 250 dropbacks has proved less than one with 600.

Designed quarterback runs and scrambles are included, and plays when the game was already decided (win probability under 5% or over 95%) are left out. The full definition, with the math, is in [FORMULA.md](FORMULA.md).

The result is a **percentile among all 371 quarterback seasons since 2015 with at least 200 dropbacks**. A 90 means the season was better than about 90% of them.

## The best seasons since 2015

| # | Season | QB | Team | QBO | Passer rating rank that season |
|---|---|---|---|---|---|
| 1 | 2019 | L.Jackson | BAL | 99.9 | 3 |
| 2 | 2025 | B.Purdy | SF | 99.6 | 8 |
| 3 | 2023 | J.Allen | BUF | 99.3 | 16 |
| 4 | 2025 | D.Maye | NE | 99.1 | 1 |
| 5 | 2024 | L.Jackson | BAL | 98.8 | 1 |
| 6 | 2015 | C.Palmer | ARI | 98.5 | 3 |
| 7 | 2023 | J.Hurts | PHI | 98.2 | 20 |
| 8 | 2022 | J.Hurts | PHI | 98.0 | 4 |
| 9 | 2020 | J.Allen | BUF | 97.7 | 4 |
| 10 | 2022 | J.Allen | BUF | 97.4 | 8 |
| 11 | 2017 | C.Wentz | PHI | 97.2 | 4 |
| 12 | 2024 | J.Daniels | WAS | 96.9 | 11 |
| 13 | 2020 | R.Tannehill | TEN | 96.6 | 5 |
| 14 | 2024 | B.Purdy | SF | 96.4 | 13 |
| 15 | 2018 | P.Mahomes | KC | 96.1 | 2 |
| 16 | 2015 | C.Newton | CAR | 95.8 | 8 |
| 17 | 2015 | A.Dalton | CIN | 95.6 | 2 |
| 18 | 2016 | D.Prescott | DAL | 95.3 | 3 |
| 19 | 2025 | M.Stafford | LA | 95.0 | 2 |
| 20 | 2016 | A.Rodgers | GB | 94.7 | 4 |

Every season is in [RANKINGS.md](RANKINGS.md). Here is the top 12 for 2025:

| Rank | QB | Team | QBO | Passer rating rank |
|---|---|---|---|---|
| 1 | B.Purdy | SF | 99.6 | 8 |
| 2 | D.Maye | NE | 99.1 | 1 |
| 3 | M.Stafford | LA | 95.0 | 2 |
| 4 | T.Lawrence | JAX | 92.3 | 20 |
| 5 | J.Love | GB | 90.7 | 6 |
| 6 | L.Jackson | BAL | 89.1 | 4 |
| 7 | D.Prescott | DAL | 88.0 | 10 |
| 8 | J.Burrow | CIN | 81.0 | 7 |
| 9 | M.Jones | SF | 79.4 | 13 |
| 10 | M.Mariota | WAS | 74.8 | 30 |
| 11 | D.Jones | IND | 73.7 | 9 |
| 12 | J.Allen | BUF | 72.1 | 5 |

## The surprise: Jameis Winston soars, Drew Brees and Jared Goff fall

![Average season percentile by passer rating and by QBO](charts/passer_rating_gap.png)

Among the 35 quarterbacks with at least five qualifying seasons, nobody gains more than Winston. By passer rating, his average season is at the 31st percentile. By QBO, it's at the 76th. Brees loses the most, from the 90th percentile to the 62nd, and Goff is just behind him, from the 69th to the 41st.

A big part of the reason is who gained the yards. About 35% of Winston's passing yards came after the catch, and in every one of his seasons he was among the four lowest qualifiers. For Goff it was 51%, and for Brees 49%. The average is 47%. In 2025 Goff was 3rd in passer rating and 27th in QBO.

The pattern holds beyond those three. Across the 35 quarterbacks, the more a passer's yards came after the catch, the further he tends to fall (correlation of -0.68). Running is the other big mover: Josh Allen, Cam Newton, Jalen Hurts and Lamar Jackson all gain, and passer rating ignores running completely.

This doesn't prove Winston was better than Goff or Brees. Throwing a catchable ball in stride helps create yards after the catch, and QBO gives no credit for that.

## Does it work?

I compared it with passer rating and ESPN's QBR in two ways. Does a quarterback's rating in the first half of a season match his second half? And does this year's rating predict next year? A higher correlation is better.

| Metric | Same-season stability | Next-season EPA/play | Next-season team win % |
|---|---|---|---|
| QBO | 0.49 | 0.41 | 0.40 |
| Passer rating | 0.39 | 0.35 | 0.28 |
| ESPN QBR | 0.46 | 0.43 | 0.37 |
| Raw EPA/play (reference) | 0.47 | 0.43 | 0.40 |

![Correlations with approximate 90% ranges](charts/validation.png)

- **It scores higher than passer rating on all three tests, but the edge isn't conclusive.** The 90% range for each gap includes zero.
- **It's roughly level with ESPN's QBR.** It's slightly ahead on two tests and slightly behind on one, all within the noise.
- **It doesn't beat plain EPA per play.** Taking out yards after the catch and adjusting for defenses gives a different view of who deserves credit. It hasn't been shown to predict the future better.
- **The interception rule helped a little, but it isn't proven.** Adding it raised the next-season EPA/play correlation from 0.385 to 0.410. That is a small gain on a small sample, and ESPN's QBR (0.434) and plain EPA per play (0.432) still score higher on that test.

## Limits

- **It can't fully separate a quarterback from his team, despite the name.** Scheme, blocking and receivers still matter. Two 49ers quarterbacks, Brock Purdy and Mac Jones, finished 1st and 9th in 2025.
- **The drop and interception rules start in 2022.** Earlier seasons are slightly harsher on quarterbacks whose receivers dropped a lot of passes, and they still carry interception luck.
- **"Interception-worthy" is a judgment.** A person charting the game decides which throws qualify. About 91% of the actual interceptions the rule covers are marked that way, so charters may be influenced by seeing the pick. Some luck probably remains in the rating.
- **Some choices are judgment calls.** The 80/20 split between efficiency and touchdowns is the clearest one. The best fit was 85/15, but the data can't clearly separate it from 80/20 or most other splits.
- **The tests are small.** The prediction tests use 125 seasons from 45 quarterbacks. Half-season QBR is my own play-weighted average of ESPN's weekly numbers, because ESPN doesn't publish it.
- **Ratings are relative to each season's league average**, so they can't show whether quarterbacks as a group are getting better.

## Data and credit

Play-by-play, rosters and ESPN QBR come from [nflverse](https://github.com/nflverse). Drop and interception-worthy throw data come from **FTN Data** via nflverse, shared under [CC BY-SA 4.0](https://creativecommons.org/licenses/by-sa/4.0/). This article, the ratings and the code are shared under the same license.
