"""Shared calculations for the dashboard, analytical report and slides."""

import numpy as np
import pandas as pd

from reference import DATA, KNOCKOUTS, PHASES

COLORS = {
    "ODI": "#00796d",
    "T20I": "#d35830",
    "Win": "#00796d",
    "Loss": "#d35830",
    "Focus nine": "#254e71",
    "Other Full Member": "#0d9488",
    "Associate": "#db702e",
    "Australia": "#b87500",
    "Bangladesh": "#00865e",
    "England": "#cb3547",
    "India": "#1567cd",
    "New Zealand": "#273443",
    "Pakistan": "#498522",
    "South Africa": "#007b8a",
    "Sri Lanka": "#7052b8",
    "West Indies": "#9d3a76",
}
BATTING = ["runs", "balls", "batter_runs", "boundary_runs", "dots", "faced"]
RR_BINS = ["<4", "4–<6", "6–<8", "8–<10", "10–<12", "12–<14", "14+"]
WICKET_BINS = ["1–2", "3–4", "5–6", "7–8", "9–10"]


def read(name):
    return pd.read_parquet(DATA / f"{name}.parquet")


def linked(rows, table):
    return rows[["match_id", "team", "format", "won", "decided", "innings_id"]].merge(
        read(table), on=["match_id", "team"], validate="1:m"
    )


def percent(a, b):
    return a * 100 / b.where(b.gt(0))


def interval(table, wins, total):
    n = table[total].replace(0, np.nan)
    p = table[wins] / n
    z = 1.96
    centre = (p + z**2 / (2 * n)) / (1 + z**2 / n)
    radius = z * np.sqrt((p * (1 - p) + z**2 / (4 * n)) / n) / (1 + z**2 / n)
    table["rate"] = 100 * p
    table["low"] = 100 * (centre - radius).clip(lower=0)
    table["high"] = 100 * (centre + radius).clip(upper=1)
    table["sample"] = np.where(n < 10, "Small sample", "")
    return table


def rates(rows, by, upset=False):
    d = rows[rows.decided]
    out = d.groupby(by, observed=True).agg(n=("won", "size"), wins=("won", "sum")).reset_index()
    if upset:
        out["wins"] = out.n - out.wins
    return interval(out, "wins", "n")


def scoring(rows, by):
    g = rows[rows.balls > 0].groupby(by, observed=True)
    out = g[BATTING].sum()
    out["n"] = g.size()
    out["strike"] = percent(out.batter_runs, out.faced)
    out["boundary"] = percent(out.boundary_runs, out.batter_runs)
    out["dot"] = percent(out.dots, out.balls)
    out["run_rate"] = out.runs * 6 / out.balls
    return out.reset_index()


def identity(rows):
    g = rows[rows.balls > 0].groupby("team")
    out = g.rr.agg(["size", "mean", "std"]).rename(columns={"size": "n"})
    out["boundary"] = percent(g.boundary_runs.sum(), g.batter_runs.sum())
    return out[out.n >= 10].reset_index()


def dependency(rows):
    d = rows[rows.decided & (rows.batter_runs > 0)].copy()
    d["outcome"] = np.where(d.won, "Win", "Loss")
    g = d.groupby(["team", "outcome"])
    out = g[["top", "middle", "lower", "batter_runs"]].sum()
    out["n"] = g.size()
    for position in ("top", "middle", "lower"):
        out[position] = percent(out[position], out.batter_runs)
    return out.reset_index().sort_values(["team", "outcome"], ascending=[True, False])


def recoveries(rows):
    counts = rows[rows.collapse.eq(True)].groupby("team").size()
    g = linked(rows, "recovery").groupby(["team", "ball"])
    out = g.agg(added=("added", "mean"), lost=("lost", "mean"), n=("added", "size")).reset_index()
    out["starts"] = out.team.map(counts)
    return out


def pressure(rows, phase="All"):
    d = linked(rows, "streaks")
    if phase != "All":
        d = d[d.phase == phase]
    out = d.groupby(["format", "streak"])[["balls", "events"]].sum().reset_index()
    return interval(out, "events", "balls")


