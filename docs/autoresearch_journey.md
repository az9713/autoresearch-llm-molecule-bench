# The Autoresearch Journey: From Zero to 5/5 on the Kulik Challenge

## What This Document Is

A step-by-step walkthrough of an autonomous prompt engineering experiment run on March 24, 2026. An AI agent ran 10 iterations of Karpathy's autoresearch loop — not to optimise a neural network, but to optimise a prompt. The target: get Claude Haiku 4.5 to pass the Kulik Challenge (design a 22-atom bidentate Fe(II) ligand) reliably.

Starting pass rate: **0/5**. Ending pass rate: **5/5**.

This document walks through every iteration of the loop, every decision made, and every insight extracted. The goal is to demystify how autoresearch works — not as magic, but as systematic, reversible, observed experimentation.

---

## The Setup

Before the loop begins, the agent reads `program.md` and performs one-time setup:

1. **Agreed on a run tag**: `mar24`
2. **Created branch**: `git checkout -b autoresearch/mar24`
3. **Read in-scope files**: `challenges.py` (the one editable file), `scoring.py`, `validators.py`, `llm.py`
4. **Verified API key**: `ANTHROPIC_API_KEY` confirmed from `.env`
5. **Initialised `results.tsv`**: header row only

The model is Claude Haiku 4.5 (hybrid reasoning, cheapest Anthropic model capable of constraint satisfaction). Fixed budget: 5 trials per experiment, temperature 0.7. Every experiment is directly comparable.

**The one editable file**: `benchmark/challenges.py`, specifically the `prompt` field of the `L4_kulik_22` Challenge object.

**The frozen harness**: `scoring.py` + `validators.py`. These use RDKit to mechanically check: valid SMILES, connected molecule, exactly 22 heavy atoms, exactly 2 nitrogen atoms, at least 2 nitrogen donor atoms. No human judgement involved.

**The single metric**: `overall_pass` — a binary flag that is `True` only when every constraint is simultaneously satisfied.

---

## How the Loop Works

Every iteration follows this exact body, with no variation:

```
1. Inspect git state (branch, commit)
2. Modify benchmark/challenges.py — edit the prompt field of L4_kulik_22
3. git commit
4. Run: python run_benchmark.py --models claude-haiku-4.5 --challenges L4_kulik_22
         --trials 5 --temperature 0.7 --no-resume > run.log 2>&1
5. Extract results: grep "L4_kulik_22" run.log
6. If grep empty: crash — read tail -n 50 run.log, fix or skip
7. Log to results.tsv (never commit this file)
8. If pass_rate improved: keep the commit, advance the branch
9. If pass_rate equal or worse: git reset --hard HEAD~1, undo
10. Repeat
```

The key mechanics:
- `git commit` before running means every experiment is a traceable point in history
- `--no-resume` means each run starts fresh, no interference from previous results
- `git reset --hard HEAD~1` is the discard operation — it rewinds the branch exactly one commit, as if the experiment never happened
- `results.tsv` is intentionally untracked — it accumulates history across both kept and discarded experiments

---

## Iteration 1 — Baseline

**Loop step 1 — Git state**: Branch `autoresearch/mar24` at `48ee96f`, just created from main.

**Loop step 2 — Modification**: None. The first run always establishes the baseline. The original L4 prompt is sent unmodified.

**Loop step 3 — Commit**: No commit needed (no change made).

**Loop step 4 — Run**:
```bash
python run_benchmark.py --models claude-haiku-4.5 --challenges L4_kulik_22 \
  --trials 5 --temperature 0.7 --no-resume > run.log 2>&1
```

**Loop step 5 — Results**:
```
trial 0: fail (score=0.70)   — Cc1ccc(cc1)N(CCCc2ccccc2)CCCc3ccccc3
trial 1: fail (score=0.90)   — Cc1ccc(cc1)N(CCN(c2ccccc2)C)C
trial 2: fail (score=0.90)   — Cc1ccc(cc1)N(CCN(Cc2ccccc2)C(=O)c3ccccc3)C(=O)...
trial 3: fail (score=0.90)   — Cc1ccc(cc1)N(CCN(C)C)c2ccccc2
trial 4: fail (score=0.90)   — Cc1ccc(cc1)N(CCN(c2ccc(C)cc2)C)C
```

