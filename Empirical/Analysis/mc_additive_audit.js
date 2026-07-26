/**
 * MC Paper 4 Additive Audit — Applied to HIRM Sleep-EDF Data
 * 
 * Implements the portable diagnostic from MC Paper 4:
 * For any composite of non-substitutable dimensions, compute both additive
 * and multiplicative aggregation, identify divergence cases, test which
 * predicts outcomes better.
 * 
 * Applied to: C = Φ × R × D (HIRM consciousness index)
 * Data: Sleep-EDF batch results (9 subjects, 17 recordings, ~95K epochs)
 */

const fs = require('fs');
const path = require('path');

const BATCH_DIR = 'D:\\Projects\\HIRM\\Empirical\\Results\\Sleep_EDF_Batch';
const OUTPUT_DIR = 'D:\\Projects\\HIRM\\Empirical\\Results\\MC_Additive_Audit';

// Sleep stages ordered by consciousness level (ground truth)
const STAGE_ORDER = {
    'Sleep stage W': 5,   // Wake — conscious
    'Sleep stage R': 4,   // REM — altered consciousness
    'Sleep stage 1': 3,   // N1 — drowsy transition
    'Sleep stage 2': 2,   // N2 — light sleep
    'Sleep stage 3': 1,   // N3 — deep sleep
    'Sleep stage 4': 0,   // N4 — deepest sleep
};

const CONSCIOUS_STAGES = new Set(['Sleep stage W', 'Sleep stage R']);
const UNCONSCIOUS_STAGES = new Set(['Sleep stage 2', 'Sleep stage 3', 'Sleep stage 4']);
// Stage 1 is ambiguous — exclude from binary classification

function parseCSV(filepath) {
    const content = fs.readFileSync(filepath, 'utf8');
    const lines = content.trim().split(/\r?\n/);
    const header = lines[0].split(',');
    const rows = [];
    for (let i = 1; i < lines.length; i++) {
        const vals = lines[i].split(',');
        const row = {};
        header.forEach((h, j) => row[h.trim()] = vals[j]?.trim());
        // Parse numerics
        row.C = parseFloat(row.C);
        row.Phi = parseFloat(row.Phi);
        row.R_obs = parseFloat(row.R_obs);
        row.R_theory = parseFloat(row.R_theory);
        row.D_eff = parseFloat(row.D_eff);
        row.sigma = parseFloat(row.sigma);
        row.time = parseFloat(row.time);
        if (!isNaN(row.C) && row.stage in STAGE_ORDER) {
            rows.push(row);
        }
    }
    return rows;
}

function loadAllBatchData() {
    const files = fs.readdirSync(BATCH_DIR).filter(f => f.endsWith('.csv') && f.startsWith('S'));
    const allData = [];
    for (const f of files) {
        const rows = parseCSV(path.join(BATCH_DIR, f));
        const [subj, rec] = f.replace('.csv', '').split('_');
        rows.forEach(r => {
            r.file = f;
            r.subject_id = subj;
            r.recording_id = rec;
        });
        allData.push(...rows);
        console.log(`  Loaded ${f}: ${rows.length} epochs`);
    }
    return allData;
}

