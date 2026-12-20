import * as m from "./metrics.js";
import {playScene} from "./scenes.js";

const sections = [
  ["competition", "Global competition", "M12 22a10 10 0 1 0 0-20 10 10 0 1 0 0 20M2 12h20M12 2c-6 5-6 15 0 20 6-5 6-15 0-20"],
  ["batting", "Batting identity", "M3 3v18h18M7 16v-5m5 5V6m5 10V9"],
  ["pressure", "Pressure & chases", "M2 12h5l3-9 4 18 3-9h5"],
  ["bowling", "Bowling & tactics", "M12 22a10 10 0 1 0 0-20 10 10 0 1 0 0 20m0-5a5 5 0 1 1 0-10 5 5 0 1 1 0 10m0-5h.1"],
  ["adaptation", "Adaptability & evolution", "M2 18l7-7 4 4 9-10m-7 0h7v7"],
  ["tournaments", "Tournament performance", "M7 3h10v6a5 5 0 0 1-10 0zM7 5H3a6 6 0 0 0 5 6m9-6h4a6 6 0 0 1-5 6m-4 3v6m-5 1h10"]
];
const $ = selector => document.querySelector(selector);
const number = n => n.toLocaleString("en-US");
const fixed = (value, places = 1) => Number.isFinite(value) ? value.toFixed(places) : "—";
const pct = value => Number.isFinite(value) ? `${fixed(value)}%` : "—";
const label = d => `${d.wins}/${d.n} · ${pct(d.rate)}`;
const interval = d => `95% interval ${fixed(d.low)}–${fixed(d.high)}%${d.n < 10 ? "<br>Small sample" : ""}`;
const teams = rows => m.unique(rows, "team");
const by = (rows, key, val) => rows.filter(row => row[key] === val);
let teal = "#00796d", navy = "#203f5d", coral = "#ce532d";
let data, full, rows, page, state, years, stages, colors, pagePanel;
const narrow = matchMedia("(max-width: 610px)");
const mobile = matchMedia("(max-width: 900px)");

function el(parent, tag, text, cls) {
  const node = document.createElement(tag);
  if (text != null) node.textContent = text;
  if (cls) node.className = cls;
  parent.append(node);
  return node;
}

function menu(open) {
  document.body.classList.toggle("open", open);
  $("#menu").setAttribute("aria-expanded", String(open));
  $("#scrim").hidden = !open;
  $("main").inert = open;
  if (open) $("#close").focus();
  else if (mobile.matches) $("#menu").focus();
}

function reset() {
  state = {
    format: "Both", start: years[0], end: years.at(-1), detail: "ODI",
    team: [], opponent: [], venue: [], tournament: [], edition: [],
    approach: "strike", era: "All years",
    phase: "All", phaseMetric: "run_rate", order: "Both innings", radar: null,
    evolution: "boundary", paired: false, strong: false, stage: "Both"
  };
  filters();
  render();
}

function segments(parent, key, title, options, names = {}) {
  const area = el(parent, "div", null, "segments");
  area.setAttribute("role", "group");
  area.setAttribute("aria-label", title);
  for (const opt of options) {
    const button = el(area, "button", names[opt] || opt);
    button.setAttribute("aria-pressed", String(state[key] === opt));
    button.onclick = () => {
      state[key] = opt;
      for (const b of area.children) b.setAttribute("aria-pressed", String(b === button));
      render();
    };
  }
}

function select(parent, key, title, options) {
  const field = el(parent, "select");
  field.setAttribute("aria-label", title);
  const yearField = key === "start" || key === "end";
  if (yearField) field.add(new Option("Select all years", "all"));
  for (const option of options) field.add(new Option(option, option, false, option === state[key]));
  field.onchange = () => {
    if (yearField && field.value === "all") {
      state.start = years[0];
      state.end = years.at(-1);
      $("#start").value = state.start;
      $("#end").value = state.end;
    } else if (yearField) {
      state[key] = Number(field.value);
      if (state.start > state.end) {
        const other = key === "start" ? "end" : "start";
        state[other] = state[key];
        $(`#${other}`).value = field.value;
      }
    } else state[key] = field.value;
    render();
  };
  field.id = key;
}

