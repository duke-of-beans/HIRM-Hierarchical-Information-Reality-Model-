// R independence test for the HIRM P0 item "may covary with Phi -> 2D not 3D".
//
// Uses the per-epoch Sleep-EDF batch (Empirical/Results/Sleep_EDF_Batch).
// Four checks, all within subject so subject identity cannot create a dimension:
//   1. partial Spearman of R vs stage given Phi (and given Phi + D), with a
//      subject-level bootstrap CI;
//   2. leave-one-subject-out logistic regression, log loss for the nested
//      feature sets {Phi}, {Phi,R}, {Phi,D}, {Phi,D,R}, with a paired
//      sign-flip test across subjects;
//   3. parallel analysis of the (Phi, R, D) rank correlation matrix: observed
//      eigenvalues vs the 95th percentile under independent within-subject
//      column shuffles, i.e. how many axes the data actually support;
//   4. the ceiling share of R (fraction of epochs at the 1.0 cap), which is the
//      operational-definition problem behind the LZC proxy.
//
// Usage: node Empirical/Analysis/r_independence_test.js [--r R_obs|R_theory] [--out file.json]
'use strict';
const fs = require('fs');
const path = require('path');

const STAGE_ORDER = {
  'Sleep stage W': 5, 'Sleep stage R': 4, 'Sleep stage 1': 3,
  'Sleep stage 2': 2, 'Sleep stage 3': 1, 'Sleep stage 4': 0,
};
const CONSCIOUS = new Set([5, 4]);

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
  if (n < 2) return 0;
  let mx = 0, my = 0;
  for (let i = 0; i < n; i++) { mx += x[i]; my += y[i]; }
  mx /= n; my /= n;
  let num = 0, dx = 0, dy = 0;
  for (let i = 0; i < n; i++) {
    const a = x[i] - mx, b = y[i] - my;
    num += a * b; dx += a * a; dy += b * b;
  }
  return dx === 0 || dy === 0 ? 0 : num / Math.sqrt(dx * dy);
}

function spearman(x, y) { return pearson(averageRanks(x), averageRanks(y)); }

function solve(A, b) {
  const n = b.length;
  const M = A.map((row, i) => row.slice().concat(b[i]));
  for (let c = 0; c < n; c++) {
    let p = c;
    for (let r = c + 1; r < n; r++) if (Math.abs(M[r][c]) > Math.abs(M[p][c])) p = r;
    [M[c], M[p]] = [M[p], M[c]];
    const piv = M[c][c];
    if (Math.abs(piv) < 1e-12) return new Array(n).fill(0);
    for (let k = c; k <= n; k++) M[c][k] /= piv;
    for (let r = 0; r < n; r++) {
      if (r === c) continue;
      const f = M[r][c];
      for (let k = c; k <= n; k++) M[r][k] -= f * M[c][k];
    }
  }
  return M.map(row => row[n]);
}

// Residual of y after least-squares regression on [1, ...controls].
function residualize(y, controls) {
  const k = controls.length;
  const X = y.map((_, i) => [1].concat(controls.map(c => c[i])));
  const XtX = Array.from({ length: k + 1 }, () => new Array(k + 1).fill(0));
  const Xty = new Array(k + 1).fill(0);
  for (let i = 0; i < y.length; i++) {
    for (let a = 0; a <= k; a++) {
      Xty[a] += X[i][a] * y[i];
      for (let b = 0; b <= k; b++) XtX[a][b] += X[i][a] * X[i][b];
    }
  }
  const w = solve(XtX, Xty);
  return y.map((v, i) => v - X[i].reduce((s, x, a) => s + x * w[a], 0));
}

function quantile(sorted, q) {
  const pos = (sorted.length - 1) * q;
  const lo = Math.floor(pos), hi = Math.ceil(pos);
  return sorted[lo] + (sorted[hi] - sorted[lo]) * (pos - lo);
}

function mean(xs) { return xs.reduce((a, b) => a + b, 0) / xs.length; }

function median(xs) {
  const s = xs.slice().sort((a, b) => a - b);
  const m = s.length >> 1;
  return s.length % 2 ? s[m] : (s[m - 1] + s[m]) / 2;
}

