"""Read the two local Cricsheet ZIPs, validate and publish Parquet tables."""

import csv
import hashlib
import json
from collections import Counter, defaultdict, deque
from datetime import datetime
from itertools import groupby
from pathlib import Path
from tempfile import TemporaryDirectory
from zipfile import ZipFile

import pandas as pd
import pyarrow as pa
import pyarrow.parquet as pq

from reference import (
    ALIASES,
    DATA,
    FORMATS,
    KNOCKOUTS,
    OVERS,
    PHASES,
    ROOT,
    category,
    included_team,
    stage_info,
)


def load_register(name):
    with (ROOT / name).open(encoding="utf-8-sig", newline="") as source:
        return {r["identifier"]: r["unique_name"] for r in csv.DictReader(source)}


def balls_in(overs):
    whole, _, fraction = str(overs).partition(".")
    return int(whole) * 6 + int(fraction or 0)


def eligible(info):
    return (
        info["gender"] == "male" and info["team_type"] == "international" and info["match_type"] in FORMATS
    )


def read_matches(audit):
    seen = set()
    for filename in ("odis_male_json.zip", "t20s_male_json.zip"):
        path = ROOT / filename
        stats = audit[filename] = {
            "source": 0,
            "retained": 0,
            "duplicates": 0,
            "excluded_world_xi": 0,
            "file_modified": datetime.fromtimestamp(path.stat().st_mtime).isoformat(),
            "sha256": hashlib.sha256(path.read_bytes()).hexdigest(),
        }
        with ZipFile(path) as archive:
            for member in archive.infolist():
                if not member.filename.endswith(".json"):
                    continue
                stats["source"] += 1
                game = json.loads(archive.read(member))
                info = game["info"]
                if not eligible(info):
                    continue
                match_id = Path(member.filename).stem
                if match_id in seen:
                    stats["duplicates"] += 1
                    continue
                seen.add(match_id)
                teams = [ALIASES.get(t, t) for t in info["teams"]]
                outcome = info["outcome"]
                winner = outcome.get("winner") or outcome.get("eliminator") or outcome.get("bowl_out")
                winner = ALIASES.get(winner, winner)
                fmt = FORMATS[info["match_type"]]
                date = info["dates"][0]
                if "ICC World XI" in teams:
                    stats["excluded_world_xi"] += 1
                    continue
                # Prior form includes earlier internationals between Associates.
                if winner:
                    audit["results"].append((date, fmt, teams, winner))
                if any(included_team(team, date) for team in teams):
                    stats["retained"] += 1
                    yield match_id, game, teams, fmt, date, winner


def prior_form(matches, results):
    form = defaultdict(lambda: deque(maxlen=20))
    history = {}
    for date, games in groupby(sorted(results), key=lambda row: row[0]):
        for _, fmt, teams, winner in games:
            for team in teams:
                form[fmt, team].append(int(team == winner))
        history[date] = {k: sum(v) / len(v) if len(v) >= 10 else None for k, v in form.items()}
    dates = sorted(history)
    from bisect import bisect_left

    for m in matches:
        before = bisect_left(dates, m["date"]) - 1
        for team in (m["team1"], m["team2"]):
            yield (
                (m["match_id"], team),
                history[dates[before]].get((m["format"], team)) if before >= 0 else None,
            )


BALL_COLUMNS = [
    "match_id",
    "innings_id",
    "sequence",
    "over",
    "actual_delivery",
    "batter",
    "non_striker",
    "bowler",
    "batter_id",
    "non_striker_id",
    "bowler_id",
    "position",
    "batter_runs",
    "extras",
    "runs",
    "wides",
    "noballs",
    "byes",
    "legbyes",
    "penalty",
    "non_boundary",
    "boundary_runs",
    "legal",
    "wickets",
    "dismissal",
    "player_out",
    "phase",
    "preceding_dots",
]


def flush_balls(output, writer, rows):
    table = pa.Table.from_pydict(dict(zip(BALL_COLUMNS, zip(*rows))))
    if writer is None:
        writer = pq.ParquetWriter(output / "deliveries.parquet", table.schema, compression="zstd")
    writer.write_table(table)
    rows.clear()
    return writer


