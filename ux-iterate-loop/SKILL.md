---
name: ux-iterate-loop
argument-hint: "<page or component> [polish|incremental|reimagine] [maxiter=N] [mode=supervised|auto] [budget=N] [stop=converged|stalled] | help"
description: Improve one web page/component with an autonomous agent loop — each iteration observes the running app (screenshots, axe, computed styles, probes), critiques it with fresh-context lens agents, tries to disprove each finding, applies the best verified fix, proves it on the exact element, checks for regressions, and records state; the loop repeats until a stop condition (converged, stalled, regressed, budget, or user stop) instead of running a fixed number of rounds. Built on the ux-iterate skill's capture tools, ledger and lenses. Use when asked to "loop on the UI until it's good", "keep iterating on this page autonomously", "run the UX agent loop", or when you want open-ended, convergence-driven UI/UX improvement rather than ux-iterate's fixed 2-round review.
---

# UX iteration — agent loop

A convergence-driven variant of `ux-iterate`. Where `ux-iterate` runs N fixed **rounds**, each managed by a
Design Lead who plans a review team, this skill runs a **loop** of small, self-contained **iterations**.
Each iteration does one pass of *observe → critique → verify → act → prove → check → record*, writes its
state to disk, then a controller decides whether to go round again.

**Why a loop instead of rounds:** an iteration is cheap and resumable; stopping is decided by evidence
(nothing left worth fixing, no progress, a regression) rather than a counter; the controller context stays
small because every heavy step runs in a fresh-context worker agent that reads state from files.

This skill **reuses** `ux-iterate`'s tools, lenses and references by path. It copies nothing:

```bash
UXI="$HOME/.claude/skills/ux-iterate"            # the base skill (must be installed)
UX_TOOLS="$UXI/scripts"                          # ux_capture.py, ux_ledger.py, ux_publish.py, ux_palette.py
UX_LENSES="$UXI/lenses"                          # lens playbooks
UX_REFS="$UXI/references"                        # heuristics, design-resources, color-palette (user-created from color-palette.example.md; only if CONTEXT.md lists it)
UX_DOCS="$(git rev-parse --show-toplevel 2>/dev/null || pwd)/docs/ux_review"   # tracked: CONTEXT.md, ledger, reports
UX_LOCAL="${UX_LOCAL_ROOT:-$HOME/.claude/ux_review/<slug>}"                     # per machine: captures, loop state, settings
```
Shell variables don't persist between Bash calls; repeat assignments or write paths out. If `$UXI`
doesn't exist, stop and tell the user this skill depends on `ux-iterate`.

Files and formats shared with `ux-iterate` (**`CONTEXT.md`, `FINDINGS.json` through `ux_ledger.py`, the
`## Standards` section, shot-plans, `settings.json`**) work exactly as documented in
`$UXI/SKILL.md`: read its "What lives where", "Standards", and Step 2 (capture) / Step 7 (data safety and
real-write rules, edit-tool-only rule, shared-component fan-out) sections when you reach them, and follow
them. This file only defines what is different: the loop.

## The loop at a glance

```
            ┌──────────────────────────────────────────────────────────────┐
            ▼                                                              │
 SETUP ─► OBSERVE ─► CRITIQUE ─► VERIFY ─► SELECT ─► ACT ─► PROVE ─► CHECK ─► DECIDE ─┬─► (continue)
 (once)  capture    lens agents  disprove  pick 1-K   edit   probe    regress  stop?   │
                    (fresh ctx)  agents    fixes             exact    + fallout       └─► STOP ─► WRAP UP
                                                              element
```

Roles (each is a separate `Agent` call with a fresh context; the controller is the main session):