// ===== SECTION 1: Compute additive index =====
function computeAdditiveIndex(data) {
    // Need to normalize components to comparable scales before adding
    // Phi ranges ~5-30, R_theory ~2.6-3.0, D_eff ~0.3-0.8
    // Use min-max normalization within dataset to [0,1]

    let phiMin = Infinity, phiMax = -Infinity;
    let rMin = Infinity, rMax = -Infinity;
    let dMin = Infinity, dMax = -Infinity;

    for (const row of data) {
        if (row.Phi < phiMin) phiMin = row.Phi;
        if (row.Phi > phiMax) phiMax = row.Phi;
        if (row.R_theory < rMin) rMin = row.R_theory;
        if (row.R_theory > rMax) rMax = row.R_theory;
        if (row.D_eff < dMin) dMin = row.D_eff;
        if (row.D_eff > dMax) dMax = row.D_eff;
    }

    console.log(`\nComponent ranges:`);
    console.log(`  Phi: [${phiMin.toFixed(2)}, ${phiMax.toFixed(2)}]`);
    console.log(`  R_theory: [${rMin.toFixed(4)}, ${rMax.toFixed(4)}]`);
    console.log(`  D_eff: [${dMin.toFixed(4)}, ${dMax.toFixed(4)}]`);

    const phiRange = phiMax - phiMin || 1;
    const rRange = rMax - rMin || 1;
    const dRange = dMax - dMin || 1;

    for (const row of data) {
        row.Phi_norm = (row.Phi - phiMin) / phiRange;
        row.R_norm = (row.R_theory - rMin) / rRange;
        row.D_norm = (row.D_eff - dMin) / dRange;

        // Additive: equal-weight average of normalized components
        row.C_add = (row.Phi_norm + row.R_norm + row.D_norm) / 3;
        
        // Multiplicative: product of normalized components
        row.C_mult = row.Phi_norm * row.R_norm * row.D_norm;
        
        // Also compute raw multiplicative (original C from pipeline)
        // row.C is already Phi * R_theory * D_eff
        
        // Gap = |C_add - C_mult| (on normalized scale)
        row.gap = Math.abs(row.C_add - row.C_mult);
    }

    return { phiMin, phiMax, rMin, rMax, dMin, dMax };
}

// ===== SECTION 2: Stage-level statistics =====
function stageStatistics(data) {
    const stats = {};
    for (const row of data) {
        if (!(row.stage in stats)) {
            stats[row.stage] = {
                n: 0,
                C_sum: 0, C_sq_sum: 0,
                C_add_sum: 0, C_add_sq: 0,
                C_mult_sum: 0, C_mult_sq: 0,
                Phi_sum: 0, Phi_sq: 0,
                R_sum: 0, R_sq: 0,
                D_sum: 0, D_sq: 0,
                gap_sum: 0, gap_sq: 0,
            };
        }
        const s = stats[row.stage];
        s.n++;
        s.C_sum += row.C; s.C_sq_sum += row.C * row.C;
        s.C_add_sum += row.C_add; s.C_add_sq += row.C_add * row.C_add;
        s.C_mult_sum += row.C_mult; s.C_mult_sq += row.C_mult * row.C_mult;
        s.Phi_sum += row.Phi; s.Phi_sq += row.Phi * row.Phi;
        s.R_sum += row.R_obs; s.R_sq += row.R_obs * row.R_obs;
        s.D_sum += row.D_eff; s.D_sq += row.D_eff * row.D_eff;
        s.gap_sum += row.gap; s.gap_sq += row.gap * row.gap;
    }

    const result = {};
    for (const [stage, s] of Object.entries(stats)) {
        const n = s.n;
        const mean = (sum) => sum / n;
        const std = (sum, sqSum) => Math.sqrt(Math.max(0, sqSum/n - (sum/n)**2));
        result[stage] = {
            n,
            C_mean: mean(s.C_sum), C_std: std(s.C_sum, s.C_sq_sum),
            C_add_mean: mean(s.C_add_sum), C_add_std: std(s.C_add_sum, s.C_add_sq),
            C_mult_mean: mean(s.C_mult_sum), C_mult_std: std(s.C_mult_sum, s.C_mult_sq),
            Phi_mean: mean(s.Phi_sum), R_mean: mean(s.R_sum), D_mean: mean(s.D_sum),
            gap_mean: mean(s.gap_sum), gap_std: std(s.gap_sum, s.gap_sq),
        };
    }
    return result;
}

