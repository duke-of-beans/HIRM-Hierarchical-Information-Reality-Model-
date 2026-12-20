// Reduced-law audit: after R is dropped, is C = Phi^a * D^b identifiable as a
// multiplicative law against an additive alternative?
//
// Uses the full per-epoch Sleep-EDF batch (Empirical/Results/Sleep_EDF_Batch,
// 94,182 epochs, 9 subjects). Every component is percentile-ranked *within
// subject* first, so subject identity cannot create a scaling effect and the
// product does not depend on the audit's global min-max range.
//
// Three questions:
//   1. Exponent choice: for each held-out subject, which (a, b) maximises the
//      training-subject Spearman with stage, and what does that choice score on
//      the held-out subject?
//   2. Classification: leave-one-subject-out logistic regression for
//      Phi, product Phi^a*D^b, and additive (a*Phi + b*D), across a fixed grid.
//      Paired across subjects with an exact sign-flip test.
//   3. Does D earn its place in the reduced law? Phi alone vs Phi+D at the
//      exponents selected for the multiplicative family.
//
// Usage: node Empirical/Analysis/reduced_law_audit.js [--out file.json]
'use strict';
const fs = require('fs');
const path = require('path');
const base = require('./r_independence_test.js');

const EPS = 1e-6;

function mean(xs) { return xs.reduce((a, b) => a + b, 0) / xs.length; }

// Percentile rank of every value inside its subject block, in (0, 1).
function withinSubjectPercentiles(rows, key) {
  const bySub = new Map();
  rows.forEach((r, i) => {
    if (!bySub.has(r.subject)) bySub.set(r.subject, []);
    bySub.get(r.subject).push(i);
  });
  const out = new Array(rows.length);
  for (const idx of bySub.values()) {
    const ranks = base.averageRanks(idx.map(i => rows[i][key]));
    idx.forEach((i, j) => { out[i] = (ranks[j] - 0.5) / idx.length; });
  }
  return out;
}

// Monotone transform of Phi^a * D^b. Logs keep the product from underflowing;
// the logistic stage standardises it, so any monotone transform is equivalent.
function productScore(p, d, a, b) {
  return p.map((pi, i) => a * Math.log(pi + EPS) + b * Math.log(d[i] + EPS));
}

function additiveScore(p, d, a, b) {
  return p.map((pi, i) => a * pi + b * d[i]);
}

function withScores(rows, p, d, a, b, kind) {
  const score = kind === 'mult' ? productScore(p, d, a, b) : additiveScore(p, d, a, b);
  return rows.map((r, i) => ({ ...r, score: score[i] }));
}

// Mean within-subject Spearman of a score column against stage.
function meanWithinSubjectSpearman(rows, subjects) {
  const bySub = new Map(subjects.map(s => [s, []]));
  rows.forEach(r => bySub.get(r.subject).push(r));
  return mean([...bySub.values()].map(rs =>
    base.spearman(rs.map(r => r.score), rs.map(r => r.target))));
}

function evaluateGrid(rows, grid) {
  const p = withinSubjectPercentiles(rows, 'Phi');
  const d = withinSubjectPercentiles(rows, 'D');
  const subjects = [...new Set(rows.map(r => r.subject))].sort();
  const models = {};
  for (const form of ['mult', 'add']) {
    for (const [a, b] of grid) {
      const key = `${form}:a=${a},b=${b}`;
      const scored = withScores(rows, p, d, a, b, form);
      const { perSubject, preds, label } = base.loso(scored, ['score']);
      const ll = Object.values(perSubject).map(v => v.log_loss);
      const acc = Object.values(perSubject).map(v => v.accuracy);
      models[key] = {
        form, a, b,
        per_subject: perSubject,
        mean_log_loss: mean(ll),
        mean_accuracy: mean(acc),
        per_subject_stage_spearman: Object.fromEntries(subjects.map(s => {
          const rs = scored.filter(r => r.subject === s);
          return [s, base.spearman(rs.map(r => r.score), rs.map(r => r.target))];
        })),
        mean_stage_spearman: meanWithinSubjectSpearman(scored, subjects),
      };
      models[key]._preds = preds;
      models[key]._label = label;
    }
  }
  return { p, d, subjects, models };
}

function bestBy(models, form) {
  return Object.entries(models)
    .filter(([, m]) => m.form === form)
    .sort((x, y) => x[1].mean_log_loss - y[1].mean_log_loss)[0];
}

function pairedDiff(models, keyA, keyB, subjects) {
  const a = models[keyA].per_subject, b = models[keyB].per_subject;
  const diffs = subjects.map(s => a[s].log_loss - b[s].log_loss);
  return {
    mean_log_loss_difference: mean(diffs),
    per_subject: Object.fromEntries(subjects.map((s, i) => [s, diffs[i]])),
    ...base.signFlipP(diffs),
  };
}

