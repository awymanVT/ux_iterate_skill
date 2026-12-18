"""
Findings ledger for ux-iterate runs. The source of truth is <dir>/FINDINGS.json; every change
re-renders <dir>/FINDINGS.md, so the table a person reads is never out of sync with the state the
next round reads. Edit the ledger ONLY through this tool.

Usage:
    python ux_ledger.py [--dir docs/ux_review] <command> [options]

--dir is the tracked docs folder (default docs/ux_review, relative to where you run it, normally the repo root).

Commands:
  add     --round N --lens a,b --sev high|medium|low --effort S|M|L --scope page|component|app-wide|backend
          --title "..." [--detail "..."] [--measured]        -> prints the new ID (F-001, ...)
          Before adding, run `find` with a few words from the title: if it already exists, use `bump`.
  bump    ID --round N [--note "..."] [--sev high] [--lens a,b]   a re-raised finding: update, don't duplicate
  set     ID [--status open|applied|fixed|declined|deferred|rejected] [--round N] [--note "..."]
             [--valid yes|no] [--fix as-proposed|minor-revision|different-approach]
             [--scope ...] [--sev ...] [--effort ...] [--check "must confirm X before applying"]
             [--check-done N] [--probe "file or result proving the fix took effect"]
             [--title "..."] [--detail "..."] [--depends F-001,F-002] [--drift "what moved"] [--force]
             --depends records "this needs / is blocked by those rows" (shown in list, show and the table).
             --drift marks a `fixed` row as possibly regressed: it stays fixed, but `brief` lists it under
             KNOWN OPEN with the drift text so the next reviewers re-check it.
  import  FILE.json         add many findings/bumps at once from a JSON file (no shell quoting; slashes
                             in titles are safe). Format: {"round": N, "findings": [{"lens": "a,b",
                             "sev": "high", "effort": "S", "scope": "page", "title": "...",
                             "detail": "...", "measured": false, "bump": "F-013"}]}. An entry with
                             "bump" re-raises that finding instead of adding one. Duplicate titles
                             (same words as an existing row) are reported, not added.
  set-batch FILE.json        many `set` calls at once, no shell quoting (apostrophes in notes are safe).
                             Format: [{"id": "F-120", "status": "open", "valid": "yes", "fix": "as-proposed",
                             "scope": "page", "sev": "high", "effort": "S", "note": "...", "check": ["..."],
                             "check_done": [1], "probe": "...", "title": "...", "detail": "...",
                             "round": 6, "depends": ["F-084"], "drift": "...", "force": false}]; every key but
                             "id" is optional. The same guards as `set` apply; one refusal stops the batch
                             before anything is saved.
  axe     FILE.json [...]    compact view of axe data (violations then incomplete: rule, impact,
                             node count, first targets) and which rules no ledger row mentions yet
  list    [--status open] [--unverified] [--scope page] [--auto-eligible] [--round N] [--ids]
  show    ID [ID ...]        print every field of one or more findings (detail, checks, probe, notes)
  hosts   TAG [--src DIR]    list the files that use a component (`<TAG ` in .razor/.cshtml/.html/.vue/
                             .jsx/.tsx files under DIR, default the current folder) so a component's
                             host pages are counted, not guessed
  brief   [--out FILE]       print (or write) the blocks to paste into reviewer briefings
  find    word [word ...]    search titles (use to avoid duplicates)
  question add "text" [--round N]  |  question answer Q-1 "answer"  |  question list
  summary                    counts by status
  render                     re-render FINDINGS.md

Status meanings: open (not yet decided or applied) | applied (changed in the code, proof missing or partial:
say what is unproven in --note) | fixed (applied AND proven, with a probe) |
declined (the user said no) | deferred (user's decision to postpone) | rejected (verifier disproved it).
`set --status fixed` is also refused without a --probe (proof file and what it shows), and is refused while a pre-apply check is still pending (tick it with --check-done N).
If you cannot prove a fix this round, use `--status applied` and say what is unproven; --force exists
for rare cases and a forced `fixed` is a smell. A bug found along the way is a finding too: title it "BUG: ...",
scope backend (or the real scope), and record it like any other.

--auto-eligible lists open findings that clear the hard gates for auto-apply: the verifier found it
valid with fix as-proposed or minor-revision; and scope is page or component. Pending pre-apply checks do
NOT exclude a finding from the list (they are shown as "[N checks pending]"): the Design Lead resolves the
ones it can settle from the source or docs, and leaves out any whose check needs a runtime test or the
user's decision. A finding still can't be marked `fixed` while a check is pending. (Component findings are
applied only with host-page verification: see SKILL.md step 7.)
How many lenses flagged it and its effort are NOT gates: in auto mode the Design Lead weighs benefit
against cost and risk and chooses which of these to apply.
"""

