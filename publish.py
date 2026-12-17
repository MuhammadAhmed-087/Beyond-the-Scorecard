"""Build the findings PDF and PowerPoint for the reviewed December 2026 snapshot."""

import base64
import json
from html import escape
from io import BytesIO
from pathlib import Path
from tempfile import TemporaryDirectory

from playwright.sync_api import Error, sync_playwright
from plotly.offline import get_plotlyjs
from pptx import Presentation
from pptx.dml.color import RGBColor
from pptx.enum.shapes import MSO_SHAPE
from pptx.util import Inches, Pt

import charts as c
import metrics as m
from reference import DATA, ROOT, TEAMS

# These interpretations were written for the snapshot in the source manifest.
# Reviewing a new season's conclusions requires more than redrawing its figures.
NOTES = {
    1: (
        "Both formats · Trailing five years",
        "21.4% vs 13.7%",
        "Associates won 52 of 243 decided T20Is and 28 of 205 ODIs against Full Members. Their T20I win rate rose from 18.4% through 2016 to 22.0% from 2017 onward. Only 38 games fell in the earlier period, and the mix of opponents changed.",
    ),
    2: (
        "ODI · Decided matches beside team names",
        "8 losses in 22",
        "Ireland lost 8 of 22 decided ODIs against Associates as a Full Member (36.4%). Zimbabwe lost 9 of 30 (30.0%) and Bangladesh 4 of 14 (28.6%). Their 95% intervals overlap, so the ranking is uncertain.",
    ),
    3: (
        "ODI · All available years",
        "8.5 more runs per 100 balls",
        "Full Members scored 83.1 runs per 100 balls against each other and 91.6 against Associates. Boundaries accounted for 47.2% and 51.1% of batter runs respectively. The teams and years represented differ between groups.",
    ),
    4: (
        "ODI · Each point represents a team",
        "5.58 runs per over",
        "Australia and India both averaged 5.58 runs per over across 477 and 526 innings. Their standard deviations were 1.11 and 1.13. Ireland averaged 5.22 with a smaller standard deviation of 0.95 across 68 innings. Dotted lines mark the 11-team means.",
    ),
    5: (
        "ODI · Share of batter runs in wins only",
        "India leads at 58.3%",
        "India’s top three scored 45,653 of 78,242 batter runs in ODI wins, the highest share among the 11 teams. Ireland followed at 57.9%. These shares exclude extras.",
    ),
    6: (
        "Both formats · All phases",
        "2.90% to 2.38%",
        "The ODI wicket rate was 2.90% after zero dots and 2.38% after six or more. In T20Is it was 5.68% and 4.51%. The latter estimate rests on 67 wicket deliveries in 1,485 balls. Phase and batter selection may affect the pattern.",
    ),
    7: (
        "ODI · At 40 overs · * Fewer than 10 chases",
        "89% vs 25%",
        "When the required rate was 6 to under 8, teams with seven or eight wickets left won 51 of 57 chases. With three or four left they won 20 of 79. The grid covers 1,166 active chases. Empty cells have no observations.",
    ),
    8: (
        "ODI · Bubble area represents qualifying defenses",
        "28 wins in 77",
        "Australia defended 36.4% of its below-average totals, with an average shortfall of 45.6 runs. India defended 22 of 66, or 33.3%, with a 49.8-run shortfall. Differences in the starting deficit matter when comparing defenses.",
    ),
    9: (
        "T20I · Both innings · Runs per over",
        "2.09 runs per over",
        "In overs 16–20, winners scored at 10.65 and losers at 8.56. The gap was 1.09 in the opening phase and 1.24 in the middle. Only innings that reached the death overs contribute to the final comparison, including 1,124 wins and 1,094 losses.",
    ),
    10: (
        "Both formats · Cohort mean equals 100",
        "India won 69.8% of T20Is",
        "India won 196 of 281 decided T20Is and 318 of 504 ODIs. Its win indices were 135 and 127 against the 11-team average of 100. Australia reached 111 and 130. Pakistan conceded the fewest runs per over in T20Is, earning a bowling index of 105.",
    ),
    11: (
        "Both formats · Annual share of batter runs from boundaries",
        "A gap of 9.1 points",
        "From 2007–11 to 2022–26, ODI boundary share increased from 44.8% to 52.2%. T20I share rose from 54.4% to 61.3%. The gap narrowed from 9.6 to 9.1 percentage points as the run-rate gap grew from 2.57 to 2.95.",
    ),
    12: (
        "T20I · Group and knockout win rates · * Small sample",
        "24.3 percentage points",
        "Pakistan won 37 of 61 group games and 4 of 11 knockouts, a drop of 24.3 percentage points. The drop rises to 30.3 points in editions where Pakistan played both stages. India won 75% at each stage, with 60 and 12 decisions.",
    ),
}
SOURCE = "Cricsheet  /  Men’s ODI and T20I archives  /  2002–2026"
TEAM_LIST = ", ".join(TEAMS[:-1]) + " and " + TEAMS[-1] + "."
MEMBERSHIP = "Ireland counted as an Associate opponent before 22 June 2017 and a Full Member from that date."
SAMPLE = "The analysis covers 2,247 ODIs and 1,383 T20Is."
MATCHUPS = "Full Members played each other in 3,168 matches and faced Associates in 462."
EXCLUSIONS = "The archives omit Afghanistan. We excluded six ICC World XI matches."
INTRO = (
    "Full Members scored faster in both formats over time. The gap in boundary share narrowed from "
    "9.6 to 9.1 percentage points. In the final ten overs of an ODI chase, wickets in hand sharply "
    "separated results even at similar required rates."
)
SENSITIVITY = (
    "Against opponents who had won at least half their recent games, Pakistan won 17 of 35 "
    "group matches and four of eight knockouts. Its drop changed to −1.4 points. Just eight "
    "knockout games meet this condition, so this estimate is sensitive to a single result."
)
METHOD = [
    (
        "Coverage",
        f"Cricsheet supplied 2,630 ODIs and 3,661 T20Is. {SAMPLE} The ODI sample spans 27 June 2002 to 4 December 2026, with 2,139 decisions. The T20I sample spans 17 February 2005 to 2 December 2026, with 1,343 decisions. The archives were last modified on 6 December 2026.",
    ),
    (
        "Who counts",
        f"{MATCHUPS} Each Full Member contributes one appearance per match, giving 6,798 appearances. Official tie-breaks count as decisions. Win rates exclude 148 unresolved matches.",
    ),
    (
        "Scoring and pressure",
        "Run rate uses team runs per six legal balls. Batting strike rate uses batter runs per 100 non-wide balls. Only genuine fours and sixes count toward boundary runs. Each legal scoreless delivery extends the team streak. Any scoring delivery ends it. The dot-ball analysis measures the chance of a wicket on the next legal delivery.",
    ),
    (
        "Fair comparisons",
        "Standard chases require the original target, full schedule, consistent overs and an active chase at over 40 or 15. Defenses use five-year format averages by venue with at least 20 games, otherwise the overall era mean. The six profile indices divide each rate by the 11-team mean and multiply by 100, reversing the ratio for runs conceded.",
    ),
    (
        "Tournaments",
        "The two World Cups, Champions Trophy and Asia Cup contribute 741 matches, including 723 decisions. League rounds count as groups. Quarter-finals, semi-finals and finals count as knockouts. The six 2006 Champions Trophy qualifiers are separate. Opponent form uses up to 20 earlier decisions in the format, with at least 10 before the match date.",
    ),
    (
        "Limits",
        f"{EXCLUSIONS} All 7,209 innings reconcile with the JSON. There are 19 missing chase targets and five T20I schedule conflicts. Wilson intervals describe binomial uncertainty. Repeated teams, deliveries and overlapping windows limit independence. Samples below 10 are especially unstable.",
    ),
]
LINKS = [
    ("Cricsheet downloads", "https://cricsheet.org/downloads/"),
    ("JSON schema", "https://cricsheet.org/format/json/"),
    ("ODC Attribution", "https://opendatacommons.org/licenses/by/1-0/"),
    (
        "ICC membership",
        "https://www.icc-cricket.com/news/ireland-and-afghanistan-icc-newest-full-members-amid-wide-ranging-governance-reform",
    ),
    (
        "2006 qualifiers",
        "https://www.icc-cricket.com/news/10-classic-bowling-performances-in-the-icc-champions-trophy",
    ),
    (
        "2015 bracket",
        "https://www.icc-cricket.com/tournaments/cricketworldcup/news/mens-cricket-world-cup-2015-overview",
    ),
    (
        "2024 semi-finals",
        "https://www.icc-cricket.com/media-releases/match-officials-named-for-icc-men-s-t20-world-cup-2024-final",
    ),
    (
        "2026 Super Eights",
        "https://www.icc-cricket.com/tournaments/mens-t20-world-cup-2026/news/groups-fixtures-confirmed-for-super-eights-at-t20-world-cup",
    ),
]


