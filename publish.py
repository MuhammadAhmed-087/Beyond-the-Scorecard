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
from reference import DATA, ROOT

# These interpretations were written for the snapshot in the source manifest.
# Reviewing a new season's conclusions requires more than redrawing its figures.
NOTES = {
    1: (
        "Both formats · Trailing five years",
        "14.9% vs 7.2%",
        "Associates won 20 of 134 decided T20Is and 11 of 153 ODIs. Their T20I win rate was 18.2% through 2016 and 13.9% since 2017. The changing opponent pool and small early samples leave the trend uncertain.",
    ),
    2: (
        "ODI · Decided matches beside team names",
        "4 losses in 14",
        "Bangladesh lost four ODIs to Associates. Its 28.6% loss rate has a wide 95% interval of 11.7–54.6%. West Indies lost three of 21, or 14.3%. The intervals overlap, so the order is uncertain.",
    ),
    3: (
        "ODI · All available years",
        "Strike rate up 9.8",
        "Across the nine teams, ODI strike rate rose from 83.8 against fellow cohort teams to 93.6 against Associates. Boundaries accounted for 47.3% and 52.0% of batter runs respectively. These pooled differences also reflect when teams played.",
    ),
    4: (
        "ODI · Each point represents a team",
        "5.58 runs per over",
        "Australia and India both averaged 5.58 runs per over across 479 and 526 innings. Their standard deviations were 1.11 and 1.13. New Zealand averaged 5.51 with wider variation at 1.41. Dotted lines mark the nine-team means.",
    ),
    5: (
        "ODI · First three wickets within 18 legal balls",
        "24 runs in 30 balls",
        "West Indies added 24.0 runs and lost another 0.88 wickets on average in the 96 of 183 collapses observed for 30 more balls. Pakistan added 20.8 runs and lost 0.44 wickets in 64 of 170. Early endings change who contributes to each mean.",
    ),
    6: (
        "ODI · Share of batter runs in wins and losses",
        "58.3% in wins",
        "India’s first three batters contributed 45,653 of 78,242 batter runs in wins and 16,979 of 40,521 in losses, a 16.4 percentage point gap. Successful chases can end before lower-order players have a turn.",
    ),
    7: (
        "Both formats · All phases",
        "2.87% to 2.33%",
        "The ODI wicket rate was 2.87% after zero dots and 2.33% after six or more. In T20Is it was 5.62% and 4.66%. The latter estimate rests on 60 wicket deliveries in 1,288 balls. Phase and batter selection may affect the pattern.",
    ),
    8: (
        "ODI · At 40 overs · * Fewer than 10 chases",
        "92% vs 27%",
        "When the required rate was 6 to under 8, teams with seven or eight wickets left won 48 of 52 chases. With three or four left they won 20 of 73. The grid covers 1,067 active chases. Empty cells have no observations.",
    ),
    9: (
        "ODI · Bubble area represents qualifying defenses",
        "29 wins in 79",
        "Australia defended 36.7% of its below-average totals, with an average shortfall of 44.8 runs. India defended 23 of 67, or 34.3%, with a 49.7-run shortfall. Differences in the starting deficit matter when comparing defenses.",
    ),
    10: (
        "Both formats · Cohort mean equals 100",
        "India won 69.8% of T20Is",
        "India won 196 of 281 T20Is and 318 of 504 ODIs with a decision, reaching win indices of 130 and 118. Australia posted 107 and 121. Pakistan’s T20I bowling index of 106 reflects the lowest runs conceded per over among the nine.",
    ),
    11: (
        "Both formats · Annual share of batter runs from boundaries",
        "A gap of 9.5 points",
        "From 2007–11 to 2022–26, ODI boundary share increased from 45.1% to 52.5%. T20I share rose from 54.5% to 62.0%. The gap rounded to 9.5 percentage points in both periods as the run-rate gap grew from 2.56 to 3.02.",
    ),
    12: (
        "T20I · Both innings · Runs per over",
        "2.07 runs per over",
        "In overs 16–20, winners scored at 10.68 and losers at 8.61. The gap was 1.12 in the opening phase and 1.21 in the middle. Only innings reaching the death overs contribute, including 1,019 wins and 939 losses.",
    ),
    13: (
        "T20I · Group and knockout win rates · * Small sample",
        "24.3 percentage points",
        "Pakistan won 37 of 61 group games and four of 11 knockouts. The performance drop index rises to 30.3 points when comparing only editions where Pakistan played both stages. India won 75% at each stage, with 60 and 12 decisions.",
    ),
}
SOURCE = "Cricsheet  /  Men’s ODI and T20I archives  /  2002–2026"
INTRO = (
    "The nine teams scored faster in both formats over time. The boundary share gap stayed near "
    "9.5 percentage points. In the final ten overs of an ODI chase, wickets in hand sharply "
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
        "Cricsheet supplied 2,630 ODIs and 3,661 T20 internationals. After filtering, the ODI sample spans 27 June 2002 to 4 December 2026, with 2,076 decisions. The T20I sample spans 17 February 2005 to 2 December 2026, with 1,223 decisions. The archive files carry 6 December 2026 modification dates. The original download date is unconfirmed.",
    ),
    (
        "Who counts",
        "A match qualifies if at least one side belongs to the nine. Each selected side contributes one team appearance. The results include official tie-breaks. The 140 unresolved matches contribute to coverage. Ireland moved to Full Member on 22 June 2017. ICC World XI stays unclassified.",
    ),
    (
        "Scoring and pressure",
        "Run rate uses team runs per six legal balls. Batting strike rate uses batter runs per 100 non-wide balls. Only genuine fours and sixes count toward boundary runs. Each legal scoreless delivery extends the team streak. Any scoring delivery ends it. The recovery window is 18 legal balls in ODIs and 12 in T20Is, aligned to the third wicket.",
    ),
    (
        "Fair comparisons",
        "Standard chases require the original target, full schedule, consistent overs and an active chase at over 40 or 15. Defenses use five-year format averages by venue with at least 20 games, otherwise the overall era mean. The six profile indices divide each rate by the nine-team mean and multiply by 100, reversing the ratio for runs conceded.",
    ),
    (
        "Tournaments",
        "The two World Cups, Champions Trophy and Asia Cup contribute 719 matches, including 702 decisions. League rounds count as groups. Quarter-finals, semi-finals and finals count as knockouts. The six 2006 Champions Trophy qualifiers are separate. Opponent form uses up to 20 earlier decisions in the format, with at least 10 before the match date.",
    ),
    (
        "Limits",
        "Archive coverage is incomplete, including withheld matches involving Afghanistan. All 6,830 innings reconcile with the JSON. There are 18 missing chase targets and five T20I schedule conflicts. Wilson intervals describe binomial uncertainty. Repeated teams, deliveries and overlapping windows limit independence. Samples below 10 are especially unstable.",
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
        5: c.recovery(odi),
        6: c.dependency(odi),
        7: c.pressure(t, "All"),
        8: c.chase(odi),
        9: c.scatter(odi),
        10: c.radar(m.profile(t, t), ["Australia", "India", "Pakistan"]),
        11: c.evolution(t, "boundary"),
        12: c.phases(short, "run_rate", 0),
        13: c.dumbbell(m.tournament(short)),
    }