import argparse
import json
import re
import sys
from pathlib import Path

STATUSES = ("open", "applied", "fixed", "declined", "deferred", "rejected")
SCOPES = ("page", "component", "app-wide", "backend")


def load(d, creates=False):
    """Read the ledger. A missing FINDINGS.json is an error for every command that only reads or edits
    rows: treating it as an empty ledger once produced a reviewer brief with four empty blocks when the
    tool was run from the wrong folder (--dir is relative to the current folder). Only `add`, `import` and
    `question add` may start a new ledger, and they say where."""
    p = Path(d) / "FINDINGS.json"
    if p.exists():
        return json.loads(p.read_text(encoding="utf-8"))
    if not creates:
        raise SystemExit(f"no ledger at {p.resolve()}. --dir is relative to the current folder: run from the "
                         "repo root or pass the absolute docs folder ($UX_DOCS). A first-ever add/import creates it.")
    print(f"NOTE: no ledger found, starting a new one at {p.resolve()}", file=sys.stderr)
    return {"findings": [], "questions": []}


def save(d, data):
    Path(d).mkdir(parents=True, exist_ok=True)
    (Path(d) / "FINDINGS.json").write_text(json.dumps(data, indent=1, ensure_ascii=False), encoding="utf-8")
    render(d, data)


def get(data, fid):
    for f in data["findings"]:
        if f["id"] == fid:
            return f
    raise SystemExit(f"no such finding: {fid}")


def verdict_text(f):
    if f.get("valid") is None:
        return "unverified"
    v = "valid" if f["valid"] else "invalid"
    return f"{v} / {f.get('fix') or '-'}"


_CODE_RE = re.compile(r"""
    (?P<file>[\w.-]+\.(?:razor|cshtml|css|cs|js|json|py|html)(?::\d+(?:-\d+)?)?\b)  # Foo.razor:45
  | (?P<tag></?[A-Za-z][\w:.-]*/?>)                                                  # <DxMemo> </DxFormLayout>
  | (?P<attr>\b[A-Za-z][\w-]*=(?:"[^"`]*"|'[^'`]*'|[\w.#-]+))                        # RenderStyle=Primary
  | (?P<css>(?<![\w/.])\.[A-Za-z][\w-]*(?:\.[A-Za-z][\w-]*)*)                        # .dxbl-popup-header
  | (?P<decl>\b(?:overflow(?:-[xy])?|position|display|align-items|min-height|max-height|border-color|
        font-size|font-weight|text-transform|box-sizing|pointer-events|opacity|box-shadow):\s?[\w#.-]+(?:\([^()]*\))?(?:\s!important)?)
  | (?P<dotted>\b[A-Z]\w*(?:\.[A-Za-z_]\w*)+(?:\([^()`]*\))?)                        # Task.Delay(1000)
  | (?P<call>\b[A-Za-z_]\w*\(\))                                                      # HandleInvalidSubmit()
  | (?P<aria>\baria-[a-z]+\b)
  | (?P<pascal>\b[A-Z][a-z0-9]+(?:[A-Z][a-z0-9]+)+\b)                                # ContractManagerTable
  | (?P<camel>\b[a-z]+[a-z0-9]*(?:[A-Z][a-z0-9]+)+\b)                                # loadingData
""", re.VERBOSE)
_NOT_CODE = {"DevExpress", "DocuSign", "JavaScript", "WebAssembly", "PowerShell"}


def codify(text):
    """Wrap code-looking tokens (razor/CSS files, tags, attributes, identifiers) in backticks for the
    markdown view. Text already in backticks is left alone."""
    def wrap(m):
        s = m.group(0)
        return s if s in _NOT_CODE else f"`{s}`"
    parts = re.split(r"(`[^`]*`)", text)
    return "".join(p if p.startswith("`") and p.endswith("`") and len(p) > 1 else _CODE_RE.sub(wrap, p)
                   for p in parts)