function multi(parent, key, title, placeholder, options) {
  const block = el(parent, "div");
  el(block, "span", title, "label");
  const details = el(block, "details", null, "multi");
  const summary = el(details, "summary");
  const list = el(details, "div");
  const choices = [];
  function update() {
    const selection = state[key];
    summary.textContent = selection.length === 0 ? placeholder : selection.length === 1 ?
      selection[0] : `${selection.length} selected`;
    summary.title = selection.join(", ");
    summary.setAttribute("aria-label", `${title} · ${summary.textContent}`);
    summary.classList.toggle("active", Boolean(selection.length));
  }
  if (options.length > 12) {
    const search = el(list, "input");
    search.type = "search";
    search.placeholder = `Find ${title.toLowerCase()}`;
    search.setAttribute("aria-label", search.placeholder);
    search.oninput = () => {
      for (const {item} of choices)
        item.hidden = !item.textContent.toLowerCase().includes(search.value.toLowerCase());
      updateBulk();
    };
  }
  const bulk = el(list, "button", "Select all", "bulk");
  bulk.type = "button";
  function updateBulk() {
    const visible = choices.filter(choice => !choice.item.hidden);
    const allChecked = visible.length > 0 && visible.every(choice => choice.checkbox.checked);
    const action = allChecked ? "Clear" : "Select";
    bulk.textContent = action + (visible.length === choices.length ? " all" : " matches");
    bulk.disabled = !visible.length;
  }
  bulk.onclick = () => {
    const visible = choices.filter(choice => !choice.item.hidden);
    const select = visible.some(choice => !choice.checkbox.checked);
    for (const choice of visible) choice.checkbox.checked = select;
    state[key] = choices.filter(choice => choice.checkbox.checked).map(choice => choice.option);
    update();
    updateBulk();
    render();
  };
  for (const option of options) {
    const item = el(list, "label");
    const checkbox = el(item, "input");
    checkbox.type = "checkbox";
    checkbox.checked = state[key].includes(option);
    item.append(option);
    choices.push({item, checkbox, option});
    checkbox.onchange = () => {
      state[key] = checkbox.checked ? [...state[key], option] : state[key].filter(x => x !== option);
      update();
      updateBulk();
      render();
    };
  }
  update();
  updateBulk();
}

function toggle(parent, key, title) {
  const field = el(parent, "label", null, "check");
  const input = el(field, "input");
  input.type = "checkbox";
  input.checked = state[key];
  field.append(title);
  input.onchange = () => {state[key] = input.checked; render();};
}

function filters() {
  const area = $("#filters");
  area.replaceChildren();
  const format = el(area, "div");
  el(format, "span", "Format", "label");
  segments(format, "format", "Format", ["Both", "ODI", "T20I"]);
  const names = teams(full);
  multi(area, "team", "Team", `All ${names.length} teams`, names);
  const dates = el(area, "div");
  el(dates, "span", "Year", "label");
  const range = el(dates, "div", null, "years");
  select(range, "start", "First year", years);
  range.append("to");
  select(range, "end", "Last year", years);
  multi(area, "opponent", "Opponent", "Any opponent", m.unique(full, "opponent"));
  multi(area, "venue", "Venue", "All grounds", m.unique(full, "venue"));
  if (page === 5) {
    const games = full.filter(r => stages.includes(r.stage));
    multi(area, "tournament", "Tournament", "All tournaments", m.unique(games, "tournament"));
    multi(area, "edition", "Edition", "All editions", m.unique(games, "edition"));
  }
}

function filtered() {
  const keys = ["team", "opponent", "venue"];
  if (page === 5) keys.push("tournament", "edition");
  return full.filter(r => (page !== 5 || stages.includes(r.stage)) &&
    (state.format === "Both" || r.format === state.format) && r.year >= state.start && r.year <= state.end &&
    keys.every(key => !state[key].length || state[key].includes(r[key])));
}

function download() {
  const keys = "match_id date format team opponent category venue winner stage edition".split(" ");
  const quote = value => `"${String(value ?? "").replaceAll('"', '""')}"`;
  const csv = [keys.join(","), ...rows.map(r => keys.map(k => quote(r[k])).join(","))].join("\r\n");
  const a = document.createElement("a");
  a.href = URL.createObjectURL(new Blob([csv], {type: "text/csv;charset=utf-8"}));
  a.download = "team_appearances.csv";
  a.click();
  setTimeout(() => URL.revokeObjectURL(a.href), 1000);
}