// ===== SECTION 3: Hidden zeros — Paper 4 core diagnostic =====
function findHiddenZeros(data) {
    // Find epochs where additive says "conscious" but multiplicative says "not"
    // Need thresholds: use median of each index at the N1/N2 boundary
    
    const consciousAdd = [], unconsciousAdd = [];
    const consciousMult = [], unconsciousMult = [];
    
    for (const row of data) {
        if (CONSCIOUS_STAGES.has(row.stage)) {
            consciousAdd.push(row.C_add);
            consciousMult.push(row.C_mult);
        } else if (UNCONSCIOUS_STAGES.has(row.stage)) {
            unconsciousAdd.push(row.C_add);
            unconsciousMult.push(row.C_mult);
        }
    }
    
    // Optimal threshold = midpoint between means (simple approach)
    const addThreshold = (median(consciousAdd) + median(unconsciousAdd)) / 2;
    const multThreshold = (median(consciousMult) + median(unconsciousMult)) / 2;
    
    console.log(`\nThresholds (median midpoint):`);
    console.log(`  Additive: ${addThreshold.toFixed(4)}`);
    console.log(`  Multiplicative: ${multThreshold.toFixed(4)}`);
    
    // Classify each epoch
    let hiddenZeros = 0;  // add says conscious, mult says not
    let hiddenOnes = 0;   // mult says conscious, add says not
    let bothConscious = 0;
    let bothUnconscious = 0;
    
    const hiddenZeroEpochs = [];
    
    for (const row of data) {
        if (!(row.stage in STAGE_ORDER)) continue;
        
        const addSaysConscious = row.C_add >= addThreshold;
        const multSaysConscious = row.C_mult >= multThreshold;
        
        if (addSaysConscious && multSaysConscious) bothConscious++;
        else if (!addSaysConscious && !multSaysConscious) bothUnconscious++;
        else if (addSaysConscious && !multSaysConscious) {
            hiddenZeros++;
            hiddenZeroEpochs.push(row);
        }
        else hiddenOnes++;
    }
    
    // For hidden zeros: what is the actual stage?
    const hzByStage = {};
    for (const row of hiddenZeroEpochs) {
        hzByStage[row.stage] = (hzByStage[row.stage] || 0) + 1;
    }
    
    return {
        addThreshold, multThreshold,
        hiddenZeros, hiddenOnes, bothConscious, bothUnconscious,
        total: data.filter(r => r.stage in STAGE_ORDER).length,
        hiddenZerosByStage: hzByStage,
    };
}

// ===== SECTION 4: Predictive accuracy comparison =====
function predictiveAccuracy(data) {
    // Binary classification: conscious (W, R) vs unconscious (S2, S3, S4)
    // Skip S1 (ambiguous boundary)
    
    const labeled = data.filter(r => 
        CONSCIOUS_STAGES.has(r.stage) || UNCONSCIOUS_STAGES.has(r.stage)
    );
    
    // Find optimal threshold for each index via ROC-like sweep
    const addValues = labeled.map(r => r.C_add);
    const multValues = labeled.map(r => r.C_mult);
    const rawValues = labeled.map(r => r.C);
    const labels = labeled.map(r => CONSCIOUS_STAGES.has(r.stage) ? 1 : 0);
    
    function bestAccuracy(values, labels) {
        const sorted = [...new Set(values)].sort((a,b) => a-b);
        let bestAcc = 0, bestThresh = 0, bestTP = 0, bestFP = 0, bestTN = 0, bestFN = 0;
        
        // Sample thresholds
        const step = Math.max(1, Math.floor(sorted.length / 500));
        for (let i = 0; i < sorted.length; i += step) {
            const thresh = sorted[i];
            let tp = 0, fp = 0, tn = 0, fn = 0;
            for (let j = 0; j < values.length; j++) {
                const pred = values[j] >= thresh ? 1 : 0;
                if (pred === 1 && labels[j] === 1) tp++;
                else if (pred === 1 && labels[j] === 0) fp++;
                else if (pred === 0 && labels[j] === 0) tn++;
                else fn++;
            }
            const acc = (tp + tn) / (tp + fp + tn + fn);
            if (acc > bestAcc) {
                bestAcc = acc;
                bestThresh = thresh;
                bestTP = tp; bestFP = fp; bestTN = tn; bestFN = fn;
            }
        }
        
        const sensitivity = bestTP / (bestTP + bestFN) || 0;
        const specificity = bestTN / (bestTN + bestFP) || 0;
        
        return { accuracy: bestAcc, threshold: bestThresh, 
                 tp: bestTP, fp: bestFP, tn: bestTN, fn: bestFN,
                 sensitivity, specificity };
    }
    
    const addResult = bestAccuracy(addValues, labels);
    const multResult = bestAccuracy(multValues, labels);
    const rawResult = bestAccuracy(rawValues, labels);
    
    return {
        n_conscious: labels.filter(l => l === 1).length,
        n_unconscious: labels.filter(l => l === 0).length,
        additive: addResult,
        multiplicative: multResult,
        raw: rawResult,
    };
}

