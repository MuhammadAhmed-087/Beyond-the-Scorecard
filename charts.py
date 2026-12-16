"""Plotly figures shared between the interactive and printable editions."""

import numpy as np
import pandas as pd
import plotly.graph_objects as go

import metrics as m
from metrics import COLORS, RR_BINS, WICKET_BINS

TEAL, CORAL, NAVY = "#00796d", "#ce532d", "#203f5d"
GRID = "#e4ebed"
METRICS = {
    "strike": "Batting strike rate",
    "dot": "Dot balls (%)",
    "boundary": "Boundary runs (%)",
    "run_rate": "Runs per over",
    "wicket_rate": "Wickets per 100 legal balls",
}
QUESTIONS = {
    1: "Are Associate teams closing the gap?",
    2: "Who loses most often to Associates?",
    3: "How does batting change with the opponent?",
    4: "Which teams combine pace with consistency?",
    5: "How quickly do teams recover after a collapse?",
    6: "Who relies most on the top three?",
    7: "Do wickets follow a string of dot balls?",
    8: "Which chases are still within reach?",
    9: "Who can defend a below-average total?",
    10: "Which teams adapt across formats?",
    11: "Is ODI batting becoming more like T20I batting?",
    12: "Where do winners pull ahead?",
    13: "Does group success carry into the knockouts?",
}


def canvas(x="", y="", height=340, percent=False):
    fig = go.Figure()
    fig.update_layout(
        template="plotly_white",
        height=height,
        margin={"l": 10, "r": 22, "b": 10, "t": 16},
        paper_bgcolor="white",
        plot_bgcolor="white",
        font={"family": "Arial", "size": 13, "color": NAVY},
        hoverlabel={"bgcolor": "#132e42", "font_color": "white", "font_size": 13},
        legend={"orientation": "h", "y": 1.015, "yanchor": "bottom", "x": 0, "font_size": 13},
        bargap=0.28,
        bargroupgap=0.06,
        hovermode="closest",
        dragmode=False,
    )
    fig.update_xaxes(title_text=x, showgrid=False, automargin=True, fixedrange=True, zeroline=False)
    fig.update_yaxes(
        title_text=y,
        gridcolor=GRID,
        automargin=True,
        fixedrange=True,
        ticksuffix="%" if percent else "",
        zeroline=False,
    )
    return fig


def data(d, *fields):
    return d[list(fields)].to_numpy(dtype=object)


def error(d):
    return {
        "type": "data",
        "array": (d.high - d.rate).clip(lower=0),
        "arrayminus": (d.rate - d.low).clip(lower=0),
        "symmetric": False,
        "thickness": 1.3,
        "width": 3,
    }


def line(fig, d, name, x, y, custom, hover, uncertainty=False):
    fig.add_scatter(
        name=name,
        x=d[x],
        y=d[y],
        mode="lines+markers",
        line={"color": COLORS[name], "width": 3},
        marker={"size": 7},
        customdata=custom,
        error_y=error(d) if uncertainty else None,
        hovertemplate="<b>" + name + "</b> · " + hover + "<extra></extra>",
    )


def associate_trend(rows, window=5):
    d = rows[(rows.category == "Associate") & rows.decided]
    fig = canvas("Year" if window == 1 else "Window ending in", "Associate win rate", 320, True)
    for fmt, sub in d.groupby("format"):
        annual = m.rates(sub, ["year"], upset=True).set_index("year")[["n", "wins"]]
        series = annual.reindex(range(sub.year.min(), sub.year.max() + 1), fill_value=0)
        series = series.rolling(window, min_periods=1).sum().reset_index()
        series = m.interval(series, "wins", "n")
        series["start"] = (series.year - window + 1).clip(lower=rows.year.min())
        line(
            fig,
            series,
            fmt,
            "year",
            "rate",
            data(series, "wins", "n", "low", "high", "sample", "start"),
            "%{customdata[5]}–%{x}<br>%{y:.1f}% · %{customdata[0]} wins in %{customdata[1]} decisions"
            "<br>95% interval %{customdata[2]:.1f}–%{customdata[3]:.1f}%<br>%{customdata[4]}",
        )
    fig.update_yaxes(rangemode="tozero")
    fig.update_xaxes(tickformat="d", dtick=2 if rows.year.nunique() > 14 else 1)
    return fig