def figures():
    t = m.read("team_matches")
    odi, short = t[t.format == "ODI"], t[t.format == "T20I"]
    return {
        1: c.associate_trend(t),
        2: c.upset(odi),
        3: c.opponent(odi, "strike"),
        4: c.scatter(odi, odi),
        5: c.dependency(odi),
        6: c.pressure(t, "All"),
        7: c.chase(odi),
        8: c.scatter(odi),
        9: c.phases(short, "run_rate", 0),
        10: c.radar(m.profile(t, t), ["Australia", "India", "Pakistan"]),
        11: c.evolution(t, "boundary"),
        12: c.dumbbell(m.tournament(short)),
    }


def render(page):
    page.set_content('<div id="chart"></div>')
    page.add_script_tag(content=get_plotlyjs())
    images = {}
    for q, fig in figures().items():
        height = {5: 390, 10: 410}.get(q, 340)
        fig.update_layout(width=855, height=height, font_size=15, legend_font_size=14)
        if q == 3:
            fig.update_xaxes(tickangle=-30, tickfont_size=13)
        if q == 5:
            fig.update_yaxes(tickfont_size=13)
            fig.update_traces(textfont_size=11, textangle=0)
        if q == 10:
            fig.update_layout(margin_t=62)
        encoded = page.evaluate(
            """async spec => {
            const el = document.querySelector('#chart')
            await Plotly.newPlot(el,spec.data,spec.layout,{staticPlot:true})
            return Plotly.toImage(el,{format:'png',width:855,height:spec.layout.height,scale:2})
        }""",
            json.loads(fig.to_json()),
        )
        images[q] = encoded
    return images