def render(d, data):
    out = ["# UX findings ledger", "",
           "_Generated from FINDINGS.json by ux_ledger.py. Do not edit this file by hand._", ""]
    counts = {}
    for f in data["findings"]:
        counts[f["status"]] = counts.get(f["status"], 0) + 1
    out.append("Status counts: " + (", ".join(f"{k} {v}" for k, v in sorted(counts.items())) or "empty"))
    out += ["", "| ID | Round | Lens(es) | Finding | Sev | Effort | Scope | Status | Verdict | Notes |",
            "|---|---|---|---|---|---|---|---|---|---|"]
    for f in data["findings"]:
        notes = []
        if f.get("measured"):
            notes.append("measured")
        if f.get("fixed_round"):
            notes.append(f"fixed r{f['fixed_round']}")
        if f.get("applied_round") and f["status"] == "applied":
            notes.append(f"applied r{f['applied_round']} (not yet proven)")
        if f.get("raised_rounds"):
            notes.append("re-raised r" + ",r".join(str(r) for r in f["raised_rounds"]))
        if f.get("depends"):
            notes.append("depends on " + ", ".join(f["depends"]))
        if f.get("drift"):
            notes.append("DRIFT: " + f["drift"])
        pend = [c["text"] for c in f.get("checks", []) if not c["done"]]
        if pend:
            notes.append("CHECK: " + "; ".join(pend))
        if f.get("probe"):
            notes.append("probe: " + f["probe"])
        if f.get("note"):
            notes.append(f["note"])
        title = codify(f["title"].replace("|", "/"))
        out.append(f"| {f['id']} | {f['round_found']} | {', '.join(f['lenses'])} | {title} | {f['severity']} | "
                   f"{f['effort']} | {f['scope']} | {f['status']} | {verdict_text(f)} | "
                   f"{codify(' · '.join(notes).replace('|', '/'))} |")
    qs = data.get("questions", [])
    out += ["", "## Questions for you (non-UI decisions)", ""]
    if not qs:
        out.append("_None._")
    for q in qs:
        state = f"**answered:** {q['answer']}" if q.get("answer") else "**open**"
        out.append(f"- {q['id']} (round {q['round']}): {codify(q['text'])} — {codify(state)}")
    (Path(d) / "FINDINGS.md").write_text("\n".join(out) + "\n", encoding="utf-8")


def eligible(f):
    return (f["status"] == "open" and f.get("valid") is True
            and f.get("fix") in ("as-proposed", "minor-revision")
            and f["scope"] in ("page", "component"))


def do_set(data, a):
    """Apply one `set` (from the command line or a set-batch entry). Raises SystemExit on a refused change."""
    f = get(data, a.id)
    for i in a.check_done:
        f["checks"][i - 1]["done"] = True
    pending = [c["text"] for c in f.get("checks", []) if not c["done"]] + list(a.check)
    if a.status == "fixed" and pending and not a.force:
        raise SystemExit(f"refusing to mark {f['id']} fixed: pending check(s): {'; '.join(pending)}. "
                         "Resolve and tick with --check-done N, or pass --force with a --note explaining why.")
    if a.status:
        f["status"] = a.status
        if a.status == "applied":
            f["applied_round"] = a.round
            if not (a.note or f.get("note")):
                print("WARNING: marking applied without a --note saying what is still unproven", file=sys.stderr)
        if a.status == "fixed":
            if not (a.probe or f.get("probe")) and not a.force:
                raise SystemExit(f"refusing to mark {f['id']} fixed without --probe: a fix is proven on the exact "
                                 "element (a probe file and what it shows). If it is changed but not yet proven, use "
                                 "--status applied with a --note saying what is unproven.")
            f["fixed_round"] = a.round
            f.pop("drift", None)
    if a.valid:
        f["valid"] = a.valid == "yes"
        if a.valid == "no" and not a.status:
            f["status"] = "rejected"
    for k, v in (("fix", a.fix), ("scope", a.scope), ("severity", a.sev), ("effort", a.effort),
                 ("note", a.note), ("probe", a.probe), ("title", a.title), ("detail", a.detail),
                 ("drift", a.drift)):
        if v:
            f[k] = v
    if a.depends:
        deps = [x.strip() for x in a.depends.split(",") if x.strip()]
        for x in deps:
            get(data, x)  # fail loudly on a typo'd ID
        f["depends"] = sorted(set(f.get("depends", [])) | set(deps))
    for c in a.check:
        f.setdefault("checks", []).append({"text": c, "done": False})
    return f


