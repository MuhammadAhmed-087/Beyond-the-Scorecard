# Beyond the Scoreboard

[**Explore the live dashboard**](https://muhammadahmed-087.github.io/Beyond-the-Scorecard/) · [Read the report](docs/Beyond%20the%20Scoreboard.pdf) · [Download the slides](https://muhammadahmed-087.github.io/Beyond-the-Scorecard/Beyond%20the%20Scoreboard.pptx)

How do teams handle dot balls, defend below-average scores and perform in knockouts? Explore 12 questions across 2,247 men's ODIs and 1,383 men's T20Is. The 11 Full Member teams are Australia, Bangladesh, England, India, Ireland, New Zealand, Pakistan, South Africa, Sri Lanka, West Indies and Zimbabwe.

![Dashboard preview with match filters and Associate win rates](preview.png)

## Explore the analysis

Q3 compares batting against **Full Members** and **Associates**. The team filter selects Full Members. The opponent filter uses membership on the match date. Ireland appears as an Associate opponent before 22 June 2017 and as a Full Member from that date. The analysis excludes six ICC World XI fixtures. The supplied archives contain no Afghanistan matches.

Use the sidebar to filter the match sample. With **Both** formats selected, a second control switches the single-format comparisons. Q10 requires data for both formats. The coverage panel at the bottom explains the denominators and exports the selected team appearances.

| Page | Research questions |
| --- | --- |
| Global competition | Q1 Associate wins over time, Q2 upsets and uncertainty, Q3 batting by opponent |
| Batting identity | Q4 pace and variability, Q5 batting-order shares in wins |
| Pressure & chases | Q6 dot streaks, Q7 chase checkpoints |
| Bowling & tactics | Q8 below-average defenses, Q9 winning and losing phases |
| Adaptability & evolution | Q10 six-index team profiles, Q11 historical scoring trends |
| Tournament performance | Q12 stage comparisons, conversion, qualification and sensitivity checks |

## Run locally

GitHub Pages serves the interactive browser version from `main` in `/docs`. Its charts and filters run locally in the browser. To preview it on your computer, run `python -m http.server 8000 --bind 127.0.0.1 --directory docs` from the repository root and open [localhost:8000](http://127.0.0.1:8000/).

The original Streamlit app uses three of the prepared Parquet tables included in `data/`. To run it on Windows, install Python and uv and run these commands from the repository root. Tested with Python 3.14.5.

```powershell
uv venv --python 3.14 .venv
uv pip install -r requirements.txt
.\.venv\Scripts\python.exe -m streamlit run app.py --server.port 8502
```

Open [localhost:8502](http://127.0.0.1:8502/). Press Ctrl+C to stop either server.

## Update the data or site

To rebuild all seven tables, download the men's ODI and T20I JSON archives and the people and venues registers from [Cricsheet](https://cricsheet.org/). Place `odis_male_json.zip`, `t20s_male_json.zip`, `people.csv` and `venues.csv` beside the scripts and run `.\.venv\Scripts\python.exe build.py`. The builder streams both archives and validates each innings. The [data dictionary](DATA_DICTIONARY.md) describes the tables and calculations. The [audit](data/audit.json) includes SHA-256 fingerprints to distinguish the reviewed snapshot from newer downloads.

To regenerate the two presentation files, run `.\.venv\Scripts\python.exe publish.py` with Chrome or Microsoft Edge installed. The report narrative describes the reviewed December 2026 snapshot. If you refresh the archives, review the counts, interpretations and archive fingerprints in `publish.py` before exporting a new report. Dashboard filters and charts compute directly from the latest built tables.

Run `.\.venv\Scripts\python.exe export_site.py` to refresh the browser data, Plotly bundle, report and slides in `docs/`. Run `.\.venv\Scripts\python.exe check_site.py` to compare the browser charts with the Python calculations and test filters, downloads and mobile navigation using Chrome or Edge. Commit the updated files and push to `main` to publish.

## Sources and coverage

The supplied Cricsheet files were reprocessed on 17 December 2026. Both archive modification dates are 6 December 2026. The exact original download date is unavailable. The observed ODI range is 27 June 2002 through 4 December 2026 and the T20I range is 17 February 2005 through 2 December 2026. Yearly coverage varies. The archive notes report 162 withheld ODIs and 166 withheld T20s before applying the cohort filter. Their impact on the selected sample is unknown.

- Data and registers come from [Cricsheet](https://cricsheet.org/downloads/). Derived tables use the [JSON specification](https://cricsheet.org/format/json/) and the archive attribution terms under [ODC-By 1.0](https://opendatacommons.org/licenses/by/1-0/).
- Ireland and Afghanistan became Full Members on 22 June 2017. [ICC announcement](https://www.icc-cricket.com/news/ireland-and-afghanistan-icc-newest-full-members-amid-wide-ranging-governance-reform)
- Historical tournament checks cover the [2006 qualifying round](https://www.icc-cricket.com/news/10-classic-bowling-performances-in-the-icc-champions-trophy), [2014 first round](https://www.icc-cricket.com/news/groups-and-fixtures-for-first-round-of-icc-wt20-bd-2014-confirmed), [2015 quarter-finals](https://www.icc-cricket.com/tournaments/cricketworldcup/news/mens-cricket-world-cup-2015-overview), [2024 semi-finals](https://www.icc-cricket.com/media-releases/match-officials-named-for-icc-men-s-t20-world-cup-2024-final) and [2026 Super Eights](https://www.icc-cricket.com/tournaments/mens-t20-world-cup-2026/news/groups-fixtures-confirmed-for-super-eights-at-t20-world-cup).
