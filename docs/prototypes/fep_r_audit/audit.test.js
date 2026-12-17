'use strict';

const test = require('node:test');
const assert = require('node:assert');
const {
  rDependentLines, parseCitations, futureDated, titleContradictions,
} = require('./audit');

test('rDependentLines flags R(t) and precision claims, skips headings', () => {
  const text = '# Heading with R(t)\nR(t) = depth\nunrelated line\nprecision matters\n';
  const lines = rDependentLines(text);
  assert.strictEqual(lines.length, 2);
  assert.deepStrictEqual(lines.map((l) => l.line), [2, 4]);
});

test('parseCitations extracts numbered bibliography entries', () => {
  const text = '1. **Friston, K.J. (2010).** "The free-energy principle." *NRN*, 11.\n';  const c = parseCitations(text);
  assert.strictEqual(c.length, 1);
  assert.strictEqual(c[0].year, 2010);
  assert.ok(c[0].authors.includes('Friston'));
});

test('futureDated catches citations after the report year', () => {
  const c = [{ year: 2024 }, { year: 2025 }, { year: 2026 }];
  assert.deepStrictEqual(futureDated(c, 2025).map((x) => x.year), [2026]);
});

test('titleContradictions flags Nourski usage/title mismatch', () => {
  const text = 'Nourski et al. (2018): Propofol disrupts hierarchical prediction';
  const c = [{ line: 1, authors: 'Nourski, K.V., et al.', year: 2018,
    title: 'Spectral organization of the human lateral superior temporal gyrus' }];
  const flags = titleContradictions(c, text);
  assert.strictEqual(flags.length, 1);
});
