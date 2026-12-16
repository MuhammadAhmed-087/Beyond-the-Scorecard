"""Export the Streamlit dashboard's inputs to a static GitHub Pages site."""

import json
import shutil

from plotly.offline import get_plotlyjs

import charts
import metrics
from reference import KNOCKOUTS, PHASES, ROOT

SITE = ROOT / "docs"
FIELDS = """
match_id date year era format team opponent category venue winner stage tournament edition
complete_bracket opponent_form decided won runs balls batter_runs faced boundary_runs dots
top middle lower rr standard innings_id benchmark collapse required_rate wickets_left conceded bowled
""".split()


def export():
    SITE.mkdir(exist_ok=True)
    rows = metrics.read("team_matches")[FIELDS].reset_index(drop=True)
    rows["date"] = rows.date.dt.strftime("%Y-%m-%d")
    payload = {
        "questions": charts.QUESTIONS,
        "colors": metrics.COLORS,
        "measures": charts.METRICS,
        "knockouts": KNOCKOUTS,
        "phaseNames": PHASES,
        "rateBins": metrics.RR_BINS,
        "wicketBins": metrics.WICKET_BINS,
        "columns": FIELDS,
        "appearances": json.loads(rows.to_json(orient="values", double_precision=15)),
    }
    # Link each phase, recovery and streak record to a single team appearance.
    # Using the row index avoids repeating the match ID and team in every record.
    keys = rows[["match_id", "team"]].reset_index()
    for table in ("phases", "recovery", "streaks"):
        linked = keys.merge(metrics.read(table), on=["match_id", "team"], validate="1:m")
        linked = linked.drop(columns=["match_id", "team"])
        if "phase" in linked:
            linked["phase"] = linked.phase.map(PHASES.index)
        payload[table] = json.loads(linked.to_json(orient="split", index=False))
    (SITE / "data.json").write_text(
        json.dumps(payload, ensure_ascii=False, separators=(",", ":"), allow_nan=False),
        encoding="utf-8",
    )
    (SITE / "plotly.min.js").write_text(get_plotlyjs(), encoding="utf-8", newline="\n")
    (SITE / ".nojekyll").touch()
    for extension in ("pdf", "pptx"):
        source = ROOT / f"Beyond the Scoreboard.{extension}"
        target = SITE / source.name
        if source.exists():
            shutil.copyfile(source, target)
        elif not target.exists():
            raise FileNotFoundError(f"Run publish.py to create {source.name}")
    print(f"Exported {len(rows):,} appearances in {rows.match_id.nunique():,} matches to {SITE}")


if __name__ == "__main__":
    export()