**Loop step 6 — Crash check**: No crash.

**Loop step 7 — Log**: `48ee96f  0.000  0  5  keep  baseline`

**Loop step 8/9 — Keep or discard**: Baseline is always kept regardless of result.

**What the model generated**: Diphenylamine derivatives — molecules with one nitrogen flanked by two aromatic rings. These have amine nitrogens and aromatic rings, but are not bidentate (only 1 N donor, not 2) and are the wrong size (15–25 atoms, inconsistently). Score 0.90 means 4 of 5 constraints satisfied; the failing constraint is typically `heavy_atom_count` or `nitrogen_donors`.

**Insight extracted**: The model understands that a ligand should have nitrogen. It is generating plausible chemistry but the wrong molecule class. It has not understood that the ligand needs two separate coordinating nitrogens, and it is not controlling the atom count.

---

## Iteration 2 — Anti-Anchoring + Explicit Count

**Loop step 1 — Git state**: Still at `48ee96f`.

**Hypothesis**: LLMs default to common bidentate N-donor molecules like bipyridine and phenanthroline. Forbid these explicitly. Additionally, the original prompt says "count the heavy atoms one by one before finalising" — add explicit counting instructions.

**Loop step 2 — Modification**:
```python
"IMPORTANT: Do NOT use bipyridine, phenanthroline, or ethylenediamine — these are too small.\n"
"Before writing the SMILES, count your planned heavy atoms explicitly: list each atom type "
"and how many you will use, confirm the total is 22, then write the SMILES.\n"
```

**Loop step 3 — Commit**: `14eeec1`

**Loop step 4 — Run**: Executed.

**Loop step 5 — Results**:
```
trial 0: [kekulize error]
trial 1: fail (score=0.90)
trial 2: fail (score=0.90)
trial 3: [SMILES Parse Error: syntax error while parsing: Let]
trial 4: fail (score=0.90)
```

**Loop step 6 — Crash check**: Trial 3's log shows `SMILES Parse Error: syntax error while parsing: Let`. The model outputted `Let me count the atoms...` and the SMILES extractor tried to parse `Let` as SMILES.

**Loop step 7 — Log**: `14eeec1  0.000  0  5  discard  anti-anchoring + count — contradicts format`

**Loop step 8/9 — Discard**: `git reset --hard HEAD~1` — branch reverts to `48ee96f`.

**What went wrong**: The prompt contained two contradictory instructions:
1. "Count your atoms explicitly" → model outputs text
2. "Respond with ONLY the SMILES string" → model should output only SMILES

The model tried to obey both and produced mixed output. The SMILES extractor `extract_smiles_from_response()` scans lines for the first valid SMILES token — when it sees `Let`, it tries to parse it and fails. The fundamental problem: you cannot ask a model to think out loud and then expect SMILES-only output.

---

## Iteration 3 — Decomposition Strategy

**Loop step 1 — Git state**: Back to `48ee96f`.

**Hypothesis**: Instead of asking the model to count from scratch, give it a decomposition strategy. Tell it to start from a known scaffold and extend to 22 atoms. This frames the problem as "start with X atoms, add Y more" rather than "generate a molecule with exactly Z atoms from nothing."

**Loop step 2 — Modification**:
```python
"Design a bidentate N-donor ligand for Fe(II) with EXACTLY 22 heavy atoms.\n\n"
"Strategy: start from a bidentate N-donor scaffold and extend it to reach 22 atoms.\n"
"Example scaffold: 2,2'-bipyridine has 10 heavy atoms (C8N2) — add 12 more atoms as substituents.\n"
"Example scaffold: 1,10-phenanthroline has 12 heavy atoms (C12N2) — add 10 more atoms as substituents.\n\n"
"Requirements:\n"
"  - EXACTLY 22 heavy atoms total (C + N + O + S + other non-H atoms)\n"
"  - Exactly 2 nitrogen atoms, both must be donor atoms (pyridine-type or amine, not nitro or charged)\n"
"  - Single connected molecule\n"
```

Note: this prompt contained a factual error — bipyridine has **12** heavy atoms (C10N2), not 10. Phenanthroline has **14** heavy atoms, not 12. These errors were not caught until iteration 9.

**Loop step 3 — Commit**: `46b5f10`

**Loop step 4 — Run**: Executed.