function overview() {
  const decided = m.decided(rows), results = m.rates(rows);
  const matches = m.unique(rows, "match_id").length;
  const balls = m.sum(rows, "balls");
  const range = m.unique(rows, "year");
  $("header").hidden = false;
  $("header .eyebrow").textContent = rows.length ?
    `Men’s cricket  /  ${m.unique(rows, "format").join(" & ")}  /  ${range[0]}–${range.at(-1)}` :
    "Men’s international cricket";
  $("h1").textContent = sections[page][1];
  $("#stats").replaceChildren();
  $("#coverage").hidden = !rows.length;
  if (!rows.length) return;
  for (const [name, value] of [
    ["Matches", number(matches)], ["Decided", number(m.unique(decided, "match_id").length)],
    ["Team win rate", pct(results.rate)], ["Runs per over", balls ? fixed(6 * m.sum(rows, "runs") / balls, 2) : "—"],
    ["Vs Associates", number(m.unique(by(rows, "category", "Associate"), "match_id").length)]
  ]) {
    const stat = el($("#stats"), "div");
    el(stat, "span", name);
    el(stat, "strong", value);
  }
  $("#sample").textContent = `${number(rows.length)} team appearances in ${number(matches)} unique matches. ` +
    `The selected teams won ${number(results.wins)} of ${number(results.n)} decided appearances.`;
}

function panel(id) {
  pagePanel = el($("#analysis"), "section");
  pagePanel.id = `q${id}`;
  const title = el(pagePanel, "h2");
  el(title, "b", `Q${id}`);
  title.append(data.questions[id]);
}

function note(text, cls) { el(pagePanel, "p", text, cls); }

function detail() {
  const formats = m.unique(rows, "format");
  const fmt = formats.length === 1 ? formats[0] : state.detail;
  if (formats.length > 1) {
    const line = el(pagePanel, "div", "Comparison format", "inline");
    segments(line, "detail", "Comparison format", formats);
  } else note(`Comparison format · ${fmt}`);
  return [by(rows, "format", fmt), fmt];
}

function table(columns, records) {
  if (!records.length) return note("No records match this selection.", "notice");
  const table = el(el(pagePanel, "div", null, "scroll"), "table");
  const header = el(el(table, "thead"), "tr");
  columns.forEach(c => el(header, "th", c));
  const body = el(table, "tbody");
  for (const values of records) {
    const row = el(body, "tr");
    values.forEach(v => el(row, "td", v));
  }
}

function plot(title, series, x = "", y = "", options = {}) {
  if (!series.length) return note("No qualifying observations. Try a wider selection.", "notice");
  const heading = el(pagePanel, "h3", title, "chart-title");
  const div = el(pagePanel, "div", null, "chart");
  heading.id = pagePanel.id + "-title-" + pagePanel.querySelectorAll(".chart").length;
  div.setAttribute("role", "group");
  div.setAttribute("aria-labelledby", heading.id);
  const dark = document.documentElement.dataset.theme === "dark";
  const background = dark ? "#182b30" : "white";
  const grid = dark ? "#3b565b" : "#e4ebed";
  const layout = {
    height: 340, margin: {t: 12, b: 12, l: 12, r: 16}, paper_bgcolor: background,
    plot_bgcolor: background, font: {family: "Arial, sans-serif", size: narrow.matches ? 11 : 13, color: dark ? "#e8f3f1" : navy},
    hoverlabel: {bgcolor: "#132e42", font: {color: "white", size: 13}},
    legend: {orientation: "h", y: 1.04, yanchor: "bottom", x: 0, itemsizing: "constant"},
    dragmode: false, bargap: 0.28, bargroupgap: 0.06,
    ...options
  };
  const axis = {automargin: true, fixedrange: true, gridcolor: grid, zeroline: false};
  layout.xaxis = {...axis, title: {text: x}, showgrid: false, ...options.xaxis};
  layout.yaxis = {...axis, title: {text: y}, ...options.yaxis};
  if (layout.polar && dark) {
    layout.polar.bgcolor = background;
    for (const axis of [layout.polar.angularaxis, layout.polar.radialaxis]) {
      Object.assign(axis, {gridcolor: grid, linecolor: grid});
    }
  }
  if (dark) {
    for (const trace of series) {
      if (trace.error_y) trace.error_y.color = "#acc7c8";
    }
  }
  return Plotly.newPlot(div, series, layout, {
    responsive: true, displaylogo: false, displayModeBar: narrow.matches ? false : "hover",
    modeBarButtonsToRemove: ["zoom2d", "pan2d", "select2d", "lasso2d"]
  });
}

function line(name, x, y, text) {
  return {type: "scatter", name, x, y, mode: "lines+markers", line: {width: 2.7, color: colors[name]},
    marker: {size: 6}, text, hovertemplate: `<b>${name}</b><br>%{text}<extra></extra>`};
}

function errors(points) {
  return {type: "data", symmetric: false, thickness: 1.3, width: 3,
    array: points.map(r => Math.max(0, r.high - r.rate)),
    arrayminus: points.map(r => Math.max(0, r.rate - r.low))};
}

function bar(name, x, y, text) {
  return {type: "bar", name, x, y, marker: {color: colors[name]}, hovertext: text,
    hovertemplate: `<b>%{x}</b> · ${name}<br>%{hovertext}<extra></extra>`};
}