| Role | Model tier | Does | Never does |
|---|---|---|---|
| **Controller** (you) | session model | talks to the user, launches/stops the app, runs captures, makes edits, reads `loop_state.json`, decides continue/stop | review the UI itself |
| **Critic** (one per lens) | standard; light for data-driven lenses | reads its lens playbook + captures, returns findings | edit anything, see other critics' output |
| **Verifier** (one per finding) | standard; strong for irreversible actions | tries to *disprove* a finding; returns VALID/FIX/SCOPE/CHECKS | see how many critics raised it |
| **Regression checker** | standard | compares before/after for damage and unproven fixes | judge new ideas |

There is no Design Lead. The controller does the cheap orchestration the Lead did (pick lenses, dedupe via
`ux_ledger.py find`, select what to apply) using the rules below, which keeps one fewer layer of context
hand-off. If a user wants the Lead's multi-lens planning at scale, they should use `ux-iterate`.

## 0. Invocation and settings

Args: `<target> [level] [maxiter=N] [mode=supervised|auto] [budget=N] [stop=...] [video=off]` or `help`.

**`help`**: print the table below and stop.

| Setting | Values | Default | Meaning |
|---|---|---|---|
| target | page/route/component/file | required | what is improved |
| level | `polish` / `incremental` / `reimagine` | incremental | same meanings as `ux-iterate` (`reimagine` is always supervised and proposal-only) |
| maxiter | 1–10 | 4 | hard ceiling on iterations (a safety net, not the goal: loop normally stops earlier) |
| mode | `supervised` / `auto` | supervised | supervised: approve each iteration's selected fixes. auto: apply only fixes meeting the auto-apply gates (below). Never auto at `reimagine`. |
| budget | agents | 12 per iteration | cap on critic+verifier agents in one iteration; iteration 2+ usually needs far fewer |
| apply | 1–5 | 3 | most fixes applied per iteration (small batches keep proof and blame clean) |
| video | on / off | on | motion filmstrips |

Prompting rules, `CONTEXT.md` creation, the Standards decision, the Local slug and `settings.json` are the
same as `ux-iterate` Step 0. Ask for anything missing in **one** `AskUserQuestion` (level, mode, maxiter),
skipping what the args answered. Print a **plan line** before starting: target, level, mode, maxiter, and
cost ("≤ budget agents per iteration, typically fewer after iteration 1").

## 1. Setup (once per run)

1. Load or create `CONTEXT.md` (confirm with the user). Load the ledger: `python "$UX_TOOLS/ux_ledger.py" --dir "$UX_DOCS" list`.
2. Launch the app per `ux-iterate` Step 1 (reuse a project `run` skill; record Launch details in `CONTEXT.md`; track whether *you* started the server; never stop one the user already had).
3. Write the shot-plan (`$UX_LOCAL/shot_plans/<target>.json`) per `ux-iterate` Step 2, including a shot for every state where a fix may land.
4. Create the loop state file (below) with `iteration: 0`.
5. The iteration numbering continues from the highest existing `$UX_LOCAL/iter_<n>` and the ledger's round field is set to the iteration number, so reports and `ux_ledger.py` work unchanged.

### Loop state — `$UX_LOCAL/loop_state.json`

The single source of truth for resuming. Every worker reads what it needs from files, never from your chat
history. Update it at the end of every phase.

```json
{
  "target": "...", "level": "incremental", "mode": "supervised",
  "maxiter": 4, "budget": 12, "apply": 3,
  "iteration": 2, "phase": "act",
  "server": {"started_by_us": true, "stop": "<exact stop command>"},
  "history": [
    {"iter": 1, "found": 9, "verified": 7, "rejected": 2, "applied": ["F-003","F-005"],
     "fixed": ["F-003"], "unproven": ["F-005"], "regressions": [], "open_above_low": 4,
     "lenses_run": ["hierarchy","accessibility","interaction","microcopy","consistency"]}
  ],
  "lens_status": {"accessibility": {"last_run": 1, "open": 1, "stale": false}},
  "stall_count": 0
}
```
After a context reset or a crash, re-read this file and the ledger, check `git status`, and resume at
`phase`. Never trust a summary over these files.

## 2. One iteration