def upset(rows):
    d = m.rates(rows[rows.category == "Associate"], ["team"], upset=True)
    fig = canvas("Loss rate against Associates", height=410)
    if d.empty:
        return fig
    d["sort"] = d.rate.where(d.n >= 10)
    d = d.sort_values(["sort", "team"], ascending=[False, True])
    fig.add_bar(
        y=[f"{r.team}  ·  {r.n}{'*' if r.n < 10 else ''}" for r in d.itertuples()],
        x=d.rate,
        orientation="h",
        marker_color=[COLORS[t] for t in d.team],
        error_x=error(d),
        customdata=data(d, "wins", "n", "low", "high", "sample"),
        hovertemplate="%{y}<br>%{customdata[0]} losses in %{customdata[1]} · %{x:.1f}%"
        "<br>95% interval %{customdata[2]:.1f}–%{customdata[3]:.1f}%<br>%{customdata[4]}<extra></extra>",
    )
    fig.update_yaxes(autorange="reversed", showgrid=False)
    fig.update_xaxes(range=[0, min(103, d.high.max() + 6)], ticksuffix="%", showgrid=True, gridcolor=GRID)
    return fig


def opponent(rows, metric):
    d = m.scoring(rows, ["team", "category"])
    fig = canvas("", METRICS[metric], 370)
    for cat in ("Focus nine", "Other Full Member", "Associate"):
        sub = d[d.category == cat]
        if not sub.empty:
            fig.add_bar(
                name=cat,
                x=sub.team,
                y=sub[metric],
                marker_color=COLORS[cat],
                customdata=data(sub, "n", "faced", "balls", "batter_runs"),
                hovertemplate="<b>%{x}</b> vs " + cat + "<br>%{y:.2f} · %{customdata[0]} innings"
                "<br>%{customdata[1]:,} balls faced · %{customdata[2]:,} legal"
                "<br>%{customdata[3]:,} batter runs<extra></extra>",
            )
    return fig


def scatter(rows, reference=None):
    defense = reference is None
    d = m.defense(rows) if defense else m.identity(rows)
    if defense:
        fig = canvas("Mean runs relative to benchmark", "Successful defenses", 420, True)
        fig.update_yaxes(rangemode="tozero")
    else:
        fig = canvas("Run rate variability (standard deviation)", "Mean innings run rate", 425)
        ref = m.identity(reference)
        if not ref.empty:
            fig.add_vline(x=ref["std"].mean(), line_color="#849ba8", line_dash="dot")
            fig.add_hline(y=ref["mean"].mean(), line_color="#849ba8", line_dash="dot")
    for r in d.to_dict("records"):
        team = r["team"]
        if defense:
            x, y = r["gap"], r["rate"]
            tip = (
                f"{r['wins']} wins in {r['n']} defenses · {y:.1f}%"
                f"<br>95% interval {r['low']:.1f}–{r['high']:.1f}%<br>{x:.1f} runs vs benchmark"
            )
        else:
            x, y = r["std"], r["mean"]
            tip = (
                f"{r['n']} innings · {r['boundary']:.1f}% boundary share"
                f"<br>Mean {y:.2f} · Standard deviation {x:.2f}"
            )
        fig.add_scatter(
            name=team,
            x=[x],
            y=[y],
            mode="markers",
            showlegend=True,
            marker={
                "size": 4 * np.sqrt(r["n"]) if defense else 16,
                "color": COLORS[team],
                "opacity": 0.86,
                "line": {"width": 1, "color": "white"},
            },
            hovertemplate="<b>" + team + "</b><br>" + tip + "<extra></extra>",
        )
    fig.update_layout(legend_itemsizing="constant")
    return fig


def recovery(rows):
    fig = canvas("Legal balls since the third wicket", "Mean runs added", 405)
    for team, sub in m.recoveries(rows).groupby("team"):
        line(
            fig,
            sub,
            team,
            "ball",
            "added",
            data(sub, "lost", "n", "starts"),
            "ball %{x}<br>%{y:.1f} runs · %{customdata[0]:.2f} more wickets lost"
            "<br>%{customdata[1]} of %{customdata[2]} innings still observed",
        )
    fig.update_traces(marker_size=4, line_width=2.4)
    return fig