def process_innings(key, raw, fmt, teams, registry, balls, phases, streaks, recovery):
    match_id, number = key
    batting = ALIASES.get(raw["team"], raw["team"])
    bowling = next(t for t in teams if t != batting)
    super_over = bool(raw.get("super_over"))
    target = raw.get("target", {})
    limit = balls_in(target.get("overs", 1 if super_over else OVERS[fmt]))
    checkpoint = 40 if fmt == "ODI" else 15
    opening = 10 if fmt == "ODI" else 6
    window = 18 if fmt == "ODI" else 12
    order = {}
    by_position = [0, 0, 0]
    phase_stats = defaultdict(Counter)
    dot_stats = defaultdict(Counter)
    recent = deque(maxlen=3)
    collapse = None
    penalty = raw.get("penalty_runs", {})
    runs = penalty.get("pre", 0)
    lost = legal = faced = batter_runs = boundaries = dots = streak = seq = 0
    check_runs = check_wickets = None
    for over in raw["overs"]:
        index = over["over"] + 1
        phase = PHASES[0] if index <= opening else PHASES[1] if index <= checkpoint else PHASES[2]
        for b in over["deliveries"]:
            seq += 1
            batter, partner, bowler = b["batter"], b["non_striker"], b["bowler"]
            # A substitute replacing an injured batter can take the same batting slot.
            for change in b.get("replacements", {}).get("match", []):
                if change["team"] == raw["team"] and change["out"] in order:
                    order[change["in"]] = order.pop(change["out"])
            for name in (batter, partner):
                order.setdefault(name, len(order) + 1)
            pos = order[batter]
            extra, score, wk = b.get("extras", {}), b["runs"], b.get("wickets", [])
            wide, nb = extra.get("wides", 0), extra.get("noballs", 0)
            valid = not (wide or nb)
            bat, total = score["batter"], score["total"]
            non_boundary = score.get("non_boundary", False)
            boundary = bat if bat in (4, 6) and not non_boundary else 0
            outs = sum(w["kind"] != "retired hurt" for w in wk)
            balls.append(
                (
                    match_id,
                    number,
                    seq,
                    index,
                    str(b.get("actual_delivery", "")),
                    batter,
                    partner,
                    bowler,
                    registry.get(batter, ""),
                    registry.get(partner, ""),
                    registry.get(bowler, ""),
                    pos,
                    bat,
                    score["extras"],
                    total,
                    wide,
                    nb,
                    extra.get("byes", 0),
                    extra.get("legbyes", 0),
                    extra.get("penalty", 0),
                    non_boundary,
                    boundary,
                    valid,
                    outs,
                    "|".join(w["kind"] for w in wk),
                    "|".join(w["player_out"] for w in wk),
                    phase,
                    streak,
                )
            )
            runs += total
            lost += outs
            legal += valid
            faced += int(not wide)
            batter_runs += bat
            boundaries += boundary
            by_position[0 if pos <= 3 else 1 if pos <= 7 else 2] += bat
            dot = valid and total == 0
            dots += dot
            p = phase_stats[phase]
            p["runs"] += total
            p["balls"] += valid
            p["wickets"] += outs
            p["dots"] += dot
            if valid:
                s = dot_stats[phase, min(streak, 6)]
                s["balls"] += 1
                s["events"] += int(outs > 0)
            streak = streak + 1 if dot else 0
            if collapse is None and outs:
                recent.extend([legal] * outs)
                if len(recent) == 3 and legal - recent[0] < window:
                    collapse = (legal, runs, lost)
            if collapse and valid and 0 < legal - collapse[0] <= 30 and not super_over:
                recovery.append(
                    (match_id, batting, legal - collapse[0], runs - collapse[1], lost - collapse[2])
                )
        if number == 2 and index == checkpoint and legal == checkpoint * 6:
            check_runs, check_wickets = runs, lost
    runs += penalty.get("post", 0)
    if not super_over:
        for phase, counts in phase_stats.items():
            phases.append(dict(match_id=match_id, team=batting, phase=phase, **counts))
        for (phase, length), counts in dot_stats.items():
            streaks.append(dict(match_id=match_id, team=batting, phase=phase, streak=length, **counts))
    # Independent reconciliation against the source, including illegal deliveries.
    source = [ball for o in raw["overs"] for ball in o["deliveries"]]
    expected = sum(b["runs"]["total"] for b in source) + sum(penalty.values())
    wickets = sum(w["kind"] != "retired hurt" for b in source for w in b.get("wickets", []))
    if (
        runs != expected
        or lost != wickets
        or sum(by_position) != batter_runs
        or runs != batter_runs + sum(b["runs"]["extras"] for b in source) + sum(penalty.values())
    ):
        raise ValueError(f"Source totals differ for {key}")
    return {
        "match_id": match_id,
        "innings_id": number,
        "team": batting,
        "bowling": bowling,
        "super_over": super_over,
        "target": target.get("runs"),
        "scheduled_balls": limit,
        "runs": runs,
        "wickets": lost,
        "balls": legal,
        "faced": faced,
        "batter_runs": batter_runs,
        "boundary_runs": boundaries,
        "dots": dots,
        "top": by_position[0],
        "middle": by_position[1],
        "lower": by_position[2],
        "collapse": bool(collapse),
        "check_runs": check_runs,
        "check_wickets": check_wickets,
        "miscount": bool(raw.get("miscounted_overs")),
    }


