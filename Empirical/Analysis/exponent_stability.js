// Exponent stability across subjects (HIRM P0).
//
// mc_exponent_fit.js fits C = Phi^a * R^b * D^g on one pooled random
// subsample, so it cannot say whether the exponents are a property of the
// theory or of which subjects happened to be pooled. This script fits the
// grid separately for each subject, then does leave-one-subject-out (LOSO):
// pick the best exponents on 8 subjects, score them on the 9th.
//
// Target is the ordinal stage rank (W 5 > R 4 > N1 3 > N2 2 > N3 1 > N4 0),
// scored by Spearman rho with average ranks for ties. Stages are heavily
// tied (6 levels), so the tie handling in mc_exponent_fit.js (ordinal ranks)
// is not reused here.
//
// Usage: node Empirical/Analysis/exponent_stability.js [--r R_theory|R_obs] [--out file.json]
'use strict';
const fs = require('fs');
const path = require('path');

const STAGE_ORDER = {
  'Sleep stage W': 5, 'Sleep stage R': 4, 'Sleep stage 1': 3,
  'Sleep stage 2': 2, 'Sleep stage 3': 1, 'Sleep stage 4': 0,
};
const FLOOR = 0.001;
const PHI_GRID = [0.2, 0.4, 0.6, 0.8, 1.0, 1.2, 1.5, 2.0];
const R_GRID = [0.0, 0.01, 0.05, 0.1, 0.2, 0.5, 1.0];
// D grid extends below the 0.2 floor of mc_exponent_fit.js: that fit's best D
// exponent sat on the grid edge, so it could not say whether D is weak or off.
// Spearman is invariant to a common scale on (a, b, g), so only ratios are identified.
const D_GRID = [0.0, 0.05, 0.1, 0.2, 0.4, 0.6, 0.8, 1.0, 1.2, 1.5, 2.0];

// Average ranks (ties share the mean rank).
function averageRanks(values) {
  const n = values.length;
  const idx = Array.from({ length: n }, (_, i) => i);
  idx.sort((i, j) => values[i] - values[j]);
  const ranks = new Array(n);
  let i = 0;
  while (i < n) {
    let j = i;
    while (j + 1 < n && values[idx[j + 1]] === values[idx[i]]) j++;
    const r = (i + j) / 2 + 1;
    for (let k = i; k <= j; k++) ranks[idx[k]] = r;
    i = j + 1;
  }
  return ranks;
}

function pearson(x, y) {
  const n = x.length;
  let mx = 0, my = 0;
  for (let i = 0; i < n; i++) { mx += x[i]; my += y[i]; }
  mx /= n; my /= n;
  let num = 0, dx = 0, dy = 0;
  for (let i = 0; i < n; i++) {
    num += (x[i] - mx) * (y[i] - my);
    dx += (x[i] - mx) ** 2;
    dy += (y[i] - my) ** 2;
  }
  return dx === 0 || dy === 0 ? 0 : num / Math.sqrt(dx * dy);
}

// Spearman with a precomputed target rank vector.
function spearmanVsRanks(scores, targetRanks) {
  return pearson(averageRanks(scores), targetRanks);
}

function buildGrid() {
  const combos = [];
  for (const a of PHI_GRID) for (const b of R_GRID) for (const g of D_GRID) combos.push({ a, b, g });
  return combos;
}

// log-space score: monotone in Phi^a R^b D^g, so Spearman is unchanged.
function logScores(rows, c) {
  return rows.map(r =>
    c.a * Math.log(Math.max(r.Phi, FLOOR)) +
    c.b * Math.log(Math.max(r.R, FLOOR)) +
    c.g * Math.log(Math.max(r.D, FLOOR)));
}

// rhoMatrix[s][k] = Spearman of combo k within subject s.
function rhoMatrix(bySubject, combos) {
  const subjects = Object.keys(bySubject);
  const out = {};
  for (const s of subjects) {
    const rows = bySubject[s];
    const tr = averageRanks(rows.map(r => r.target));
    out[s] = combos.map(c => spearmanVsRanks(logScores(rows, c), tr));
  }
  return out;
}

function argmax(arr) {
  let best = 0;
  for (let i = 1; i < arr.length; i++) if (arr[i] > arr[best]) best = i;
  return best;
}