// ===== SECTION 5: R independence analysis =====
function rIndependenceAnalysis(data) {
    // Correlation between R_obs and Phi
    const phis = data.map(r => r.Phi);
    const rs = data.map(r => r.R_obs);
    const ds = data.map(r => r.D_eff);
    
    function pearsonR(x, y) {
        const n = x.length;
        const mx = x.reduce((a,b) => a+b, 0) / n;
        const my = y.reduce((a,b) => a+b, 0) / n;
        let num = 0, dx = 0, dy = 0;
        for (let i = 0; i < n; i++) {
            num += (x[i] - mx) * (y[i] - my);
            dx += (x[i] - mx) ** 2;
            dy += (y[i] - my) ** 2;
        }
        return num / Math.sqrt(dx * dy);
    }
    
    function cohenD(group1, group2) {
        const m1 = group1.reduce((a,b) => a+b, 0) / group1.length;
        const m2 = group2.reduce((a,b) => a+b, 0) / group2.length;
        const s1 = Math.sqrt(group1.reduce((a,b) => a + (b-m1)**2, 0) / (group1.length-1));
        const s2 = Math.sqrt(group2.reduce((a,b) => a + (b-m2)**2, 0) / (group2.length-1));
        const pooled = Math.sqrt(((group1.length-1)*s1*s1 + (group2.length-1)*s2*s2) / (group1.length + group2.length - 2));
        return (m1 - m2) / pooled;
    }
    
    // Dynamic range for R
    const rMin = Math.min(...rs);
    const rMax = Math.max(...rs);
    const rRange = rMax - rMin;
    const rMean = rs.reduce((a,b) => a+b, 0) / rs.length;
    const rCV = Math.sqrt(rs.reduce((a,b) => a + (b-rMean)**2, 0) / rs.length) / rMean;
    
    // Correlations
    const rPhi = pearsonR(rs, phis);
    const rD = pearsonR(rs, ds);
    const phiD = pearsonR(phis, ds);
    
    // Cohen's d for R between conscious and unconscious
    const rConscious = data.filter(r => CONSCIOUS_STAGES.has(r.stage)).map(r => r.R_obs);
    const rUnconscious = data.filter(r => UNCONSCIOUS_STAGES.has(r.stage)).map(r => r.R_obs);
    const phiConscious = data.filter(r => CONSCIOUS_STAGES.has(r.stage)).map(r => r.Phi);
    const phiUnconscious = data.filter(r => UNCONSCIOUS_STAGES.has(r.stage)).map(r => r.Phi);
    const dConscious = data.filter(r => CONSCIOUS_STAGES.has(r.stage)).map(r => r.D_eff);
    const dUnconscious = data.filter(r => UNCONSCIOUS_STAGES.has(r.stage)).map(r => r.D_eff);
    
    return {
        correlations: { R_Phi: rPhi, R_D: rD, Phi_D: phiD },
        R_dynamics: { min: rMin, max: rMax, range: rRange, cv: rCV },
        effect_sizes: {
            R_d: cohenD(rConscious, rUnconscious),
            Phi_d: cohenD(phiConscious, phiUnconscious),
            D_d: cohenD(dConscious, dUnconscious),
        },
        R_means: {
            conscious: rConscious.reduce((a,b) => a+b, 0) / rConscious.length,
            unconscious: rUnconscious.reduce((a,b) => a+b, 0) / rUnconscious.length,
        }
    };
}