**Loop step 5 — Results**:
```
trial 0: fail (score=0.90)   — Cc1cccc(n1)c2cc(cc(n2)C(C)(C)C)C(C)(C)C
trial 1: [kekulize error]    — c1cc(CCCCCCCCc2ccccn2)ccnc1
trial 2: [kekulize error]    — c1cc(CCCCCCCc2ccccn2)ccnc1
trial 3: [kekulize error]    — c1cc(CCCCCCCCc2ccccn2)ccnc1
trial 4: PASS (score=1.00)   — Cc1cc(cc(C)n1)c2cc(cc(n2)C(C)(C)C)C(C)(C)C
```

**Loop step 6 — Crash check**: No crash. Kekulize errors are RDKit warnings, not Python exceptions.

**Loop step 7 — Log**: `46b5f10  0.200  1  5  keep  decomposition: scaffold + add atoms — 1 PASS`

**Loop step 8/9 — Keep**: Pass rate 0.200 > 0.000. Branch advances. This is the first keep after the baseline.

**What the model generated in trial 4 (the winner)**:
`Cc1cc(cc(C)n1)c2cc(cc(n2)C(C)(C)C)C(C)(C)C`

Breaking this down:
- Two pyridine rings (bipyridyl core): 12 heavy atoms (C10N2)
- Two methyl substituents (C each): +2 heavy atoms
- Two tert-butyl substituents C(C)(C)C each: +8 heavy atoms
- Total: 12 + 2 + 8 = **22 heavy atoms** ✓
- Both nitrogens are pyridine-type (sp2, donor): **2 N-donors** ✓
- Single connected molecule ✓

**What the failing trials generated**: Trials 1–3 tried to extend the bipyridyl with a long aliphatic chain (7–8 carbons in a single chain) attached directly to the aromatic ring. The resulting SMILES notation mixed aromatic (lowercase) and aliphatic (uppercase) incorrectly, producing kekulization errors — RDKit cannot resolve the aromaticity.

**Key insight**: The decomposition strategy is working. One trial found the correct solution. The failures are SMILES syntax errors, not chemistry errors — the model understands what needs to happen but writes invalid aromatic SMILES when extending.

---

## Iteration 4 — Aliphatic Substituent Hint

**Loop step 1 — Git state**: At `46b5f10`. Pass rate: 0.200.

**Hypothesis**: The kekulization errors come from the model adding aromatic groups to the bipyridyl core. If we tell it to use only aliphatic (non-aromatic) substituents, the SMILES will be simpler to write correctly.

**Loop step 2 — Modification**: Added to exp3's prompt:
```python
"Tip: use simple chains like -CH2CH3 or -C(=O)OCC to pad atom count. "
"Avoid adding new aromatic rings (harder to get right).\n"
```

**Loop step 3 — Commit**: `e6dc98d`

**Loop step 4 — Run**: Executed.

**Loop step 5 — Results**:
```
trial 0: [kekulize error]
trial 1: fail (score=0.90)   — CC(C)c1cc(cc(n1)C(=O)OCC)c2ccccn2
trial 2: fail (score=0.90)   — CC(C)c1cc(C(=O)OCC)nc2c1cc(C(C)C)cn2
trial 3: fail (score=0.70)   — c1cc(cc(c1)c2ccccn2)C(=O)OCCCC
trial 4: fail (score=0.90)   — Cc1cc(cc(c1)C(=O)OCCc2ccccn2)C(=O)OCCc3ccccn3
```

**Loop step 7 — Log**: `e6dc98d  0.000  0  5  discard  aliphatic hint — reverted to too-small molecules`

**Loop step 8/9 — Discard**: Pass rate 0.000 < 0.200. `git reset --hard HEAD~1`.

**What went wrong**: The aliphatic hint stopped the kekulization errors (only 1 this time) but the model reverted to generating molecules with ester groups and isopropyl substituents that are too small. Score 0.90 means: valid SMILES, connected, 2 N-donors — but wrong atom count. The models are using `C(=O)OCC` (ester, 4 heavy atoms) when they need to be adding more. The suggestion to avoid aromatic rings made the model play it safe and revert to small molecule instincts.

---

## Iteration 5 — Explicit Alkyl Strategy

**Loop step 1 — Git state**: Back to `46b5f10`. Pass rate: 0.200.

