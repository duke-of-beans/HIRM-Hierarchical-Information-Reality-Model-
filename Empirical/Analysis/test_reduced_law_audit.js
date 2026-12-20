'use strict';
// Run: node --test Empirical/Analysis/test_reduced_law_audit.js
const test = require('node:test');
const assert = require('node:assert');
const m = require('./reduced_law_audit.js');
const base = require('./r_independence_test.js');

function lcg(seed) {
  let s = seed >>> 0;
  return () => ((s = (s * 1664525 + 1013904223) >>> 0) / 4294967296);
}
function gauss(rnd) {
  const u = Math.max(rnd(), 1e-12), v = rnd();
  return Math.sqrt(-2 * Math.log(u)) * Math.cos(2 * Math.PI * v);
}

function synth({ subjects = 9, perStage = 40, dSignal = 0, seed = 3 } = {}) {
  const rnd = lcg(seed);
  const rows = [];
  for (let s = 0; s < subjects; s++) {
    for (let stage = 0; stage <= 5; stage++) {
      for (let i = 0; i < perStage; i++) {
        rows.push({
          Phi: 4 + 6 * stage + 3 * gauss(rnd),
          D: 0.4 + 0.08 * dSignal * stage + 0.3 * gauss(rnd),
          R: 1,
          target: stage,
          subject: String(s),
        });
      }
    }
  }
  return rows;
}

test('within-subject percentiles are invariant to a per-subject rescaling', () => {
  const rows = synth();
  const p1 = m.withinSubjectPercentiles(rows, 'Phi');
  const scaled = rows.map(r => ({ ...r, Phi: r.Phi * 1000 + 7 }));
  const p2 = m.withinSubjectPercentiles(scaled, 'Phi');
  p1.forEach((v, i) => assert.ok(Math.abs(v - p2[i]) < 1e-12));
  p1.forEach(v => assert.ok(v > 0 && v < 1));
});

test('product score is the log-domain product with the requested exponents', () => {
  const p = [0.1, 0.5, 0.9], d = [0.2, 0.4, 0.6];
  const s = m.productScore(p, d, 2, 0.5);
  s.forEach((v, i) => {
    assert.ok(Math.abs(v - (2 * Math.log(p[i] + 1e-6) + 0.5 * Math.log(d[i] + 1e-6))) < 1e-12);
  });
});

test('additive score is the requested linear combination', () => {
  const p = [0.1, 0.5, 0.9], d = [0.2, 0.4, 0.6];
  const s = m.additiveScore(p, d, 2, 0.5);
  [0.3, 1.2, 2.1].forEach((want, i) => assert.ok(Math.abs(s[i] - want) < 1e-12));
});

test('zero exponents collapse the product to a constant, correlation 0', () => {
  const rows = synth();
  const p = m.withinSubjectPercentiles(rows, 'Phi');
  const d = m.withinSubjectPercentiles(rows, 'D');
  const s = m.productScore(p, d, 0, 0);
  assert.ok(Math.max(...s) - Math.min(...s) < 1e-12);
  assert.strictEqual(base.spearman(s, rows.map(r => r.target)), 0);
});

test('when only Phi tracks stage the rank-selected exponents keep b at 0 or irrelevant', () => {
  const rows = synth({ dSignal: 0 });
  const folds = m.foldExponentChoice(rows, [[0.5, 0], [1, 0], [1, 0.5], [1, 1]], 'mult');
  for (const f of Object.values(folds)) {
    assert.ok(f.chosen.a >= 0.5, 'a should be non-zero');
    assert.ok(Math.abs(f.held_out_rho) > 0.5, 'held-out rho should show the Phi signal');
  }
});

test('when D carries the signal too, the additive family benefits from b > 0', () => {
  const rows = synth({ dSignal: 6 });
  const { models, subjects } = m.evaluateGrid(rows, [[1, 0], [1, 1]]);
  const phiOnly = models['mult:a=1,b=0'];
  const phiD = models['mult:a=1,b=1'];
  const better = subjects.filter(s => phiD.per_subject[s].log_loss < phiOnly.per_subject[s].log_loss);
  assert.ok(better.length >= 7, `D should help in most subjects, helped ${better.length}/9`);
});

test('paired comparison of a model with itself is zero with p = 1', () => {
  const rows = synth();
  const { models, subjects } = m.evaluateGrid(rows, [[1, 0]]);
  const c = m.pairedDiff(models, 'mult:a=1,b=0', 'mult:a=1,b=0', subjects);
  assert.ok(Math.abs(c.mean_log_loss_difference) < 1e-12);
  assert.strictEqual(c.p, 1);
});

test('analysis returns one entry per grid point for both forms', () => {
  const rows = synth();
  const res = m.analyse(rows);
  assert.strictEqual(Object.keys(res.models).length, res.grid.length * 2);
  assert.ok(res.n_epochs === rows.length && res.n_subjects === 9);
  for (const [k, v] of Object.entries(res.models)) {
    if (k.startsWith('mult')) assert.strictEqual(v.form, 'mult');
    else assert.strictEqual(v.form, 'add');
    assert.ok(!('_preds' in v));
  }
});