def find_hosts(tag, src):
    """Print the files that use a component tag, so host-page counts are measured."""
    import re
    pat = re.compile(r"<" + re.escape(tag) + r"[\s/>]")
    skip = {"bin", "obj", "node_modules", ".git", "wwwroot", "packages"}
    exts = (".razor", ".cshtml", ".html", ".vue", ".jsx", ".tsx", ".svelte")
    hits = []
    for p in sorted(Path(src).rglob("*")):
        if p.suffix.lower() in exts and not (set(p.parts) & skip):
            try:
                n = len(pat.findall(p.read_text(encoding="utf-8", errors="replace")))
            except OSError:
                continue
            if n:
                hits.append((p, n))
    for p, n in hits:
        print(f"{p}  ({n} use{'s' if n != 1 else ''})")
    print(f"{len(hits)} file(s) use <{tag}>. A shared component's host pages are these files "
          "(and any page that renders them in turn).")


def main():
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("--dir", default="docs/ux_review")
    sub = ap.add_subparsers(dest="cmd", required=True)

    a = sub.add_parser("add")
    a.add_argument("--round", type=int, required=True)
    a.add_argument("--lens", required=True)
    a.add_argument("--sev", choices=["high", "medium", "low"], required=True)
    a.add_argument("--effort", choices=["S", "M", "L"], required=True)
    a.add_argument("--scope", choices=SCOPES, required=True)
    a.add_argument("--title", required=True)
    a.add_argument("--detail", default="")
    a.add_argument("--measured", action="store_true")

    b = sub.add_parser("bump")
    b.add_argument("id")
    b.add_argument("--round", type=int, required=True)
    b.add_argument("--note", default="")
    b.add_argument("--sev", choices=["high", "medium", "low"])
    b.add_argument("--lens")

    s = sub.add_parser("set")
    s.add_argument("id")
    s.add_argument("--status", choices=STATUSES)
    s.add_argument("--round", type=int)
    s.add_argument("--note")
    s.add_argument("--valid", choices=["yes", "no"])
    s.add_argument("--fix", choices=["as-proposed", "minor-revision", "different-approach"])
    s.add_argument("--scope", choices=SCOPES)
    s.add_argument("--sev", choices=["high", "medium", "low"])
    s.add_argument("--effort", choices=["S", "M", "L"])
    s.add_argument("--check", action="append", default=[])
    s.add_argument("--check-done", type=int, action="append", default=[])
    s.add_argument("--probe")
    s.add_argument("--title")
    s.add_argument("--detail")
    s.add_argument("--force", action="store_true")
    s.add_argument("--depends", help="comma-separated IDs this finding depends on / is blocked by")
    s.add_argument("--drift", help="mark a fixed row as possibly regressed (brief lists it under KNOWN OPEN)")

    sb = sub.add_parser("set-batch")
    sb.add_argument("file")

    ls = sub.add_parser("list")
    ls.add_argument("--round", type=int)
    ls.add_argument("--status")
    ls.add_argument("--unverified", action="store_true")
    ls.add_argument("--scope")
    ls.add_argument("--auto-eligible", action="store_true")
    ls.add_argument("--ids", action="store_true")

    im = sub.add_parser("import")
    im.add_argument("file")
    ax = sub.add_parser("axe")
    ax.add_argument("files", nargs="+")
    sh = sub.add_parser("show")
    sh.add_argument("ids", nargs="+")
    br = sub.add_parser("brief")
    br.add_argument("--out")
    ho = sub.add_parser("hosts")
    ho.add_argument("tag")
    ho.add_argument("--src", default=".")
    fd = sub.add_parser("find")
    fd.add_argument("words", nargs="+")
    q = sub.add_parser("question")
    q.add_argument("action", choices=["add", "answer", "list"])
    q.add_argument("args", nargs="*")
    q.add_argument("--round", type=int, default=0)
    sub.add_parser("summary")
    sub.add_parser("render")

    args = ap.parse_args()
    sys.stdout.reconfigure(encoding="utf-8", errors="replace")
    d = args.dir
    if args.cmd == "hosts":
        return find_hosts(args.tag, args.src)
    data = load(d, creates=args.cmd in ("add", "import") or (args.cmd == "question" and args.action == "add"))

    if args.cmd == "add":
        n = max([int(f["id"][2:]) for f in data["findings"]] + [0]) + 1
        f = {"id": f"F-{n:03d}", "round_found": args.round, "lenses": [x.strip() for x in args.lens.split(",")],
             "title": args.title, "detail": args.detail, "severity": args.sev, "effort": args.effort,
             "scope": args.scope, "status": "open", "valid": None, "fix": None, "checks": [],
             "measured": args.measured, "note": ""}
        data["findings"].append(f)
        save(d, data)
        print(f["id"])
    elif args.cmd == "bump":
        f = get(data, args.id)
        f.setdefault("raised_rounds", []).append(args.round)
        if args.sev:
            f["severity"] = args.sev
        if args.lens:
            f["lenses"] = sorted(set(f["lenses"]) | {x.strip() for x in args.lens.split(",")})
        if args.note:
            f["note"] = (f.get("note", "") + " " + args.note).strip()
        save(d, data)
        print(f"{f['id']} bumped")
    elif args.cmd == "set":
        f = do_set(data, args)
        save(d, data)
        print(f"{f['id']} updated")
    elif args.cmd == "set-batch":
        spec = json.loads(Path(args.file).read_text(encoding="utf-8"))
        # Apply to a copy first: one refused row must not leave a half-applied batch saved.
        work = json.loads(json.dumps(data))
        keys = ("status", "round", "note", "valid", "fix", "scope", "sev", "effort", "probe", "title",
                "detail", "drift")
        for e in spec:
            ns = argparse.Namespace(id=e["id"], check=list(e.get("check", [])),
                                    check_done=list(e.get("check_done", [])), force=bool(e.get("force")),
                                    depends=",".join(e["depends"]) if isinstance(e.get("depends"), list)
                                    else e.get("depends"),
                                    **{k: e.get(k) for k in keys})
            f = do_set(work, ns)
            print(f"{f['id']} updated")
        save(d, work)
    elif args.cmd == "list":
        rows = data["findings"]
        if args.round:
            rows = [f for f in rows if f["round_found"] == args.round]
        if args.status:
            rows = [f for f in rows if f["status"] == args.status]
        if args.unverified:
            rows = [f for f in rows if f.get("valid") is None and f["status"] == "open"]
        if args.scope:
            rows = [f for f in rows if f["scope"] == args.scope]
        if args.auto_eligible:
            rows = [f for f in rows if eligible(f)]
        rank = {"high": 0, "medium": 1, "low": 2}
        rows.sort(key=lambda f: (rank[f["severity"]], f["id"]))
        for f in rows:
            pend = sum(1 for c in f.get("checks", []) if not c["done"])
            print(f["id"] if args.ids else
                  f"{f['id']} [{f['severity']}/{f['effort']}/{f['scope']}] ({','.join(f['lenses'])}) {f['title']}"
                  + (f"  [{pend} checks pending]" if pend else ""))
    elif args.cmd == "brief":
        lines = []

        def block(title, rows):
            lines.append(f"{title}:")
            lines.append("\n".join(f"- {f['id']}: {f['title']}"
                                   + (f"  [DRIFT: {f['drift']}]" if f.get("drift") else "")
                                   + (f"  [depends on {', '.join(f['depends'])}]" if f.get("depends") else "")
                                   for f in rows) or "- none")
            lines.append("")
        fs = data["findings"]
        block("ALREADY DECIDED (declined/deferred/rejected: do not re-raise unless visibly worse)",
              [f for f in fs if f["status"] in ("declined", "deferred", "rejected")])
        block("KNOWN OPEN (not yet applied, or fixed but marked as drifted: say if it got worse, otherwise skip)",
              [f for f in fs if f["status"] == "open" or (f["status"] == "fixed" and f.get("drift"))])
        block("FIXED (applied and proven: the regression lens verifies these still hold)",
              [f for f in fs if f["status"] == "fixed" and not f.get("drift")])
        block("APPLIED (changed in the code but not fully proven: try to prove or disprove each)",
              [f for f in fs if f["status"] == "applied"])
        text = "\n".join(lines)
        if args.out:
            Path(args.out).write_text(text + "\n", encoding="utf-8")
            print(f"wrote {args.out} ({len(fs)} findings in the ledger)")
        else:
            print(text)
    elif args.cmd == "find":
        words = [w.lower() for w in args.words]
        for f in data["findings"]:
            if any(w in f["title"].lower() for w in words):
                print(f"{f['id']} [{f['status']}] {f['title']}")
    elif args.cmd == "question":
        qs = data.setdefault("questions", [])
        if args.action == "add":
            qs.append({"id": f"Q-{len(qs) + 1}", "round": args.round, "text": " ".join(args.args)})
            save(d, data)
            print(qs[-1]["id"])
        elif args.action == "answer":
            for x in qs:
                if x["id"] == args.args[0]:
                    x["answer"] = " ".join(args.args[1:])
            save(d, data)
        else:
            for x in qs:
                print(f"{x['id']} {'ANSWERED' if x.get('answer') else 'OPEN'}: {x['text']}")
    elif args.cmd == "import":
        spec = json.loads(Path(args.file).read_text(encoding="utf-8"))
        rnd = spec["round"]
        for e in spec["findings"]:
            if e.get("bump"):
                f = get(data, e["bump"])
                f.setdefault("raised_rounds", []).append(rnd)
                if e.get("sev"):
                    f["severity"] = e["sev"]
                if e.get("lens"):
                    f["lenses"] = sorted(set(f["lenses"]) | {x.strip() for x in e["lens"].split(",")})
                if e.get("note"):
                    f["note"] = (f.get("note", "") + " " + e["note"]).strip()
                print(f"{f['id']} bumped")
                continue
            words = {w for w in e["title"].lower().split() if len(w) > 4}
            dup = [x for x in data["findings"] if len(words & {w for w in x["title"].lower().split() if len(w) > 4}) >= max(4, len(words) * 0.6)]
            if dup:
                print(f"SKIPPED possible duplicate of {dup[0]['id']}: {e['title'][:80]} (use \"bump\")")
                continue
            n = max([int(x["id"][2:]) for x in data["findings"]] + [0]) + 1
            data["findings"].append({"id": f"F-{n:03d}", "round_found": rnd,
                "lenses": [x.strip() for x in e["lens"].split(",")], "title": e["title"],
                "detail": e.get("detail", ""), "severity": e["sev"], "effort": e["effort"],
                "scope": e["scope"], "status": "open", "valid": None, "fix": None, "checks": [],
                "measured": bool(e.get("measured")), "note": ""})
            print(f"F-{n:03d} {e['title'][:80]}")
        save(d, data)
    elif args.cmd == "axe":
        blob = " ".join((f["title"] + " " + f.get("detail", "") + " " + f.get("note", "")).lower()
                        for f in data["findings"])
        uncovered = set()
        for fp in args.files:
            a = json.loads(Path(fp).read_text(encoding="utf-8"))
            print(f"== {fp}")
            for kind in ("violations", "incomplete"):
                for v in a.get(kind, []):
                    tg = [n["target"][-1] if n.get("target") else "?" for n in v.get("nodes", [])][:3]
                    seen = v["id"].lower() in blob
                    if kind == "violations" and not seen:
                        uncovered.add(v["id"])
                    print(f"  {kind[:4]:4} {v['id']} [{v.get('impact')}] x{v.get('nodeCount', len(v.get('nodes', [])))}"
                          f"{'' if seen else '  <-- no ledger row mentions this rule'}  e.g. {'; '.join(tg)}")
        if uncovered:
            print("\nViolations with no ledger row: " + ", ".join(sorted(uncovered)) +
                  "\nAdd a row for each, or say in the report why it is excluded.")
    elif args.cmd == "show":
        for fid in args.ids:
            f = get(data, fid)
            print(f"{f['id']}  [{f['severity']}/{f['effort']}/{f['scope']}]  status={f['status']}  "
                  f"round={f['round_found']}  lenses={','.join(f['lenses'])}")
            print(f"  title:   {f['title']}")
            for k in ("detail", "note", "probe"):
                if f.get(k):
                    print(f"  {k + ':':8} {f[k]}")
            print(f"  verdict: {verdict_text(f)}")
            for i, c in enumerate(f.get("checks", []), 1):
                print(f"  check {i}: [{'x' if c['done'] else ' '}] {c['text']}")
            if f.get("depends"):
                print(f"  depends on: {', '.join(f['depends'])}")
            if f.get("drift"):
                print(f"  DRIFT: {f['drift']}")
            if f.get("raised_rounds"):
                print(f"  re-raised in rounds: {f['raised_rounds']}")
    elif args.cmd == "summary":
        counts = {}
        for f in data["findings"]:
            counts[f["status"]] = counts.get(f["status"], 0) + 1
        print(json.dumps(counts))
    elif args.cmd == "render":
        render(d, data)
        print("rendered")


if __name__ == "__main__":
    main()