def match_row(match_id, info, teams, fmt, date, winner, innings, venues):
    event = info.get("event", {})
    tournament, edition, stage = stage_info(event, date)
    venue_id = info["registry"].get("venues", {}).get(info.get("venue"), "")
    outcome = info["outcome"]
    year = int(date[:4])
    era = year // 5 * 5
    chase = innings[1] if len(innings) >= 2 else {}
    shortened = info["overs"] < OVERS[fmt] or chase.get("scheduled_balls", OVERS[fmt] * 6) < OVERS[fmt] * 6
    standard = bool(
        chase
        and chase["target"] == innings[0]["runs"] + 1
        and not outcome.get("method")
        and info["overs"] == OVERS[fmt]
        and chase["scheduled_balls"] == OVERS[fmt] * 6
        and not any(i["miscount"] for i in innings[:2])
    )
    return {
        "match_id": match_id,
        "date": date,
        "year": year,
        "era": f"{era}–{era + 4}",
        "season": str(info["season"]),
        "format": fmt,
        "raw_format": info["match_type"],
        "team1": teams[0],
        "team2": teams[1],
        "raw_teams": " | ".join(info["teams"]),
        "venue": venues.get(venue_id, info.get("venue")),
        "venue_id": venue_id,
        "raw_venue": info.get("venue"),
        "city": info.get("city"),
        "overs": info["overs"],
        "toss": info.get("toss", {}).get("winner"),
        "decision": info.get("toss", {}).get("decision"),
        "winner": winner,
        "result": outcome.get("result", "win"),
        "method": outcome.get("method"),
        "margin": json.dumps(outcome.get("by", {})),
        "event": event.get("name"),
        "group": str(event.get("group", "")),
        "raw_stage": event.get("stage"),
        "tournament": tournament,
        "edition": edition,
        "stage": stage,
        "shortened": shortened,
        "standard": standard,
        "decided": bool(winner),
        "first_total": innings[0]["runs"] if innings else None,
    }


def team_matches(matches, innings, form):
    first = matches[matches.standard & matches.decided]
    baseline = first.groupby(["format", "era"]).first_total.mean()
    grounds = first.groupby(["format", "era", "venue"]).first_total.agg(["mean", "size"])
    known = grounds[grounds["size"] >= 20]["mean"]
    rows = []
    for m in matches.to_dict("records"):
        key = m["format"], m["era"]
        venue_key = (*key, m["venue"])
        for team, opponent in [(m["team1"], m["team2"]), (m["team2"], m["team1"])]:
            if not included_team(team, m["date"]):
                continue
            rows.append(
                dict(
                    **m,
                    team=team,
                    opponent=opponent,
                    category=category(opponent, m["date"]),
                    opponent_form=form[m["match_id"], opponent],
                    won=m["winner"] == team,
                    benchmark=known.get(venue_key, baseline.get(key)),
                    venue_adjusted=venue_key in known,
                )
            )
    tm = pd.DataFrame(rows)
    normal = innings[~innings.super_over].drop(columns=["super_over"])
    join = ["match_id", "team"]
    tm = tm.merge(normal, on=join, how="left", validate="1:1")
    bowl = normal[["match_id", "bowling", "runs", "balls", "wickets"]].rename(
        columns={"bowling": "team", "runs": "conceded", "balls": "bowled", "wickets": "taken"}
    )
    tm = tm.merge(bowl, on=join, how="left", validate="1:1")
    tm["rr"] = 6 * tm.runs / tm.balls.where(tm.balls > 0)
    checkpoint = tm.format.map({"ODI": 240, "T20I": 90})
    needed = tm.target - tm.check_runs
    valid = tm.standard & tm.decided & (needed > 0) & (tm.check_wickets < 10) & (tm.balls > checkpoint)
    tm["required_rate"] = (6 * needed / (tm.scheduled_balls - checkpoint)).where(valid)
    tm["wickets_left"] = (10 - tm.check_wickets).where(valid)
    return tm


def validate_brackets(matches):
    selected = matches[matches.tournament.ne("")]
    stages = selected.groupby(["edition", "stage"]).size().unstack(fill_value=0)
    stages = stages.reindex(columns=["Group", *KNOCKOUTS, "Qualifier", "Unknown"], fill_value=0)
    stages["complete_bracket"] = (
        (stages["Final"] == 1)
        & (stages["Unknown"] == 0)
        & (stages["Group"] > 0)
        & (stages["Semi-final"] == [0 if e.startswith("Asia Cup") else 2 for e in stages.index])
        & (
            stages["Quarter-final"]
            == [4 if e in ("ODI World Cup 2011", "ODI World Cup 2015") else 0 for e in stages.index]
        )
    )
    matches["complete_bracket"] = matches.edition.isin(stages.index[stages.complete_bracket])
    return stages


