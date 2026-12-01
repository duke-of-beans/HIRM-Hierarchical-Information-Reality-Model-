'use strict';
// Run: node --test Empirical/Analysis/test_exponent_stability.js
const test = require('node:test');
const assert = require('node:assert');
const m = require('./exponent_stability.js');

test('averageRanks gives tied values the mean rank', () => {
  assert.deepStrictEqual(m.averageRanks([10, 20, 20, 30]), [1, 2.5, 2.5, 4]);
  assert.deepStrictEqual(m.averageRanks([5, 5, 5]), [2, 2, 2]);
});

test('spearman is 1 for monotone, -1 for reversed', () => {
  const t = m.averageRanks([0, 1, 2, 3, 4]);
  assert.ok(Math.abs(m.spearmanVsRanks([1, 5, 9, 20, 100], t) - 1) < 1e-12);
  assert.ok(Math.abs(m.spearmanVsRanks([9, 7, 5, 3, 1], t) + 1) < 1e-12);
});

test('grid contains the unit exponents and R=0', () => {
  const g = m.buildGrid();
  assert.ok(g.some(c => c.a === 1 && c.b === 1 && c.g === 1));
  assert.ok(g.some(c => c.b === 0));
});

// Synthetic subjects: Phi carries the stage signal, R is noise. Fitting must
// switch R off (b <= 0.05) in every subject and LOSO must beat unit exponents.
function lcg(seed) { let s = seed; return () => (s = (s * 1664525 + 1013904223) % 4294967296) / 4294967296; }

function synth(seed) {
  const rnd = lcg(seed);
  const rows = [];
  for (let stage = 0; stage <= 5; stage++) {
    for (let i = 0; i < 40; i++) {
      rows.push({
        Phi: 1 + 4 * stage + 3 * rnd(),
        D: 0.5 + 0.1 * rnd(),
        R: 0.2 + 5 * rnd() + 3 * rnd() * (stage % 2),
        target: stage,
      });
    }
  }
  return rows;
}

test('noise R is switched off in every synthetic subject and LOSO beats unit', () => {
  const by = {};
  for (let s = 0; s < 5; s++) by[String(s)] = synth(100 + s);
  const res = m.analyse(by, m.buildGrid());
  assert.strictEqual(res.n_subjects, 5);
  assert.strictEqual(res.r_off_share, 1);
  assert.ok(res.loso_mean_rho > res.loso_mean_rho_unit);
  assert.strictEqual(res.loso.length, 5);
  for (const l of res.loso) assert.ok(l.rho_held_out <= l.rho_subject_best + 1e-12);
});

test('spread reports min <= q25 <= median <= q75 <= max', () => {
  const by = { a: synth(1), b: synth(2), c: synth(3) };
  const { spread } = m.analyse(by, m.buildGrid());
  for (const k of ['a', 'b', 'g']) {
    const s = spread[k];
    assert.ok(s.min <= s.q25 && s.q25 <= s.median && s.median <= s.q75 && s.q75 <= s.max);
  }
});
