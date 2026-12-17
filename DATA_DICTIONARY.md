# Data dictionary

The files below live in `data/`. IDs are strings. Dates use the first recorded match day. Missing values indicate unavailable observations, while zero is an observed value. Use `pandas.read_parquet` for the seven Parquet tables.

## Keys and row counts

| File | One row represents | Key | Rows in this snapshot |
| --- | --- | --- | ---: |
| matches.parquet | Match involving at least one Full Member | match_id | 3,630 |
| innings.parquet | Recorded innings, including super overs | match_id, innings_id | 7,209 |
| deliveries.parquet | Recorded delivery, including illegal balls | match_id, innings_id, sequence | 1,509,432 |
| team_matches.parquet | Full Member appearance in a match | match_id, team | 6,798 |
| phases.parquet | Observed phase of an ordinary innings | match_id, team, phase | 20,059 |
| streaks.parquet | Wicket opportunities by preceding dots | match_id, team, phase, streak | 108,594 |
| recovery.parquet | Legal ball after the first collapse | match_id, team, ball | 53,098 |

Join the last three tables to team appearances on both key fields. These tables include Associate innings. Team summaries use ordinary innings only. The 3,168 matches between Full Members each contribute two team appearances. The 462 matches against Associates each contribute one. Each match counts once in the match total.

## Match fields

| Fields | Meaning |
| --- | --- |
| match_id, date, year, era, season | JSON filename stem, start date, year, fixed five-year bin starting in a multiple of five and original season |
| format, raw_format, overs | ODI or T20I, source match type, scheduled overs from match metadata. International T20 and IT20 map to T20I |
| team1, team2, raw_teams | Listed sides after alias handling and original team names in source order |
| venue, venue_id, raw_venue, city | Register name, Cricsheet ground ID, source name and recorded city. Venue identifies the ground, including neutral sites |
| toss, decision | Toss winner and choice |
| winner, decided, result, margin, method | Winner including eliminator or bowl-out, decision flag, regulation result, source margin as JSON and adjustment method |
| event, group, raw_stage | Original competition name, group and stage. Missing event names occur in 72 records |
| tournament, edition, stage | Normalized competition, competition plus year, and stage from reference.py. Only approved events enter Q12 |
| complete_bracket | Observed edition contains the expected number of quarter-finals, semi-finals and finals, group observations and no unknown stages |
| first_total, shortened, standard | First score with extras, known reduction in allotted overs and eligibility for standard-length comparisons. Standard requires a chase target exactly one above the first score, regular schedule, no adjustment method or recorded miscount |

## Innings and deliveries

| Fields | Meaning |
| --- | --- |
| innings_id, team, bowling, super_over | One-based innings number, batting and fielding sides, super-over indicator |
| target, scheduled_balls | Source target in runs and allotted balls from the innings target. Fallback is the nominal format length, or six for a super over. A missing target disqualifies checkpoint analysis |
| runs, wickets, balls, faced | Team runs including extras and innings penalties, wickets lost excluding retired hurt, legal balls and non-wide deliveries |
| batter_runs, boundary_runs, dots | Runs credited to batters, genuine boundary runs excluding flagged non-boundaries, legal balls yielding zero team runs |
| top, middle, lower | Batter runs from positions 1–3, 4–7 and 8–11. First appearance at either end sets entry order. An incoming replacement for an injured batter inherits that slot. Unused batters receive no position |
| collapse, check_runs, check_wickets, miscount | First three-wicket event exists, chase score and wickets lost at 40 ODI or 15 T20I overs with the correct legal count, and recorded miscounted overs |
| sequence, over, actual_delivery | One-based delivery sequence, one-based over number and original delivery label. The source label may repeat on illegal balls |
| batter, non_striker, bowler, position | Recorded player names and striker's batting position. Corresponding fields ending in _id join to people.csv on identifier |
| runs, extras, wides, noballs, byes, legbyes, penalty | Delivery total and breakdown of extras in runs. Wides and no-balls make legal false |
| batter_runs, boundary_runs, non_boundary | Batter runs on a delivery, runs hit as genuine fours or sixes and the source exclusion flag |
| wickets, dismissal, player_out | Count of wickets lost and the recorded dismissal kinds and players, pipe-delimited for multiple entries. Retired hurt remains in the labels |
| phase, preceding_dots | Standardized over phase and team dot streak immediately before this delivery. Any scoring delivery resets the streak, including an illegal ball |

## Team metrics and supporting tables

Team rows carry the match and ordinary batting fields plus opponent, category, won, opponent_form, conceded, bowled, taken, rr, benchmark, venue_adjusted, required_rate and wickets_left. The last two fields are populated for active, decided standard chases only.

- **Results** use wins or losses over decided team appearances. Unique match KPIs count distinct IDs. Wilson 95% intervals accompany principal rates. The dashboard flags or suppresses small samples in rankings. Treat any denominator below 10 with caution.
- **Opposition** uses two match-day categories, `Full Member` and `Associate`. The team column covers 11 Full Members, including Zimbabwe and Ireland. Ireland appears only as an Associate opponent before 22 June 2017 and enters the team column from that date. The analysis excludes two ODI and four T20I fixtures against ICC World XI. Afghanistan has no records in the archives. Opponent form uses the last 20 available decisions in the format strictly before match day, including games outside the cohort. At least 10 earlier results are required.
- **Scoring** uses six times team runs divided by legal balls. Strike rate uses 100 times batter runs divided by non-wide balls. Boundary share uses batter runs. Dot share uses legal balls. Q4 gives each innings equal weight and uses sample standard deviation.
- **Q5** pools batter runs in wins only. Each team's bar shows the shares scored by positions 1–3, 4–7 and 8–11. Extras are excluded. Teams without a qualifying win have no bar.
- **Phase rows** sum runs, balls, dots and wickets. Opening, middle and death cover overs 1–10, 11–40 and 41–50 in ODIs and 1–6, 7–15 and 16–20 in T20Is. Wicket rate is dismissals per 100 legal balls.
- **Streak rows** count legal opportunities in balls and those with at least one dismissal in events. Streak 6 pools six or more preceding dots. Q6 assigns phase by the delivery being predicted.
- **Recovery rows** track cumulative runs added and wickets lost after the first three wickets within 18 legal balls for ODIs or 12 for T20Is. The third wicket is time zero. Only innings reaching a given ball contribute to its mean through ball 30.
- **Chases** require runs still needed and wickets left at the checkpoint. Required rate equals six times runs needed divided by legal balls remaining. Wickets left equals ten less wickets lost.
- **Defense** uses the first-innings mean of unique decided standard fixtures within a format and era. At least 20 such games at the same venue trigger venue adjustment. Only totals below this benchmark qualify.
- **Adaptability** gives 100 to the equal-weight mean of the full cohort for each format. Batting rate and win percentage use team divided by reference. Bowling uses reference divided by runs conceded per six legal balls.
- **Tournaments** count non-elimination rounds as group games in known editions. Quarter-finals, semi-finals and finals are explicit source labels. Qualifiers, unknown stages and other events stay outside the comparison. Performance drop equals group win percentage less knockout win percentage. Qualification uses observed team entries in editions with a complete knockout bracket. Filters select entries, then the entire edition determines whether the team advanced.

## Audit files

`coverage.csv` records yearly format counts and date bounds. `team_coverage.csv` adds team-level decisions and wins. `editions.csv` records stage counts and bracket checks. `audit.json` holds archive fingerprints, source counts, excluded and missing data indicators, and reconciliation totals. Source limitations and references appear in the [project guide](README.md).
