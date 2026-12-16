"""Run with streamlit run app.py."""

from contextlib import contextmanager

import streamlit as st

import charts as c
import metrics as m
from reference import DATA, KNOCKOUTS, PHASES, ROOT, TEAMS

PAGES = [
    "Global competition",
    "Batting identity",
    "Pressure & recovery",
    "Bowling & tactics",
    "Adaptability & evolution",
    "Tournament performance",
]
st.set_page_config(page_title="Beyond the Scoreboard", page_icon="🏏", layout="wide")
st.html("<style>" + (ROOT / "dashboard.css").read_text(encoding="utf-8") + "</style>")


@st.cache_data
def load_dataset(version):
    return m.read("team_matches")


def reset(year_range):
    defaults = {
        "format": "Both",
        "years": year_range,
        "detail": "ODI",
        "window": "5-year rolling",
        "paired": False,
        "strong": False,
        "stage": "Both",
        "era": "All years",
        "phase": "All",
        "order": "Both innings",
        "phase_metric": "run_rate",
        "approach": "strike",
        "evolution": "boundary",
        "radar": ["Australia", "India", "Pakistan"],
    }
    for key in ("teams", "opponents", "categories", "venues", "cups", "editions"):
        defaults[key] = []
    for key, value in defaults.items():
        if key in st.session_state:
            st.session_state[key] = value


def choose(label, options, key, **kwargs):
    return st.segmented_control(label, options, key=key, default=options[0], required=True, **kwargs)


def filter_rows(full, page):
    with st.sidebar:
        st.markdown('<div class="eyebrow">Match filters</div>', unsafe_allow_html=True)
        fmt = choose("Format", ["Both", "ODI", "T20I"], "format", width="stretch")
        teams = st.multiselect("Team", TEAMS, placeholder="All nine teams", key="teams")
        year_range = int(full.year.min()), int(full.year.max())
        start, end = st.slider("Year", *year_range, year_range, key="years", format="%d")
        opponents = st.multiselect(
            "Opponent", sorted(full.opponent.unique()), placeholder="Any opponent", key="opponents"
        )
        categories = st.multiselect(
            "Opponent category",
            sorted(full.category.unique()),
            placeholder="All categories",
            key="categories",
        )
        grounds = st.multiselect(
            "Venue", sorted(full.venue.dropna().unique()), placeholder="All grounds", key="venues"
        )
        selected = full[full.year.between(start, end)]
        if fmt != "Both":
            selected = selected[selected.format == fmt]
        for column, values in [
            ("team", teams),
            ("opponent", opponents),
            ("category", categories),
            ("venue", grounds),
        ]:
            if values:
                selected = selected[selected[column].isin(values)]
        if page == PAGES[-1]:
            selected = selected[selected.stage.isin(["Group", *KNOCKOUTS])]
            competitions = st.multiselect(
                "Tournament",
                sorted(selected.tournament.unique()),
                placeholder="All tournaments",
                key="cups",
            )
            if competitions:
                selected = selected[selected.tournament.isin(competitions)]
            editions = st.multiselect(
                "Edition", sorted(selected.edition.unique()), placeholder="All editions", key="editions"
            )
            if editions:
                selected = selected[selected.edition.isin(editions)]
        st.button(
            "Reset filters",
            on_click=reset,
            args=(year_range,),
            width="stretch",
            icon=":material/restart_alt:",
        )
        st.caption("Cricsheet · Men’s internationals")
    return selected


def overview(rows, page):
    formats = " & ".join(sorted(rows.format.unique()))
    st.html(
        f'<div class="banner"><div class="pitch"></div><div class="eyebrow">'
        f"Men’s cricket &nbsp; / &nbsp; {formats} &nbsp; / &nbsp; {rows.year.min()}–{rows.year.max()}"
        f"</div><h1>{page}</h1></div>"
    )
    decided = rows[rows.decided]
    rate = f"{100 * decided.won.mean():.1f}%" if len(decided) else "—"
    rr = f"{6 * rows.runs.sum() / rows.balls.sum():.2f}" if rows.balls.sum() else "—"
    values = [
        ("Matches", f"{rows.match_id.nunique():,}"),
        ("Decided", f"{decided.match_id.nunique():,}"),
        ("Team win rate", rate),
        ("Runs per over", rr),
        ("Vs Associates", f"{rows[rows.category.eq('Associate')].match_id.nunique():,}"),
    ]
    st.html(
        '<section class="stats">'
        + "".join(f"<div><span>{label}</span><strong>{value}</strong></div>" for label, value in values)
        + "</section>"
    )


@contextmanager
def panel(number):
    with st.container(border=True, key=f"panel{number}", gap="small"):
        st.html(f'<div class="question"><b>Q{number}</b>{c.QUESTIONS[number]}</div>')
        yield


def plot(fig, key):
    if fig.data:
        st.plotly_chart(
            fig,
            theme=None,
            key=f"figure{key}",
            width="stretch",
            config={
                "displaylogo": False,
                "displayModeBar": "hover",
                "modeBarButtonsToRemove": ["zoom2d", "pan2d", "select2d", "lasso2d"],
            },
        )
    else:
        st.info("No qualifying observations for this chart. Widen the match filters to include more games.")