// Symmetric eigen-decomposition by cyclic Jacobi rotations.
function eigenvalues(A) {
  const n = A.length;
  const M = A.map(r => r.slice());
  for (let sweep = 0; sweep < 100; sweep++) {
    let off = 0;
    for (let p = 0; p < n; p++) for (let q = p + 1; q < n; q++) off += M[p][q] * M[p][q];
    if (off < 1e-18) break;
    for (let p = 0; p < n; p++) {
      for (let q = p + 1; q < n; q++) {
        if (Math.abs(M[p][q]) < 1e-15) continue;
        const theta = (M[q][q] - M[p][p]) / (2 * M[p][q]);
        const t = Math.sign(theta || 1) / (Math.abs(theta) + Math.sqrt(theta * theta + 1));
        const c = 1 / Math.sqrt(t * t + 1), s = t * c;
        for (let k = 0; k < n; k++) {
          const mkp = M[k][p], mkq = M[k][q];
          M[k][p] = c * mkp - s * mkq;
          M[k][q] = s * mkp + c * mkq;
        }
        for (let k = 0; k < n; k++) {
          const mpk = M[p][k], mqk = M[q][k];
          M[p][k] = c * mpk - s * mqk;
          M[q][k] = s * mpk + c * mqk;
        }
      }
    }
  }
  return M.map((row, i) => row[i]).sort((a, b) => b - a);
}

function correlationMatrix(columns) {
  const k = columns.length;
  const out = Array.from({ length: k }, () => new Array(k).fill(0));
  for (let i = 0; i < k; i++) {
    for (let j = i; j < k; j++) {
      const r = pearson(columns[i], columns[j]);
      out[i][j] = r; out[j][i] = r;
    }
  }
  return out;
}

function lcg(seed) {
  let s = seed >>> 0;
  return () => ((s = (s * 1664525 + 1013904223) >>> 0) / 4294967296);
}

function shuffleInPlace(a, rnd) {
  for (let i = a.length - 1; i > 0; i--) {
    const j = Math.floor(rnd() * (i + 1));
    const t = a[i]; a[i] = a[j]; a[j] = t;
  }
}

// Standardised logistic regression, L2 penalty on weights (intercept free).
function fitLogit(X, y, lambda = 1.0, iters = 50) {
  const n = X.length, k = X[0].length;
  const w = new Array(k + 1).fill(0);
  const design = X.map(row => [1].concat(row));
  for (let it = 0; it < iters; it++) {
    const g = new Array(k + 1).fill(0);
    const H = Array.from({ length: k + 1 }, () => new Array(k + 1).fill(0));
    for (let i = 0; i < n; i++) {
      const z = design[i].reduce((s, x, a) => s + x * w[a], 0);
      const p = 1 / (1 + Math.exp(-Math.max(-30, Math.min(30, z))));
      for (let a = 0; a <= k; a++) {
        g[a] += design[i][a] * (p - y[i]);
        for (let b = 0; b <= k; b++) H[a][b] += design[i][a] * design[i][b] * p * (1 - p);
      }
    }
    for (let a = 1; a <= k; a++) g[a] += lambda * w[a];
    for (let a = 1; a <= k; a++) H[a][a] += lambda;
    const step = solve(H, g);
    for (let a = 0; a <= k; a++) w[a] -= step[a];
  }
  return w;
}

function standardize(train, test) {
  const k = train[0].length;
  const mu = new Array(k).fill(0), sd = new Array(k).fill(0);
  for (const row of train) for (let a = 0; a < k; a++) mu[a] += row[a];
  for (let a = 0; a < k; a++) mu[a] /= train.length;
  for (const row of train) for (let a = 0; a < k; a++) sd[a] += (row[a] - mu[a]) ** 2;
  for (let a = 0; a < k; a++) sd[a] = Math.sqrt(sd[a] / train.length) || 1;
  const tf = row => row.map((v, a) => (v - mu[a]) / sd[a]);
  return { train: train.map(tf), test: test.map(tf) };
}

function predict(w, X) {
  return X.map(row => {
    const z = row.reduce((s, x, a) => s + x * w[a + 1], w[0]);
    return 1 / (1 + Math.exp(-Math.max(-30, Math.min(30, z))));
  });
}