function foldExponentChoice(rows, grid, form) {
  const p = withinSubjectPercentiles(rows, 'Phi');
  const d = withinSubjectPercentiles(rows, 'D');
  const subjects = [...new Set(rows.map(r => r.subject))].sort();
  const folds = {};
  for (const held of subjects) {
    let best = null;
    for (const [a, b] of grid) {
      const score = form === 'mult' ? productScore(p, d, a, b) : additiveScore(p, d, a, b);
      let num = 0, den = 0;
      for (const s of subjects) {
        if (s === held) continue;
        const idx = rows.map((r, i) => (r.subject === s ? i : -1)).filter(i => i >= 0);
        const rho = base.spearman(idx.map(i => score[i]), idx.map(i => rows[i].target));
        num += rho; den++;
      }
      const trainRho = num / den;
      if (!best || trainRho > best.train_rho) best = { a, b, train_rho: trainRho };
    }
    const heldIdx = rows.map((r, i) => (r.subject === held ? i : -1)).filter(i => i >= 0);
    const score = form === 'mult' ? productScore(p, d, best.a, best.b) : additiveScore(p, d, best.a, best.b);
    folds[held] = {
      chosen: { a: best.a, b: best.b },
      train_rho: best.train_rho,
      held_out_rho: base.spearman(heldIdx.map(i => score[i]), heldIdx.map(i => rows[i].target)),
    };
  }
  return folds;
}

function analyse(rows) {
  const grid = [];
  for (const a of [0.5, 1, 1.5, 2]) for (const b of [0, 0.5, 1]) grid.push([a, b]);
  const { subjects, models } = evaluateGrid(rows, grid);

  const [bestMultKey, bestMult] = bestBy(models, 'mult');
  const [bestAddKey, bestAdd] = bestBy(models, 'add');
  const unitKey = 'mult:a=1,b=1';

  const rankFolds = { mult: foldExponentChoice(rows, grid, 'mult'), add: foldExponentChoice(rows, grid, 'add') };

  const comparisons = {
    'best product vs best additive': pairedDiff(models, bestMultKey, bestAddKey, subjects),
    'unit product Phi*D vs unit additive Phi+D': pairedDiff(models, unitKey, 'add:a=1,b=1', subjects),
    'best product vs Phi alone': pairedDiff(models, bestMultKey, 'mult:a=1,b=0', subjects),
    'best additive vs Phi alone': pairedDiff(models, bestAddKey, 'mult:a=1,b=0', subjects),
  };
  // Same exponents, different composition: the only clean form comparison.
  for (const [a, b] of grid) {
    if (b === 0) continue;
    comparisons[`product vs additive at a=${a},b=${b}`] =
      pairedDiff(models, `mult:a=${a},b=${b}`, `add:a=${a},b=${b}`, subjects);
  }

  const clean = {};
  for (const [k, m] of Object.entries(models)) {
    const { _preds, _label, ...rest } = m;
    clean[k] = rest;
  }
  return {
    n_epochs: rows.length,
    n_subjects: subjects.length,
    grid,
    rank_note: 'components are within-subject percentiles in (0,1); scores are monotone transforms of Phi^a*D^b or a*Phi+b*D',
    identifiability_note: 'with b=0 every a>0 gives the same rank order, so the rank grid cannot identify a; the fold choices landing on the lower edge are that invariance, not a fitted exponent',
    models: clean,
    best: {
      product: { key: bestMultKey, a: bestMult.a, b: bestMult.b },
      additive: { key: bestAddKey, a: bestAdd.a, b: bestAdd.b },
    },
    exponent_choice_by_fold: rankFolds,
    comparisons,
  };
}

function main() {
  const args = process.argv.slice(2);
  const arg = (name, dflt) => { const i = args.indexOf(name); return i >= 0 ? args[i + 1] : dflt; };
  const root = path.resolve(__dirname, '..', '..');
  const dir = path.join(root, 'Empirical', 'Results', 'Sleep_EDF_Batch');
  const outFile = arg('--out', path.join(root, 'Empirical', 'Results', 'MC_Additive_Audit', 'reduced_law_audit.json'));
  const rows = base.loadRows(dir, 'R_obs');
  const res = analyse(rows);

  const fmt = x => Number(x).toFixed(4);
  console.log(`Epochs ${res.n_epochs}; subjects ${res.n_subjects}`);
  console.log(`Best product: ${res.best.product.key} log loss ${fmt(res.models[res.best.product.key].mean_log_loss)} acc ${fmt(res.models[res.best.product.key].mean_accuracy)}`);
  console.log(`Best additive: ${res.best.additive.key} log loss ${fmt(res.models[res.best.additive.key].mean_log_loss)} acc ${fmt(res.models[res.best.additive.key].mean_accuracy)}`);
  for (const [name, c] of Object.entries(res.comparisons)) {
    console.log(`  ${name}: log-loss diff ${fmt(c.mean_log_loss_difference)} p=${fmt(c.p)}`);
  }
  for (const form of ['mult', 'add']) {
    const chosen = Object.values(res.exponent_choice_by_fold[form]).map(f => `${f.chosen.a},${f.chosen.b}`);
    console.log(`  ${form} rank-chosen exponents by fold: ${chosen.join(' | ')}`);
  }
  fs.writeFileSync(outFile, JSON.stringify(res, null, 2));
  console.log(`Saved ${outFile}`);
}

if (require.main === module) main();

module.exports = {
  withinSubjectPercentiles, productScore, additiveScore, evaluateGrid, analyse,
  meanWithinSubjectSpearman, foldExponentChoice, pairedDiff, bestBy,
};