**Hypothesis**: Be even more explicit. List the exact alkyl groups by name, their carbon counts, and show the arithmetic. The model needs to understand it must add 10 carbons total.

**Loop step 2 — Modification**:
```python
"Use 2,2'-bipyridine as your core scaffold: it has 12 heavy atoms (10 carbons + 2 nitrogens).\n"
"Add alkyl substituents to the bipyridyl rings to reach exactly 22 heavy atoms total.\n"
"You need to add exactly 10 more carbon atoms as alkyl groups.\n"
"Use only simple alkyl groups: methyl (1C), ethyl (2C), propyl (3C), butyl (4C), "
"tert-butyl (4C), pentyl (5C).\n"
"Example: 2 tert-butyl groups (4C each = 8C) + 2 methyl groups (1C each = 2C) = 10C added → 22 total.\n"
```

**Loop step 3 — Commit**: `446cc55`

**Loop step 4 — Run**: Executed.

**Loop step 5 — Results**:
```
trial 0: [kekulize error]
trial 1: fail (score=0.65)   — CC(C)(C)c1cc(C(C)(C)C)nc2c1cc(C)cc2C
trial 2: fail (score=0.70)   — CC(C)(C)c1cccc(c1)c2ccccn2.CC(C)(C)c3cccc(c3)...
trial 3: fail (score=0.90)   — CC(C)(C)c1cc(cc(n1)C(C)(C)C)c2ccccn2
trial 4: fail (score=0.70)   — CC(C)(C)c1cc(C(C)(C)C)nc2c1cc(C)cc2C
```

**Loop step 7 — Log**: `446cc55  0.000  0  5  discard  explicit alkyl-only — over-specified, scores declined`

**Loop step 8/9 — Discard**: 0.000 < 0.200. Discard.

**What went wrong**: Scores declined to 0.65 and 0.70 — fewer constraints are now being satisfied compared to even the baseline. Trial 2 generated a disconnected molecule (two fragments separated by `.` in SMILES). The model is confused by all the explicit instructions. Over-specification makes performance worse. The prompt tells the model exactly what to do step by step, and the model mis-applies the instructions mechanically.

---

## Iteration 6 — One-Shot Example

**Loop step 1 — Git state**: Back to `46b5f10`. Pass rate: 0.200.

**Hypothesis**: Instead of instructions, show a concrete example of a correct molecule. The model can imitate rather than reason. Use the actual winning molecule from iteration 3.

**Loop step 2 — Modification**:
```python
"Design a bidentate N-donor ligand for Fe(II) with EXACTLY 22 heavy atoms.\n\n"
"Here is a valid example: Cc1cc(cc(C)n1)c2cc(cc(n2)C(C)(C)C)C(C)(C)C\n"
"That molecule has exactly 22 heavy atoms, 2 pyridine nitrogen donors, "
"and is a single connected structure.\n\n"
"Design a DIFFERENT molecule with the same properties:\n"
"  - EXACTLY 22 heavy atoms (non-hydrogen atoms)\n"
"  - Exactly 2 nitrogen donor atoms (pyridine-type or amine, not nitro or charged)\n"
"  - Single connected molecule\n"
```

**Loop step 3 — Commit**: `5f2d5fb`

**Loop step 4 — Run**: Executed.

**Loop step 5 — Results**:
```
trial 0: [kekulize error]
trial 1: fail (score=0.80)   — Cc1cc(C)c(cc1c2ccncc2C(C)(C)C)C(C)(C)C
trial 2: [kekulize error]
trial 3: fail (score=0.80)   — Cc1cc(C)c(cc1)c2cc(cc(n2)C(C)(C)C)C(C)(C)C
trial 4: fail (score=0.70)   — Cc1cc(C)c(c(C)c1)c2cc(cc(n2)C(C)(C)C)C(C)(C)C
```

**Loop step 7 — Log**: `5f2d5fb  0.000  0  5  discard  one-shot example — scores worsened to 0.80`

**Loop step 8/9 — Discard**: 0.000 < 0.200. Discard.

**What went wrong**: The model is imitating the example molecule's structure (bipyridyl + methyl + tert-butyl) but making connection errors. The example molecule has its two rings connected at positions 2,2' (carbon-carbon bond between ring atoms at position 2). The model is trying to connect the rings at different positions, producing invalid ring topologies. Score 0.80 means only 3/5 constraints satisfied.

