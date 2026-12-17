"""Cohort, historical membership and tournament rules for the supplied archives."""

from pathlib import Path

ROOT = Path(__file__).resolve().parent
DATA = ROOT / "data"
TEAMS = (
    "Australia",
    "Bangladesh",
    "England",
    "India",
    "Ireland",
    "New Zealand",
    "Pakistan",
    "South Africa",
    "Sri Lanka",
    "West Indies",
    "Zimbabwe",
)
FORMATS = {"T20": "T20I", "IT20": "T20I", "T20I": "T20I", "ODI": "ODI"}
OVERS = {"ODI": 50, "T20I": 20}
PHASES = ["Opening", "Middle", "Death"]
ALIASES = {
    "USA": "United States of America",
    "UAE": "United Arab Emirates",
    "Hong Kong China": "Hong Kong",
    "West Indies Cricket Team": "West Indies",
}
ASSOCIATES = {
    "Austria",
    "Bahrain",
    "Bermuda",
    "Botswana",
    "Canada",
    "Denmark",
    "Gambia",
    "Germany",
    "Ghana",
    "Hong Kong",
    "Italy",
    "Japan",
    "Jersey",
    "Kenya",
    "Malaysia",
    "Mozambique",
    "Namibia",
    "Nepal",
    "Netherlands",
    "Nigeria",
    "Oman",
    "Papua New Guinea",
    "Rwanda",
    "Scotland",
    "Seychelles",
    "Singapore",
    "Tanzania",
    "Uganda",
    "United Arab Emirates",
    "United States of America",
}
PROMOTED = {"Ireland": "2017-06-22", "Afghanistan": "2017-06-22"}


def category(team, date):
    if team in PROMOTED:
        return "Associate" if date < PROMOTED[team] else "Full Member"
    if team in TEAMS:
        return "Full Member"
    if team in ASSOCIATES:
        return "Associate"
    return "Other / unknown"


def included_team(team, date):
    return team in TEAMS and category(team, date) == "Full Member"


EVENT_NAMES = {
    "ICC Cricket World Cup": "ODI World Cup",
    "ICC World Cup": "ODI World Cup",
    "World Cup": "ODI World Cup",
    "ICC Men's Cricket World Cup": "ODI World Cup",
    "ICC World Twenty20": "T20 World Cup",
    "ICC Men's T20 World Cup": "T20 World Cup",
    "World T20": "T20 World Cup",
    "ICC Champions Trophy": "Champions Trophy",
    "Asia Cup": "Asia Cup",
    "Men's T20 Asia Cup": "Asia Cup",
}
# Expected quarter-finals, semi-finals and finals. Only known editions with an
# observed elimination bracket can contribute to qualification percentages.
EDITIONS = {
    "ODI World Cup": [2003, 2007, 2011, 2015, 2019, 2023],
    "T20 World Cup": [2007, 2009, 2010, 2012, 2014, 2016, 2021, 2022, 2024, 2026],
    "Champions Trophy": [2004, 2006, 2009, 2013, 2017, 2025],
    "Asia Cup": [2004, 2008, 2010, 2012, 2014, 2016, 2018, 2022, 2023, 2025],
}
KNOCKOUTS = ["Quarter-final", "Semi-final", "Final"]


def stage_info(event, date):
    name = event.get("name", "")
    tournament = EVENT_NAMES.get(name, "")
    year = int(date[:4])
    raw = event.get("stage", "")
    if not tournament:
        return "", "", "Qualifier" if "Qualifier" in name else "Outside scope"
    edition = f"{tournament} {year}"
    if year not in EDITIONS[tournament]:
        return tournament, edition, "Unknown"
    if tournament == "Champions Trophy" and "2006-10-07" <= date <= "2006-10-14":
        return tournament, edition, "Qualifier"
    stage = raw.lower().replace("-", " ").strip()
    if stage in (
        "",
        "first round",
        "super four",
        "super sixes",
        "super 8",
        "super 10",
        "super 12",
        "group",
        "group stage",
        "league",
    ):
        # In these editions the elimination games carry explicit stage labels.
        return tournament, edition, "Group"
    labels = {"quarter final": "Quarter-final", "semi final": "Semi-final", "final": "Final"}
    return tournament, edition, labels.get(stage, "Unknown")
