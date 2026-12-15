# mailearn

Chart recommendations for maimai DX players. mailearn tells a player which charts to play next and what to aim for on each one:

- **Rating:** charts where a reachable rank adds the most DX rating.
- **Weak charts:** charts the player scores below their usual level.
- **Revisit:** old records worth replaying.

Each recommendation shows the rating gained at every rank from S to SSS+, and the player's estimated chance of reaching it.

Live at <https://mailearn.duskoide.org>, for a small group of friends.

**Unofficial fan project. Not affiliated with SEGA.**

## Where the data comes from

| Data | Source | How |
|---|---|---|
| Best score per chart | [maishift](https://maimai.shiftpsh.com) `/me/records` | Read with the player's OAuth login. Re-fetched only when maishift has a newer sync. |
| Chart list and constants | maishift `/songs` | Synced daily. |
| Rank counts per chart, by rating band | maishift `/stats/level-charts` | Synced daily for each band a player is in. These are counts of players at each rank, with no individual player data; groups under 5 are suppressed by maishift. |
| Per-play judgments | maimai DX NET, through the player's own bookmarklet | The bookmarklet loads `/collector.js`, which reads each new play's detail page: the note-type × judgment table, fast/late, combo and sync. It uploads them to the server. |
| Jacket images | URLs given by maishift | Shown as given, never copied or re-hosted. |

maishift data is used under its Developer Terms. Each player's data is visible only to that player. It is deleted when they disconnect: at once if they delete their account on mailearn, or 30 days after maishift access is lost, unless they log in again.

## How the data is processed

**1. Rating gain per rank.** DX rating is the sum of a player's best 15 new-version charts and best 35 old ones. A chart's rating is `floor(constant × min(achievement, 100.5) × rank coefficient / 100)`. For each chart and each rank from S to SSS+, mailearn computes how much the total would rise: compared with the chart's current entry if it's already in the best 50, otherwise with the cut-off of its pool.

**2. Chance of reaching each rank.** This is a logistic item-response model:

```
P(player reaches rank t on chart c) = sigmoid(skill + difficulty adjustment − b[c, t])
```

- **`b[c, t]`:** how hard rank `t` on chart `c` is for players in the same rating band, taken from maishift's rank counts as `b = −logit(share of the band that reached t)`. Where almost nobody in the band reached a rank, `b` is extrapolated from the step sizes typical across charts.
- **Skill and difficulty adjustment:** fitted to the player's own best scores, as one overall number plus a small adjustment each for Expert, Master and Re:Master. Priors keep both near zero when evidence is thin.
- **Played charts:** the chance is conditional on the player's current best on that chart.
- **Speed:** fitting takes milliseconds and runs on each request, so there's no separate model server and no stored model file.

**3. Ranking.** Rating recommendations are sorted by chance × rating gain.

**Fallback.** Charts without community stats use rules based on the player's own scores instead. That covers charts below constant 12.0, charts with fewer than 10 players in the band, and bands not yet fetched.
- **"Usual" score:** a running median of the player's best scores by constant, made non-increasing, with a per-difficulty offset.
- **Next rank:** considered reachable when the usual score reaches it, or when it's close to the player's own best on that chart.

**4. Weak charts.** These are charts whose best score is furthest below the player's usual score at that constant. Where judgment data exists, mailearn shows which note types lose the most achievement: taps, holds, slides, touches or breaks.

**5. Checks on uploads.** For each uploaded play, the server recomputes the DX score, note count and break-loss range from the judgment table, and flags plays that don't add up.

## The code

| Path | What it does |
|---|---|
| `mailearn/app.py` | FastAPI app: maishift login, API routes, and the hourly background job (chart sync, access checks, deletion, community stats) |
| `mailearn/maishift_client.py` | maishift OAuth and API client |
| `mailearn/community.py` | fetches and stores maishift's per-band rank counts |
| `mailearn/skill.py` | item-response model: fitting and chances |
| `mailearn/recommend.py` | rating, weak-chart and revisit recommendations; rating formula; fallback rules |
| `mailearn/ingest.py`, `scoring.py` | play uploads from the bookmarklet and their checks |
| `mailearn/analytics.py` | stats: note-type accuracy, trends, timing, records |
| `mailearn/housekeeping.py` | daily maishift access check and 30-day deletion |
| `mailearn/db.py` | SQLite schema and migrations |
| `mailearn/static/collector.js` | the DX NET collector the bookmarklet loads |
| `frontend/` | SvelteKit site: recommendations, stats, plays, records, bookmarklet, account |
| `tests/` | pytest suite |


## License

The code is MIT-licensed; see [LICENSE](LICENSE). maimai DX and its jackets belong to SEGA, and maishift data is used under maishift's Developer Terms; neither is covered by this license.