def build(output):
    audit = {"results": []}
    venues = load_register("venues.csv")
    people = load_register("people.csv")
    matches, innings, balls, phases, streaks, recovery = [], [], [], [], [], []
    player_ids = set()
    writer = None
    try:
        for match_id, game, teams, fmt, date, winner in read_matches(audit):
            info = game["info"]
            registry = info["registry"]["people"]
            player_ids.update(registry.values())
            parts = [
                process_innings(
                    (match_id, number), raw, fmt, teams, registry, balls, phases, streaks, recovery
                )
                for number, raw in enumerate(game["innings"], 1)
            ]
            innings.extend(parts)
            matches.append(match_row(match_id, info, teams, fmt, date, winner, parts, venues))
            if len(balls) >= 50000:
                writer = flush_balls(output, writer, balls)
        if balls:
            writer = flush_balls(output, writer, balls)
    finally:
        if writer:
            writer.close()
    form = dict(prior_form(matches, audit.pop("results")))
    matches = pd.DataFrame(matches).sort_values(["date", "match_id"])
    innings = pd.DataFrame(innings)
    brackets = validate_brackets(matches)
    brackets.to_csv(output / "editions.csv")
    tm = team_matches(matches, innings, form)
    if not matches.match_id.is_unique or tm.match_id.nunique() != len(matches):
        raise ValueError("Match ID or cohort mismatch")
    if tm.duplicated(["match_id", "team"]).any() or tm.won.sum() > matches.decided.sum():
        raise ValueError("Invalid team results")
    unknown = sorted(tm.loc[~tm.category.isin(["Full Member", "Associate"]), "opponent"].unique())
    if unknown:
        raise ValueError(f"Review membership for {unknown}")
    sizes = tm.groupby("match_id").size()
    if not tm.match_id.map(sizes).eq(tm.category.map({"Full Member": 2, "Associate": 1})).all():
        raise ValueError("Expected one appearance per participating Full Member")
    audit.update(
        matches=len(matches),
        team_matches=len(tm),
        innings=len(innings),
        deliveries=pq.read_metadata(output / "deliveries.parquet").num_rows,
        super_overs=int(innings.super_over.sum()),
        unmatched_registry_ids=len(player_ids - people.keys()),
        missing_venue_ids=int((~matches.venue_id.isin(venues)).sum()),
        missing_event=int(matches.event.isna().sum()),
        missing_city=int(matches.city.isna().sum()),
        missing_target=int((innings.innings_id.eq(2) & innings.target.isna()).sum()),
        unknown_opponents=unknown,
        overs_conflict=int(matches.overs.ne(matches.format.map(OVERS)).sum()),
        revised_method=int(matches.method.notna().sum()),
        shortened=int(matches.shortened.sum()),
        no_winner=int((~matches.decided).sum()),
        missing_stage_in_scope=int((matches.stage == "Unknown").sum()),
        source_reconciliations=len(innings),
    )
    matches.groupby(["format", "year"]).agg(
        matches=("match_id", "size"),
        decided=("decided", "sum"),
        first=("date", "min"),
        last=("date", "max"),
    ).to_csv(output / "coverage.csv")
    tm.groupby(["format", "year", "team"]).agg(
        matches=("match_id", "size"), decided=("decided", "sum"), wins=("won", "sum")
    ).to_csv(output / "team_coverage.csv")
    matches["date"] = pd.to_datetime(matches.date)
    tm["date"] = pd.to_datetime(tm.date)
    for name, df in {
        "matches": matches,
        "innings": innings,
        "team_matches": tm,
        "phases": pd.DataFrame(phases),
        "streaks": pd.DataFrame(streaks),
        "recovery": pd.DataFrame(recovery, columns=["match_id", "team", "ball", "added", "lost"]),
    }.items():
        df.to_parquet(output / f"{name}.parquet", index=False, compression="zstd")
    (output / "audit.json").write_text(json.dumps(audit, indent=2), encoding="utf-8")
    print(json.dumps(audit, indent=2))


if __name__ == "__main__":
    DATA.mkdir(exist_ok=True)
    with TemporaryDirectory(dir=DATA) as tmp:
        build(Path(tmp))
        for path in Path(tmp).iterdir():
            path.replace(DATA / path.name)