Create `$UX_LOCAL/iter_<n>/{before,after}`. Do the phases in order.

### OBSERVE — capture "before"
Same mechanics as `ux-iterate` Step 2. From iteration 2, if no source changed since the last "after",
copy it to this iteration's `before` and capture only new shots (`--only`). **Look at each screenshot
yourself** and confirm it shows what its caption claims before any critic sees it. Pass `--src` so a
mid-capture source change is flagged. Critics receive filmstrips, never raw `.webm`.

### CRITIQUE — fresh-context lens agents
**Choose the lenses (controller decision, recorded in `loop_state.json`):**
- **Iteration 1 / a new page:** accessibility, visual-hierarchy, interaction-workflow, microcopy,
  design-consistency; motion if filmstrips exist.
- **Iteration 2+:** `regression` always. Re-run another lens only if it is **stale**: something in its area
  changed last iteration (CSS/shared components → consistency; layout/flow → hierarchy, interaction; text →
  microcopy; transitions → motion; any axe change or remaining violations → accessibility) or it still has
  open findings. Mark a lens `stale: false` after a clean pass. Skipping clean lenses is what makes the
  loop cheap and lets it converge.
- At `polish`, drop lenses whose findings would all be out of scope.

**Brief each critic** (`Agent`, `subagent_type: "general-purpose"`, explicit `model`, all spawned in **one
message**). Write the shared part once to `$UX_LOCAL/iter_<n>/shared_brief.md` (app context from
`CONTEXT.md` first four sections, settled decisions, level spelled out, captions with absolute paths and
**which row/record each shows**, a short "code facts — verify, don't trust" block, and the ledger block
from `python "$UX_TOOLS/ux_ledger.py" --dir "$UX_DOCS" brief --out "$UX_LOCAL/iter_<n>/ledger_brief.md"`),
then each prompt is: the shared-brief path, the lens playbook `$UX_LENSES/<lens>.md` (read first, stay in
lane), its data files (`*_a11y.json` for accessibility, `*_styles.json` for consistency; brand-palette output
from `ux_palette.py` only if `CONTEXT.md` Standards lists the palette), the references available, and the
output format from `ux-iterate`'s `team/lead.md` step 3 (5–8 findings; what/why/fix/severity/effort/scope/
measured-evidence; `Basis:` citation; **600-word cap**).
Reviewers 1+: model order is standard `sonnet`, light `haiku`→`sonnet`; if a spawn fails with
model-not-found, retry once one step down and record the model in `$UX_LOCAL/settings.json` `unavailable` map (same shape as in ux-iterate).
Wait for all hand-backs; don't poll.

**Quality gate.** A critic that returns <3 findings on a clearly rich state, restates axe rule ids without
targets, or ignores its data is re-run **once** a tier up. Don't escalate twice.

### VERIFY — try to disprove
Merge duplicates (`ux_ledger.py find`), drop anything settled, write survivors to a JSON file in
`$UX_LOCAL/iter_<n>/` and `ux_ledger.py import` it (`BUG: ...` titles; non-UI questions via `question add`).
Findings raised by 2+ critics independently are **consensus**.

Then spawn **verifier** agents in one message, within the budget: open never-verified backlog first,
`BUG:` findings next, then new findings by severity; irreversible-action findings on the strong tier; a
finding whose evidence is a measurement (axe/styles) needs one batched scope check, not a verifier each.
Verifier brief, as in `team/lead.md` step 5: state finding + evidence only (not who raised it, not your
opinion); its job is to **disprove**; check evidence, scope/blast radius, side effects, fix adequacy;
return `VALID`, `FIX`, `SCOPE`, blocking checks (only real preconditions, not implementation advice),
reason. Standards claims (a WCAG SC number, a Baymard figure) are checked against the references and, when
wording matters, a public page fetch with **only public standards terms in the query**. Record with
`ux_ledger.py set ID --valid ... --fix ... --scope ... --check ... --note ...`. Anything past the cap stays
open/unverified and is listed, never silently dropped.