def dependency(rows):
    d = m.dependency(rows)
    fig = canvas("Share of batter runs", height=max(300, len(d) * 28 + 100))
    if d.empty:
        return fig
    for col, label, color in [
        ("top", "Top 3", NAVY),
        ("middle", "4–7", TEAL),
        ("lower", "8–11", "#e58a4e"),
    ]:
        fig.add_bar(
            y=d.team + " · " + d.outcome,
            x=d[col],
            name=label,
            orientation="h",
            marker_color=color,
            texttemplate="%{x:.0f}%",
            textposition="inside",
            customdata=data(d, "n", "batter_runs"),
            hovertemplate="%{y}<br>" + label + " · %{x:.1f}%<br>%{customdata[0]} innings · "
            "%{customdata[1]:,} batter runs<extra></extra>",
        )
    fig.update_layout(barmode="stack", uniformtext={"minsize": 10, "mode": "hide"})
    fig.update_xaxes(range=[0, 100], ticksuffix="%")
    fig.update_yaxes(autorange="reversed", showgrid=False)
    return fig


def pressure(rows, phase):
    fig = canvas("Consecutive dots before delivery", "Wicket probability", 355, True)
    for fmt, sub in m.pressure(rows, phase).groupby("format"):
        line(
            fig,
            sub,
            fmt,
            "streak",
            "rate",
            data(sub, "events", "balls", "sample", "low", "high"),
            "%{y:.2f}%<br>%{customdata[0]:,} wicket balls in %{customdata[1]:,} legal balls"
            "<br>95% interval %{customdata[3]:.2f}–%{customdata[4]:.2f}%<br>%{customdata[2]}",
            True,
        )
    fig.update_xaxes(tickvals=list(range(7)), ticktext=["0", "1", "2", "3", "4", "5", "6+"])
    fig.update_yaxes(rangemode="tozero")
    return fig


def chase(rows):
    d = m.chase(rows)
    fig = canvas("Required runs per over", "Wickets remaining", 375)
    if d.empty:
        return fig

    def grid(column):
        return (
            d.pivot(index="remaining", columns="needed", values=column)
            .reindex(index=WICKET_BINS, columns=RR_BINS)
            .to_numpy()
        )

    labels = [
        [f"{v:.0f}%{'*' if count < 10 else ''}" if pd.notna(v) else "" for v, count in zip(rate, n)]
        for rate, n in zip(grid("rate"), grid("n"))
    ]
    fig.add_heatmap(
        x=RR_BINS,
        y=WICKET_BINS,
        z=grid("rate"),
        zmin=0,
        zmax=100,
        xgap=3,
        ygap=3,
        colorscale=["#edf3f5", "#99d8cc", "#36a294", "#006452", "#003e37"],
        text=labels,
        texttemplate="%{text}",
        hoverongaps=False,
        showscale=False,
        customdata=np.dstack([grid(c) for c in ("wins", "n", "low", "high")]),
        hovertemplate="%{x} required · %{y} wickets left<br>%{customdata[0]} wins in "
        "%{customdata[1]} · %{z:.1f}%<br>95% interval %{customdata[2]:.1f}–%{customdata[3]:.1f}%<extra></extra>",
    )
    return fig


def radar(profiles, teams):
    fig = canvas(height=465)
    axes = [f"{fmt} {stat.lower()}" for fmt in ("ODI", "T20I") for stat in ("Batting", "Bowling", "Wins")]
    values = profiles[profiles.team.isin(teams)]
    if values.empty:
        return fig
    for team, group in values.groupby("team"):
        stats, details = [], []
        for _, row in group.sort_values("format").iterrows():
            for metric in ("Batting", "Bowling", "Wins"):
                stats.append(row[metric + " index"])
                details.append([row[metric], row.decided, row.balls, row.bowled])
        fig.add_scatterpolar(
            name=team,
            theta=axes + axes[:1],
            r=stats + stats[:1],
            line_color=COLORS[team],
            mode="lines+markers",
            customdata=details + details[:1],
            hovertemplate="<b>" + team + "</b> · %{theta}<br>Index %{r:.1f} · raw %{customdata[0]:.2f}"
            "<br>%{customdata[1]} decisions · %{customdata[2]:,} legal balls batted"
            "<br>%{customdata[3]:,} bowled<extra></extra>",
        )
    fig.add_scatterpolar(
        name="Cohort mean",
        theta=axes + axes[:1],
        r=[100] * 7,
        line_dash="dot",
        line_color="#6c8190",
        mode="lines",
        hoverinfo="skip",
    )
    fig.update_layout(
        polar={
            "bgcolor": "white",
            "radialaxis": {"gridcolor": GRID, "rangemode": "tozero", "angle": 90},
            "angularaxis": {"gridcolor": GRID, "direction": "clockwise"},
        },
        margin={"t": 50, "l": 70, "r": 70, "b": 36},
        legend_y=1.1,
    )
    return fig


