// Lightweight exponent fitting - subsample for speed
const fs = require('fs');
const path = require('path');

const BATCH_DIR = 'D:\\Projects\\HIRM\\Empirical\\Results\\Sleep_EDF_Batch';
const OUTPUT_DIR = 'D:\\Projects\\HIRM\\Empirical\\Results\\MC_Additive_Audit';

const STAGE_ORDER = {
    'Sleep stage W': 5, 'Sleep stage R': 4, 'Sleep stage 1': 3,
    'Sleep stage 2': 2, 'Sleep stage 3': 1, 'Sleep stage 4': 0,
};

function parseCSV(filepath) {
    const content = fs.readFileSync(filepath, 'utf8');
    const lines = content.trim().split(/\r?\n/);
    const header = lines[0].split(',');
    const rows = [];
    for (let i = 1; i < lines.length; i++) {
        const vals = lines[i].split(',');
        const row = {};
        header.forEach((h, j) => row[h.trim()] = vals[j]?.trim());
        row.Phi = parseFloat(row.Phi);
        row.R_theory = parseFloat(row.R_theory);
        row.D_eff = parseFloat(row.D_eff);
        row.stage = row.stage;
        if (!isNaN(row.Phi) && row.stage in STAGE_ORDER) rows.push(row);
    }
    return rows;
}

// Load and subsample
const files = fs.readdirSync(BATCH_DIR).filter(f => f.endsWith('.csv') && f.startsWith('S'));
let allData = [];
for (const f of files) {
    allData.push(...parseCSV(path.join(BATCH_DIR, f)));
}
console.log(`Total: ${allData.length}`);

// Stratified subsample: 500 per stage
const byStage = {};
for (const r of allData) {
    if (!byStage[r.stage]) byStage[r.stage] = [];
    byStage[r.stage].push(r);
}

let sample = [];
for (const [stage, rows] of Object.entries(byStage)) {
    // Shuffle and take up to 500
    for (let i = rows.length - 1; i > 0; i--) {
        const j = Math.floor(Math.random() * (i + 1));
        [rows[i], rows[j]] = [rows[j], rows[i]];
    }
    sample.push(...rows.slice(0, 500));
}
console.log(`Sample: ${sample.length}`);

const targets = sample.map(r => STAGE_ORDER[r.stage]);

function spearmanR(x, y) {
    function rank(arr) {
        const indexed = arr.map((v, i) => [v, i]);
        indexed.sort((a, b) => a[0] - b[0]);
        const ranks = new Array(arr.length);
        for (let i = 0; i < indexed.length; i++) ranks[indexed[i][1]] = i + 1;
        return ranks;
    }
    const rx = rank(x), ry = rank(y);
    const n = x.length;
    const mx = rx.reduce((a,b) => a+b, 0) / n;
    const my = ry.reduce((a,b) => a+b, 0) / n;
    let num = 0, dx = 0, dy = 0;
    for (let i = 0; i < n; i++) {
        num += (rx[i] - mx) * (ry[i] - my);
        dx += (rx[i] - mx) ** 2;
        dy += (ry[i] - my) ** 2;
    }
    return num / Math.sqrt(dx * dy);
}

// MULTIPLICATIVE grid search
console.log('\n--- MULTIPLICATIVE Phi^a * R^b * D^g ---');
const multResults = [];
for (const a of [0.2, 0.4, 0.6, 0.8, 1.0, 1.2, 1.5, 2.0]) {
    for (const b of [0.0, 0.01, 0.05, 0.1, 0.2, 0.5, 1.0]) {
        for (const g of [0.2, 0.4, 0.6, 0.8, 1.0, 1.2, 1.5, 2.0]) {
            const scores = sample.map(r =>
                Math.pow(Math.max(r.Phi, 0.001), a) *
                Math.pow(Math.max(r.R_theory, 0.001), b) *
                Math.pow(Math.max(r.D_eff, 0.001), g)
            );
            const rho = spearmanR(scores, targets);
            multResults.push({ a, b, g, rho });
        }
    }
}
multResults.sort((a, b) => b.rho - a.rho);
console.log('Top 10:');
for (const e of multResults.slice(0, 10)) {
    console.log(`  Phi^${e.a} * R^${e.b} * D^${e.g}  rho=${e.rho.toFixed(4)}`);
}
const unit = multResults.find(r => r.a === 1.0 && r.b === 1.0 && r.g === 1.0);
if (unit) console.log(`Unit (1,1,1): rho=${unit.rho.toFixed(4)}`);

