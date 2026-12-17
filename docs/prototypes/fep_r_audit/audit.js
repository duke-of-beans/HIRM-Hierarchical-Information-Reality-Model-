#!/usr/bin/env node
'use strict';

const fs = require('fs');
const path = require('path');

const R_KEYWORDS = [
  /\bR\(t\)/, /\bR_critical\b/, /\bR_expert\b/, /\bR_novice\b/,
  /\bR\b\s*(?:component|dimension|axis|term|factor)/i,
  /self-referen/i, /self-model/i, /self-evidenc/i,
  /hierarchical depth/i, /epistemic depth/i,
  /recursive/i, /precision/i,
];

const CITATION_RE =
  /^\s*\d+\.\s+\*\*(.+?)\s*\((\d{4})\)\.\*\*\s*"([^"]+)"/;

function rDependentLines(text) {
  const out = [];
  text.split('\n').forEach((line, i) => {
    if (line.trim().startsWith('#')) return;
    const hits = R_KEYWORDS.filter((re) => re.test(line));
    if (hits.length) out.push({ line: i + 1, text: line.trim() });
  });
  return out;
}

function parseCitations(text) {
  const out = [];
  text.split('\n').forEach((line, i) => {
    const m = line.match(CITATION_RE);
    if (!m) return;
    out.push({ line: i + 1, authors: m[1], year: Number(m[2]), title: m[3] });
  });
  return out;
}

function futureDated(citations, reportYear) {
  return citations.filter((c) => c.year > reportYear);
}

function titleContradictions(citations, text) {
  const flags = [];
  const usage = [
    { authors: 'Nourski', cited: /Propofol disrupts hierarchical prediction/i,
      expected: /hierarchical/i },
  ];
  for (const u of usage) {
    const c = citations.find((x) => x.authors.includes(u.authors));
    if (!c) continue;
    if (u.cited.test(text) && !u.expected.test(c.title)) {
      flags.push({
        citation: `${c.authors} (${c.year})`,
        citedTitle: c.title,
        problem: 'in-text use describes a different study than the cited title',
      });
    }
  }
  return flags;
}

function audit(reportText, reportYear) {
  const rLines = rDependentLines(reportText);
  const citations = parseCitations(reportText);
  return {
    rDependentLineCount: rLines.length,
    rDependentLines: rLines,
    citationCount: citations.length,
    citations,
    futureDated: futureDated(citations, reportYear).map(
      (c) => `${c.authors} (${c.year})`),
    titleContradictions: titleContradictions(citations, reportText),
  };
}

function loadReport(root) {
  const p = path.join(
    root, 'Theory/Extensions/FEP_HIRM_Integration_Complete_Report.md');
  return { path: p, text: fs.readFileSync(p, 'utf8') };
}

function main() {
  const root = path.resolve(__dirname, '..', '..', '..');
  const { path: p, text } = loadReport(root);
  const reportYear = 2025;
  const res = audit(text, reportYear);
  process.stdout.write(JSON.stringify({
    report: path.relative(root, p),
    reportYear,
    rDependentLineCount: res.rDependentLineCount,
    citationCount: res.citationCount,
    futureDated: res.futureDated,
    titleContradictions: res.titleContradictions,
  }, null, 2) + '\n');
}

if (require.main === module) main();

module.exports = {
  R_KEYWORDS, rDependentLines, parseCitations, futureDated,
  titleContradictions, audit, loadReport,
};