// Leave-one-subject-out logistic regression. Returns per-subject held-out
// log loss, balanced accuracy at the prior-corrected 0.5 cut, and predictions.
function loso(rows, keys) {
  const subjects = [...new Set(rows.map(r => r.subject))].sort();
  const perSubject = {};
  const preds = new Array(rows.length).fill(0);
  const label = rows.map(r => (CONSCIOUS.has(r.target) ? 1 : 0));
  for (const s of subjects) {
    const trIdx = [], teIdx = [];
    rows.forEach((r, i) => (r.subject === s ? teIdx : trIdx).push(i));
    const Xtr = trIdx.map(i => keys.map(k => rows[i][k]));
    const Xte = teIdx.map(i => keys.map(k => rows[i][k]));
    const { train, test } = standardize(Xtr, Xte);
    const w = fitLogit(train, trIdx.map(i => label[i]));
    const p = predict(w, test);
    const prior = Math.log((1 - mean(trIdx.map(i => label[i]))) / mean(trIdx.map(i => label[i])));
    let ll = 0, correct = 0;
    p.forEach((pi, j) => {
      const i = teIdx[j], yi = label[i];
      const q = Math.max(1e-12, Math.min(1 - 1e-12, pi));
      ll -= yi * Math.log(q) + (1 - yi) * Math.log(1 - q);
      const pred = Math.log(q / (1 - q)) + prior > 0 ? 1 : 0;
      if (pred === yi) correct++;
      preds[i] = pi;
    });
    perSubject[s] = { n: teIdx.length, log_loss: ll / teIdx.length, accuracy: correct / teIdx.length };
  }
  return { perSubject, preds, label };
}