def chase(rows):
    d = rows[rows.required_rate.notna()].copy()
    d["needed"] = pd.cut(
        d.required_rate, [-np.inf, 4, 6, 8, 10, 12, 14, np.inf], labels=RR_BINS, right=False
    )
    d["remaining"] = pd.cut(d.wickets_left, [0, 2, 4, 6, 8, 10], labels=WICKET_BINS)
    return rates(d, ["remaining", "needed"])


def defense(rows):
    d = rows[rows.standard & rows.decided & rows.innings_id.eq(1) & (rows.runs < rows.benchmark)].copy()
    d["gap"] = d.runs - d.benchmark
    out = rates(d, ["team"])
    out["gap"] = out.team.map(d.groupby("team").gap.mean())
    return out[out.n >= 10]


def profile(rows, full):
    def measures(d):
        g = d.groupby(["format", "team"])
        t = g[["runs", "balls", "conceded", "bowled", "won", "decided"]].sum()
        t["Batting"] = 6 * t.runs / t.balls
        t["Bowling"] = 6 * t.conceded / t.bowled
        t["Wins"] = percent(t.won, t.decided)
        return t

    selected = measures(rows)
    reference = measures(full).groupby(level="format").mean()
    for metric in ("Batting", "Bowling", "Wins"):
        ratio = (
            selected[metric] / selected.index.get_level_values("format").map(reference[metric]).to_numpy()
        )
        selected[metric + " index"] = 100 / ratio if metric == "Bowling" else 100 * ratio
    eligible = selected[selected.decided >= 10].reset_index()
    return eligible[eligible.groupby("team").team.transform("size") == 2]


def phase_summary(rows, innings=0):
    d = linked(rows[rows.decided], "phases")
    if innings:
        d = d[d.innings_id == innings]
    d["outcome"] = np.where(d.won, "Win", "Loss")
    d["phase"] = pd.Categorical(d.phase, categories=PHASES, ordered=True)
    g = d.groupby(["phase", "outcome"], observed=True)
    out = g[["runs", "balls", "dots", "wickets"]].sum()
    out["n"] = g.size()
    out["run_rate"] = 6 * out.runs / out.balls
    out["dot"] = percent(out.dots, out.balls)
    out["wicket_rate"] = percent(out.wickets, out.balls)
    return out.reset_index()


def tournament(rows, paired=False):
    d = rows[rows.stage.isin(["Group", *KNOCKOUTS])].copy()
    d["group_game"] = d.stage.eq("Group")
    d["knockout"] = ~d.group_game
    if paired:
        pairs = d[d.decided].groupby(["team", "edition"]).group_game.nunique()
        d = d.merge(pairs[pairs == 2].reset_index()[["team", "edition"]], on=["team", "edition"])
    out = pd.DataFrame(index=sorted(d.team.unique()))
    for label, mask in [
        ("Group", d.group_game),
        ("Knockout", d.knockout),
        ("Semi-final", d.stage.eq("Semi-final")),
        ("Final", d.stage.eq("Final")),
    ]:
        values = rates(d[mask], ["team"]).set_index("team")
        out[label] = values.rate
        out[label + " n"] = values.n.reindex(out.index, fill_value=0)
        out[label + " wins"] = values.wins.reindex(out.index, fill_value=0)
        out[label + " low"] = values.low
        out[label + " high"] = values.high
    out["Drop"] = out.Group - out.Knockout
    out["Small sample"] = (out["Group n"] < 10) | (out["Knockout n"] < 10)
    out = out.rename_axis("team").reset_index()
    # Keep small samples visible, in alphabetical order after the eligible teams.
    return out.sort_values(
        "Drop", key=lambda x: x.mask(out["Small sample"]), ascending=False, kind="stable"
    )


def qualification(rows):
    d = rows[rows.complete_bracket & rows.stage.isin(["Group", *KNOCKOUTS])]
    entry = d.assign(reached=d.stage.isin(KNOCKOUTS)).groupby(["team", "edition"]).reached.max()
    out = (
        entry.groupby(level="team")
        .agg(["size", "sum"])
        .rename(columns={"size": "entered", "sum": "reached"})
    )
    return interval(out.reset_index(), "reached", "entered")