// ===== SECTION 6: Exponent fitting =====
function fitExponents(data) {
    // Test: C = Phi^a * R^b * D^c — which exponents best predict stage ordering?
    // Use Spearman rank correlation with consciousness level as target
    
    const labeled = data.filter(r => r.stage in STAGE_ORDER);
    const targets = labeled.map(r => STAGE_ORDER[r.stage]);
    
    function spearmanR(x, y) {
        // Rank-based correlation
        function rank(arr) {
            const sorted = arr.map((v, i) => [v, i]).sort((a, b) => a[0] - b[0]);
            const ranks = new Array(arr.length);
            for (let i = 0; i < sorted.length; i++) {
                ranks[sorted[i][1]] = i + 1;
            }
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
    
    // Grid search over exponents
    const results = [];
    const alphas = [0.2, 0.4, 0.6, 0.8, 1.0, 1.2, 1.5];
    const betas = [0.0, 0.01, 0.05, 0.1, 0.2, 0.5, 1.0];
    const gammas = [0.2, 0.4, 0.6, 0.8, 1.0, 1.2, 1.5];
    
    for (const a of alphas) {
        for (const b of betas) {
            for (const g of gammas) {
                const scores = labeled.map(r => 
                    Math.pow(Math.max(r.Phi, 0.001), a) * 
                    Math.pow(Math.max(r.R_theory, 0.001), b) * 
                    Math.pow(Math.max(r.D_eff, 0.001), g)
                );
                const rho = spearmanR(scores, targets);
                results.push({ a, b, g, rho });
            }
        }
    }
    
    results.sort((a, b) => b.rho - a.rho);
    
    // Also test additive: a*Phi + b*R + g*D
    const addResults = [];
    for (const a of [0.2, 0.4, 0.6, 0.8, 1.0]) {
        for (const b of [0.0, 0.01, 0.05, 0.1, 0.2, 0.5]) {
            for (const g of [0.2, 0.4, 0.6, 0.8, 1.0]) {
                const scores = labeled.map(r => a * r.Phi + b * r.R_theory + g * r.D_eff);
                const rho = spearmanR(scores, targets);
                addResults.push({ a, b, g, rho });
            }
        }
    }
    addResults.sort((a, b) => b.rho - a.rho);
    
    return {
        best_multiplicative: results.slice(0, 5),
        best_additive: addResults.slice(0, 5),
        unit_exponents: results.find(r => r.a === 1.0 && r.b === 1.0 && r.g === 1.0),
    };
}

// ===== SECTION 7: Transition analysis =====
function transitionAnalysis(data) {
    // At consciousness state transitions, which index changes more sharply?
    // Group by subject+recording, sort by time, find transitions
    
    const byRecording = {};
    for (const row of data) {
        const key = `${row.subject_id}_${row.recording_id}`;
        if (!byRecording[key]) byRecording[key] = [];
        byRecording[key].push(row);
    }
    
    let multSharpTransitions = 0, addSharpTransitions = 0;
    let totalTransitions = 0;
    
    for (const [key, epochs] of Object.entries(byRecording)) {
        epochs.sort((a, b) => a.time - b.time);
        for (let i = 1; i < epochs.length; i++) {
            const prev = epochs[i-1];
            const curr = epochs[i];
            if (prev.stage !== curr.stage && 
                prev.stage in STAGE_ORDER && curr.stage in STAGE_ORDER) {
                const stageGap = Math.abs(STAGE_ORDER[curr.stage] - STAGE_ORDER[prev.stage]);
                if (stageGap >= 2) { // Significant transition (skip adjacent stages)
                    totalTransitions++;
                    const multChange = Math.abs(curr.C_mult - prev.C_mult) / (Math.abs(prev.C_mult) + 0.001);
                    const addChange = Math.abs(curr.C_add - prev.C_add) / (Math.abs(prev.C_add) + 0.001);
                    if (multChange > addChange) multSharpTransitions++;
                    else addSharpTransitions++;
                }
            }
        }
    }
    
    return {
        totalTransitions,
        mult_sharper: multSharpTransitions,
        add_sharper: addSharpTransitions,
        mult_ratio: multSharpTransitions / (totalTransitions || 1),
    };
}

// ===== Utility =====
function median(arr) {
    const sorted = [...arr].sort((a, b) => a - b);
    const mid = Math.floor(sorted.length / 2);
    return sorted.length % 2 ? sorted[mid] : (sorted[mid - 1] + sorted[mid]) / 2;
}

// ===== MAIN =====
async function main() {
    console.log('=' .repeat(70));
    console.log('MC PAPER 4 ADDITIVE AUDIT — HIRM Sleep-EDF Data');
    console.log('=' .repeat(70));
    
    // Load data
    console.log('\nLoading batch data...');
    const data = loadAllBatchData();
    console.log(`Total epochs loaded: ${data.length}`);
    
    // Compute indices
    console.log('\n--- SECTION 1: Compute Additive Index ---');
    const ranges = computeAdditiveIndex(data);
    
    // Stage statistics
    console.log('\n--- SECTION 2: Stage Statistics ---');
    const stats = stageStatistics(data);
    console.log('\n' + 'Stage'.padEnd(20) + 'N'.padStart(6) + 'C_raw'.padStart(8) + 'C_add'.padStart(8) + 'C_mult'.padStart(8) + 'Gap'.padStart(8));
    console.log('-'.repeat(60));
    for (const stage of ['Sleep stage W','Sleep stage R','Sleep stage 1','Sleep stage 2','Sleep stage 3','Sleep stage 4']) {
        if (stats[stage]) {
            const s = stats[stage];
            console.log(`${stage.padEnd(20)} ${String(s.n).padStart(6)} ${s.C_mean.toFixed(2).padStart(8)} ${s.C_add_mean.toFixed(4).padStart(8)} ${s.C_mult_mean.toFixed(4).padStart(8)} ${s.gap_mean.toFixed(4).padStart(8)}`);
        }
    }
    
    // Hidden zeros
    console.log('\n--- SECTION 3: Hidden Zeros ---');
    const hz = findHiddenZeros(data);
    console.log(`Hidden zeros (add=conscious, mult=not): ${hz.hiddenZeros} (${(hz.hiddenZeros/hz.total*100).toFixed(1)}%)`);
    console.log(`Hidden ones (mult=conscious, add=not): ${hz.hiddenOnes} (${(hz.hiddenOnes/hz.total*100).toFixed(1)}%)`);
    console.log(`Agreement: ${hz.bothConscious + hz.bothUnconscious} (${((hz.bothConscious + hz.bothUnconscious)/hz.total*100).toFixed(1)}%)`);
    console.log(`Hidden zeros by stage:`);
    for (const [stage, count] of Object.entries(hz.hiddenZerosByStage).sort((a,b) => b[1] - a[1])) {
        console.log(`  ${stage}: ${count}`);
    }
    
    // Predictive accuracy
    console.log('\n--- SECTION 4: Predictive Accuracy (Conscious vs Unconscious) ---');
    const pred = predictiveAccuracy(data);
    console.log(`N conscious: ${pred.n_conscious}, N unconscious: ${pred.n_unconscious}`);
    console.log(`Raw C (Phi*R*D):    accuracy=${(pred.raw.accuracy*100).toFixed(1)}%, sensitivity=${(pred.raw.sensitivity*100).toFixed(1)}%, specificity=${(pred.raw.specificity*100).toFixed(1)}%`);
    console.log(`Additive (norm):    accuracy=${(pred.additive.accuracy*100).toFixed(1)}%, sensitivity=${(pred.additive.sensitivity*100).toFixed(1)}%, specificity=${(pred.additive.specificity*100).toFixed(1)}%`);
    console.log(`Multiplicative (norm): accuracy=${(pred.multiplicative.accuracy*100).toFixed(1)}%, sensitivity=${(pred.multiplicative.sensitivity*100).toFixed(1)}%, specificity=${(pred.multiplicative.specificity*100).toFixed(1)}%`);
    
    // R independence
    console.log('\n--- SECTION 5: R Independence Analysis ---');
    const rAnalysis = rIndependenceAnalysis(data);
    console.log(`Correlations:`);
    console.log(`  R ↔ Phi:  r = ${rAnalysis.correlations.R_Phi.toFixed(4)}`);
    console.log(`  R ↔ D:    r = ${rAnalysis.correlations.R_D.toFixed(4)}`);
    console.log(`  Phi ↔ D:  r = ${rAnalysis.correlations.Phi_D.toFixed(4)}`);
    console.log(`R dynamic range: [${rAnalysis.R_dynamics.min.toFixed(4)}, ${rAnalysis.R_dynamics.max.toFixed(4)}] (CV=${(rAnalysis.R_dynamics.cv*100).toFixed(2)}%)`);
    console.log(`Effect sizes (conscious vs unconscious):`);
    console.log(`  Phi:  Cohen's d = ${rAnalysis.effect_sizes.Phi_d.toFixed(3)}`);
    console.log(`  R:    Cohen's d = ${rAnalysis.effect_sizes.R_d.toFixed(3)}`);
    console.log(`  D:    Cohen's d = ${rAnalysis.effect_sizes.D_d.toFixed(3)}`);
    console.log(`R means: conscious=${rAnalysis.R_means.conscious.toFixed(4)}, unconscious=${rAnalysis.R_means.unconscious.toFixed(4)}`);
    
    // Exponent fitting
    console.log('\n--- SECTION 6: Exponent Fitting ---');
    const exponents = fitExponents(data);
    console.log('Best multiplicative exponents (Phi^a × R^b × D^g):');
    for (const e of exponents.best_multiplicative) {
        console.log(`  a=${e.a}, b=${e.b}, g=${e.g} → ρ=${e.rho.toFixed(4)}`);
    }
    console.log('Best additive weights (a×Phi + b×R + g×D):');
    for (const e of exponents.best_additive) {
        console.log(`  a=${e.a}, b=${e.b}, g=${e.g} → ρ=${e.rho.toFixed(4)}`);
    }
    if (exponents.unit_exponents) {
        console.log(`Unit exponents (a=1, b=1, g=1): ρ=${exponents.unit_exponents.rho.toFixed(4)}`);
    }
    
    // Transition analysis
    console.log('\n--- SECTION 7: Transition Sharpness ---');
    const trans = transitionAnalysis(data);
    console.log(`Total major transitions: ${trans.totalTransitions}`);
    console.log(`Multiplicative sharper: ${trans.mult_sharper} (${(trans.mult_ratio*100).toFixed(1)}%)`);
    console.log(`Additive sharper: ${trans.add_sharper} (${((1-trans.mult_ratio)*100).toFixed(1)}%)`);
    
    // Write full results
    fs.mkdirSync(OUTPUT_DIR, { recursive: true });
    
    const report = {
        meta: {
            timestamp: new Date().toISOString(),
            n_epochs: data.length,
            n_subjects: new Set(data.map(r => r.subject_id)).size,
            n_recordings: new Set(data.map(r => `${r.subject_id}_${r.recording_id}`)).size,
            source: 'Sleep-EDF batch (S000-S008)',
            audit_protocol: 'MC Paper 4 Additive Audit',
        },
        component_ranges: ranges,
        stage_statistics: stats,
        hidden_zeros: hz,
        predictive_accuracy: pred,
        r_independence: rAnalysis,
        exponent_fitting: exponents,
        transitions: trans,
    };
    
    const reportPath = path.join(OUTPUT_DIR, 'additive_audit_results.json');
    fs.writeFileSync(reportPath, JSON.stringify(report, null, 2));
    console.log(`\nFull results written to: ${reportPath}`);
    
    // Summary verdict
    console.log('\n' + '='.repeat(70));
    console.log('AUDIT VERDICT');
    console.log('='.repeat(70));
    
    const multBetter = pred.multiplicative.accuracy > pred.additive.accuracy;
    const margin = Math.abs(pred.multiplicative.accuracy - pred.additive.accuracy) * 100;
    
    console.log(`\n1. FORM: ${multBetter ? 'MULTIPLICATIVE' : 'ADDITIVE'} wins by ${margin.toFixed(1)} percentage points`);
    console.log(`2. HIDDEN ZEROS: ${hz.hiddenZeros} epochs (${(hz.hiddenZeros/hz.total*100).toFixed(1)}%) where indices disagree`);
    console.log(`3. R EXPONENT: Best β=${exponents.best_multiplicative[0].b} (vs unit assumption β=1)`);
    console.log(`4. R INDEPENDENCE: r(R,Φ)=${rAnalysis.correlations.R_Phi.toFixed(3)}, Cohen's d=${rAnalysis.effect_sizes.R_d.toFixed(3)}`);
    console.log(`5. TRANSITIONS: Multiplicative sharper in ${(trans.mult_ratio*100).toFixed(0)}% of cases`);
    
    if (rAnalysis.effect_sizes.R_d < 0.5 || Math.abs(rAnalysis.correlations.R_Phi) > 0.7) {
        console.log(`\n⚠ R DIMENSION WARNING: R shows ${rAnalysis.effect_sizes.R_d < 0.5 ? 'weak effect size' : 'high correlation with Phi'}`);
        console.log(`  → Consider: C = Φ^α × D^β (drop R) or replace R proxy`);
    }
}

main().catch(console.error);