// Spearman only sees the ordering of a*logPhi + b*logR + g*logD, so (a, b, g)
// is identified only up to a positive common scale, and when b = g = 0 the
// value of a is not identified at all (every a > 0 ranks the same; any
// difference between them is float noise). Report that case as a = 1.
function canonical(c) {
  return c.b === 0 && c.g === 0 ? { a: 1, b: 0, g: 0 } : c;
}

function median(xs) {
  const s = xs.slice().sort((a, b) => a - b);
  const m = s.length >> 1;
  return s.length % 2 ? s[m] : (s[m - 1] + s[m]) / 2;
}

function quantile(xs, q) {
  const s = xs.slice().sort((a, b) => a - b);
  const pos = (s.length - 1) * q;
  const lo = Math.floor(pos), hi = Math.ceil(pos);
  return s[lo] + (s[hi] - s[lo]) * (pos - lo);
}

function mean(xs) { return xs.reduce((a, b) => a + b, 0) / xs.length; }

function edgeHits(perSubject) {
  const edge = (v, grid) => v === grid[0] || v === grid[grid.length - 1];
  const out = { a: 0, b: 0, g: 0 };
  for (const p of perSubject) {
    if (edge(p.best.a, PHI_GRID)) out.a++;
    if (edge(p.best.b, R_GRID)) out.b++;
    if (edge(p.best.g, D_GRID)) out.g++;
  }
  return out;
}

// Per-subject best exponents, spread, and LOSO transfer.
function analyse(bySubject, combos) {
  const subjects = Object.keys(bySubject);
  const rho = rhoMatrix(bySubject, combos);
  const unitIdx = combos.findIndex(c => c.a === 1 && c.b === 1 && c.g === 1);
  const phiOnlyIdx = combos.findIndex(c => c.a === 1.0 && c.b === 0 && c.g === 0);

  const perSubject = subjects.map(s => {
    const k = argmax(rho[s]);
    return { subject: s, n: bySubject[s].length, best: canonical(combos[k]), rho: rho[s][k], rhoUnit: rho[s][unitIdx] };
  });

  const loso = subjects.map(held => {
    const train = subjects.filter(s => s !== held);
    const trainMean = combos.map((_, k) => mean(train.map(s => rho[s][k])));
    const k = argmax(trainMean);
    return {
      held_out: held,
      chosen: canonical(combos[k]),
      rho_held_out: rho[held][k],
      rho_unit_held_out: rho[held][unitIdx],
      rho_subject_best: perSubject.find(p => p.subject === held).rho,
    };
  });

  const spread = {};
  for (const key of ['a', 'b', 'g']) {
    const vals = perSubject.map(p => p.best[key]);
    spread[key] = {
      min: Math.min(...vals), q25: quantile(vals, 0.25), median: median(vals),
      q75: quantile(vals, 0.75), max: Math.max(...vals),
    };
  }
  // Edge hits on a are meaningless in the Phi-only case (a unidentified); count b and g only.
  // Share of subjects whose best R exponent is at or below 0.05 ("R switched off").
  const rOffShare = perSubject.filter(p => p.best.b <= 0.05).length / perSubject.length;

  const allMean = combos.map((_, k) => mean(subjects.map(s => rho[s][k])));
  // How much does the best combination that keeps D alive (g >= 0.05, any R) lose to Phi alone?
  const dAlive = combos.map((c, k) => (c.g >= 0.05 ? k : -1)).filter(k => k >= 0);
  const margin = perSubject.map(p => {
    const k = dAlive.reduce((b, j) => (rho[p.subject][j] > rho[p.subject][b] ? j : b), dAlive[0]);
    return { subject: p.subject, best_with_D: combos[k], rho_best_with_D: rho[p.subject][k], phi_only_minus_best_with_D: rho[p.subject][phiOnlyIdx] - rho[p.subject][k] };
  });
  const pooledBest = argmax(allMean);

  return {
    n_subjects: subjects.length,
    pooled_best: { ...canonical(combos[pooledBest]), mean_rho: allMean[pooledBest] },
    // Subjects whose best fit is Phi alone (R and D exponents both 0).
    phi_only_best_share: perSubject.filter(p => p.best.b === 0 && p.best.g === 0).length / perSubject.length,
    unit_mean_rho: allMean[unitIdx],
    phi_only_mean_rho: allMean[phiOnlyIdx],
    d_alive_margin: margin,
    // Subjects whose best fit lies on a grid edge (a bound, not an interior optimum).
    edge_hits: edgeHits(perSubject),
    per_subject: perSubject,
    spread,
    r_off_share: rOffShare,
    loso,
    loso_mean_rho: mean(loso.map(l => l.rho_held_out)),
    loso_mean_rho_unit: mean(loso.map(l => l.rho_unit_held_out)),
    loso_mean_rho_subject_best: mean(loso.map(l => l.rho_subject_best)),
    _phiOnlyIdx: phiOnlyIdx,
  };
}

