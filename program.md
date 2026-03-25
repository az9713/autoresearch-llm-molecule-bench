# autoprompt

This is an experiment to have an LLM do its own prompt engineering research — autonomously iterating on prompt text to maximise the L4 Kulik Challenge pass rate.

Inspired by [Karpathy's autoresearch](https://github.com/karpathy/autoresearch): give an agent a single editable file, a frozen evaluation harness, a single metric, and let it loop overnight.

## Setup

To set up a new experiment, work with the user to:

1. **Agree on a run tag**: propose a tag based on today's date (e.g. `mar24`). The branch `autoresearch/<tag>` must not already exist — this is a fresh run.
2. **Create the branch**: `git checkout -b autoresearch/<tag>` from current main.
3. **Read the in-scope files**: Read these files for full context:
   - `README.md` — repository context and the Kulik Challenge background
   - `program.md` — these instructions
   - `benchmark/challenges.py` — the file you modify (prompt strings only, not constraints)
   - `benchmark/scoring.py` — how responses are graded (do not modify)
   - `benchmark/validators.py` — RDKit validation logic (do not modify)
   - `benchmark/llm.py` — how LLMs are called (do not modify)
4. **Verify API key**: `python -c "import os; assert os.environ.get('ANTHROPIC_API_KEY'), 'Set ANTHROPIC_API_KEY'"`
5. **Initialize results.tsv**: Create `results.tsv` with just the header row. The baseline will be recorded after the first run.
6. **Confirm and go**: Confirm setup looks good.

Once you get confirmation, kick off the experimentation.

## Experimentation

Each experiment runs against the Claude Haiku 4.5 API with a **fixed budget of 5 trials at temperature 0.7**. You launch it as:

```bash
python run_benchmark.py --models claude-haiku-4.5 --challenges L4_kulik_22 --trials 5 --temperature 0.7 --no-resume > run.log 2>&1
```

**What you CAN do:**
- Modify `benchmark/challenges.py` — this is the **only file** you edit. Specifically: change the `prompt` field of the `L4_kulik_22` Challenge object.
- Everything is fair game: wording, chain-of-thought instructions, step-by-step atom counting guidance, few-shot examples embedded in the prompt, decomposition strategies, format instructions, anti-anchoring hints, negative examples, structured output formats.

**What you CANNOT do:**
- Modify any other Python file (`scoring.py`, `validators.py`, `runner.py`, `config.py`, `llm.py`).
- Change the `constraints` dict in any Challenge. That is the ground-truth evaluation harness.
- Change the `id`, `level`, or `name` fields of any Challenge.
- Install new packages or add dependencies.
- Modify the scoring weights or evaluation logic.

**The goal is simple: get the highest L4_kulik_22 pass_rate (passes / 5 trials).** The model, trial count, and temperature are fixed — every experiment is directly comparable. The only thing that changes is the prompt text.

**Simplicity criterion**: All else being equal, simpler is better. A small improvement that adds 500 words of convoluted instructions? Probably not worth it. A small improvement from *removing* prompt text? Definitely keep. Equal pass rate but shorter, cleaner prompt? Keep.

**The first run**: Your very first run should always be to establish the baseline — run with the existing prompt unmodified.

## Output format

Once the script finishes it prints per-trial results like this:

```
  RUN    [1/5] claude-haiku-4.5 / L4_kulik_22 / trial 0 ... PASS (score=0.95, 8.2s)
  RUN    [2/5] claude-haiku-4.5 / L4_kulik_22 / trial 1 ... fail (score=0.60, 7.1s)
  RUN    [3/5] claude-haiku-4.5 / L4_kulik_22 / trial 2 ... fail (score=0.55, 6.8s)
  RUN    [4/5] claude-haiku-4.5 / L4_kulik_22 / trial 3 ... PASS (score=0.95, 9.1s)
  RUN    [5/5] claude-haiku-4.5 / L4_kulik_22 / trial 4 ... fail (score=0.60, 7.4s)
```

Extract results from the log:

```bash
grep "L4_kulik_22" run.log
```

Count PASS vs fail. Pass rate = PASS count / 5.

## Logging results

When an experiment is done, log it to `results.tsv` (tab-separated, NOT comma-separated — commas break in descriptions).

The TSV has a header row and 6 columns:

```
commit	pass_rate	passes	trials	status	description
```

1. git commit hash (short, 7 chars)
2. pass_rate: passes/trials as decimal (e.g. 0.400) — use 0.000 for crashes
3. passes: integer count (e.g. 2)
4. trials: always 5
5. status: `keep`, `discard`, or `crash`
6. short text description of what this experiment tried

Example:

```
commit	pass_rate	passes	trials	status	description
a1b2c3d	0.000	0	5	keep	baseline
b2c3d4e	0.200	1	5	keep	add step-by-step atom counting instruction
c3d4e5f	0.000	0	5	discard	add few-shot bipyridine example (model still anchors to it)
d4e5f6g	0.400	2	5	keep	decompose into scaffold + sidechain strategy
e5f6g7h	0.400	2	5	discard	add aromatic ring hint (no improvement, more complexity)
f6g7h8i	0.600	3	5	keep	anti-anchoring: explicitly forbid bipyridine and phenanthroline
```

## The experiment loop

The experiment runs on a dedicated branch (e.g. `autoresearch/mar24`).

LOOP FOREVER:

1. Look at the git state: the current branch/commit we're on
2. Tune `benchmark/challenges.py` with a prompt engineering idea by editing the `prompt` field of `L4_kulik_22`
3. git commit
4. Run the experiment: `python run_benchmark.py --models claude-haiku-4.5 --challenges L4_kulik_22 --trials 5 --temperature 0.7 --no-resume > run.log 2>&1` (redirect everything — do NOT use tee or let output flood your context)
5. Read out the results: `grep "L4_kulik_22" run.log`
6. If the grep output is empty, the run crashed. Run `tail -n 50 run.log` to read the Python stack trace and attempt a fix. If you can't get things to work after more than a few attempts, give up on that idea.
7. Record the results in the tsv (NOTE: do not commit the results.tsv file, leave it untracked by git)
8. If pass_rate improved (higher), you "advance" the branch, keeping the git commit
9. If pass_rate is equal or worse, you `git reset --hard HEAD~1` back to where you started
10. Repeat

**Timeout**: Each experiment should take ~60s (5 API calls). If a run exceeds 5 minutes, kill it and treat it as a failure (discard and revert).

**Crashes**: If a run crashes (bad Python syntax in challenges.py, API error, etc.), use your judgment: If it's something dumb and easy to fix (e.g. a typo, unclosed string), fix it and re-run. If the idea itself is fundamentally broken, just skip it, log "crash" as the status in the tsv, and move on.

**NEVER STOP**: Once the experiment loop has begun (after the initial setup), do NOT pause to ask the human if you should continue. Do NOT ask "should I keep going?" or "is this a good stopping point?". The human might be asleep, or gone from a computer and expects you to continue working *indefinitely* until you are manually stopped. You are autonomous. If you run out of ideas, think harder — re-read the challenge constraints and scoring logic, study SMILES syntax and why LLMs fail at atom counting, try combining previous near-misses, try more radical prompt restructuring. The loop runs until the human interrupts you, period.

As an example use case, a user might leave you running while they sleep. If each experiment takes ~60s you can run approx 60/hour, for a total of about 480 over the duration of the average human sleep. The user then wakes up to a log of experiments and (hopefully) a much better prompt!

## Prompt engineering strategies to explore

Non-exhaustive list, in rough order of what to try:

1. **Anti-anchoring** — forbid the models' default answers: "Do NOT use bipyridine, phenanthroline, or ethylenediamine"
2. **Step-by-step counting** — "Before writing the SMILES, list each heavy atom you plan to include and count them"
3. **Decomposition** — "First design a 10-atom aromatic scaffold with 2 N donors, then add 12 more atoms as substituents"
4. **Self-verification** — "Generate a candidate SMILES, then count its heavy atoms. If the count is not 22, generate a new one"
5. **Format scaffolding** — "Write: ATOMS: [list]. COUNT: [n]. SMILES: [string]"
6. **Enumeration** — "Specify how many C, N, O, S atoms you'll use before writing the SMILES"
7. **Constraint reordering** — put the hardest constraint (atom count) first and most prominent
8. **Chemistry hints** — mention that phenanthroline has 18 atoms and needs 4 more; terpyridine has 15 and needs 7 more
9. **Negative examples** — show what a wrong answer looks like and why it fails
10. **Simplification** — remove instructions and see if fewer words improves performance
11. **Bold emphasis** — use ALL CAPS on the critical constraint: "EXACTLY 22 HEAVY ATOMS"
12. **Two-step generation** — ask for atom plan first, then SMILES (two separate sections in one response)