def report(page, images, output):
    style = """
    @page {size: 794px 1122px; margin:0}
    * {box-sizing:border-box}
    body {margin:0;font:16px/1.42 Arial;color:#17384c}
    section {height:1122px;position:relative;break-after:page;padding:47px 52px}
    section:last-of-type {break-after:auto}
    header,footer,.label {font-size:13px;text-transform:uppercase;letter-spacing:1.35px;font-weight:bold}
    header,.label,a {color:#007569}
    footer {position:absolute;left:52px;right:52px;bottom:30px;border-top:1px solid #cadae0;
            font-weight:normal; font-size:11px;padding-top:12px}
    footer span {float:right}
    h1,h2,h3,p {margin:0}
    h1 {font-size:35px;letter-spacing:-1px;margin:10px 0 17px;line-height:1.08}
    h2 {font-size:22px;line-height:1.2;margin:6px 0 5px;letter-spacing:-.4px}
    h3 {font-size:17px;margin-top:19px;color:#007568}
    article {border-top:1px solid #cadae0;padding:14px 0 10px}
    img {display:block;object-fit:contain;width:100%;height:267px;margin:6px 0 10px}
    #q5 img {height:300px}
    .feature {background:#10384a;color:white;margin:-47px -52px 30px;padding:66px 52px 55px}
    .feature h1 {font-size:64px;letter-spacing:-2px;margin:65px 0 24px;width:570px}
    .feature p {font-size:22px;color:#b4e5dc}
    .numbers {display:flex;justify-content:space-between;margin:26px 0 40px}
    .numbers b {display:block;font-size:34px;color:#007569}
    .intro {font-size:22px;margin:10px 0 34px}
    .topic {background:#e7f5f1;margin:24px 0;padding:20px;border-radius:8px}
    .topic h2 {margin:0 0 10px}
    .methods p {font-size:15.5px}
    .methods a {display:inline-block;margin:3px 14px 2px 0;font-size:14px}
    """
    pages = []

    def add(body, css=""):
        pages.append(
            f'<section class="{css}"><main>{body}</main><footer>Beyond the Scoreboard'
            f" &nbsp; / &nbsp; Cricsheet &nbsp; · &nbsp; 2002–2026<span>{len(pages) + 1:02}</span></footer></section>"
        )

    add(f"""<div class="feature"><header style="color:#ace5d7">International cricket &nbsp; / &nbsp; Analysis report</header>
        <h1>Beyond the<br>Scoreboard</h1><p>How 11 Full Members bat, bowl and compete in men’s ODI and T20I cricket</p></div>
        <div class="numbers"><div><b>3,630</b>unique matches</div><div><b>3,482</b>decided matches</div>
        <div><b>1,509,432</b>recorded deliveries</div></div><h2>What the matches show</h2>
        <p class="intro">{INTRO}</p>
        <h2>Teams in the study</h2><p>{TEAM_LIST} {MEMBERSHIP}</p>
        <div class="topic"><h2>Reading the results</h2><p>The {len(c.QUESTIONS)} questions cover competition, batting, pressure, tactics,
        adaptation and tournaments. Each figure shows a selected comparison. The dashboard lets you change the
        format, teams, years and venues. Historical associations can reflect schedules and the opponents faced.</p></div>""")
    sections = [
        ("Competition and upsets", 1, 2),
        ("Batting against different opponents", 3),
        ("Batting identity", 4, 5),
        ("Pressure and chases", 6, 7),
        ("Bowling and tactics", 8, 9),
        ("Adaptability and evolution", 10, 11),
        ("Tournament performance", 12),
    ]
    for title, *numbers in sections:
        body = f"<header>Match analysis &nbsp; / &nbsp; Men’s internationals</header><h1>{title}</h1>"
        for q in numbers:
            context, _, text = NOTES[q]
            body += (
                f'<article id="q{q}"><div class="label">Q{q} &nbsp; {escape(context)}</div>'
                f'<h2>{escape(c.QUESTIONS[q])}</h2><img src="{images[q]}"><p>{text}</p></article>'
            )
        if numbers == [3]:
            body += f"""<div class="topic"><h2>Which teams count?</h2><p>{TEAM_LIST} {MEMBERSHIP}</p></div>
                <h2>How to read the bars</h2>
                <p>Each pair shows how the same team batted against Full Members and Associates.
                Strike rate is the number of runs batters scored per 100 balls faced. It excludes extras.</p>
                <h3>Comparing the two groups</h3>
                <p>Of the 2,247 ODIs in the study, 2,034 were between Full Members and 213 were against
                Associates. The overall strike rates give each ball faced equal weight, so teams with more
                batting opportunities contribute more to the result.</p>"""
        if numbers == [12]:
            body += f"""<div class="topic"><h2>How much does opponent strength matter?</h2><p>{SENSITIVITY}</p></div>
                <h2>Reaching and winning a knockout</h2>
                <p>Pakistan reached the knockouts in eight of 12 observed T20I editions with a complete elimination bracket.
                Across all observed T20I editions it won three of six semi-finals and one of five finals.
                The 2024 World Cup semi-final between South Africa and Afghanistan is absent, so that edition
                is excluded from the qualification rate.</p>
                <h3>Reading the performance drop index</h3><p>Subtract knockout win percentage from group win
                percentage. Positive values indicate lower knockout success. Advancing teams face a selected
                field of opponents, so a drop alone cannot establish a psychological cause.</p>"""
        add(body)
    body = "<header>Research notes</header><h1>Methods and coverage</h1>"
    body += "".join(f"<h3>{label}</h3><p>{text}</p>" for label, text in METHOD)
    body += "<h3>Data and tournament references</h3>" + "".join(
        f'<a href="{url}">{name}</a>' for name, url in LINKS
    )
    add(body, "methods")
    page.set_content(
        '<!DOCTYPE html><meta charset="utf-8"><title>Beyond the Scoreboard</title>'
        f"<style>{style}</style>" + "".join(pages)
    )
    page.evaluate("Promise.all(Array.from(document.images, img => img.decode()))")
    end = page.evaluate("""Array.from(document.querySelectorAll('main'), el =>
                        el.getBoundingClientRect().bottom - el.parentElement.getBoundingClientRect().top)""")
    if max(end) > 1055:
        raise ValueError(f"Report text exceeds the printable area on pages {end}")
    page.pdf(path=str(output), print_background=True, prefer_css_page_size=True)