function signFlipP(diffs) {
  const n = diffs.length;
  const obs = Math.abs(mean(diffs));
  let hits = 0;
  const total = 1 << n;
  for (let mask = 0; mask < total; mask++) {
    let s = 0;
    for (let i = 0; i < n; i++) s += ((mask >> i) & 1 ? -1 : 1) * diffs[i];
    if (Math.abs(s / n) >= obs - 1e-15) hits++;
  }
  return { p: hits / total, n_permutations: total };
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

function loadRows(dir, rKey) {
  const files = fs.readdirSync(dir).filter(f => /^S\d+_R\d+\.csv$/.test(f)).sort();
  return files.flatMap(f => parseCSV(path.join(dir, f), rKey));
}

function groupBySubject(rows) {
  const m = new Map();
  for (const r of rows) {
    if (!m.has(r.subject)) m.set(r.subject, []);
    m.get(r.subject).push(r);
  }
  return m;
}

function withinSubjectResiduals(rows, yKey, controlKeys) {
  const bySub = groupBySubject(rows);
  const out = new Map();
  for (const [s, rs] of bySub) {
    const y = averageRanks(rs.map(r => (yKey === 'target' ? r.target : r[yKey])));
    const ctrl = controlKeys.map(k => averageRanks(rs.map(r => r[k])));
    out.set(s, residualize(y, ctrl));
  }
  return out;
}

function pooledResidualCorrelation(resX, resY, subjects) {
  const xs = [], ys = [];
  for (const s of subjects) { xs.push(...resX.get(s)); ys.push(...resY.get(s)); }
  return pearson(xs, ys);
}

function bootstrapCorrelation(resX, resY, subjects, reps, seed) {
  const rnd = lcg(seed);
  const vals = [];
  for (let b = 0; b < reps; b++) {
    const draw = [];
    for (let i = 0; i < subjects.length; i++) draw.push(subjects[Math.floor(rnd() * subjects.length)]);
    vals.push(pooledResidualCorrelation(resX, resY, draw));
  }
  vals.sort((a, b) => a - b);
  return { low: quantile(vals, 0.025), high: quantile(vals, 0.975) };
}

function perSubjectPartial(rows, xKey, yKey, controls) {
  const bySub = groupBySubject(rows);
  const out = {};
  for (const [s, rs] of bySub) {
    const x = averageRanks(rs.map(r => r[xKey]));
    const y = averageRanks(rs.map(r => (yKey === 'target' ? r.target : r[yKey])));
    const ctrl = controls.map(k => averageRanks(rs.map(r => r[k])));
    out[s] = pearson(residualize(x, ctrl), residualize(y, ctrl));
  }
  return out;
}

function parallelAnalysis(rows, keys, reps, seed) {
  const bySub = groupBySubject(rows);
  const rankBlocks = [];
  for (const rs of bySub.values()) {
    rankBlocks.push(keys.map(k => averageRanks(rs.map(r => r[k])).map((v, i, a) => v / a.length)));
  }
  const pooled = keys.map((_, j) => [].concat(...rankBlocks.map(b => b[j])));
  const observed = eigenvalues(correlationMatrix(pooled));
  const rnd = lcg(seed);
  const nulls = keys.map(() => []);
  for (let b = 0; b < reps; b++) {
    const cols = keys.map(() => []);
    for (const block of rankBlocks) {
      for (let j = 0; j < keys.length; j++) {
        const copy = block[j].slice();
        shuffleInPlace(copy, rnd);
        cols[j].push(...copy);
      }
    }
    const ev = eigenvalues(correlationMatrix(cols));
    ev.forEach((v, j) => nulls[j].push(v));
  }
  const thresholds = nulls.map(v => { v.sort((a, b) => a - b); return quantile(v, 0.95); });
  return {
    keys,
    observed_eigenvalues: observed,
    null_95th_percentile: thresholds,
    dimensions_retained: observed.filter((v, j) => v > thresholds[j]).length,
  };
}

function analyse(rows, rKey, options = {}) {
  const reps = options.bootstrapReps || 1000;
  const paReps = options.parallelReps || 200;
  const subjects = [...new Set(rows.map(r => r.subject))].sort();

  const rStats = rows.map(r => r.R);
  const rMax = Math.max(...rStats);
  const atCap = v => v >= rMax - 1e-9;
  const ceilingShare = rStats.filter(atCap).length / rStats.length;
  const rMean = mean(rStats), rSd = Math.sqrt(mean(rStats.map(v => (v - rMean) ** 2)));

  const bySubCorr = {};
  for (const [s, rs] of groupBySubject(rows)) {
    const subMax = Math.max(...rs.map(r => r.R));
    bySubCorr[s] = {
      n: rs.length,
      R_Phi: spearman(rs.map(r => r.R), rs.map(r => r.Phi)),
      R_D: spearman(rs.map(r => r.R), rs.map(r => r.D)),
      Phi_D: spearman(rs.map(r => r.Phi), rs.map(r => r.D)),
      R_ceiling_share: rs.filter(r => r.R >= subMax - 1e-9).length / rs.length,
    };
  }

  const resR = withinSubjectResiduals(rows, 'R', ['Phi']);
  const resT = withinSubjectResiduals(rows, 'target', ['Phi']);
  const partialRStageGivenPhi = pooledResidualCorrelation(resR, resT, subjects);
  const ciR = bootstrapCorrelation(resR, resT, subjects, reps, 12345);

  const resR2 = withinSubjectResiduals(rows, 'R', ['Phi', 'D']);
  const resT2 = withinSubjectResiduals(rows, 'target', ['Phi', 'D']);
  const partialRStageGivenPhiD = pooledResidualCorrelation(resR2, resT2, subjects);
  const ciR2 = bootstrapCorrelation(resR2, resT2, subjects, reps, 54321);

  const partialPerSubject = perSubjectPartial(rows, 'R', 'target', ['Phi']);
  const partialGivenPhiDPerSubject = perSubjectPartial(rows, 'R', 'target', ['Phi', 'D']);

  const uncappedRows = rows.filter(r => !atCap(r.R));
  const uncappedSubjects = [...new Set(uncappedRows.map(r => r.subject))].sort();
  const resR3 = withinSubjectResiduals(uncappedRows, 'R', ['Phi']);
  const resT3 = withinSubjectResiduals(uncappedRows, 'target', ['Phi']);
  const partialUncapped = pooledResidualCorrelation(resR3, resT3, uncappedSubjects);

  const sets = {
    Phi: ['Phi'], 'Phi+R': ['Phi', 'R'], 'Phi+D': ['Phi', 'D'], 'Phi+D+R': ['Phi', 'D', 'R'],
  };
  const modelStats = {};
  for (const [name, keys] of Object.entries(sets)) {
    const { perSubject } = loso(rows, keys);
    modelStats[name] = {
      per_subject_log_loss: Object.fromEntries(Object.entries(perSubject).map(([s, v]) => [s, v.log_loss])),
      mean_log_loss: mean(Object.values(perSubject).map(v => v.log_loss)),
      mean_accuracy: mean(Object.values(perSubject).map(v => v.accuracy)),
    };
  }
  const llDiff = (a, b) => subjects.map(s => modelStats[a].per_subject_log_loss[s] - modelStats[b].per_subject_log_loss[s]);
  const comparison = {
    'Phi+R vs Phi': { mean_log_loss_difference: mean(llDiff('Phi+R', 'Phi')), ...signFlipP(llDiff('Phi+R', 'Phi')) },
    'Phi+D+R vs Phi+D': { mean_log_loss_difference: mean(llDiff('Phi+D+R', 'Phi+D')), ...signFlipP(llDiff('Phi+D+R', 'Phi+D')) },
    'Phi+D vs Phi': { mean_log_loss_difference: mean(llDiff('Phi+D', 'Phi')), ...signFlipP(llDiff('Phi+D', 'Phi')) },
  };

  const pa = parallelAnalysis(rows, ['Phi', 'R', 'D'], paReps, 999);

  return {
    r_column: rKey,
    n_epochs: rows.length,
    n_subjects: subjects.length,
    r_summary: { mean: rMean, sd: rSd, cv: rSd / rMean, max: rMax, ceiling_share: ceilingShare },
    within_subject_correlations: bySubCorr,
    partial_spearman_R_stage_given_Phi: {
      pooled: partialRStageGivenPhi, bootstrap_95ci: ciR,
      per_subject: partialPerSubject,
      median_per_subject: median(Object.values(partialPerSubject)),
    },
    partial_spearman_R_stage_given_Phi_D: {
      pooled: partialRStageGivenPhiD, bootstrap_95ci: ciR2,
      per_subject: partialGivenPhiDPerSubject,
      median_per_subject: median(Object.values(partialGivenPhiDPerSubject)),
    },
    partial_spearman_R_stage_given_Phi_uncapped: {
      pooled: partialUncapped,
      n_uncapped: uncappedRows.length,
      bootstrap_95ci: bootstrapCorrelation(resR3, resT3, uncappedSubjects, reps, 24680),
    },
    loso_models: modelStats,
    nested_model_comparisons: comparison,
    parallel_analysis: pa,
  };
}

function fmt(x) { return Number(x).toFixed(4); }

function main() {
  const args = process.argv.slice(2);
  const arg = (name, dflt) => { const i = args.indexOf(name); return i >= 0 ? args[i + 1] : dflt; };
  const rKey = arg('--r', 'R_obs');
  const root = path.resolve(__dirname, '..', '..');
  const dir = path.join(root, 'Empirical', 'Results', 'Sleep_EDF_Batch');
  const outFile = arg('--out', path.join(root, 'Empirical', 'Results', 'MC_Additive_Audit', 'r_independence_test.json'));
  const rows = loadRows(dir, rKey);
  const res = analyse(rows, rKey);

  console.log(`R column: ${rKey}; epochs: ${res.n_epochs}; subjects: ${res.n_subjects}`);
  console.log(`R at its cap (${fmt(res.r_summary.max)}): ${fmt(res.r_summary.ceiling_share)}; mean ${fmt(res.r_summary.mean)} sd ${fmt(res.r_summary.sd)} cv ${fmt(res.r_summary.cv)}`);
  console.log(`Partial Spearman R vs stage given Phi: ${fmt(res.partial_spearman_R_stage_given_Phi.pooled)} ` +
    `[${fmt(res.partial_spearman_R_stage_given_Phi.bootstrap_95ci.low)}, ${fmt(res.partial_spearman_R_stage_given_Phi.bootstrap_95ci.high)}]`);
  console.log(`Partial Spearman R vs stage given Phi + D: ${fmt(res.partial_spearman_R_stage_given_Phi_D.pooled)} ` +
    `[${fmt(res.partial_spearman_R_stage_given_Phi_D.bootstrap_95ci.low)}, ${fmt(res.partial_spearman_R_stage_given_Phi_D.bootstrap_95ci.high)}]`);
  for (const [name, m] of Object.entries(res.loso_models)) {
    console.log(`LOSO ${name}: log loss ${fmt(m.mean_log_loss)} accuracy ${fmt(m.mean_accuracy)}`);
  }
  for (const [name, c] of Object.entries(res.nested_model_comparisons)) {
    console.log(`  ${name}: log loss diff ${fmt(c.mean_log_loss_difference)} sign-flip p=${fmt(c.p)}`);
  }
  const pa = res.parallel_analysis;
  console.log(`Parallel analysis (${pa.keys.join(', ')}): observed ${pa.observed_eigenvalues.map(fmt).join(', ')}`);
  console.log(`  null 95th ${pa.null_95th_percentile.map(fmt).join(', ')}; dimensions retained ${pa.dimensions_retained}`);

  fs.writeFileSync(outFile, JSON.stringify(res, null, 2));
  console.log(`Saved ${outFile}`);
}

module.exports = {
  averageRanks, pearson, spearman, solve, residualize, eigenvalues, correlationMatrix,
  fitLogit, standardize, predict, loso, signFlipP, parallelAnalysis, analyse, loadRows, quantile, median,
};

if (require.main === module) main();