function competition() {
  panel(1);
  const associates = m.decided(by(rows, "category", "Associate"));
  const trend = m.unique(associates, "format").map(fmt => {
    const sample = by(associates, "format", fmt);
    const yearList = m.unique(sample, "year");
    const points = [];
    for (let year = yearList[0]; year <= yearList.at(-1); year++) {
      const start = Math.max(year - 4, rows[0].year);
      const d = m.rates(sample.filter(r => r.year >= start && r.year <= year), true);
      points.push({year, ...d, tip: `${start}–${year} · ${label(d)}<br>${interval(d)}`});
    }
    return line(fmt, points.map(d => d.year), points.map(d => d.rate), points.map(d => d.tip));
  });
  // Leave room below zero for markers, even when every win rate is zero.
  const peak = Math.max(10, ...trend.flatMap(trace => trace.y));
  plot(`Associate win rate against Full Members over five-year windows`, trend, "5-year window ending in", "winrate against full member nations", {
    height: 320, xaxis: {tickformat: "d", dtick: narrow.matches ? 4 : 2},
    yaxis: {range: [-0.1 * peak, 1.1 * peak], ticksuffix: "%", zeroline: true, zerolinecolor: "#c5d5dc"}
  });

  panel(2);
  const [single, fmt] = detail();
  note(`${fmt} · Hover over a bar or a zero-rate dot for match results.`);
  const sample = by(associates, "format", fmt);
  const losses = teams(sample).map(team => ({team, ...m.rates(by(sample, "team", team), true)}))
    .sort((a, b) => b.rate - a.rate || a.team.localeCompare(b.team));
  const resultTip = d => `${d.wins} losses in ${d.n} decided matches · ${pct(d.rate)}`;
  const zero = losses.filter(d => d.rate === 0);
  const seriesQ2 = losses.length ? [{
    type: "bar", orientation: "h", x: losses.map(d => d.rate),
    y: losses.map(d => d.team),
    marker: {color: losses.map(d => colors[d.team])}, showlegend: false,
    hovertext: losses.map(resultTip),
    hovertemplate: "%{y}<br>%{hovertext}<extra></extra>"
  }] : [];
  if (zero.length) seriesQ2.push({
    type: "scatter", mode: "markers", x: zero.map(d => d.rate), y: zero.map(d => d.team),
    marker: {size: 9, color: zero.map(d => colors[d.team])}, showlegend: false,
    hovertext: zero.map(resultTip), hovertemplate: "%{y}<br>%{hovertext}<extra></extra>"
  });
  plot(`Full Member loss rates against Associates · ${fmt}`, seriesQ2, "Loss rate against Associates", "", {height: 410,
    xaxis: {showgrid: true, ticksuffix: "%", range: [-1, Math.min(101, (losses[0]?.rate || 10) * 1.08)]},
    yaxis: {autorange: "reversed", showgrid: false}});

  panel(3);
  segments(pagePanel, "approach", "Measure", ["strike", "boundary", "dot"], data.measures);
  const eras = ["All years", ...m.unique(single, "era")];
  if (!eras.includes(state.era)) state.era = eras[0];
  select(el(pagePanel, "div", "Five-year era", "inline"), "era", "Five-year era", eras);
  const selected = state.era === eras[0] ? single : by(single, "era", state.era);
  const series = [];
  for (const category of ["Full Member", "Associate"]) {
    const games = by(selected, "category", category).filter(r => r.balls > 0);
    if (!games.length) continue;
    const names = teams(games);
    const measures = names.map(team => m.scoring(by(games, "team", team)));
    series.push(bar(category + "s", names, measures.map(d => d[state.approach]),
      measures.map(d => `${fixed(d[state.approach], 2)} · ${d.n} innings<br>${number(d.balls)} legal balls · ${number(d.runs)} batter runs`)));
  }
  plot(`${data.measures[state.approach]} against Full Members and Associates · ${fmt}`, series, "", data.measures[state.approach], {
    height: narrow.matches ? 415 : 370,
    xaxis: {categoryorder: "category ascending", tickangle: narrow.matches ? -55 : "auto"}
  });
  note(`${fmt} · Opponents are classified by membership on match day. Boundary share uses batter runs. Dot rate uses legal balls with zero team runs.`);
}

