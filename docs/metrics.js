// Calculations follow metrics.py. Keep match and team-appearance denominators distinct.

function unpack(data) {
  const record = (columns, values) => Object.fromEntries(columns.map((key, i) => [key, values[i]]));
  const rows = data.appearances.map(values => record(data.columns, values));
  for (const link of ["recovery", "phases", "streaks"]) {
    for (const row of rows) row[link] = [];
    const {columns, data: values} = data[link];
    for (const list of values) {
      const {index, ...entry} = record(columns, list);
      if ("phase" in entry) entry.phase = data.phaseNames[entry.phase];
      rows[index][link].push(entry);
    }
    delete data[link];
  }
  delete data.appearances;
  return rows;
}

const sum = (rows, key) => rows.reduce((n, row) => n + Number(row[key]), 0);
const unique = (rows, key) => [...new Set(rows.map(row => row[key]))].sort();
const group = (rows, key) => Object.groupBy(rows, row => row[key]);
const percent = (x, y) => y ? x * 100 / y : null;
const decided = rows => rows.filter(row => row.decided);

function interval(wins, n) {
  if (!n) return {wins, n, rate: null, low: null, high: null};
  const p = wins / n, z = 1.96, k = z * z / n;
  const middle = (p + k / 2) / (1 + k);
  const delta = z * Math.sqrt((p * (1 - p) + k / 4) / n) / (1 + k);
  return {wins, n, rate: 100 * p, low: 100 * Math.max(0, middle - delta),
    high: 100 * Math.min(1, middle + delta)};
}

function rates(rows, upset = false) {
  const sample = decided(rows);
  const won = sum(sample, "won");
  return interval(upset ? sample.length - won : won, sample.length);
}

function scoring(rows) {
  const sample = rows.filter(r => r.balls > 0);
  const balls = sum(sample, "balls"), runs = sum(sample, "batter_runs");
  return {
    n: sample.length, balls, runs,
    strike: percent(runs, sum(sample, "faced")),
    boundary: percent(sum(sample, "boundary_runs"), runs),
    dot: percent(sum(sample, "dots"), balls),
    run_rate: balls ? 6 * sum(sample, "runs") / balls : null
  };
}

function identity(rows) {
  const results = [];
  for (const [team, games] of Object.entries(group(rows.filter(r => r.balls > 0), "team"))) {
    if (games.length < 10) continue;
    const mean = sum(games, "rr") / games.length;
    const variance = games.reduce((acc, r) => acc + (r.rr - mean) ** 2, 0) / (games.length - 1);
    results.push({team, mean, std: Math.sqrt(variance), ...scoring(games)});
  }
  return results;
}

function defenses(rows) {
  const sample = decided(rows).filter(r => r.standard && r.innings_id === 1 && r.runs < r.benchmark);
  return Object.entries(group(sample, "team")).filter(([, games]) => games.length >= 10)
    .map(([team, games]) => ({team, ...rates(games),
      gap: (sum(games, "runs") - sum(games, "benchmark")) / games.length}));
}

function chase(rows) {
  const cells = Array.from({length: 5}, () => Array.from({length: 7}, () => []));
  for (const row of rows) {
    if (row.required_rate == null || !row.wickets_left) continue;
    const x = [4, 6, 8, 10, 12, 14, Infinity].findIndex(limit => row.required_rate < limit);
    cells[Math.ceil(row.wickets_left / 2) - 1][x].push(row);
  }
  return cells.map(line => line.map(cell => rates(cell)));
}

function profile(rows, full) {
  function measures(games) {
    return [6 * sum(games, "runs") / sum(games, "balls"),
      6 * sum(games, "conceded") / sum(games, "bowled"), rates(games).rate];
  }
  const result = {};
  for (const fmt of ["ODI", "T20I"]) {
    const base = Object.values(group(full.filter(r => r.format === fmt), "team")).map(measures);
    const ref = [0, 1, 2].map(i => sum(base, i) / base.length);
    for (const [team, games] of Object.entries(group(rows.filter(r => r.format === fmt), "team"))) {
      const n = decided(games).length;
      if (n < 10) continue;
      const series = result[team] ??= [];
      measures(games).forEach((value, i) => series.push({
        value, n, index: 100 * (i === 1 ? ref[i] / value : value / ref[i])
      }));
    }
  }
  return Object.fromEntries(Object.entries(result).filter(([, values]) => values.length === 6));
}

function tournament(rows, paired, strong) {
  const results = [];
  if (strong) rows = rows.filter(r => r.opponent_form >= 0.5);
  for (const [team, matches] of Object.entries(group(rows, "team"))) {
    let games = matches;
    if (paired) {
      games = Object.values(group(matches, "edition")).filter(edition => {
        const sample = decided(edition);
        return sample.some(r => r.stage === "Group") && sample.some(r => r.stage !== "Group");
      }).flat();
    }
    if (!games.length) continue;
    const groups = rates(games.filter(r => r.stage === "Group"));
    const knockouts = rates(games.filter(r => r.stage !== "Group"));
    results.push({
      team, groups, knockouts,
      small: groups.n < 10 || knockouts.n < 10,
      drop: groups.n && knockouts.n ? groups.rate - knockouts.rate : null,
      "Semi-final": rates(games.filter(r => r.stage === "Semi-final")),
      Final: rates(games.filter(r => r.stage === "Final"))
    });
  }
  return results.sort((a, b) => Number(a.small) - Number(b.small) ||
    (!a.small && b.drop - a.drop) || a.team.localeCompare(b.team));
}

function qualification(rows, full, stages) {
  const results = [];
  for (const [team, selected] of Object.entries(group(rows, "team"))) {
    const editions = new Set(unique(selected, "edition"));
    const sample = full.filter(r => r.team === team && editions.has(r.edition) &&
      r.complete_bracket && stages.includes(r.stage));
    const entered = unique(sample, "edition").length;
    const reached = unique(sample.filter(r => r.stage !== "Group"), "edition").length;
    if (entered) results.push({team, ...interval(reached, entered)});
  }
  return results.sort((a, b) => a.team.localeCompare(b.team));
}
export {unpack, sum, unique, group, percent, decided, interval, rates, scoring,
  identity, defenses, chase, profile, tournament, qualification};