def evolution(rows, metric):
    fig = canvas("Year", METRICS[metric], 350)
    for fmt, sub in m.scoring(rows, ["format", "year"]).groupby("format"):
        line(
            fig,
            sub,
            fmt,
            "year",
            metric,
            data(sub, "n", "balls", "batter_runs"),
            "%{x} · %{y:.2f}<br>%{customdata[0]} innings · %{customdata[1]:,} legal balls"
            "<br>%{customdata[2]:,} batter runs",
        )
    fig.update_xaxes(tickformat="d", dtick=2 if rows.year.nunique() > 14 else 1)
    return fig


def phases(rows, metric, innings):
    fig = canvas("", METRICS[metric], 330)
    for outcome, sub in m.phase_summary(rows, innings).groupby("outcome", sort=False):
        fig.add_bar(
            x=sub.phase,
            y=sub[metric],
            name=outcome,
            marker_color=COLORS[outcome],
            texttemplate="%{y:.2f}",
            textposition="auto",
            customdata=data(sub, "n", "balls"),
            hovertemplate=outcome + " · %{x}<br>%{y:.2f} · %{customdata[0]:,} innings"
            "<br>%{customdata[1]:,} legal balls<extra></extra>",
        )
    return fig


def dumbbell(summary):
    d = summary.dropna(subset=["Group", "Knockout"], how="all").copy()
    fig = canvas("Win rate", height=max(260, len(d) * 39 + 95))
    if d.empty:
        return fig
    d["label"] = d.team + np.where(d["Small sample"], " *", "")
    for _, r in d.dropna(subset=["Drop"]).iterrows():
        fig.add_scatter(
            x=[r.Group, r.Knockout],
            y=[r.label, r.label],
            mode="lines",
            line_color="#b5c8cf",
            line_width=4,
            showlegend=False,
            hoverinfo="skip",
        )
    for stage, color, symbol in [("Group", TEAL, "circle"), ("Knockout", CORAL, "diamond")]:
        sub = d[d[stage].notna()]
        if sub.empty:
            continue
        fig.add_scatter(
            x=sub[stage],
            y=sub.label,
            name=stage,
            mode="markers",
            marker={"color": color, "symbol": symbol, "size": 15 if stage == "Group" else 11},
            customdata=data(sub, stage + " wins", stage + " n", stage + " low", stage + " high", "Drop"),
            hovertemplate="%{y} · " + stage + "<br>%{customdata[0]}/%{customdata[1]} wins · %{x:.1f}%"
            "<br>95% interval %{customdata[2]:.1f}–%{customdata[3]:.1f}%"
            "<br>Drop %{customdata[4]:+.1f} pp<extra></extra>",
        )
    fig.update_yaxes(categoryorder="array", categoryarray=d.label.tolist(), autorange="reversed")
    fig.update_xaxes(range=[-3, 103], ticksuffix="%", showgrid=True, gridcolor=GRID)
    return fig


def conversion(summary):
    fig = canvas("", "Win rate", 340, True)
    for stage, color in [("Semi-final", NAVY), ("Final", TEAL)]:
        d = summary[summary[stage].notna()]
        if d.empty:
            continue
        fig.add_bar(
            x=d.team,
            y=d[stage],
            name=stage,
            marker_color=color,
            text=[f"{w}/{n}" for w, n in zip(d[stage + " wins"], d[stage + " n"])],
            textposition="outside",
            cliponaxis=False,
            customdata=data(d, stage + " wins", stage + " n", stage + " low", stage + " high"),
            hovertemplate="%{x} · " + stage + "<br>%{customdata[0]}/%{customdata[1]} wins · %{y:.1f}%"
            "<br>95% interval %{customdata[2]:.1f}–%{customdata[3]:.1f}%<extra></extra>",
        )
    fig.update_yaxes(range=[0, 116], dtick=25)
    return fig