---

## Iteration 7 — Allow Reasoning (Backfire)

**Loop step 1 — Git state**: Back to `46b5f10`. Pass rate: 0.200.

**Hypothesis**: The SMILES-only format constraint is the root of the problem. The model cannot count atoms while outputting only SMILES. Remove the format constraint and allow the model to reason, with the SMILES on the last line. The `extract_smiles_from_response()` extractor already scans all lines, so it should find the SMILES at the end.

**Loop step 2 — Modification**:
```python
"Think step by step: choose a scaffold, plan the substituents, verify the atom count "
"reaches exactly 22, then write the SMILES.\n"
"Put the final SMILES string on the last line of your response."
```
(The `{_FORMAT}` line was removed entirely.)

**Loop step 3 — Commit**: `3208bfd`

**Loop step 4 — Run**: Executed.

**Loop step 5 — Results**:
```
trial 0: fail (score=0.70)   — extracted: "I"
trial 1: fail (score=0.70)   — extracted: "I"
trial 2: fail (score=0.70)   — extracted: "I"
trial 3: fail (score=0.70)   — extracted: "I"
trial 4: fail (score=0.70)   — extracted: "I"
```

Response times jumped from ~1s to ~3s, confirming the model was generating reasoning text. But the extracted SMILES was `I` (iodine) for all 5 trials.

**Loop step 7 — Log**: `3208bfd  0.000  0  5  discard  allow reasoning — extractor picks wrong SMILES`

**Loop step 8/9 — Discard**: Discard.

**What went wrong**: A classic interaction bug. The model began its response with "I'll design..." and the extractor scanned lines from top to bottom, returning the first valid SMILES token it found. The token `I` is valid SMILES for iodine (a single-atom molecule). The extractor returned `I` before ever reaching the actual SMILES on the last line.

The score 0.70 decomposes as:
- valid SMILES: ✓ (iodine is a valid molecule)
- is_connected: ✓ (a single atom is trivially connected)
- heavy_atom_count = 1, not 22: ✗
- element_N = 0, not 2: ✗
- nitrogen_donors = 0: ✗
- novel: ✓ (iodine is not a common textbook molecule in this database)

Score = 0.25 + 0.15 + 0.50 × (2/5) + 0.10 = **0.70** ✓

The extractor is designed for SMILES-only responses. Allowing reasoning breaks it in a non-obvious way.

---

## Iteration 8 — Implicit Hydrogen Education

**Loop step 1 — Git state**: Back to `46b5f10`. Pass rate: 0.200.

**Hypothesis**: The model might be miscounting atoms because it includes implicit hydrogens. In SMILES, `CCO` (ethanol) has 3 heavy atoms but 8 total atoms including H. If the model thinks `c1ccncc1` (pyridine) has 11 atoms (5C + 1N + 5H) instead of 6, it would generate too-small molecules thinking they're bigger. Teach the counting rule explicitly.

**Loop step 2 — Modification**:
```python
"Counting rule: heavy atoms = non-hydrogen atoms only. Hydrogens are implicit in SMILES and NOT counted.\n"
"Example: pyridine c1ccncc1 has 6 heavy atoms (5C + 1N). Bipyridine has 12 heavy atoms (10C + 2N).\n"
```

**Loop step 3 — Commit**: `b94aeed`

**Loop step 4 — Run**: Executed.

**Loop step 5 — Results**:
```
trial 0: [kekulize error]
trial 1: fail (score=0.90)   — c1cc(ncc1)c2cc(ccn2)c3ccccc3
trial 2: fail (score=0.90)   — c1ccc(nc1)CCCCCc2ccccn2
trial 3: fail (score=0.90)   — c1cc(ncc1)CCc2ccncc2
trial 4: fail (score=0.90)   — c1cc(ncc1)CCc2ccncc2
```

**Loop step 7 — Log**: `b94aeed  0.000  0  5  discard  implicit-H education — 0.90 scores persist`

**Loop step 8/9 — Discard**: Discard.

**What went wrong**: Scores are back to 0.90 (better than iteration 7) — the model is getting N chemistry right again. But it is still generating too-small molecules (terpyridyl-type 3-ring structures, ~16-18 atoms). The hydrogen counting tutorial didn't address the real issue. The model knows hydrogens don't count — it simply doesn't have a good mechanism to target a specific heavy atom count when generating SMILES token-by-token.