def detail_format(rows, label="Comparison format"):
    formats = sorted(rows.format.unique())
    if len(formats) > 1:
        fmt = choose(label, formats, "detail")
    else:
        fmt = formats[0]
        st.caption(f"{label} · {fmt}")
    return rows[rows.format == fmt], fmt


def metric_choice(options, key):
    return choose("Measure", options, key, format_func=c.METRICS.get, label_visibility="collapsed")


def competition(rows):
    with panel(1):
        window = choose("Time window", ["5-year rolling", "Annual"], "window", label_visibility="collapsed")
        plot(c.associate_trend(rows, 5 if window == "5-year rolling" else 1), 1)
        summary = m.rates(rows[rows.category.eq("Associate")], ["format"], upset=True)
        if len(summary):
            st.caption(
                "  •  ".join(
                    f"{r.format} · {r.wins} wins in {r.n} decisions ({r.rate:.1f}%)"
                    for r in summary.itertuples()
                )
                + ". Each point uses the available years in its window."
            )
    single, fmt = detail_format(rows, "Format for Q2 and Q3")
    with panel(2):
        st.caption(
            f"{fmt} · Counts beside teams show decided matches. Lines show 95% Wilson intervals. "
            "An asterisk marks fewer than 10 matches."
        )
        plot(c.upset(single), 2)
    with panel(3):
        metric = metric_choice(["strike", "boundary", "dot"], "approach")
        era = st.selectbox("Five-year era", ["All years", *sorted(single.era.unique())], key="era")
        plot(c.opponent(single if era == "All years" else single[single.era == era], metric), 3)
        st.caption(
            f"{fmt} · Membership on the match date. Boundary share uses batter runs. "
            "Dot rate uses legal balls with zero team runs."
        )


def batting(rows, full):
    single, fmt = detail_format(rows)
    with panel(4):
        st.caption(
            f"{fmt} · Further left means more consistent. The dotted lines show the full cohort’s "
            "mean values in this format. Minimum 10 innings."
        )
        plot(c.scatter(single, full[full.format == fmt]), 4)
    with panel(6):
        st.caption(
            f"{fmt} · Batting positions follow first appearance at either end. Shares exclude extras."
        )
        plot(c.dependency(single), 6)


def pressure(rows):
    single, fmt = detail_format(rows, "Format for Q5 and Q8")
    with panel(5):
        window = 18 if fmt == "ODI" else 12
        st.caption(
            f"{fmt} · First loss of three wickets within {window} legal balls. Hover for further "
            "dismissals and the number of innings still in progress."
        )
        plot(c.recovery(single), 5)
        starts = single.collapse.eq(True).sum()
        if starts:
            finished = m.recoveries(single).query("ball == 30").n.sum()
            st.caption(
                f"{starts:,} collapses · {finished:,} innings reached ball 30. "
                "The mean at each point uses only innings that reached that ball."
            )
    with panel(7):
        phase = choose("Innings phase", ["All", *PHASES], "phase", label_visibility="collapsed")
        plot(c.pressure(rows, phase), 7)
        st.caption(
            "Wicket on the next legal delivery. Any scoring ball resets the streak, including wides "
            "and no-balls. Lines at points show 95% Wilson intervals."
        )
    with panel(8):
        checkpoint = 40 if fmt == "ODI" else 15
        st.caption(
            f"{fmt} · Win rate after over {checkpoint} in {single.required_rate.count():,} ongoing chases. "
            "Darker cells indicate more wins. Blank cells have no matches. * Fewer than 10 chases."
        )
        plot(c.chase(single), 8)
        st.caption("Only decided, standard-length games with a consistent target and over count qualify.")


def tactics(rows):
    single, fmt = detail_format(rows)
    with panel(9):
        st.caption(
            f"{fmt} · Bubble area represents decided defenses. Each total is compared with the "
            "five-year format mean at its ground when at least 20 games are available, "
            "otherwise the format and era mean. Minimum 10 defenses."
        )
        plot(c.scatter(single), 9)
    with panel(12):
        metric = metric_choice(["run_rate", "wicket_rate", "dot"], "phase_metric")
        which = choose("Innings", ["Both innings", "First", "Second"], "order")
        plot(c.phases(single, metric, ["Both innings", "First", "Second"].index(which)), 12)
        st.caption(
            "Opening, middle and death overs cover "
            + ("1–10, 11–40 and 41–50 in ODIs." if fmt == "ODI" else "1–6, 7–15 and 16–20 in T20Is.")
        )