def render(page):
    page.set_content('<div id="chart"></div>')
    page.add_script_tag(content=get_plotlyjs())
    images = {}
    for q, fig in figures().items():
        height = {6: 485, 10: 410}.get(q, 340)
        fig.update_layout(width=855, height=height, font_size=15, legend_font_size=14)
        if q == 6:
            fig.update_yaxes(tickfont_size=13)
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
        <h1>Beyond the<br>Scoreboard</h1><p>How nine teams compete, adapt and recover in men’s ODI and T20I cricket</p></div>
        <div class="numbers"><div><b>3,439</b>unique matches</div><div><b>3,299</b>decided matches</div>
        <div><b>1,443,892</b>recorded deliveries</div></div><h2>What the matches show</h2>
        <p class="intro">{INTRO}</p>
        <h2>Teams in the study</h2><p>Australia, Bangladesh, England, India, New Zealand, Pakistan, South Africa,
        Sri Lanka and West Indies. The cohort is fixed across the study. Every international opponent is eligible.</p>
        <div class="topic"><h2>Reading the results</h2><p>The 13 questions cover competition, batting, pressure, tactics,
        adaptation and tournaments. Each figure shows a selected comparison. The dashboard lets you change the
        format, teams, years and venues. Historical associations can reflect schedules and the opponents faced.</p></div>""")
    sections = [
        ("Competition and upsets", 1, 2),
        ("Batting approach", 3, 4),
        ("Recovery and the batting order", 5, 6),
        ("Pressure in a chase", 7, 8),
        ("Defending and adapting", 9, 10),
        ("Scoring over time and by phase", 11, 12),
        ("Tournament performance", 13),
    ]
    for title, *numbers in sections:
        body = f"<header>Match analysis &nbsp; / &nbsp; Men’s internationals</header><h1>{title}</h1>"
        for q in numbers:
            context, _, text = NOTES[q]
            body += (
                f'<article><div class="label">Q{q} &nbsp; {escape(context)}</div>'
                f'<h2>{escape(c.QUESTIONS[q])}</h2><img src="{images[q]}"><p>{text}</p></article>'
            )
        if numbers == [13]:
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
    label(cover, "Competition, batting and pressure across nine teams", 0.72, 3.32, 12, 0.75, 25, mint)
    label(
        cover,
        "3,439 matches     /     1,443,892 deliveries     /     13 research questions",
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
                "Nine teams",
                "Australia, Bangladesh, England, India, New Zealand, Pakistan, South Africa, Sri Lanka and West Indies face any international opponent.",
            ),
            (
                "Two formats",
                "2,179 ODIs from 2002 and 1,260 T20Is from 2005. Each team has its own batting and bowling record. A fixture counts once in the match total.",
            ),
            (
                "3,299 decisions",
                "Official tie-break winners count. Win rates exclude unresolved games. Comparisons flag small samples, missing games and revised targets.",
            ),
        ]
    ):
        x = 0.55 + n * 4.15
        box(slide, x, 1.94, 3.85, 4.36, "EAF4F2")
        label(slide, title, x + 0.22, 2.28, 3.45, 0.54, 20, jade, True)
        label(slide, body, x + 0.22, 3.05, 3.38, 3.1, 16)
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
                "At the same required rate of 6 to under 8, the ODI chase win rate rose from 27% with three or four wickets left to 92% with seven or eight.",
            ),
            (
                "Coverage",
                "The supplied archives omit matches involving Afghanistan. Small knockout samples and overlapping streaks limit precision. Use the dashboard to inspect the underlying counts.",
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
        audit["odis_male_json.zip"]["sha256"]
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