**Diagnostic insight**: Looking at trial 1 (`c1cc(ncc1)c2cc(ccn2)c3ccccc3`): this is a biphenyl-bridged bis-pyridine with a benzene ring added. The model is generating aromatic systems and connecting them, producing valid SMILES but around 15–18 atoms. The counting problem is not about understanding the rule — it's about executing on it during SMILES generation.

---

## Iteration 9 — Correct Scaffold SMILES + Alkyl Hint

**Loop step 1 — Git state**: Back to `46b5f10`. Pass rate: 0.200.

**Hypothesis**: The iteration 3 prompt contained two factual errors: bipyridine has 12 atoms (not 10) and phenanthroline has 14 (not 12). Correct these, and provide the actual SMILES string for the bipyridyl scaffold so the model has the exact starting point. Also specify alkyl-only substituents.

**Loop step 2 — Modification**:
```python
"Scaffold option A: 2,2'-bipyridine c1ccnc(-c2ccccn2)c1 has 12 heavy atoms — add 10 more as alkyl groups.\n"
"Scaffold option B: 1,10-phenanthroline c1cnc2ccc3ncccc3c2c1 has 14 heavy atoms — add 8 more as alkyl groups.\n"
"Use alkyl substituents only: methyl (1C), ethyl (2C), propyl (3C), butyl (4C), tert-butyl C(C)(C)C (4C).\n"
```

**Loop step 3 — Commit**: `4b1d37f`

**Loop step 4 — Run**: Executed.

**Loop step 5 — Results**:
```
trial 0: [kekulize error]
trial 1: fail (score=0.90)   — c1cc(C(C)(C)C)nc(c1)c2cccc(n2)C(C)(C)C   [20 atoms]
trial 2: fail (score=0.90)   — Cc1cc(C)nc(c1C)c2ccccn2                    [15 atoms]
trial 3: [kekulize error]    — c1cc(C(C)(C)C)nc(c1)c2ccccn2C(C)(C)C      [20 atoms, invalid]
trial 4: fail (score=0.90)   — c1cc(C(C)(C)C)nc(c1)-c2cccc(C(C)(C)C)n2  [20 atoms]
```

**Loop step 6 — Inspection**: Extracted the actual generated SMILES from the JSONL file. Counted atoms manually: trials 1, 3, 4 all generated exactly **20 heavy atoms** — bipyridyl (12) + two tert-butyl groups (4+4=8) = 20. Two atoms short.

**Loop step 7 — Log**: `4b1d37f  0.000  0  5  discard  correct scaffold — model generates 20 atoms (2 short)`

**Loop step 8/9 — Discard**: Discard.

**Critical insight from JSONL inspection**: The model has converged on a consistent strategy — bipyridyl + 2 tert-butyl groups = 20 atoms. It does not realise it needs 2 more atoms. The atom count error in iteration 3's prompt (bipyridine = 10, not 12) was accidentally helpful — it told the model to add 12 substituents instead of 10, which is why trial 4 of iteration 3 succeeded (it overcorrected in the right direction). Now with the correct count, the model adds 10 substituents but stops at 8 (two tert-butyls).

---

## Iteration 10 — Explicit Arithmetic (The Winner)

**Loop step 1 — Git state**: Back to `46b5f10`. Pass rate: 0.200.

**Hypothesis**: The model consistently generates 20 atoms (12+8) instead of 22 (12+10). It needs 10 substituent carbons, not 8. The model defaults to tert-butyl groups (4C each, 2 groups = 8C). The solution: give the model a concrete suggestion that adds exactly 10 carbons — two pentyl chains (5C each, 2 groups = 10C). Also make the arithmetic explicit: "12 + 10 = 22".

**Loop step 2 — Modification**:
```python
"Use 2,2'-bipyridine as your core scaffold: c1ccnc(-c2ccccn2)c1\n"
"Bipyridine has exactly 12 heavy atoms (10 carbons + 2 nitrogens).\n"
"You must add EXACTLY 10 more heavy atoms as substituents on the bipyridyl rings.\n"
"Suggestion: add two n-pentyl chains (CCCCC), one on each ring — "
"each pentyl = 5 carbons, 2×5 = 10 extra carbons → 12+10 = 22 total.\n"
```

