"""Compare the GitHub Pages charts with the Python calculations in a real browser."""

import csv
import sys
from functools import partial
from http.server import SimpleHTTPRequestHandler, ThreadingHTTPServer
from math import isclose
from pathlib import Path
from threading import Thread

from playwright.sync_api import Error, sync_playwright

import metrics as m
from reference import KNOCKOUTS, ROOT, TEAMS


def verify(page, url):
    errors = []
    page.on("pageerror", lambda error: errors.append(str(error)))
    page.on("console", lambda msg: errors.append(msg.text) if msg.type == "error" else None)
    page.set_default_timeout(12000)
    page.goto(url, wait_until="load", timeout=90000)
    if page.locator("#status").is_visible():
        print(page.locator("#status").inner_text(), errors)
    assert page.locator(".cards a").count() == 6
    page.get_by_role("link", name="Explore the dashboard").click()
    page.locator("#q1 .js-plotly-plot").wait_for()
    full = m.read("team_matches")
    assert set(full.team) == set(TEAMS)
    assert set(full.category) == {"Full Member", "Associate"}
    assert full[full.team.eq("Ireland")].date.ge("2017-06-22").all()
    ireland = full[full.opponent.eq("Ireland")]
    assert ireland.category.eq("Associate").eq(ireland.date.lt("2017-06-22")).all()
    assert not full.duplicated(["match_id", "team"]).any()
    assert full.groupby("match_id").team.transform("size").eq(
        full.category.map({"Full Member": 2, "Associate": 1})
    ).all()
    odi = full[full.format == "ODI"]
    t20 = full[full.format == "T20I"]

    def chart(q, index=0):
        return page.locator(f"#q{q} .chart").nth(index).evaluate("el => el.data")

    def go(slug, q):
        page.locator(f'nav a[href="#{slug}"]').click()
        page.locator(f"#q{q} .js-plotly-plot").first.wait_for()
        assert not errors, errors

    def check(actual, expected):
        assert isclose(actual, expected, abs_tol=1e-8), (actual, expected)

    def check_format_scroll(group, fmt):
        before = page.evaluate("window.scrollY")
        assert before > 0
        group.get_by_text(fmt, exact=True).click()
        after = page.evaluate("window.scrollY")
        assert after == before, (page.url, fmt, before, after)

    assert page.locator("#stats strong").first.inner_text() == f"{full.match_id.nunique():,}"
    values = chart(1)[0]
    associates = odi[odi.category.eq("Associate")]
    recent = associates[associates.year > max(values["x"]) - 5]
    check(values["y"][-1], m.rates(recent, ["format"], upset=True).rate.iloc[0])
    comparison = page.get_by_role("group", name="Comparison format")
    comparison.evaluate("el => el.scrollIntoView({block: 'center'})")
    for fmt, sample in [("T20I", t20), ("ODI", odi)]:
        check_format_scroll(comparison, fmt)
        losses = m.rates(sample[sample.category.eq("Associate")], ["team"], upset=True)
        losses = losses.sort_values(["rate", "team"], ascending=[False, True])
        bars = chart(2)[0]
        assert [label.split(" · ")[0] for label in bars["y"]] == losses.team.tolist()
        for rate, expected in zip(bars["x"], losses.rate, strict=True):
            check(rate, expected)
        grouped = m.scoring(sample[sample.balls > 0], ["team", "category"]).set_index(["team", "category"])
        bars = chart(3)
        assert [bar["name"] for bar in bars] == ["Full Members", "Associates"]
        for bar, category in zip(bars, ["Full Member", "Associate"]):
            assert set(bar["x"]) == set(TEAMS)
            for team, value in zip(bar["x"], bar["y"], strict=True):
                check(value, grouped.loc[(team, category), "strike"])
    print("Competition passed")

    go("batting", 4)
    identity = m.identity(odi).set_index("team")
    for point in chart(4):
        check(point["x"][0], identity.loc[point["name"], "std"])
        check(point["y"][0], identity.loc[point["name"], "mean"])
    for fmt, sample in [("T20I", t20), ("ODI", odi)]:
        comparison.get_by_text(fmt, exact=True).click()
        shares = m.dependency(sample).set_index("team")
        wins = sample[sample.winner.eq(sample.team)].groupby("team")
        top_share = wins.top.sum() / wins.batter_runs.sum()
        order = sorted(TEAMS, key=lambda team: (-top_share[team], team))
        assert shares.index.tolist() == order
        for bar, position in zip(chart(5), ["top", "middle", "lower"], strict=True):
            assert bar["y"] == order
            expected = 100 * wins[position].sum() / wins.batter_runs.sum()
            for team, value in zip(bar["y"], bar["x"], strict=True):
                check(value, expected[team])
                check(shares.loc[team, position], expected[team])
    print("Batting passed")

    go("pressure", 6)
    pressure = m.pressure(full).set_index(["format", "streak"])
    for line in chart(6):
        for streak, value in zip(line["x"], line["y"]):
            check(value, pressure.loc[(line["name"], streak), "rate"])
    chases = m.chase(odi).set_index(["remaining", "needed"])
    grid = chart(7)[0]
    for i, wickets in enumerate(grid["y"]):
        for j, rate in enumerate(grid["x"]):
            if (wickets, rate) in chases.index:
                check(grid["z"][i][j], chases.loc[(wickets, rate), "rate"])
            else:
                assert grid["z"][i][j] is None
    print("Pressure passed")

    go("bowling", 8)
    defenses = m.defense(odi).set_index("team")
    for point in chart(8):
        check(point["x"][0], defenses.loc[point["name"], "gap"])
        check(point["y"][0], defenses.loc[point["name"], "rate"])
    page.evaluate("window.scrollTo(0, 200)")
    check_format_scroll(page.get_by_role("group", name="Comparison format"), "T20I")
    phases = m.phase_summary(t20).set_index(["phase", "outcome"])
    for bar in chart(9):
        for phase, value in zip(bar["x"], bar["y"]):
            check(value, phases.loc[(phase, bar["name"]), "run_rate"])
    print("Bowling passed")

    go("adaptation", 10)
    profiles = m.profile(full, full).set_index(["team", "format"])
    page.locator("#q10 summary").click()
    for team in ["Ireland", "Zimbabwe"]:
        page.locator("#q10").get_by_label(team, exact=True).check()
    grid = chart(10)[0]
    assert {"Ireland · ODI", "Zimbabwe · T20I"}.issubset(grid["y"])
    for label, scores in zip(grid["y"], grid["z"], strict=True):
        team, fmt = label.split(" · ")
        for measure, value in zip(grid["x"], scores, strict=True):
            check(value, profiles.loc[(team, fmt), measure + " index"])
    trends = m.scoring(full, ["format", "year"]).set_index(["format", "year"])
    for line in chart(11):
        for year, value in zip(line["x"], line["y"]):
            check(value, trends.loc[(line["name"], year), "boundary"])
    print("Adaptability passed")

    go("tournaments", 12)
    tournament = t20[t20.stage.isin(["Group", *KNOCKOUTS])]
    for paired, strong in [(False, False), (True, False), (True, True)]:
        if paired or strong:
            page.locator("#q12 input").nth(int(strong)).check()
        sample = tournament[tournament.opponent_form.ge(0.5)] if strong else tournament
        scores = m.tournament(sample, paired).set_index("team")
        for line in chart(12):
            if "name" in line:
                for team, value in zip(line["y"], line["x"]):
                    check(value, scores.loc[team.removesuffix(" *"), line["name"]])
        for bar in chart(12, 1):
            for team, value in zip(bar["x"], bar["y"]):
                check(value, scores.loc[team, bar["name"]])
    print("Tournaments passed")

    go("competition", 1)
    page.locator("#filters .multi summary").first.click()
    page.locator("#filters .multi").first.get_by_label("Pakistan", exact=True).check()
    page.locator("#start").select_option("2015")
    page.evaluate("window.scrollTo(0, 200)")
    check_format_scroll(page.locator("#filters .segments"), "T20I")
    expected = t20[t20.team.eq("Pakistan") & (t20.year >= 2015)]
    assert page.locator("#stats strong").first.inner_text() == f"{len(expected):,}"
    page.locator("#coverage summary").click()
    with page.expect_download() as event:
        page.locator("#csv").click()
    with Path(event.value.path()).open(encoding="utf-8", newline="") as source:
        assert [r["match_id"] for r in csv.DictReader(source)] == list(expected.match_id)
    page.locator("aside .reset").click()
    assert page.locator("#stats strong").first.inner_text() == f"{full.match_id.nunique():,}"
    for suffix, signature in [("pdf", b"%PDF"), ("pptx", b"PK")]:
        link = page.locator(f'a[href$=".{suffix}"]').evaluate("a => a.href")
        result = page.request.get(link, timeout=60000)
        assert result.ok and result.body().startswith(signature), link
    print("Team, year, format, CSV, reset, PDF and slides passed")
    page.set_viewport_size({"width": 390, "height": 844})
    page.wait_for_timeout(400)
    seen = []
    for i, q in enumerate([1, 4, 6, 8, 10, 12]):
        page.locator("#menu").click()
        page.locator("nav a").nth(i).click()
        page.locator(f"#q{q} .js-plotly-plot").first.wait_for()
        seen.extend(page.locator("#analysis h2 b").all_text_contents())
        assert page.evaluate("document.documentElement.scrollWidth <= innerWidth"), q
        page.evaluate("window.scrollTo(0, 200)")
        page.locator("#menu").click()
        check_format_scroll(page.locator("#filters .segments"), "ODI")
        check_format_scroll(page.locator("#filters .segments"), "Both")
        page.locator("#show").click()
        assert page.evaluate("window.scrollY") == 200, q
    assert seen == [f"Q{i}" for i in range(1, 13)], seen
    assert not errors, errors
    print("Mobile navigation, widths and format scroll position passed")


if __name__ == "__main__":
    with ThreadingHTTPServer(("127.0.0.1", 0), partial(SimpleHTTPRequestHandler, directory=ROOT / "docs")) as server:
        Thread(target=server.serve_forever, daemon=True).start()
        url = sys.argv[1] if len(sys.argv) > 1 else f"http://127.0.0.1:{server.server_port}/"
        with sync_playwright() as p:
            try:
                browser = p.chromium.launch(channel="chrome")
            except Error:
                browser = p.chromium.launch(channel="msedge")
            page = browser.new_page(viewport={"width": 1440, "height": 1000})
            try:
                verify(page, url)
            finally:
                browser.close()
                server.shutdown()