def adaptation(rows, full):
    with panel(10):
        profiles = m.profile(rows, full)
        if profiles.empty:
            st.info("Select both formats and include at least 10 decided games per team in each format.")
        else:
            options = sorted(profiles.team.unique())
            defaults = [name for name in ["Australia", "India", "Pakistan"] if name in options] or options[
                :3
            ]
            teams = st.multiselect("Compare teams", options, default=defaults, key="radar")
            plot(c.radar(profiles, teams), 10)
            st.caption(
                "100 marks the full nine-team mean for each format. Higher scores mean faster batting, "
                "fewer runs conceded per over or a higher win rate. Minimum 10 decisions per format."
            )
    with panel(11):
        metric = metric_choice(["boundary", "dot", "run_rate"], "evolution")
        plot(c.evolution(rows, metric), 11)
        st.caption(
            "Annual rates pool the selected teams’ batting innings. Early and partial years can be sparse."
        )


def tournaments(rows, full):
    single, fmt = detail_format(rows)
    paired = st.toggle("Compare only editions where the team played both stages", key="paired")
    strong = st.toggle(
        "Limit to opponents who won at least half their recent games",
        key="strong",
        help="Last 20 decided games in this format before match day. At least 10 required.",
    )
    selected = single[single.opponent_form.ge(0.5)] if strong else single
    summary = m.tournament(selected, paired)
    with panel(13):
        st.caption(
            f"{fmt} · The performance drop index is group win percentage minus knockout win "
            "percentage. Positive values mean fewer wins in knockouts. * Fewer than 10 decisions in either stage."
        )
        plot(c.dumbbell(summary), 13)
        if not summary.empty:
            scores = summary[["team", "Group", "Group n", "Knockout", "Knockout n", "Drop"]].copy()
            scores.columns = ["Team", "Group %", "Group games", "Knockout %", "Knockout games", "Drop (pp)"]
            st.dataframe(scores.round(1), hide_index=True)
        st.subheader("Stage conversion")
        stage = choose("Stage", ["Both", "Semi-final", "Final"], "stage")
        subset = summary.copy()
        if stage != "Both":
            subset["Final" if stage == "Semi-final" else "Semi-final"] = float("nan")
        plot(c.conversion(subset), "13b")
        st.caption("Labels show wins / decided matches. A missing bar means no decisions in that stage.")
        st.subheader("Knockout qualification")
        # Use whole editions for each selected entrant, even under venue or opponent filters.
        entries = single[["team", "edition"]].drop_duplicates()
        qualification = m.qualification(full.merge(entries, on=["team", "edition"]))
        st.caption(
            "Entire editions for selected team entries, including group exits. "
            "Only editions with complete knockout records qualify. The 2024 T20 World Cup lacks one semi-final."
        )
        if not qualification.empty:
            q = qualification[["team", "entered", "reached", "rate", "low", "high"]].round(1)
            q.columns = ["Team", "Entered", "Reached", "Rate %", "95% low", "95% high"]
            st.dataframe(q, hide_index=True)
        else:
            st.info("No complete knockout bracket for this selection.")


def main():
    dataset = DATA / "team_matches.parquet"
    if not dataset.exists():
        st.info("Build the Cricsheet tables with python build.py before opening this dashboard.")
        st.stop()
    full = load_dataset(dataset.stat().st_mtime_ns)
    with st.sidebar:
        st.html('<div class="brand"><span class="ball"></span>Beyond the<br>Scoreboard</div>')
        st.markdown('<div class="eyebrow">Analysis</div>', unsafe_allow_html=True)
        page = st.radio("Analysis", PAGES, label_visibility="collapsed", key="page")
        st.divider()
    rows = filter_rows(full, page)
    if rows.empty:
        st.info(
            "No matches meet all filters. Use Reset filters in the sidebar to restore the full selection."
        )
        return
    overview(rows, page)
    if page == PAGES[0]:
        competition(rows)
    elif page == PAGES[1]:
        batting(rows, full)
    elif page == PAGES[2]:
        pressure(rows)
    elif page == PAGES[3]:
        tactics(rows)
    elif page == PAGES[4]:
        adaptation(rows, full)
    else:
        tournaments(rows, full)
    with st.expander("Coverage and calculations"):
        st.write(
            f"{len(rows):,} team appearances in {rows.match_id.nunique():,} unique fixtures. "
            f"The selected teams won {rows.won.sum():,} of {rows.decided.sum():,} decided appearances. "
            "When two selected teams meet, each has its own result. Runs per over pool all legal balls."
        )
        st.write(
            "Tie-break winners count. Unresolved ties and no-results stay in coverage. "
            "Super overs are separate. Samples under 10 warrant caution. These comparisons are descriptive."
        )
        st.write(
            "The supplied archives omit some matches, including games involving Afghanistan. "
            "Ireland counts as a Full Member from 22 June 2017. ICC World XI is outside the member categories."
        )
        st.markdown(
            "Data from [Cricsheet](https://cricsheet.org/downloads/) under "
            "[ODC Attribution](https://opendatacommons.org/licenses/by/1-0/)."
        )
        fields = [
            "match_id",
            "date",
            "format",
            "team",
            "opponent",
            "category",
            "venue",
            "winner",
            "stage",
            "edition",
        ]
        st.download_button(
            "Download selected team appearances",
            rows[fields].to_csv(index=False),
            "team_appearances.csv",
            "text/csv",
        )


if __name__ == "__main__":
    main()