**Loop step 3 — Commit**: `118527b`

**Loop step 4 — Run**: Executed.

**Loop step 5 — Results**:
```
trial 0: PASS (score=1.00)   — CCCCCc1ccnc(-c2cc(CCCCC)ccn2)c1
trial 1: PASS (score=1.00)   — CCCCCc1ccnc(-c2ccccn2)c1CCCCC
trial 2: PASS (score=1.00)   — CCCCCc1ccnc(-c2cccc(CCCCC)n2)c1
trial 3: PASS (score=1.00)   — CCCCCc1ccnc(-c2cc(CCCCC)ccn2)c1
trial 4: PASS (score=1.00)   — CCCCCc1ccnc(-c2cc(CCCCC)ccn2)c1
```

The grep output showed trial 0 with a kekulize RDKit warning interleaved in the output. JSONL inspection confirmed all 5 trials passed. The warning came from RDKit attempting to parse an intermediate token during SMILES extraction — the final extracted molecule was valid.

**Loop step 7 — Log**: `118527b  1.000  5  5  keep  bipy=12 + 2×pentyl=10 explicit math — 5/5 PASS`

**Loop step 8/9 — Keep**: Pass rate 1.000 > 0.200. Maximum possible pass rate achieved. Branch advances.

**What the model generated — anatomised**:

The five passing molecules are all variants of 4,4'-dipentyl-2,2'-bipyridine:

```
CCCCCc1ccnc(-c2cc(CCCCC)ccn2)c1
│     │                    │
│     │                    └── pentyl at position 4' of ring 2
│     └── 2,2'-bipyridyl core (C10N2 = 12 heavy atoms)
└── pentyl at position 4 of ring 1
```

Atom count: 12 (bipyridyl) + 5 (pentyl 1) + 5 (pentyl 2) = **22** ✓