function dots(results, defense) {
  return results.map(d => ({
    type: "scatter", name: d.team, mode: "markers", showlegend: true,
    x: [defense ? d.gap : d.std], y: [defense ? d.rate : d.mean],
    marker: {size: defense ? 4 * Math.sqrt(d.n) : 16, color: colors[d.team], opacity: 0.86,
      line: {width: 1, color: "white"}},
    hovertemplate: `<b>${d.team}</b><br>` + (defense ?
      `${label(d)}<br>${interval(d)}<br>${fixed(d.gap)} runs vs benchmark` :
      `${d.n} innings · ${pct(d.boundary)} from boundaries<br>Mean ${fixed(d.mean, 2)} · SD ${fixed(d.std, 2)}`) + "<extra></extra>"
  }));
}

function batting() {
  panel(4);
  const [single, fmt] = detail();
  note(`${fmt} · Further left means more consistent. Dotted lines mark the ${teams(full).length}-team means. Minimum 10 innings.`);
  const ref = m.identity(by(full, "format", fmt));
  const x = m.sum(ref, "std") / ref.length, y = m.sum(ref, "mean") / ref.length;
  const guide = {type: "line", line: {color: "#849ba8", dash: "dot"}, layer: "below"};
  plot(`Average innings run rate and variability by team · ${fmt}`, dots(m.identity(single), false), "Run rate variability (standard deviation)", "Mean innings run rate", {
    height: narrow.matches ? 510 : 425, shapes: [
      {...guide, x0: x, x1: x, y0: 0, y1: 1, yref: "paper"},
      {...guide, y0: y, y1: y, x0: 0, x1: 1, xref: "paper"}
    ]
  });

  panel(5);
  note(`${fmt} · Wins only. Batting positions follow first appearance at either end. Shares exclude extras.`);
  const wins = m.group(single.filter(r => r.decided && r.won && r.batter_runs > 0), "team");
  const results = Object.entries(wins).map(([name, matches]) => {
    const runs = m.sum(matches, "batter_runs");
    return {name, matches, runs, topShare: m.percent(m.sum(matches, "top"), runs)};
  }).sort((a, b) => b.topShare - a.topShare || a.name.localeCompare(b.name));
  const series = [["top", "Top 3", navy], ["middle", "4–7", teal], ["lower", "8–11", "#e58a4e"]]
    .map(([key, name, color]) => ({
      type: "bar", orientation: "h", name, marker: {color}, y: results.map(r => r.name),
      x: results.map(r => m.percent(m.sum(r.matches, key), r.runs)),
      texttemplate: "%{x:.0f}%", textposition: "inside",
      hovertext: results.map(r => `${r.matches.length} innings · ${number(r.runs)} batter runs`),
      hovertemplate: `%{y}<br>${name} · %{x:.1f}%<br>%{hovertext}<extra></extra>`
    }));
  plot(`Share of batter runs by batting position in wins · ${fmt}`, results.length ? series : [], "Share of batter runs", "", {
    height: Math.max(300, results.length * 28 + 100), barmode: "stack",
    legend: {orientation: "h", y: 1.04, yanchor: "bottom", traceorder: "normal"},
    uniformtext: {minsize: 10, mode: "hide"}, xaxis: {range: [0, 100], ticksuffix: "%"},
    yaxis: {autorange: "reversed", showgrid: false}
  });
}

function pressure() {
  panel(6);
  segments(pagePanel, "phase", "Innings phase", ["All", ...data.phaseNames]);
  const lines = [];
  for (const fmt of m.unique(rows, "format")) {
    const grouped = m.group(by(rows, "format", fmt).flatMap(r => r.streaks)
      .filter(d => state.phase === "All" || d.phase === state.phase), "streak");
    if (!Object.keys(grouped).length) continue;
    const pts = Object.values(grouped).map(p => m.interval(m.sum(p, "events"), m.sum(p, "balls")));
    lines.push({...line(fmt, Object.keys(grouped).map(Number), pts.map(p => p.rate),
      pts.map(p => `${fixed(p.rate, 2)}% · ${number(p.wins)} wicket balls in ${number(p.n)}<br>${interval(p)}`)),
      error_y: errors(pts)});
  }
  plot(`Wicket probability by preceding dot-ball streak`, lines, "Consecutive dots before delivery", "Wicket probability", {
    xaxis: {tickvals: [0, 1, 2, 3, 4, 5, 6], ticktext: ["0", "1", "2", "3", "4", "5", "6+"]},
    yaxis: {ticksuffix: "%", rangemode: "tozero"}
  });
  note("Wicket on the next legal delivery. Any scoring ball resets the streak, including wides and no-balls. Lines show 95% Wilson intervals.");

  panel(7);
  const [single, fmt] = detail();
  const n = single.filter(r => r.required_rate != null).length;
  note(`${fmt} · Win rate after over ${fmt === "ODI" ? 40 : 15} in ${number(n)} ongoing chases. Darker cells indicate more wins. An asterisk marks fewer than 10 chases.`);
  const grid = m.chase(single);
  plot(`Chase win rate by required run rate and wickets left · ${fmt}`, n ? [{
    type: "heatmap", x: data.rateBins, y: data.wicketBins, z: grid.map(row => row.map(d => d.rate)),
    zmin: 0, zmax: 100, xgap: 3, ygap: 3, showscale: false, hoverongaps: false,
    colorscale: [[0, "#edf3f5"], [0.25, "#99d8cc"], [0.5, "#36a294"], [0.75, "#006452"], [1, "#003e37"]],
    text: grid.map(row => row.map(d => d.n ? `${fixed(d.rate, 0)}%${d.n < 10 ? "*" : ""}` : "")),
    texttemplate: "%{text}", textfont: {size: narrow.matches ? 9 : 13},
    hovertext: grid.map(row => row.map(d => `${label(d)}<br>${interval(d)}`)),
    hovertemplate: "%{x} required · %{y} wickets left<br>%{hovertext}<extra></extra>"
  }] : [], "Required runs per over", "Wickets remaining", {height: 375});
  note("Only decided, standard-length games with a consistent target and over count qualify.");
}

