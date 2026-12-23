# QBO: QB Only Rating

**[2026 rankings](2026/README.md)** (updated weekly) · **[2015-2025 rankings](RANKINGS.md)** · **[Article](ARTICLE.md)** · **[Formula](FORMULA.md)**

QBO is an open NFL quarterback rating that gives quarterbacks no credit for yards after the catch, doesn't charge them for drops, judges uncaught passes by how risky the throw was instead of whether it was picked, and adjusts for the defense. It covers 2015-2025. The drop and interception rules start in 2022, when the data they need begins. Every QBO is a percentile among the 371 quarterback seasons with at least 200 dropbacks (100 = best).

This is an independent project. It isn't affiliated with ESPN or its Total QBR.

- **[2026 rankings](2026/README.md)**: every week, plus the season to date. They update automatically once nflverse posts a completed week, and are scored against 2015-2025.
- **[Read the article](ARTICLE.md)**: the idea, the rankings, one surprise, and the limits
- **[All rankings, 2015-2025](RANKINGS.md)**
- **[The formula](FORMULA.md)**

![Who falls and who rises under QBO compared with passer rating](charts/passer_rating_gap.png)

## Run it

Needs Python 3.9 or newer. The data download is about 240 MB.

```bash
pip install -r requirements.txt
python load_data.py      # download the nflverse data into data/
python qb_rating.py      # season ratings
python game_ratings.py   # single-game ratings
python validate.py       # tests against passer rating and ESPN QBR
python make_article.py   # RANKINGS.md and the charts
python rankings_2026.py  # the 2026 page (downloads its own data, about 18 MB)
```

GitHub runs `rankings_2026.py` every hour during the season and publishes the page when the results change ([workflow](.github/workflows/update-2026.yml)).

## Results files

| File | What's in it |
|---|---|
| `out/season_ratings.csv` | Every qualifying season. `Rating` is the QBO percentile. |
| `out/qb_game_ratings.csv` | 5,855 single games with at least 15 dropbacks. `percentile` compares each game with all the others. |
| `2026/season_to_date.csv`, `2026/weekly_rankings.csv` | The 2026 rankings in full |
| `out/fit_summary.txt`, `out/fitted_values.json` | The fitted weights |
| `out/validation.csv`, `out/validation_diffs.csv` | Test results |
| `out/passer_rating_gap.csv` | Average percentile by QBO and by passer rating, QBs with 5+ seasons |

## Credit and license

- Drop and interception-worthy throw data: **FTN Data** via [nflverse](https://github.com/nflverse), CC BY-SA 4.0. Both are used in the ratings from 2022 on.
- Play-by-play, rosters and ESPN QBR: [nflverse](https://github.com/nflverse).

Everything in this repository is shared under [CC BY-SA 4.0](LICENSE). If you use it, credit this project and FTN Data, and share your version under the same license.
