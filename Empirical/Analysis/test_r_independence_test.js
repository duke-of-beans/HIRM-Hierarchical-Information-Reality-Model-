'use strict';
// Run: node --test Empirical/Analysis/test_r_independence_test.js
const test = require('node:test');
const assert = require('node:assert');
const m = require('./r_independence_test.js');

function lcg(seed) {
  let s = seed >>> 0;
  return () => ((s = (s * 1664525 + 1013904223) >>> 0) / 4294967296);
}

function gauss(rnd) {
  const u = Math.max(rnd(), 1e-12), v = rnd();
  return Math.sqrt(-2 * Math.log(u)) * Math.cos(2 * Math.PI * v);
}

test('averageRanks gives tied values the mean rank', () => {
  assert.deepStrictEqual(m.averageRanks([10, 20, 20, 30]), [1, 2.5, 2.5, 4]);
  assert.deepStrictEqual(m.averageRanks([5, 5, 5]), [2, 2, 2]);
});

test('eigenvalues of the identity are all one', () => {
  const ev = m.eigenvalues([[1, 0, 0], [0, 1, 0], [0, 0, 1]]);
  ev.forEach(v => assert.ok(Math.abs(v - 1) < 1e-12));
  const ev2 = m.eigenvalues([[2, 0], [0, 1]]);
  assert.ok(Math.abs(ev2[0] - 2) < 1e-12 && Math.abs(ev2[1] - 1) < 1e-12);
});

test('residualize removes the linear component of the control', () => {
  const ctrl = [1, 2, 3, 4, 5, 6, 7, 8];
  const y = ctrl.map(v => 3 * v + 5);
  const res = m.residualize(y, [ctrl]);
  res.forEach(v => assert.ok(Math.abs(v) < 1e-9));
});

function synth({ subjects = 9, perStage = 60, rSignal = 0, seed = 7 } = {}) {
  const rnd = lcg(seed);
  const rows = [];
  for (let s = 0; s < subjects; s++) {
    for (let stage = 0; stage <= 5; stage++) {
      for (let i = 0; i < perStage; i++) {
        const phi = 4 + 6 * stage + 3 * gauss(rnd);
        const d = 0.4 + 0.08 * stage + 0.3 * gauss(rnd);
        const r = rSignal > 0
          ? 0.5 + 0.05 * stage + (1 - rSignal) * gauss(rnd)
          : 0.5 + gauss(rnd) * 0.2;
        rows.push({ Phi: phi, D: d, R: r, target: stage, subject: String(s) });
      }
    }
  }
  return rows;
}

test('partial correlation is ~0 when R is independent of stage, positive when it carries stage', () => {
  const noise = m.analyse(synth({ rSignal: 0 }), 'R', { bootstrapReps: 40, parallelReps: 10 });
  assert.ok(Math.abs(noise.partial_spearman_R_stage_given_Phi.pooled) < 0.08);
  const signal = m.analyse(synth({ rSignal: 1 }), 'R', { bootstrapReps: 40, parallelReps: 10 });
  assert.ok(signal.partial_spearman_R_stage_given_Phi.pooled > 0.3);
});

test('parallel analysis retains one dimension when one factor drives all three proxies', () => {
  const rnd = lcg(11);
  const rows = [];
  for (let s = 0; s < 9; s++) {
    for (let i = 0; i < 400; i++) {
      const f = gauss(rnd);
      rows.push({ Phi: f + 0.5 * gauss(rnd), D: f + 0.5 * gauss(rnd), R: f + 0.5 * gauss(rnd), target: i % 6, subject: String(s) });
    }
  }
  const pa = m.parallelAnalysis(rows, ['Phi', 'R', 'D'], 40, 3);
  assert.strictEqual(pa.dimensions_retained, 1);
  assert.ok(pa.observed_eigenvalues[0] > pa.null_95th_percentile[0]);
});

test('sign-flip test: six positive differences give p = 2/64', () => {
  const out = m.signFlipP([0.1, 0.2, 0.3, 0.4, 0.5, 0.6]);
  assert.strictEqual(out.n_permutations, 64);
  assert.ok(Math.abs(out.p - 2 / 64) < 1e-12);
});

test('adding a noise R does not improve held-out log loss beyond Phi + D', () => {
  const rows = synth({ rSignal: 0, subjects: 9, perStage: 50, seed: 21 });
  const res = m.analyse(rows, 'R', { bootstrapReps: 20, parallelReps: 10 });
  const cmp = res.nested_model_comparisons['Phi+D+R vs Phi+D'];
  assert.ok(Math.abs(cmp.mean_log_loss_difference) < 0.02);
  assert.ok(cmp.p > 0.1);
});

test('R and a positive rescaling of R give identical rank results', () => {
  const rows = synth({ rSignal: 1, subjects: 9, perStage: 40, seed: 33 });
  const scaled = rows.map(r => ({ ...r, R: 3 * r.R }));
  const a = m.analyse(rows, 'R', { bootstrapReps: 20, parallelReps: 10 });
  const b = m.analyse(scaled, 'R', { bootstrapReps: 20, parallelReps: 10 });
  assert.ok(Math.abs(a.partial_spearman_R_stage_given_Phi.pooled - b.partial_spearman_R_stage_given_Phi.pooled) < 1e-9);
  assert.ok(Math.abs(a.loso_models['Phi+R'].mean_log_loss - b.loso_models['Phi+R'].mean_log_loss) < 1e-9);
});