function bowling() {
  panel(8);
  const [single, fmt] = detail();
  note(`${fmt} · Bubble area represents decided defenses. The benchmark is the five-year format mean at that ground when at least 20 games are available, otherwise the format and era mean. Minimum 10 defenses.`);
  plot(`Defense win rate for below-benchmark totals · ${fmt}`, dots(m.defenses(single), true), "Mean runs relative to benchmark", "Successful defenses", {
    height: narrow.matches ? 500 : 420, yaxis: {rangemode: "tozero", ticksuffix: "%"}
  });

  panel(9);
  segments(pagePanel, "phaseMetric", "Measure", ["run_rate", "wicket_rate", "dot"], data.measures);
  const order = ["Both innings", "First", "Second"];
  segments(el(pagePanel, "div", "Innings", "inline"), "order", "Innings", order);
  const innings = order.indexOf(state.order);
  const games = m.decided(single).filter(r => !innings || r.innings_id === innings);
  const bars = [];
  for (const outcome of ["Win", "Loss"]) {
    const groups = m.group(by(games, "won", outcome === "Win").flatMap(r => r.phases), "phase");
    const phases = data.phaseNames.filter(phase => groups[phase]);
    if (!phases.length) continue;
    const points = phases.map(phase => {
      const plays = groups[phase], balls = m.sum(plays, "balls");
      return {n: plays.length, balls, run_rate: 6 * m.sum(plays, "runs") / balls,
        wicket_rate: m.percent(m.sum(plays, "wickets"), balls), dot: m.percent(m.sum(plays, "dots"), balls)};
    });
    bars.push({...bar(outcome, phases, points.map(d => d[state.phaseMetric]),
      points.map(d => `${fixed(d[state.phaseMetric], 2)} · ${number(d.n)} innings · ${number(d.balls)} legal balls`)),
      texttemplate: "%{y:.2f}", textposition: "auto"});
  }
  plot(`${data.measures[state.phaseMetric]} by innings phase in wins and losses · ${fmt}`, bars, "", data.measures[state.phaseMetric], {xaxis: {categoryorder: "array", categoryarray: data.phaseNames}});
  note("Opening, middle and death overs cover " + (fmt === "ODI" ? "1–10, 11–40 and 41–50 in ODIs." : "1–6, 7–15 and 16–20 in T20Is."));
}

