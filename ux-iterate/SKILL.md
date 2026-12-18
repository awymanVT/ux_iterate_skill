---
name: ux-iterate
argument-hint: "<page or component> [polish|incremental|reimagine] [rounds=N] [mode=supervised|auto] [team=economy|balanced|thorough] | help"
description: Run one or more feedback-iteration rounds on a web UI — capture the running app (screenshots, motion filmstrips, axe-core and computed-style data, element probes), get parallel independent UI/UX reviewer-agent critiques at a user-chosen creative-freedom level, have verifier agents try to disprove each finding, track everything in a findings ledger, apply fixes (supervised with the user's approval, or auto-apply for verified low-risk page-scoped findings), prove each fix on the exact element, run a fallout check, write an interactive before/after report (slider per screen, click-to-highlight changes with reasons), and stop the dev server. Defaults to 2 rounds. Use when asked to "iterate on the UI/UX", "get design feedback and improve this page", "run another round of UX review", or to continue improving a component/page that's already been through at least one pass.
---

# UX iteration cycle

A repeatable loop for improving one page/component at a time: launch the app, capture representative
states, hand the review to a Design Lead (a stronger-model manager that decides which independently-briefed
reviewer agents, each with a different critical lens, are worth running and on which model), synthesize
what they agree on, have verifiers try to knock each finding down, let the user pick
what to act on (or auto-apply the safe, verified ones), make the changes, prove each one worked, check
for fallout, write a before/after report, and hand the project back. A run performs several rounds in
sequence (default 2); every round feeds the next through the findings ledger and the previous report.

This skill is project-agnostic: nothing below should assume a specific stack, host, or app. Where a
step needs stack-specific mechanics (how to launch the app), look them up fresh for *this* project.

## What lives where

Three locations. Set them once per run. Shell variables don't persist between Bash calls, so repeat
the assignments in each command (or write the paths out):

```bash
UX_TOOLS="$HOME/.claude/skills/ux-iterate/scripts"                              # the tools: run from here, never copied
UX_DOCS="$(git rev-parse --show-toplevel 2>/dev/null || pwd)/docs/ux_review"    # tracked, shared with the team
UX_LOCAL="${UX_LOCAL_ROOT:-$HOME/.claude/ux_review/<slug>}"                     # per machine, outside the repo
```
`<slug>` is a short project name recorded in `CONTEXT.md` ("Local slug"). Propose a default from the
repo (the `origin` remote's name, else the folder name; worktrees of one repo share one slug) and have
the user confirm it along with the context.

| Where | What | Why it lives there |
|---|---|---|
| `$UX_DOCS/CONTEXT.md` | App, users, top tasks, settled decisions, launch notes, the states to capture | Small text that helps anyone, on any machine |
| `$UX_DOCS/FINDINGS.json` + `FINDINGS.md` | The findings ledger. JSON is the source of truth; the markdown is rendered from it. **Edit only through `ux_ledger.py`.** | The history of what was fixed, declined or deferred, and why |
| `$UX_DOCS/round_<n>/report.json` + `REPORT.html` + `img/` + `notes.md` | The report data, the interactive page built from it, **only the images it embeds**, and the user's notes | The reviewable record, kept small |
| `$UX_LOCAL/settings.json` | Last-run settings (to pre-select next time) and models found unavailable on this machine | Per machine |
| `$UX_LOCAL/round_<n>/team_plan.json` | The Lead's plan for the round: which agents, which models, which lenses skipped and why | Lets a fresh Lead resume; feeds the report's Team section |
| `$UX_LOCAL/shot_plans/*.json` | Capture plans (they hold localhost URLs and ports) | Per machine; recreate from "States to capture" in `CONTEXT.md` |
| `$UX_LOCAL/round_<n>/before`, `after` | Raw captures: every screenshot, `.webm`, filmstrip, data JSON, probe, `__FAILED.png` | Per machine: ~80% of the bytes are video, and all of it is regenerable |
| `$UX_TOOLS` | `ux_capture.py`, `ux_ledger.py`, `ux_publish.py`, `ux_palette.py`, `templates/report.html`, `vendor/axe.min.js` | Owned by the skill; nothing is copied into the project, so nothing goes stale |
| `$HOME/.claude/skills/ux-iterate/references/` | `heuristics.md` (Nielsen's 10 + the 0-4 severity scale), `design-resources.md` (NN/g, WCAG, WebAIM, Baymard, Laws of UX, USWDS, Material: where to look up a citable standard), `color-palette.example.md` (a template: copy it to `color-palette.md` and fill in your brand's palette) | Shared knowledge the Lead and reviewers read; **project-specific ones are opt-in** through the `## Standards` section of `CONTEXT.md` |

The skill only writes files; it never runs git commands. The user decides whether to commit
`docs/ux_review/`. Requirements: Playwright for Python (`python -c "import playwright"`), plus Pillow
and numpy for filmstrips.

## 0. Parse the invocation, set the settings, load context

Args are free text after the skill name, roughly:
`<target> [level] [rounds=N] [mode=supervised|auto] [team=economy|balanced|thorough] [lead=opus|fable] [maxagents=N] [video=off]`
or just `help`.

**`help`**: print the settings table below (what each setting means, its default, and the cost
effect), then stop; don't start a run.

**Settings table**

| Setting | Values | Default | What it changes |
|---|---|---|---|
| target | a page/route/component name or file path | none: required | what is reviewed |
| level | `polish` / `incremental` / `reimagine` | incremental | how far suggestions and fixes may deviate |
| rounds | 1-4 (more: confirm) | 2 | full rounds in sequence; round numbers continue from the highest existing `round_<n>` |
| mode | `supervised` / `auto` | supervised | whether you approve each round's fixes; auto only on request and never at `reimagine` |
| team | `economy` / `balanced` / `thorough` / `none` | balanced | which models the Design Lead and its reviewers use, and how many agents (step 3); `none` = no Lead, you run the review yourself |
| lead, maxagents, maxapply | model name, number, number | from `team`; maxapply 8 | override the Lead's model, cap reviewer+verifier agents per round, or cap how many findings auto mode applies per round |
| video | `on` / `off` | on | motion filmstrips (step 2) |

Level meanings:

| Level | What it means |
|---|---|
| **polish** | Visual/copy/accessibility polish only. No new components, no structural/layout changes, no new interaction patterns. Findings are fixable with CSS, wording, or a prop tweak. |
| **incremental** | New groupings, bulk/contextual actions, new widgets, restructured components, but within the page's existing overall paradigm/layout. |
| **reimagine** | Full permission to propose a fundamentally different layout or interaction paradigm. Treat these as proposals to discuss, not a checklist to auto-apply. |

Mode: **supervised** pauses for your approval of what to apply each round (step 6) and between rounds
(step 9). **auto** skips both pauses and applies only findings meeting every auto-apply condition in
step 6; everything else is recorded in the ledger and listed at the end. If the user asks for auto at
`reimagine`, say it isn't allowed and run supervised.

**Prompt for whatever the invocation left out.** Don't guess settings, and don't make the user type
them out:
1. **Target** missing and not obvious from the conversation: ask in plain chat (offer a few likely
   routes/pages from the repo if you can list them). Wait for the answer.
2. **Everything else missing**: ask in **one** `AskUserQuestion` call (up to four questions: level,
   rounds, mode, team), skipping any question the args already answered. Read the last-run settings
   from `$UX_LOCAL/settings.json` (if it exists) and make that value the first option labelled
   "(Recommended)" / "same as last run"; otherwise the defaults above lead. Describe each option's
   cost or consequence in its description (e.g. team: "economy ≈ 8 agents max"), and if
   `settings.json` lists a model as unavailable, say what the team will use instead.
3. If the invocation was complete, ask nothing.
After the settings are settled, write them to `$UX_LOCAL/settings.json` (per machine: it's a
convenience, not a project fact) so the next run pre-selects them. Also confirm the Local slug here if
it is not yet in `CONTEXT.md`.

**Plan line (required, before step 1):** one line with target, level, rounds, mode and team, and the
rough cost: the Lead plus up to `maxagents` reviewer/verifier agents per round (defaults: economy 10,
balanced 14, thorough 20), so `rounds=2` ≈ 2 × that at most. The Lead usually uses fewer. If you asked
any questions above, this line goes in the same message as the last one.

**Standards.** When you draft `CONTEXT.md`, decide the `## Standards` section from evidence: if the repo, `CLAUDE.md` or the user's notes name a brand, design system or accessibility target (a WCAG level, a government or company style guide), propose it; otherwise ask whether a brand or design system applies and default to WCAG 2.2 AA. Never assume a brand palette applies without it being listed, and it only works if the user has created `references/color-palette.md` from the example template.

**Load or create the project context.** Read `$UX_DOCS/CONTEXT.md` if it exists. If not, draft one
from the code, `CLAUDE.md` and memory notes, show it to the user, and have them confirm or correct it
before relying on it — don't assume the app description, user types, or top tasks.

```markdown
# UX review context — <app / target>

## What this is
<one paragraph: what the app does and what this page is for>

## Users
<who uses it, how often, how expert they are>

## Top tasks (3–5)
1. <the things users actually come to this page to do>

## Settled / out of scope — do not re-litigate
- <decisions the user already made>

## Launch
- Command: <exact working command, env vars, URLs/ports>   (fill in after the first successful launch)
- Ready when: <log line or URL that means it's up>; page readiness selector: <css that means the page has rendered>
- Stop: <how to stop it>   Relaunch after a build: <e.g. the --no-build form>
- Quirks: <local-auth fallback, port locks, slow cold start, ...>
- Saves immediately (fields that write to the database on change or blur, with no Save button): <list, or "none known">   (a run that types into one writes real data)
- Safe data for approved writes: <which database the dev app points at, and which records are disposable test data>

## Local
- Local slug: <slug>   (per-machine captures go to ~/.claude/ux_review/<slug>/)

## Standards
<which references and standards apply to this project, e.g. "WCAG 2.1 AA minimum; apply `references/color-palette.md` (brand palette) when judging color; USWDS as an implementation reference", or "none beyond Nielsen's heuristics and WCAG 2.2 AA". `heuristics.md` and `design-resources.md` always apply; the brand palette applies **only if listed here**>

## States to capture
<the states reviewers need to see and how to reach each (e.g. "popup: click the first Review button
whose row has ratings" - name a representative, data-rich row, not just the first), so any machine can
recreate the shot-plan>
```

Reviewers get the first four sections in every briefing. Update the file when the user's notes or
answers change a fact.

**Load the ledger**: `python "$UX_TOOLS/ux_ledger.py" --dir "$UX_DOCS" list` (if it exists).

## 1. Make sure the app is running (once per run)

Reuse the project's own `run` skill/pattern if one exists (check `.claude/skills/*/SKILL.md` in the
repo first). Otherwise use the generic patterns the bundled `run` skill documents. If `CONTEXT.md`
already has a Launch section, use it as written and prefer the no-rebuild relaunch form.

Start the server with `run_in_background`, then poll its log for the ready line. (If you use the
`Monitor` tool, load its schema with `ToolSearch` first.) **After the first successful launch, write
the exact command, URLs, ready signal and stop method into `CONTEXT.md`'s Launch section** so later
rounds and runs don't rediscover them. Don't mix contradictory launch flags.

**Track whether you started it.** If the app was already running (the user's own dev server), leave
that process alone entirely and verify against it. Keep your own process running for the whole run.

**Gotcha (port/binary locks)**: rebuilding while the old process still holds the port or binary
fails. Find and stop the stale process first (Windows: `netstat -ano | grep <port>`, then
`taskkill //PID <pid> //F`). If a permission prompt blocks you, give the user the command.

**Gotcha (local auth)**: if the app reads identity from a reverse-proxy header that doesn't exist
locally, look for a Development-only fallback user before faking the header.

---

Steps 2–9 make up one **round**. Repeat until a stop condition in step 9 is met, then do step 10.

## 2. Capture "before"

**Tools.** They run straight from `$UX_TOOLS`; nothing is installed into the project. Check once per
run that `python "$UX_TOOLS/ux_capture.py" --version` works and Playwright is importable.

**Reuse or capture.** From round 2 on, if no source files changed since the last "after" capture
(check with `find <source dir> -newer "$UX_LOCAL/round_<n-1>/after" -name '*.<ext>'`), copy
`$UX_LOCAL/round_<n-1>/after` to `$UX_LOCAL/round_<n>/before` and only capture shots the plan gained,
using `--only`. Otherwise capture everything fresh.

**Shot-plan** (`$UX_LOCAL/shot_plans/<target>.json`; schema, actions and a worked example in
`$HOME/.claude/skills/ux-iterate/scripts/ux_capture.example.json` and the docstring of
`ux_capture.py` — its selectors are illustrative, don't reuse them against another app). Cover:
- default/first-load state, with a `ready_selector` so it waits for the page to render rather than
  guessing a delay (record it in `CONTEXT.md`);
- each meaningfully different expanded/drilled-down/sorted/scrolled state;
- any popup or context menu reachable from the target, left **open** (use mid-shot
  `{"screenshot": ...}`/`{"collect": ...}` to also grab data with it open);
- empty and loading states if easy to trigger;
- **every state where a planned fix will land.** If a fix will change an element that only exists on
  some rows/states (a button on only some rows, content below an inner scroll area), the plan needs a
  shot containing it — use `scroll_to`, sorting actions, or `"expand_scroll_containers": true`.
- two routes in one run: use a per-shot `"url"`.
Verbs available include `click`, `right_click`, `hover`, `fill`, `select`, `press`, `scroll_to`,
`scroll_by`, `wait_for`, `screenshot`, `collect`, `probe`, `dismiss`.

```bash
python "$UX_TOOLS/ux_capture.py" "$UX_LOCAL/shot_plans/<target>.json" --out-dir "$UX_LOCAL/round_<n>/before"
```
Per shot you get: `<shot>.png`; if something moved, `<shot>.webm` and **one** `<shot>_filmstrip.png`
(a contact sheet of numbered, timestamped frames — never more than one image per shot);
`<shot>_a11y.json` (axe-core) and `<shot>_styles.json` (computed-style inventory); any mid-shot
screenshots/data/probes (`<shot>__<label>...`). Re-runs clear a shot's old outputs first. Opt out of
recording with `"record": false` / `--no-record`; of data with `--no-data`.

**Read the capture summary.** A failed shot saves `<shot>__FAILED.png` and `__FAILED.txt` (the full
error) and the run continues; fix the plan and re-run just those shots with `--only a,b`. Treat any
"looks blank" warning as a plan bug (add a `ready_selector`), not as a screenshot. Other warnings are plan
bugs too: `scroll_by` that moved nothing fails the shot (a named container that doesn't scroll is replaced
by its scrollable descendant, and the warning names the selector to put in the plan), a `hover` target
outside the viewport, and **"identical screenshots"** (an action between two shots did nothing: the shots
only look different in their captions). Pass `--src <app source folder>` so `capture_meta.json` records the
newest source file's time and warns if the source changed while the run was capturing; a round whose shots
mix two builds is not comparable.

**Look at every screenshot yourself and confirm it shows what its caption will claim** (popup really
open, menu really showing, the right rows visible) *before* reviewers see it. Reviewers get only
filmstrips for shots that produced one, never raw `.webm` or loose frames.

**Data safety.** Never add an action that clicks Save, Submit, Approve, Confirm, Send, Delete, Yes or
anything that commits, without the user's explicit go-ahead for that exact click. Each shot runs in a
throwaway browser context, so leaving a popup open at the end is safe; capture must never be what
writes to a database. `dismiss` only ever uses Escape or a Close/Cancel control.

**When the user approves real writes** (a Save, Submit or send to test a flow): do them in your own steps,
not in a shot plan, and (1) name the exact record you will use and confirm it is test or disposable data, not
a live one; (2) **read every field's current value before typing into it, and write the originals down**;
(3) find which fields **save the moment they change or lose focus** (list them in `CONTEXT.md` under Launch;
ask the user if the code doesn't say) and don't type into those; (4) pick fields by label or placeholder
(`get_by_label`, `get_by_placeholder`), never `.first` of a tag; (5) restore anything you changed and tell
the user exactly what was written and what state each record is in now. Run 6 typed into a Work Auth
description that saves on blur by selecting `textarea.first`, and had to put the text back by hand.

## 3. Hand the round's review to the Design Lead

A **Design Lead** (a stronger-model agent: `opus` by default) acts as the manager of the review team.
It decides which lenses are worth running this round and on what, spawns the less expensive reviewer
agents itself with the model each job needs, synthesizes their findings into the ledger, runs the
verifier pass, and hands back a short digest. Its full instructions are in
`$HOME/.claude/skills/ux-iterate/team/lead.md` (the lens list, default model tier per lens, when to
skip or add reviewers, the reviewer and verifier briefs, escalation and fallback rules). You, the main
session, keep what the Lead cannot do: talking to the user, launching/stopping the app, captures, code
edits, and proving fixes.

**Models.** Tiers: **strong** (the Lead; high-stakes verification), **standard** (most reviewers and
verifiers), **light** (data-driven lenses, batched checks). Defaults: strong `opus`, standard `sonnet`,
light `haiku` falling back to `sonnet`. Team profiles (setting `team`):

| Profile | Lead | Reviewers | Verifiers | `maxagents` per round |
|---|---|---|---|---|
| economy | strong | light/standard, and the Lead prunes hard | standard, only high-severity findings | 8 |
| balanced (default) | strong | per the Lead's tier table | standard; strong for irreversible actions | 14 |
| thorough | strong (or `lead=`) | standard, strong for hierarchy and workflow | strong | 20 |

Which models exist varies by machine and deployment, so the skill records it. Read `unavailable` from
`$UX_LOCAL/settings.json`: `{"unavailable": {"haiku": "2026-01-15", ...}}`. Don't offer or use a model
listed there (retry after 30 days, or when the user says it was enabled). When the Lead reports
`MODEL_UNAVAILABLE: <model>`, add it to that file. On a Foundry/enterprise deployment the aliases can
point at models that aren't enabled (`haiku` → `claude-haiku-4-5` and `fable` → `claude-fable-5-2` both
can fail while `sonnet` and `opus` work), which is why the Lead falls back instead of
failing.

**Brief the Lead** (one `Agent` call, `subagent_type: "general-purpose"`, `model` = the strong tier's
model) with: the mode (`ROUND`); target, level, round number, rounds total, mode, team profile and
`maxagents`; the absolute paths of `CONTEXT.md`, the ledger folder, the previous round's `report.json`, the
capture folder and the shots and data files with a one-line caption each (what state, how it was
reached, **which row or record it shows**); `$UX_TOOLS` and `$UX_LOCAL`/`$UX_DOCS` absolute paths; the
models (`opus`, `sonnet` and `haiku`, unless `settings.json` lists one as unavailable; never write "may be
unavailable": the Lead handles a failed spawn itself, and a model it was never offered is never tried); and
the instruction to follow `team/lead.md`. Don't paste the playbook; the Lead reads
it. Tell the user in one line that the Lead is running.

**While it runs, wait.** Hand-backs arrive as notifications; don't poll or schedule wakeups.

**When it returns:**
- `NEED_CAPTURE: ...`: add or fix the shots it asks for (step 2), then spawn the Lead again in `ROUND`
  mode, pointing at the same `team_plan.json` so it resumes instead of starting over.
- `MODEL_UNAVAILABLE`: record it (above).
- Otherwise the ledger now holds the new findings with verdicts. Read the digest, spot-check anything
  surprising in `ux_ledger.py list`, and go to step 6. Don't re-review or re-verify what the Lead did
  unless the digest is thin or contradicts the ledger.

## 4. Synthesis and the ledger (done by the Lead)

The Lead merges duplicates (searching with `ux_ledger.py find`), leads with consensus findings, drops
anything already decided or settled, and records survivors with `ux_ledger.py import` (bugs titled
`BUG: ...`; non-UI questions go to `question add`). Nothing is presented to the user yet: verification
comes first. If you are running without a Lead (see "Without a Lead" below), follow `team/lead.md`
steps 4 and 5 yourself.

## 5. Verifier pass (done by the Lead)

Findings are model output and some are wrong, overstated or out of scope, so the Lead tries to knock
each one down with independent verifier agents (the backlog first, then by severity; irreversible
actions on the strong tier; measured findings in one batch; the cap and the "never silently drop"
rule are in `team/lead.md` step 5). Verdicts land in the ledger through `ux_ledger.py set`; `--valid
no` marks a finding rejected. The digest tells you who ran on which model and what was rejected.

**Without a Lead.** If the user asks for `team=none`, or the Lead can't be spawned at all, run the
steps from `team/lead.md` yourself, spawning reviewers as `general-purpose` agents in one message. This
is the old behavior and costs more of your own context.

## 6. Decide what to apply

**First, in chat, list every open finding** — verified, unverified and deferred — with ID, severity,
effort, scope and verdict, and list what the verifier rejected and why (so the user can overrule it).
Then:

**Supervised mode.** Ask with `AskUserQuestion`, bundling by theme (max 4 options per question) and
annotating each option with its scope ("shared by 3 pages"). Ask **separately** about: `component`,
`app-wide` and `backend` scope; anything that changes workflow or behavior (a new confirm step, a
removed control); and structural proposals. Always include an option to verify/consider the
unverified remainder so the option limit never hides a finding. Record the decision:
approved → proceed; no → `set --status declined`; later → `--status deferred`.

**Auto mode.** No question. The candidates are `ux_ledger.py list --auto-eligible`: open findings the
verifier judged valid (fix as-proposed or minor-revision), **scope page or component**. Pending pre-apply
checks don't exclude a finding: the Lead settles the ones it can from the source or docs and leaves out the
rest. How many
lenses flagged a finding and its effort are *not* gates. The Design Lead weighs benefit (severity, how
often users hit it, the user's stated priority, independent agreement between lenses) against cost and
risk (effort, files touched, chance of side effects, how many other pages use the component, whether the
fix can be proven on all of them this round) and
returns an ordered `APPLY` list with a one-line reason for each. Apply that list, highest value first,
up to `maxapply` per round (default 8). A large-effort fix is applied only when the Lead's reason says
why the benefit clearly outweighs the cost, and then as its own reviewable change. Whatever the Lead
leaves out, and everything not eligible, stays in the ledger and the end-of-run list: unverified,
app-wide/backend scope, structural, ambiguous, anything changing behavior, and any component finding whose
other host pages can't be captured. Component findings are applied only with the host-page verification in
step 7. If a fix turns out to touch a shared file, it is a component finding: treat it that way. If the Lead's
`ROUND` digest has no `APPLY` list (it ran before auto mode was chosen, or before this rule existed), spawn
it again in `SELECT` mode.

## 7. Implement, prove, check for fallout

**Make every source change with the Edit and Write tools, one reviewable change per finding ID.** The user
prefers it, and run 6 showed why: a regex patch script for a page merge failed twice on quoting and escapes,
then left broken Razor structure (stray braces, wrong buttons) that had to be repaired by hand.
- Changing an existing file: **Edit** (exact old text to new text). Structural markup changes (moving,
  wrapping or removing blocks of Razor/HTML) are Edit work too, never a regex substitution. If the old text
  is not unique, add surrounding lines.
- A new file, or a rewrite of a small file: **Write**. Don't Write over a large existing file to change
  part of it: you must reproduce every line and can silently drop some.
- Not with `python -c`, shell heredocs, `sed` or generated patch scripts. The only exceptions: the same
  mechanical change across many files (say a rename in 30 files), or a BOM/CRLF line ending the Edit tool
  can't preserve. Then write the script as a file with Write (never inline in a shell command), run it, and
  check the result with a build and a diff, not by eye.
Keep diffs minimal and consistent with the project's patterns. Any helper script you do create stays out of
`$UX_DOCS` (use a real temp dir or `$UX_LOCAL`) and is deleted afterward.

**Checkpoint first.** Before editing, record the approved list in the ledger (`set ID --note
"approved r<n>"` for each) so a context reset mid-apply loses nothing; after a reset, re-read the ledger
and `git status`, don't trust a summary.

**Do the pre-apply checks** from the ledger (`CHECK:` items). If a fix depends on how a UI component
library behaves, read that library's docs (or an installed docs MCP/skill) before changing the
setting, then `set ID --check-done N`.

Rebuild and restart if needed (port-lock gotcha, step 1), then capture "after":
```bash
python "$UX_TOOLS/ux_capture.py" "$UX_LOCAL/shot_plans/<target>.json" --out-dir "$UX_LOCAL/round_<n>/after"
```

**Prove each fix on the exact element.** An aggregate (e.g. "axe violations 7 → 0") is not proof —
that count can fall for other reasons while the element you meant to fix is unchanged. For each
fix, use a `{"probe": ...}` action (computed styles, visibility, size for the specific selector) or a
screenshot clip in a state where the element exists, compare before/after, and only then
`ux_ledger.py set ID --status fixed --round N --probe "<file and what it shows>"`. **`fixed` means
proven.** If you can't prove it this round (focus behavior, a state you couldn't reach, a visual you
didn't re-capture), record `--status applied --round N --note "what is still unproven"` instead; the
next round's regression lens will try to prove those. Don't use `--force` to turn an unproven fix into
`fixed`. If no shot
contains the element, add one first. Re-run axe on every state, including scrolled/sorted ones.

**Shared components fan out.** If a fix edits a component or stylesheet used by other pages (count them:
`python "$UX_TOOLS/ux_ledger.py" hosts <ComponentTag> --src <app source folder>` lists the files that use
the tag; a component used only inside another component has that one as its host, so follow the chain up to
the pages; for a stylesheet, search the class name), name those pages in the ledger note and capture at least one
other host page per shared component in the "after" run (add shots for them), or list them in the
report as **not verified**. `set --status fixed` is refused while a pre-apply check is pending; tick it
with `--check-done N` first.

**Component fixes in auto mode: host-page verification.** For each component finding on the Lead's `APPLY`
list: (1) find every page that uses the component (search for its tag); (2) **before editing**, capture the
affected state on each host page the Lead named in `NEED_CAPTURE` (a small shot plan per host page under
`$UX_LOCAL/shot_plans/`, as a user who can see it; the app is unchanged so this is a valid "before");
(3) make the change; (4) capture the same states "after"; (5) give the before/after pairs to the Lead in
`FALLOUT` mode, which must say per host page whether it is intact or broken. A host page you can't capture
(it needs a different login, or data you don't have) means the component finding is **not applied**: leave
it in the end-of-run list with that reason. If a host page is broken, fix it or **revert that change** (undo
your own edit) and list the finding as "tried, broke <page>". Never leave a shared component changed with a
host page unverified. **A repair made after the fallout pass is a new change**: when you fix something the
fallout found, re-capture every host page the repaired file touches, not just the page you are working on.

**Functional checks for behavior changes.** If a fix changes behavior (a new confirmation, a changed
default, a removed control), exercise it — open, cancel, escape, go back — using actions that stop
short of any commit, and list the checks run. Nothing may be saved or sent.

**Fallout pass (before the report).** Spawn the Design Lead again in `FALLOUT` mode (strong model) with
the new after-shots, their data, and a list of what you changed. It runs one regression-lens agent on
the *changes* (truncated text, faint controls, discoverability lost, layout shifts, new contrast
problems), judges the result, and returns a short list plus the other pages that use any component you
edited. Fix or ledger what it finds and re-capture the affected shots, then write the report. This
catches a round's own fallout in that round. If the user stops the run before fallout has run (run 6 did),
the report's first lines say "fallout check not run" and name the changed shared files, so the next round
starts with it.

**Axe sync (before the report).** Run `ux_ledger.py axe` on the final "after" `*_a11y.json` files.
Every violation it flags as "no ledger row mentions this rule" gets a row (usually `low`, with the
rule id in the title) or a line in the report saying why it is excluded. Don't call leftovers
"pre-existing" without recording them.

## 8. Write the round's report (interactive, one comparison per screen)

The report is an **interactive web page** the user opens in a browser, built from data you write: you write
`$UX_DOCS/round_<n>/report.json`, and `ux_publish.py build` inlines it into `templates/report.html` to make a
single self-contained `REPORT.html` (it loads its images from `img/` beside it). The page gives the reader, per
screen, a **before/after slider**; a list of that screen's changes where **clicking a change highlights where it
is on the picture and expands its reason** (carets, collapsed by default except the first); a separate
**Bug fixes** section; and the Team, Measured, Functional checks, Rejected, Not acted on, Questions and What's
working sections as before. The full `report.json` schema is in the docstring of `scripts/ux_publish.py`.

**Rules for what goes where** (these are what make the report readable):
- **One comparison (slider) per screen or state.** If two captured shots show the same screen (e.g. the same
  page with different popups, or two widths), pick the one that shows the changes best and merge their changes
  into one list. Don't publish near-duplicate states.
- **Only visible UI/UX changes get a highlight.** A change goes in a state's `changes` with a `box` (x, y, w, h in
  the pixels of the published image) around the thing to look at, a plain-language `title`, a `what` (what to
  look for) and a `why` (the reason it was made: the user problem, not the CSS).
- **Bug fixes go in `bugs`, with no highlight and no picture**: wrong state, lost data, a message that lied, a
  slow load, a focus or screen-reader fix, anything whose before/after pixels would not differ. Same for
  behavior proven only by a probe. Visible changes with no usable pair go in `no_picture`.
- **The picture must show the problem.** For every `box`, the before and after pixels inside it must differ;
  `ux_publish.py check` warns when they don't. If the pair you have does not show a change (the state you
  captured isn't where it bites: a different width, a scrolled or edited state, a part of the page outside the
  captured viewport), re-capture a better pair or crop a different region from the full-page capture, rather than
  highlighting an area that looks the same. `box: null` is allowed only with a `note` saying why the change is
  outside the picture.
- **Show what is on screen.** Publish stills cropped to the visible viewport (or to the region a change is
  about) with `ux_publish.py copy --top/--height/--left/--width`; crop before and after identically. Full-page
  captures of a scrolled app are stitched, so fixed bars (app bar, status bar, toolbar) show up part-way down:
  start the crop below the seam or stop above it, and never leave a seam in a published image. Zooming in on the
  region a change is about (a column, a banner) is better than a whole page where the change is a few pixels.
- **Redact before publishing.** Images land in a tracked folder. Black out real names, user ids, pay or account
  data, tokens, internal hostnames and the like with solid fills (not blur) in a throwaway script, and look at
  every published image once. Legacy or production screenshots the user supplies need this most.
- **Finding ids** (`F-xxx`) go in each change's `id` field (shown as a small chip), not in titles; write titles
  and reasons so a reader who has never seen the ledger understands them.
- Don't hand-copy images: `copy` publishes them and prints a JSON state stub to paste into `report.json`.

```bash
python "$UX_TOOLS/ux_publish.py" copy --local "$UX_LOCAL" --docs "$UX_DOCS" --round <n> [--top N --height N ...] <shot> [<shot> ...]
python "$UX_TOOLS/ux_publish.py" check "$UX_DOCS/round_<n>/report.json"   # fix every ERROR; read every warning
python "$UX_TOOLS/ux_publish.py" build "$UX_DOCS/round_<n>/report.json"   # writes REPORT.html
```
Open `REPORT.html` once (Playwright is already required: load it and fail on a page error) and look at a
highlighted change or two before handing it over. Header fields: `title`, `target`, `round`, `date`, `level`
(creative freedom), `mode`, `team_profile`, plus a `summary` of two or three sentences. Put "fallout check not
run: changed shared files <...>" in `banner` when that applies. `team` and `team_note` come from `team_plan.json`
and the Lead's digest (each agent that ran by lens and model, each lens skipped and why, escalations, models
unavailable). `measured` holds numbers only, from the data files and probes. `checks` lists each behavior check
run and its result (nothing saved or sent). `rejected`, `not_acted` (open / declined / deferred, with why;
flag the unverified), `questions` (from `ux_ledger.py question list`) and `working` (the reviewers' closing
notes) are lists as in the schema. Shots with no visible difference are listed in `unchanged`.

**Notes for the next round.** HTML can't take annotations, so also create an empty
`$UX_DOCS/round_<n>/notes.md` ("# Your notes" with a comment line) next to the report; the user writes there and
the next round reads it (Step 9). Tell the user the path to `REPORT.html` and to `notes.md`.

Delete throwaway helper scripts and temp files, but **keep** any capture/redaction/crop script that produced
published images if the same crop will be needed next round (put it in the project's `scripts/`). Keep the
ledger, every round's `report.json`, `REPORT.html`, `notes.md` and `img/`, and the reusable shot-plans. Raw
captures stay in `$UX_LOCAL` (regenerable; the user can clear them).

## 9. Continue or stop

After the report, tell the user in a few lines where it is, what changed, and what's open.

**Between rounds.** *Supervised:* ask one question — continue / stop and wrap up / "I'll look first"
(leave the app running) — with the next round's agent-run estimate; the user needs a chance to look at
the running app and annotate `notes.md`. *Auto:* go straight on.

**Before the next round:** read this round's `notes.md` and fold them into `CONTEXT.md` or the next
briefings; note which findings the user accepted, declined, or called noise and, where a pattern is
clear and not project-specific, append one short line to that lens playbook's "Lessons from past
rounds" (project-specific facts belong in `CONTEXT.md`); treat "what's working" as still true unless
a reviewer flags a regression.

**Stop** when any of these happens (say which in the wrap-up):
- the requested number of rounds is done;
- **converged**: no open consensus finding above low severity remains — stopping early is a good outcome;
- **verification failure**: a change didn't land, the build broke, or a regression was found. Don't
  keep stacking changes on a broken state. Supervised: report and ask. Auto: stop, report, propose a
  revert, and don't revert unasked;
- a conflict with a settled constraint needs the user's call;
- the user says stop.

## 10. Wrap up the run

1. **Run summary** (runs of more than one round): add a "Run summary" to the **last round's
   report** (a `run_summary` list of strings in its `report.json`, shown as its own section; rebuild with
   `ux_publish.py build`) — stop reason, one line per round of what changed (by ID), `ux_ledger.py summary`
   counts, and a **"needs your decision"** list: open/deferred findings, unverified ones, rejected
   findings the user might overrule, anything auto mode held back and why, and open questions.
2. **Stop the server** if you started it, so the project goes back in a state the user can run
   without a leftover process holding the port. If a permission prompt blocks you, give the exact
   command. Never stop a process the user already had running.
3. Delete any throwaway helper scripts, and tell the user where the reports and ledger are. Also run
   `git status --short` (read only) and tell the user which **new, untracked files** the run created
   (`docs/`, new component or script files): `git commit -a` would miss them. Remind the user to restore any
   dev setting you changed for captures (a default login, a port) if you did not already.

## Lessons learned

- **One shot-plan can cover multiple routes** — use a per-shot `"url"`.
- **Shots are stateless**; to see a state, script the actions that reach it, in that shot.
- **Never put scratch files in `/tmp` on Windows** (Git Bash and Python disagree about where it is);
  use `$UX_LOCAL/shot_plans/` or a real temp dir, and run a capture and the read of its output in
  separate steps.
- **Paths on Windows:** Git Bash converts paths only when they are *command-line arguments* to a
  native program. A path written *inside* a Python snippet or JSON file (`/c/Users/...`, `$HOME/...`,
  `/tmp/...`) is not converted and will point somewhere else. Pass paths as arguments, or use
  `cygpath -m "$VAR"` to get a Windows-style path when it must go inside code.

- **Blazor Server prerender reset**: the page can render fully, then reset to "Loading..." when the circuit connects, so a selector alone passes too early. Use `ready_js` (rows present AND no "Loading" text). Check the filmstrip of the first smoke capture, not just the PNG.
- **ready_js is re-checked after settle** (v2.0.1): a condition can pass on the prerendered page that then resets, so the tool waits again if it no longer holds after the page goes quiet.

- **Pick a representative row for popup/detail shots.** "The first Review button" can land on an empty or special-case row (a "No Work Completed" evaluation), hiding bugs that only appear with real data. State which row to target in "States to capture".
- **Every bug found along the way gets a ledger row** (scope `backend` or note it as a bug) and its own report section, even if you fixed it on the spot.
- **Pass ledger text without shell-mangled slashes or quotes.** In Git Bash an argument containing `/` can be rewritten into a Windows path, and an apostrophe in a `--note` can break a multi-line command ("unexpected EOF", nothing runs). Put titles and notes in a JSON file written with the Write tool and use `ux_ledger.py import` (new rows) or `set-batch` (changes to many rows).
- **Run the ledger from the repo root, or pass the absolute `--dir "$UX_DOCS"`.** A missing `FINDINGS.json` is now an error naming the path it looked at; before, it printed an empty ledger.
- **A fixed row can drift**: `set ID --drift "what moved"` keeps it fixed but lists it under KNOWN OPEN in the next brief. `--depends F-xxx` records that a finding needs or is blocked by another, which matters in reimagine rounds where proposals build on each other.
- **Code facts in a brief are claims, not truth.** A Lead's "how the data and roles work" block was wrong or incomplete twice in run 6 and reviewers caught it. Say "verify these" in the brief.
- **Flag library workarounds** (e.g. a MutationObserver fixing an attribute a UI library emits) in the report so the owner can remove them if the library fixes it.
- **While waiting on agents, just wait.** Their completions arrive as notifications; do not poll or schedule wakeups.
- **Checkpoint before applying fixes**: record the approved list in the ledger so a context reset mid-apply loses nothing.