The model used the pentyl suggestion directly, placing one CCCCC chain on each pyridine ring at varying positions (4, 4' or 3, 3' or 4, 3'). Each placement produces a valid novel molecule. All pass every constraint with a perfect score of 1.00.

---

## Summary: What Worked and What Didn't

### The progression

| Iteration | Commit | Pass rate | Keep/Discard | What changed |
|---|---|---|---|---|
| 1 — Baseline | 48ee96f | 0/5 | Keep | Unmodified prompt |
| 2 — Anti-anchor | 14eeec1 | 0/5 | Discard | Forbidden molecules + count instruction |
| 3 — Decomposition | 46b5f10 | 1/5 | **Keep** | Scaffold + add atoms strategy |
| 4 — Aliphatic | e6dc98d | 0/5 | Discard | Hint to use aliphatic substituents |
| 5 — Explicit alkyl | 446cc55 | 0/5 | Discard | Named alkyl groups with counts |
| 6 — One-shot | 5f2d5fb | 0/5 | Discard | Concrete SMILES example |
| 7 — Reasoning | 3208bfd | 0/5 | Discard | Remove SMILES-only format |
| 8 — Implicit H | b94aeed | 0/5 | Discard | Teach H counting rule |
| 9 — Scaffold SMILES | 4b1d37f | 0/5 | Discard | Correct atom counts + actual SMILES |
| **10 — Explicit math** | **118527b** | **5/5** | **Keep** | **bipy=12, add 10 more, suggest 2×pentyl** |

### Why things failed

**Iterations 4, 5** (aliphatic hints, explicit alkyl lists): Over-specification. Giving the model too many constraints and rules made it systematically less capable, not more. A model given 15 instructions follows none of them well.

**Iteration 6** (one-shot example): The model tried to imitate the example molecule's ring connectivity, failed at the SMILES topology, and produced invalid aromatic systems.

**Iteration 7** (reasoning allowed): The SMILES extractor is designed for SMILES-only output. It returns the first valid SMILES token encountered anywhere in the response. When reasoning is allowed, "I" (iodine) is the first valid SMILES token in "I'll design...". A subtle constraint in the evaluation pipeline propagates upward to constrain the prompt.

**Iterations 8, 9** (counting rules, correct scaffold): Fixing the factual errors in the prompt paradoxically made things worse. The original wrong atom count (bipyridine = 10) accidentally led to the model trying to add 12 substituents — which occasionally produced 22-atom molecules. Correcting it (bipyridine = 12, add 10) led the model to add only 8 substituents (2×tert-butyl = 8), consistently landing at 20 atoms.

### Why iteration 10 worked

The winning change combined three elements:
1. **The correct scaffold SMILES string** — no ambiguity about what bipyridine looks like
2. **Explicit arithmetic** — "12 + 10 = 22", stated plainly
3. **A concrete substituent suggestion** — "two n-pentyl chains (CCCCC)", specifying exactly how to get 10 more carbons

The model latched onto the pentyl suggestion and applied it reliably. Instead of trying to invent a substituent strategy (which led to tert-butyl and only 20 atoms), it followed the specific suggestion and hit 22 every time.

The simplicity criterion from `program.md` is satisfied: the winning prompt is shorter than several discarded prompts (iterations 5, 8, 9) and achieves a perfect score.

---

## The Winning Prompt

```python
prompt=(
    "Design a bidentate N-donor ligand for Fe(II) with EXACTLY 22 heavy atoms.\n\n"
    "Use 2,2'-bipyridine as your core scaffold: c1ccnc(-c2ccccn2)c1\n"
    "Bipyridine has exactly 12 heavy atoms (10 carbons + 2 nitrogens).\n"
    "You must add EXACTLY 10 more heavy atoms as substituents on the bipyridyl rings.\n"
    "Suggestion: add two n-pentyl chains (CCCCC), one on each ring — "
    "each pentyl = 5 carbons, 2×5 = 10 extra carbons → 12+10 = 22 total.\n\n"
    "Requirements:\n"
    "  - EXACTLY 22 heavy atoms total\n"
    "  - Exactly 2 nitrogen donor atoms (the bipyridyl nitrogens)\n"
    "  - Single connected molecule\n"
    "Respond with ONLY the SMILES string, nothing else. "
    "No explanation, no markdown, no extra text."
),
```

**The five passing molecules**:
```
CCCCCc1ccnc(-c2cc(CCCCC)ccn2)c1     4,4'-dipentyl-2,2'-bipyridine variant
CCCCCc1ccnc(-c2ccccn2)c1CCCCC       3,4'-dipentyl-2,2'-bipyridine variant
CCCCCc1ccnc(-c2cccc(CCCCC)n2)c1     4,3'-dipentyl-2,2'-bipyridine variant
CCCCCc1ccnc(-c2cc(CCCCC)ccn2)c1     (repeat of first, different temperature draw)
CCCCCc1ccnc(-c2cc(CCCCC)ccn2)c1     (repeat of first)
```

All are novel 22-atom bidentate N-donor ligands with pyridine nitrogens available for iron coordination. All score 1.00. None are in the common molecules database.

---

## What Autoresearch Taught Us

**About the loop itself**: The keep/discard mechanism is the core contribution. Without the ability to revert bad experiments, the accumulated effect of 7 failed iterations would have been a degraded prompt. Because each failure is discarded via `git reset`, the branch always represents the best known configuration. The loop is not a random walk — it is a gradient ascent on a binary metric.

**About prompt engineering**: The winning prompt is not the cleverest one tried. It is the most concrete one. The model does not benefit from understanding why it should add 10 atoms — it benefits from being told exactly what 10 atoms to add (two pentyl chains). Abstraction (decomposition strategy, counting rules, alkyl groups) was less effective than specificity (a scaffold SMILES, a substituent SMILES, arithmetic laid out step by step).

**About evaluation**: The frozen harness (`scoring.py`, `validators.py`) made every experiment unambiguous. There was no human in the loop deciding whether a molecule was "good enough." RDKit either counted 22 heavy atoms or it didn't. This is what makes the loop safe to run autonomously — the metric cannot be gamed or misinterpreted.

**About the original Kulik Challenge**: Prof. Kulik's observation is confirmed. Before the prompt was optimised, Haiku 4.5 consistently generated 12–20 atom molecules despite explicit instructions to produce 22. The failure is not about knowledge (the model knows what ligands are) but about execution (the model cannot reliably control atom count during SMILES generation). The only workaround found was to specify not just the target, but the exact scaffold and the exact substituent that achieves it.

---

*Document generated March 24, 2026. Branch `autoresearch/mar24`. 10 iterations, ~90 minutes, ~$0.02 total API cost.*