### SELECT — pick this iteration's fixes
Candidates are verified-valid findings with a workable fix.
- **Supervised:** list every open finding in chat (ID, severity, effort, scope, verdict) plus what the
  verifiers rejected and why, then `AskUserQuestion` (bundled by theme, ≤4 options/question, annotate scope;
  ask separately about `component`/`app-wide`/`backend` scope, behavior changes and structural proposals;
  always include "consider the unverified remainder"). Declined → `set --status declined`; later → `deferred`.
- **Auto:** use `ux_ledger.py list --auto-eligible` (valid, page or component scope). Rank by benefit
  (severity, task frequency, independent agreement, unblocks others) against cost/risk (effort, files
  touched, side-effect chance, host-page count, provability this iteration, behavior change). Take the top
  ≤ `apply`. Settle pre-apply checks yourself from source/docs (`set --check-done N`); a check needing a
  runtime test or the user's call excludes the finding. Effort-L only with a stated reason. `app-wide`,
  `backend`, structural, ambiguous or behavior-changing findings are never auto-applied; they stay in the
  ledger and the final list. **Component findings** need host-page evidence (step ACT below); if a host page
  can't be captured, leave the finding out and say why.

Record the chosen list: `set ID --note "approved i<n>"` for each (a checkpoint so a reset loses nothing).

### ACT — apply
Follow `ux-iterate` Step 7's editing rules exactly: **Edit/Write tools only**, one reviewable change per
finding ID, minimal diffs matching project patterns, no regex/`sed`/heredoc patch scripts, do pre-apply
`CHECK:` items first. For `component` fixes: find hosts (`ux_ledger.py hosts <Tag> --src <src>`), capture
each host page's affected state **before** editing, edit, capture the same states after. Rebuild/restart if
needed (watch the port-lock gotcha), then capture "after" into `iter_<n>/after`.
Data safety is unchanged and absolute: no click that commits (Save/Submit/Approve/Confirm/Send/Delete/Yes)
without explicit user go-ahead for that exact click; real writes follow `ux-iterate`'s six-step discipline.

### PROVE — each fix, on the exact element
Aggregates are not proof. For each applied finding use a `probe` or element-clip comparison in a state where
the element exists, then `ux_ledger.py set ID --status fixed --round <n> --probe "<file and what it shows>"`.
Cannot prove it this iteration → `--status applied --note "what is unproven"` (the next iteration's
regression checker tries to prove it). Never `--force`. Behavior changes get functional checks that stop
short of any commit. Re-run axe on every state.

### CHECK — regression and fallout
Spawn one **regression checker** (standard tier) with `$UX_LENSES/regression.md` in fallout mode, the
before/after pairs (including each host page for component fixes), the change list, and the ledger. Also
check yourself the two things it tends to miss: **inputs on every host** of a changed shared component, and
**discoverability** of anything hidden/moved/removed (for each top task in `CONTEXT.md`: where is it now,
how is it found). Return per host page `INTACT` or `BROKEN` with evidence. A repair made after this check
is a new change: re-capture every host page it touches. Run `ux_ledger.py axe` on the final "after" files
and give every unmatched violation a ledger row or a stated exclusion.

If a change broke something: fix it, or revert your own edit and ledger the finding as "tried, broke <page>".
Never leave a shared component changed with an unverified host.

### RECORD
Write `$UX_DOCS/iter_<n>/report.json` using `ux-iterate`'s Step 8 format (interactive report: slider per screen,
click-to-highlight changes with reasons, a separate Bug fixes section; same rules) with these differences: heading
"UX loop — <target> — iteration <n>"; the Team section lists critics/verifiers and models actually run and
lenses skipped as not-stale; add a short **Loop status** block (in `summary` or `headline`) (open findings above low severity before and
after, fixed/unproven counts, stall count, the DECIDE outcome). Publish only the embedded images with
`ux_publish.py copy --local "$UX_LOCAL" --docs "$UX_DOCS" --round <n> <shots...>`, then
`ux_publish.py check <report.json>` then `ux_publish.py build <report.json>`. Every implemented change must trace to a before/after pair. Append this
iteration to `loop_state.json` `history`.