function adaptation() {
  panel(10);
  const profiles = m.profile(rows, full);
  const names = Object.keys(profiles).sort();
  if (!names.length) {
    note("Choose both formats and include at least 10 decided games per team in each format.", "notice");
  } else {
    const defaults = ["Australia", "India", "Pakistan"].filter(team => names.includes(team));
    if (state.radar === null || (state.radar.length && !state.radar.some(t => names.includes(t)))) {
      state.radar = defaults.length ? defaults : names.slice(0, 3);
    }
    state.radar = state.radar.filter(t => names.includes(t));
    multi(pagePanel, "radar", "Compare teams", "Select teams", names);
    const theta = ["ODI batting", "ODI bowling", "ODI wins", "T20I batting", "T20I bowling", "T20I wins", "ODI batting"];
    const series = state.radar.map(team => {
      const values = [...profiles[team], profiles[team][0]];
      return {
        type: "scatterpolar", name: team, theta, r: values.map(d => d.index),
        mode: "lines+markers", line: {color: colors[team]},
        text: values.map(d => `Index ${fixed(d.index)} · Raw ${fixed(d.value, 2)}<br>${d.n} decisions`),
        hovertemplate: `<b>${team}</b> · %{theta}<br>%{text}<extra></extra>`
      };
    });
    if (series.length) series.push({type: "scatterpolar", name: "Cohort mean", theta, r: theta.map(() => 100),
      mode: "lines", line: {dash: "dot", color: "#6c8190"}, hoverinfo: "skip"});
    if (series.length) plot(`ODI and T20I batting, bowling and win indices`, series, "", "", {height: narrow.matches ? 395 : 470,
      polar: {radialaxis: {rangemode: "tozero", angle: 90}, angularaxis: {direction: "clockwise"}},
      margin: {t: 60, l: 74, r: 74, b: 30}, legend: {orientation: "h", y: 1.1, yanchor: "bottom"}});
    else note("Select teams to compare.", "notice");
    note(`100 marks the ${teams(full).length}-team mean for each format. Higher scores mean faster batting, fewer runs conceded per over or a higher win rate. Minimum 10 decisions per format.`);
  }

  panel(11);
  segments(pagePanel, "evolution", "Measure", ["boundary", "dot", "run_rate"], data.measures);
  const lines = [];
  for (const fmt of m.unique(rows, "format")) {
    const sample = by(rows, "format", fmt).filter(r => r.balls > 0);
    if (!sample.length) continue;
    const dates = m.unique(sample, "year");
    const series = dates.map(year => m.scoring(by(sample, "year", year)));
    lines.push(line(fmt, dates, series.map(d => d[state.evolution]),
      series.map((d, i) => `${dates[i]} · ${fixed(d[state.evolution], 2)}<br>${d.n} innings · ${number(d.balls)} legal balls`)));
  }
  plot(`Annual ${data.measures[state.evolution].toLowerCase()} by format`, lines, "Year", data.measures[state.evolution], {xaxis: {tickformat: "d", dtick: narrow.matches ? 4 : 2}});
  note("Annual rates pool the selected teams’ batting innings. Early and partial years can be sparse.");
}

function tournaments() {
  panel(12);
  const [single, fmt] = detail();
  toggle(pagePanel, "paired", "Compare only editions where the team played both stages");
  toggle(pagePanel, "strong", "Limit to opponents who won at least half their recent games");
  note(`${fmt} · The performance drop index subtracts knockout win percentage from group win percentage. An asterisk marks fewer than 10 decisions in either stage. Recent form uses up to 20 prior decisions, with at least 10 required.`);
  const results = m.tournament(single, state.paired, state.strong);
  const teamLabel = d => d.team + (d.small ? " *" : "");
  const series = results.filter(d => d.drop != null).map(d => ({
    type: "scatter", mode: "lines", showlegend: false, hoverinfo: "skip",
    x: [d.groups.rate, d.knockouts.rate], y: [teamLabel(d), teamLabel(d)], line: {color: "#b5c8cf", width: 4}
  }));
  for (const [key, name, color, symbol] of [["groups", "Group", teal, "circle"], ["knockouts", "Knockout", coral, "diamond"]]) {
    const points = results.filter(d => d[key].n);
    if (points.length) series.push({type: "scatter", mode: "markers", name, marker: {color, symbol, size: 13},
      x: points.map(d => d[key].rate), y: points.map(teamLabel),
      text: points.map(d => `${label(d[key])}<br>${interval(d[key])}`),
      hovertemplate: `%{y} · ${name}<br>%{text}<extra></extra>`});
  }
  plot(`Group and knockout win rates by team · ${fmt}`, series, "Win rate", "", {height: Math.max(260, results.length * 39 + 95),
    yaxis: {categoryorder: "array", categoryarray: results.map(teamLabel), autorange: "reversed"},
    xaxis: {ticksuffix: "%", range: [-3, 103], showgrid: true}});
  if (results.length) table(["Team", "Group %", "Group games", "Knockout %", "Knockout games", "Drop (pp)"],
    results.map(d => [d.team, fixed(d.groups.rate), d.groups.n, fixed(d.knockouts.rate), d.knockouts.n, fixed(d.drop)]));

  segments(pagePanel, "stage", "Stage", ["Both", "Semi-final", "Final"]);
  const bars = [];
  for (const stage of ["Semi-final", "Final"]) {
    const points = results.filter(d => d[stage].n && (state.stage === "Both" || state.stage === stage));
    if (points.length) bars.push({
      ...bar(stage, points.map(d => d.team), points.map(d => d[stage].rate), points.map(d => label(d[stage]))),
      text: points.map(d => `${d[stage].wins}/${d[stage].n}`),
      marker: {color: stage === "Final" ? teal : navy}, textposition: "outside", cliponaxis: false
    });
  }
  plot(`${state.stage === "Both" ? "Semi-final and final" : state.stage} win rates by team · ${fmt}`, bars, "", "Win rate", {yaxis: {range: [0, 116], dtick: 25, ticksuffix: "%"}});
  note("Labels show wins per decided match. A missing bar means no decisions in that stage.");
  el(pagePanel, "h3", "Knockout qualification");
  note("Uses entire editions for the selected entrants, including group exits. Only complete knockout brackets qualify. The 2024 T20 World Cup is missing one semi-final.");
  table(["Team", "Entered", "Reached", "Rate %", "95% low", "95% high"],
    m.qualification(single, full, stages).map(d => [d.team, d.n, d.wins, fixed(d.rate), fixed(d.low), fixed(d.high)]));
}