def presentation(images, output):
    deck = Presentation()
    deck.slide_width, deck.slide_height = Inches(13.333), Inches(7.5)
    ink, jade, mint, white = "10384A", "00796D", "AFE4D9", "FFFFFF"

    def box(slide, x, y, w, h, color):
        rect = slide.shapes.add_shape(MSO_SHAPE.RECTANGLE, Inches(x), Inches(y), Inches(w), Inches(h))
        rect.fill.solid()
        rect.fill.fore_color.rgb = RGBColor.from_string(color)
        rect.line.fill.background()

    def label(slide, text, x, y, w, h, size, color=ink, bold=False):
        frame = slide.shapes.add_textbox(Inches(x), Inches(y), Inches(w), Inches(h)).text_frame
        frame.word_wrap = True
        frame.margin_left = frame.margin_top = frame.margin_bottom = frame.margin_right = 0
        p = frame.paragraphs[0]
        p.text = text
        p.font.name, p.font.size, p.font.bold = "Arial", Pt(size), bold
        p.font.color.rgb = RGBColor.from_string(color)
        p.line_spacing = 1.1

    def new_slide(title, tag):
        slide = deck.slides.add_slide(deck.slide_layouts[6])
        label(slide, tag.upper(), 0.57, 0.38, 12, 0.34, 12, jade, True)
        label(slide, title, 0.55, 0.79, 12.4, 0.9, 28, ink, True)
        box(slide, 0.55, 6.88, 12.22, 0.015, "D7E2E5")
        label(slide, SOURCE, 0.57, 7, 11, 0.25, 10, "496274")
        label(slide, str(len(deck.slides)), 12.32, 7, 0.4, 0.27, 10, jade, True)
        return slide

    cover = deck.slides.add_slide(deck.slide_layouts[6])
    box(cover, 0, 0, 13.333, 7.5, ink)
    box(cover, 0.72, 1.28, 1.1, 0.075, "F58150")
    label(cover, "MEN’S INTERNATIONAL CRICKET     /     2002–2026", 0.72, 0.79, 11, 0.5, 15, mint, True)
    label(cover, "Beyond the Scoreboard", 0.67, 2.05, 12.2, 1.2, 51, white, True)
    label(cover, "Competition, batting and pressure across 11 Full Members", 0.72, 3.32, 12, 0.75, 25, mint)
    label(
        cover,
        f"3,630 matches     /     1,509,432 deliveries     /     {len(c.QUESTIONS)} research questions",
        0.72,
        5.67,
        12,
        0.7,
        19,
        white,
    )
    label(cover, "Source   Cricsheet  ·  ODC Attribution", 0.72, 6.78, 11, 0.4, 12, mint)
    slide = new_slide("Which matches count?", "Sample and methods")
    for n, (title, body) in enumerate(
        [
            (
                "11 Full Members",
                TEAM_LIST,
            ),
            (
                "Two formats",
                f"{SAMPLE} {MATCHUPS}",
            ),
            (
                "3,482 decisions",
                "Each Full Member contributes one appearance per match, giving 6,798 appearances. Win rates count official tie-breaks and exclude 148 unresolved matches.",
            ),
        ]
    ):
        x = 0.55 + n * 4.15
        box(slide, x, 1.94, 3.85, 4.0, "EAF4F2")
        label(slide, title, x + 0.22, 2.28, 3.45, 0.54, 20, jade, True)
        label(slide, body, x + 0.22, 3.05, 3.38, 2.8, 16)
    label(slide, MEMBERSHIP, 0.57, 6.2, 12.2, 0.5, 15)
    for q, (context, stat, text) in NOTES.items():
        slide = new_slide(c.QUESTIONS[q], f"Q{q}    /    {context}")
        picture = slide.shapes.add_picture(
            BytesIO(base64.b64decode(images[q].split(",")[1])),
            Inches(0.38),
            Inches(1.7),
            width=Inches(8.06),
        )
        picture.top = int(Inches(4.12) - picture.height / 2)
        box(slide, 8.66, 1.74, 4.13, 4.87, "EAF4F2")
        label(slide, stat, 8.93, 2.04, 3.6, 1.1, 20, jade, True)
        label(slide, text, 8.93, 3.12, 3.63, 3.28, 14)
    slide = new_slide("What changes the comparison?", "Interpretation")
    for n, (title, text) in enumerate(
        [
            ("Opponent strength", SENSITIVITY),
            (
                "Wickets in hand",
                "At a required rate of 6 to under 8, ODI teams won 25% of chases with three or four wickets left and 89% with seven or eight.",
            ),
            (
                "Coverage",
                f"{EXCLUSIONS} Small knockout samples and overlapping streaks limit precision.",
            ),
        ]
    ):
        y = 1.75 + n * 1.67
        label(slide, title, 0.56, y, 3.15, 1, 19, jade, True)
        label(slide, text, 3.95, y, 8.69, 1.55, 16)
    deck.core_properties.title = "Beyond the Scoreboard"
    deck.save(output)


if __name__ == "__main__":
    audit = json.loads((DATA / "audit.json").read_text(encoding="utf-8"))
    if (
        audit["matches"] != 3630 or audit["team_matches"] != 6798
        or audit["odis_male_json.zip"]["sha256"]
        != "69d844ee285adcad396cc8ff44802444f3858c2f37ffbee9d0bbccc75eb87b14"
        or audit["t20s_male_json.zip"]["sha256"]
        != "c1643f6b26ddc6b831d72020abe63705b0ad4d7d43eefccccfe2107e23d73d3e"
    ):
        raise ValueError(
            "Source snapshot changed. Review the report text and update the two source hashes."
        )
    with TemporaryDirectory(dir=ROOT) as tmp, sync_playwright() as engine:
        try:
            browser = engine.chromium.launch(channel="chrome")
        except Error:
            browser = engine.chromium.launch(channel="msedge")
        page = browser.new_page()
        images = render(page)
        report(page, images, Path(tmp) / "Beyond the Scoreboard.pdf")
        presentation(images, Path(tmp) / "Beyond the Scoreboard.pptx")
        browser.close()
        for item in Path(tmp).iterdir():
            item.replace(ROOT / item.name)