function parseCSV(filepath, rKey) {
  const lines = fs.readFileSync(filepath, 'utf8').trim().split(/\r?\n/);
  const header = lines[0].split(',').map(h => h.trim());
  const col = n => header.indexOf(n);
  const iPhi = col('Phi'), iR = col(rKey), iD = col('D_eff'), iStage = col('stage'), iSub = col('subject');
  const rows = [];
  for (let i = 1; i < lines.length; i++) {
    const v = lines[i].split(',');
    const stage = (v[iStage] || '').trim();
    if (!(stage in STAGE_ORDER)) continue;
    const Phi = parseFloat(v[iPhi]), R = parseFloat(v[iR]), D = parseFloat(v[iD]);
    if ([Phi, R, D].some(Number.isNaN)) continue;
    rows.push({ Phi, R, D, target: STAGE_ORDER[stage], subject: v[iSub].trim() });
  }
  return rows;
}

function loadBySubject(dir, rKey) {
  const bySubject = {};
  const files = fs.readdirSync(dir).filter(f => /^S\d+_R\d+\.csv$/.test(f)).sort();
  for (const f of files) {
    for (const r of parseCSV(path.join(dir, f), rKey)) {
      (bySubject[r.subject] = bySubject[r.subject] || []).push(r);
    }
  }
  return bySubject;
}

function fmt(c) { return `Phi^${c.a} R^${c.b} D^${c.g}`; }

function main() {
  const args = process.argv.slice(2);
  const arg = (name, dflt) => { const i = args.indexOf(name); return i >= 0 ? args[i + 1] : dflt; };
  const rKey = arg('--r', 'R_theory');
  const root = path.resolve(__dirname, '..', '..');
  const dir = path.join(root, 'Empirical', 'Results', 'Sleep_EDF_Batch');
  const outFile = arg('--out', path.join(root, 'Empirical', 'Results', 'MC_Additive_Audit', `exponent_stability_${rKey}.json`));

  const combos = buildGrid();
  const bySubject = loadBySubject(dir, rKey);
  const res = analyse(bySubject, combos);
  delete res._phiOnlyIdx;
  res.r_column = rKey;
  res.grid = { phi: PHI_GRID, r: R_GRID, d: D_GRID };

  console.log(`R column: ${rKey}; subjects: ${res.n_subjects}`);
  console.log(`Pooled best (mean of per-subject rho): ${fmt(res.pooled_best)} rho=${res.pooled_best.mean_rho.toFixed(4)}; unit rho=${res.unit_mean_rho.toFixed(4)}`);
  for (const p of res.per_subject) {
    console.log(`  S${p.subject} n=${p.n} best ${fmt(p.best)} rho=${p.rho.toFixed(4)} unit=${p.rhoUnit.toFixed(4)}`);
  }
  console.log('Spread of per-subject best exponents:', JSON.stringify(res.spread));
  console.log(`Phi alone (a=1,b=0,g=0) mean rho=${res.phi_only_mean_rho.toFixed(4)}; subjects whose best sits on a grid edge: ${JSON.stringify(res.edge_hits)}`);
  console.log('Phi alone minus best D-alive combo, per subject: ' + res.d_alive_margin.map(m => `${m.subject}:${m.phi_only_minus_best_with_D.toFixed(4)}(${fmt(m.best_with_D)})`).join(' '));
  console.log(`Subjects whose best fit is Phi alone (R and D exponents 0): ${(res.phi_only_best_share * 100).toFixed(0)}%`);
  console.log(`Subjects with R exponent <= 0.05: ${(res.r_off_share * 100).toFixed(0)}%`);
  console.log(`LOSO mean held-out rho: fitted ${res.loso_mean_rho.toFixed(4)}, unit ${res.loso_mean_rho_unit.toFixed(4)}, own-best ${res.loso_mean_rho_subject_best.toFixed(4)}`);

  fs.writeFileSync(outFile, JSON.stringify(res, null, 2));
  console.log(`Saved ${outFile}`);
}

module.exports = { averageRanks, spearmanVsRanks, buildGrid, logScores, rhoMatrix, analyse, quantile, median };

if (require.main === module) main();