function render() {
  const main = $("#content");
  const container = $("#analysis");
  const focusable = "button, input, select, summary";
  const active = [...container.querySelectorAll(focusable)].indexOf(document.activeElement);
  const radar = $("#q10 details");
  const keepOpen = radar?.open;
  const scroll = radar?.querySelector("div").scrollTop;
  // Keep the page scrollable while Plotly removes and rebuilds the charts.
  main.style.minHeight = `${main.getBoundingClientRect().height}px`;
  for (const div of container.querySelectorAll(".chart")) Plotly.purge(div);
  container.replaceChildren();
  rows = filtered();
  overview();
  if (rows.length) {
    [competition, batting, pressure, bowling, adaptation, tournaments][page]();
  } else {
    const empty = el(container, "section", "No matches meet these filters. ");
    el(empty, "button", "Reset filters", "reset").onclick = reset;
  }
  if (keepOpen && $("#q10 details")) {
    $("#q10 details").open = true;
    $("#q10 details div").scrollTop = scroll;
  }
  if (active >= 0) container.querySelectorAll(focusable)[active]?.focus({preventScroll: true});
  main.style.minHeight = "";
}

function navigate() {
  page = Math.max(0, sections.findIndex(([slug]) => `#${slug}` === location.hash));
  for (const [i, link] of document.querySelectorAll("nav a").entries()) {
    if (i === page) link.setAttribute("aria-current", "page");
    else link.removeAttribute("aria-current");
  }
  if (state) {
    filters();
    render();
  } else reset();
  playScene($("#section-scene"), sections[page][0]);
  window.scrollTo(0, 0);
}

async function start() {
  const response = await fetch("data.json?v=q1-label");
  if (!response.ok || !window.Plotly) throw new Error("Missing chart or data file");
  data = await response.json();
  full = m.unpack(data);
  function applyChartTheme() {
    colors = {...data.colors};
    if (document.documentElement.dataset.theme === "dark") {
      for (const [name, color] of Object.entries(colors)) {
        const channels = color.slice(1).match(/../g).map(hex => parseInt(hex, 16));
        colors[name] = "rgb(" + channels.map(c => Math.round(c + (255 - c) * 0.36)).join(",") + ")";
      }
      navy = "#749fc6"; teal = "#45b8a5"; coral = "#f38f69";
    } else {
      navy = "#203f5d"; teal = "#00796d"; coral = "#ce532d";
    }
  }
  applyChartTheme();
  window.addEventListener("themechange", () => { applyChartTheme(); if (state) render(); });
  years = m.unique(full, "year");
  stages = ["Group", ...data.knockouts];
  for (const [slug, name, icon] of sections) {
    const link = el($("nav"), "a");
    link.href = `#${slug}`;
    link.innerHTML = `<svg viewBox="0 0 24 24" width="18" height="18" aria-hidden="true"
      fill="none" stroke="currentColor" stroke-width="1.8" stroke-linecap="round"
      stroke-linejoin="round"><path d="${icon}"/></svg>`;
    link.append(name);
    link.onclick = () => menu(false);
  }
  $("#csv").onclick = download;
  $(".reset").onclick = reset;
  $("#menu").onclick = () => menu(true);
  $("#scrim").onclick = $("#close").onclick = $("#show").onclick = () => menu(false);
  document.addEventListener("keydown", e => {
    if (e.key === "Escape" && document.body.classList.contains("open")) menu(false);
  });
  mobile.addEventListener("change", () => menu(false));
  narrow.addEventListener("change", render);
  window.addEventListener("hashchange", navigate);
  navigate();
  $("#status").hidden = true;
}

start().catch(error => {
  $("#status").textContent = "Could not load the dashboard. Reload this page or open the PDF report from the menu.";
  console.error(error);
});