// ADDITIVE grid search
console.log('\n--- ADDITIVE a*Phi + b*R + g*D ---');
const addResults = [];
for (const a of [0.2, 0.4, 0.6, 0.8, 1.0, 1.5, 2.0]) {
    for (const b of [0.0, 0.01, 0.05, 0.1, 0.2, 0.5, 1.0]) {
        for (const g of [0.2, 0.4, 0.6, 0.8, 1.0, 1.5, 2.0]) {
            const scores = sample.map(r => a * r.Phi + b * r.R_theory + g * r.D_eff);
            const rho = spearmanR(scores, targets);
            addResults.push({ a, b, g, rho });
        }
    }
}
addResults.sort((a, b) => b.rho - a.rho);
console.log('Top 10:');
for (const e of addResults.slice(0, 10)) {
    console.log(`  ${e.a}*Phi + ${e.b}*R + ${e.g}*D  rho=${e.rho.toFixed(4)}`);
}

// PHI-ONLY and D-ONLY baselines
const phiOnly = spearmanR(sample.map(r => r.Phi), targets);
const dOnly = spearmanR(sample.map(r => r.D_eff), targets);
const rOnly = spearmanR(sample.map(r => r.R_theory), targets);
console.log(`\nSingle-variable baselines:`);
console.log(`  Phi alone: rho=${phiOnly.toFixed(4)}`);
console.log(`  D alone:   rho=${dOnly.toFixed(4)}`);
console.log(`  R alone:   rho=${rOnly.toFixed(4)}`);

// 2D model: Phi^a * D^g (drop R)
console.log('\n--- 2D MODEL: Phi^a * D^g (no R) ---');
const twoD = [];
for (const a of [0.2, 0.4, 0.6, 0.8, 1.0, 1.2, 1.5, 2.0]) {
    for (const g of [0.2, 0.4, 0.6, 0.8, 1.0, 1.2, 1.5, 2.0]) {
        const scores = sample.map(r =>
            Math.pow(Math.max(r.Phi, 0.001), a) *
            Math.pow(Math.max(r.D_eff, 0.001), g)
        );
        const rho = spearmanR(scores, targets);
        twoD.push({ a, g, rho });
    }
}
twoD.sort((a, b) => b.rho - a.rho);
console.log('Top 5:');
for (const e of twoD.slice(0, 5)) {
    console.log(`  Phi^${e.a} * D^${e.g}  rho=${e.rho.toFixed(4)}`);
}

// Best mult vs best add vs best 2D
console.log('\n=== COMPARISON ===');
console.log(`Best 3D multiplicative: rho=${multResults[0].rho.toFixed(4)} (a=${multResults[0].a}, b=${multResults[0].b}, g=${multResults[0].g})`);
console.log(`Best 3D additive:      rho=${addResults[0].rho.toFixed(4)} (a=${addResults[0].a}, b=${addResults[0].b}, g=${addResults[0].g})`);
console.log(`Best 2D (Phi*D):       rho=${twoD[0].rho.toFixed(4)} (a=${twoD[0].a}, g=${twoD[0].g})`);
console.log(`Phi alone:             rho=${phiOnly.toFixed(4)}`);

// Save results
fs.mkdirSync(OUTPUT_DIR, { recursive: true });
const results = {
    timestamp: new Date().toISOString(),
    sample_size: sample.length,
    best_3d_mult: multResults.slice(0, 10),
    best_3d_add: addResults.slice(0, 10),
    best_2d: twoD.slice(0, 10),
    baselines: { phi: phiOnly, d: dOnly, r: rOnly },
    unit_exponents: unit,
};
fs.writeFileSync(path.join(OUTPUT_DIR, 'exponent_fitting.json'), JSON.stringify(results, null, 2));
console.log('\nResults saved to exponent_fitting.json');
