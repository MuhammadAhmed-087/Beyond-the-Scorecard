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
from reference import KNOCKOUTS, ROOT


def verify(page, url):
    errors = []
    page.on("pageerror", lambda error: errors.append(str(error)))
    page.on("console", lambda msg: errors.append(msg.text) if msg.type == "error" else None)
    page.set_default_timeout(12000)
    page.goto(url, wait_until="load", timeout=90000)
    if page.locator("#status").is_visible():
        print(page.locator("#status").inner_text(), errors)
    page.locator("#q1 .js-plotly-plot").wait_for()
    full = m.read("team_matches")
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

    assert page.locator("#stats strong").first.inner_text() == f"{full.match_id.nunique():,}"
    values = chart(1)[0]
    associates = odi[odi.category.eq("Associate")]
    recent = associates[associates.year > max(values["x"]) - 5]
    check(values["y"][-1], m.rates(recent, ["format"], upset=True).rate.iloc[0])
    losses = m.rates(associates, ["team"], upset=True).set_index("team")
    for team, rate in zip(chart(2)[0]["y"], chart(2)[0]["x"]):
        check(rate, losses.loc[team.split(" · ")[0], "rate"])
    grouped = m.scoring(odi, ["team", "category"]).set_index(["team", "category"])
    for bar in chart(3):
        for team, value in zip(bar["x"], bar["y"]):
            check(value, grouped.loc[(team, bar["name"]), "strike"])
    print("Competition passed")

    go("batting", 4)
    identity = m.identity(odi).set_index("team")
    for point in chart(4):
        check(point["x"][0], identity.loc[point["name"], "std"])
        check(point["y"][0], identity.loc[point["name"], "mean"])
    top = m.dependency(odi).set_index(["team", "outcome"])
    for team, value in zip(chart(6)[0]["y"], chart(6)[0]["x"]):
        check(value, top.loc[tuple(team.split(" · ")), "top"])
    print("Batting passed")

    go("pressure", 5)
    recovery = m.recoveries(odi).set_index(["team", "ball"])
    for line in chart(5):
        check(line["y"][-1], recovery.loc[(line["name"], line["x"][-1]), "added"])
    pressure = m.pressure(full).set_index(["format", "streak"])
    for line in chart(7):
        for streak, value in zip(line["x"], line["y"]):
            check(value, pressure.loc[(line["name"], streak), "rate"])
    chases = m.chase(odi).set_index(["remaining", "needed"])
    grid = chart(8)[0]
    for i, wickets in enumerate(grid["y"]):
        for j, rate in enumerate(grid["x"]):
            if (wickets, rate) in chases.index:
                check(grid["z"][i][j], chases.loc[(wickets, rate), "rate"])
            else:
                assert grid["z"][i][j] is None
    print("Pressure passed")

    go("bowling", 9)
    defenses = m.defense(odi).set_index("team")
    for point in chart(9):
        check(point["x"][0], defenses.loc[point["name"], "gap"])
        check(point["y"][0], defenses.loc[point["name"], "rate"])
    page.get_by_role("group", name="Comparison format").get_by_text("T20I").click()
    phases = m.phase_summary(t20).set_index(["phase", "outcome"])
    for bar in chart(12):
        for phase, value in zip(bar["x"], bar["y"]):
            check(value, phases.loc[(phase, bar["name"]), "run_rate"])
    print("Bowling passed")

    go("adaptation", 10)
    profiles = m.profile(full, full).set_index(["team", "format"])
    for line in chart(10)[:-1]:
        for axis, value in zip(line["theta"], line["r"]):
            fmt, measure = axis.split()
            check(value, profiles.loc[(line["name"], fmt), measure.title() + " index"])
    trends = m.scoring(full, ["format", "year"]).set_index(["format", "year"])
    for line in chart(11):
        for year, value in zip(line["x"], line["y"]):
            check(value, trends.loc[(line["name"], year), "boundary"])
    print("Adaptability passed")

    go("tournaments", 13)
    tournament = t20[t20.stage.isin(["Group", *KNOCKOUTS])]
    for paired, strong in [(False, False), (True, False), (True, True)]:
        if paired or strong:
            page.locator("#q13 input").nth(int(strong)).check()
        sample = tournament[tournament.opponent_form.ge(0.5)] if strong else tournament
        scores = m.tournament(sample, paired).set_index("team")
        for line in chart(13):
            if "name" in line:
                for team, value in zip(line["y"], line["x"]):
                    check(value, scores.loc[team.removesuffix(" *"), line["name"]])
        for bar in chart(13, 1):
            for team, value in zip(bar["x"], bar["y"]):
                check(value, scores.loc[team, bar["name"]])
    print("Tournaments passed")

    go("competition", 1)
    page.locator("#filters .multi summary").first.click()
    page.locator("#filters .multi").first.get_by_label("Pakistan", exact=True).check()
    page.locator("#start").select_option("2015")
    page.locator("#filters").get_by_text("T20I", exact=True).click()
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
    for i, q in enumerate([1, 4, 5, 9, 10, 13]):
        page.locator("#menu").click()
        page.locator("nav a").nth(i).click()
        page.locator(f"#q{q} .js-plotly-plot").first.wait_for()
        assert page.evaluate("document.documentElement.scrollWidth <= innerWidth"), q
    assert not errors, errors
    print("Mobile navigation and widths passed")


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