## 3. DECIDE — continue or stop

Evaluate **in this order** after RECORD; the first that matches ends the loop (say which in the wrap-up):

1. **User stop** — the user said stop.
2. **Regressed** — a change didn't land, the build broke, or the checker found damage you couldn't repair.
   Don't stack changes on a broken state. Supervised: report and ask. Auto: stop, propose a revert, don't revert unasked.
3. **Settled-constraint conflict** — the next-best fix contradicts a settled decision and needs the user.
4. **Converged** — no open verified finding above low severity remains, and the regression checker is clean. Stopping early is a good outcome.
5. **Stalled** — this iteration's `open_above_low` is not lower than the previous iteration's **and** it
   proved (`fixed`) nothing new. Increment `stall_count`; stop at 2 consecutive stalled iterations
   (or 1 in auto mode). A stall means the loop is churning: report what's blocking (usually unverifiable or
   out-of-scope findings) rather than spend more agents.
6. **Budget** — `iteration == maxiter`.

Otherwise **continue**. Supervised mode: after each iteration ask one question: *continue / stop and wrap
up / "I'll look first"* (leave the app running), with the next iteration's likely agent count (stale
lenses + regression + verifiers). Auto mode: continue immediately.

**Before looping:** read the report's "Your notes", fold them into `CONTEXT.md` or the next briefings, and
update `lens_status` (which lenses are now stale or clean). Where a user's accept/decline pattern is clear
and not project-specific, append one line to that lens playbook's "Lessons from past rounds".

## 4. Wrap up the run

1. Add a **Run summary** (`run_summary` in the last iteration's `report.json`, then rebuild): stop reason, one line per iteration of what changed
   (by ID), `ux_ledger.py summary` counts, and a **"needs your decision"** list: open/deferred, unverified,
   verifier-rejected findings the user might overrule, anything auto mode held back and why, open questions.
2. Stop the server **only if you started it** (`loop_state.json` → `server`). If a permission prompt blocks
   you, give the exact command.
3. Delete throwaway helper scripts. Tell the user where the reports and ledger are, and run
   `git status --short` (read only) to list **new untracked files** the run created (`docs/ux_review/`, new
   component files) because `git commit -a` would miss them. The skill never runs git write commands.
   Remind the user to restore any dev setting changed for captures.

## Lessons carried over from ux-iterate (still apply)

- One shot-plan can cover several routes with a per-shot `"url"`; shots are stateless.
- Never use `/tmp` for scratch on Windows; use `$UX_LOCAL`. Paths inside Python/JSON aren't converted by Git Bash: pass them as arguments or use `cygpath -m`.
- Blazor Server prerender can reset to "Loading…": use `ready_js` (rows present AND no "Loading" text) and check the first filmstrip.
- Pick a representative, data-rich row for popup/detail shots, and say which in "States to capture".
- Every bug found along the way gets a ledger row.
- Pass ledger text through JSON files (`import`, `set-batch`), not shell arguments with slashes or apostrophes.
- Code facts in a brief are claims, not truth; say "verify these".
- While agents run, just wait for their notifications; don't poll or schedule wakeups.

## Lessons from past runs
<!-- Append short, project-agnostic lessons here. -->
- `ux_ledger.py set`/`set-batch` `--note` **replaces** the note (only `bump` appends). To add an approval or proof note, build the batch from the row's current note plus the new text, or the verifier's fix text is lost.
- Don't re-run an earlier iteration's workflow script by `scriptPath` if it hard-codes `iter_<n>` paths; write the iteration folder into the new script (or pass it as `args`).
- Run the motion lens the iteration after any loading-state change: it caught a regressed earlier fix (rows jumping when async data arrived) that static shots never show.
