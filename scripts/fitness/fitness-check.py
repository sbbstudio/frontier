#!/usr/bin/env python3
# Felles: fitness-sjekk og sperre-grunnlinje for alle repoer (byggestandardens Del 2; RB-19, RB-20 og RB-24 i agents/_global/REPO-BASELINE.md).
"""Measure a repository's design fitness and hold it to a baseline that only improves.

Usage:
    python3 -I scripts/fitness-check.py [REPO]                   report: JSON on stdout, exit 0
    python3 -I scripts/fitness-check.py [REPO] --enforce         exit 1 when a number is worse than REPO/fitness/baseline.json
    python3 -I scripts/fitness-check.py [REPO] --write-baseline  write REPO/fitness/baseline.json (the repo's CTO, in a PR)

REPO defaults to the current directory and must be the root of a git work
tree. The script lives in always-agents and is run from there against any
repo. Its parameters (languages, excluded directories, the two caps, the
RB-04c exemptions and the RB-08 test patterns) are read from the
```json repo-baseline block in REPO-BASELINE.md (--rules), so this script and
score-repo-baseline.py take their numbers from one place. score-repo-baseline.py
also imports the predicates below, so RB-19 and RB-20 count what this counts.

Population: tracked files (`git ls-files`, no submodules), contents read from
the work tree; --include-untracked adds new files git does not ignore (the Stop
hook uses it, so a file the agent has not added yet is measured too). A code file is a tracked file with an extension from `språk`,
outside `unntatte_kataloger`, without `.min.` in the name and not a symlink.

The only write is --write-baseline, to REPO/fitness/baseline.json. Every
subprocess gets stdin=DEVNULL and a timeout. Exit 0: report, enforce not
worse, or baseline written; 1: enforce found something worse; 2: usage, rules
or input error.
"""

from __future__ import annotations

import argparse
import ast
import datetime as dt
import fnmatch
import json
import os
import re
import subprocess
import sys

HERE = os.path.dirname(os.path.abspath(__file__))
DEFAULT_RULES = os.path.join(os.path.dirname(HERE), "agents", "_global", "REPO-BASELINE.md")
BLOCK_RE = re.compile(r"(?ms)^```json repo-baseline\n(.*?)^```[ \t]*$")
GIT_TIMEOUT = 120
CATEGORIES = ("http", "subprocess", "llm", "annet")
SHIM_RE = re.compile(r"(?m)^\s*(#|//)\s*shim:")


class ToolError(Exception):
    """Usage, rules or input error: exit 2."""


# --------------------------------------------------------------------------
# Out-of-process calls (RB-20). A call is timed when it passes `timeout=`
# (not `timeout=None`), passes the timeout positionally where the API allows
# it, or passes `**kwargs` (which may carry it; we cannot see inside).

_HTTP = ("get", "post", "put", "patch", "delete", "head", "options", "request")
# full name -> (category, positional index of timeout or None, kind)
CALLS = {
    **{f"requests.{m}": ("http", None, "kw") for m in _HTTP},
    **{f"httpx.{m}": ("http", None, "kw") for m in _HTTP + ("stream", "Client", "AsyncClient")},
    "urllib.request.urlopen": ("http", 2, "kw"),
    **{f"subprocess.{m}": ("subprocess", None, "kw") for m in ("run", "call", "check_call", "check_output")},
    # Popen has no timeout parameter: the wait is timed with communicate()/wait().
    "subprocess.Popen": ("subprocess", None, "popen"),
    **{n: ("subprocess", None, "never") for n in ("os.system", "os.popen", "subprocess.getoutput",
                                                  "subprocess.getstatusoutput")},
    **{n: ("llm", None, "kw") for n in ("anthropic.Anthropic", "anthropic.AsyncAnthropic",
                                        "anthropic.AnthropicBedrock", "anthropic.AnthropicVertex",
                                        "openai.OpenAI", "openai.AsyncOpenAI", "openai.AzureOpenAI",
                                        "openai.AsyncAzureOpenAI")},
    "socket.create_connection": ("annet", 1, "kw"),
    "smtplib.SMTP": ("annet", 3, "kw"),
    "http.client.HTTPConnection": ("annet", 2, "kw"),
    "ftplib.FTP": ("annet", 4, "kw"),
    # Keyword-only timeout in current Python (position 2/3 was key_file/keyfile before).
    **{n: ("annet", None, "kw") for n in ("smtplib.SMTP_SSL", "http.client.HTTPSConnection")},
}
WAIT_POS = {"communicate": 1, "wait": 0}  # communicate(input=None, timeout=None), wait(timeout=None)
FETCH_RE = re.compile(r"(?:(?<![\w$.])|(?<=\bwindow\.)|(?<=\bglobalThis\.))fetch\s*\(")


def _aliases(tree: ast.AST) -> dict[str, str]:
    """Local name -> module path, from the file's own imports."""
    names: dict[str, str] = {}
    for node in ast.walk(tree):
        if isinstance(node, ast.Import):
            for a in node.names:
                names[a.asname or a.name.split(".")[0]] = a.name if a.asname else a.name.split(".")[0]
        elif isinstance(node, ast.ImportFrom) and node.module and not node.level:
            for a in node.names:
                names[a.asname or a.name] = f"{node.module}.{a.name}"
    return names


def _dotted(node: ast.AST) -> str | None:
    parts = []
    while isinstance(node, ast.Attribute):
        parts.append(node.attr)
        node = node.value
    if not isinstance(node, ast.Name):
        return None
    return ".".join([node.id] + parts[::-1])


def _has_timeout(call: ast.Call, pos: int | None) -> bool:
    for kw in call.keywords:
        if kw.arg is None:  # **kwargs
            return True
        if kw.arg == "timeout":
            return not (isinstance(kw.value, ast.Constant) and kw.value.value is None)
    return pos is not None and len(call.args) > pos


def _bound_name(parent: ast.AST, call: ast.Call) -> str | None:
    """The name a Popen is bound to: `p = Popen(...)`, `self.p = Popen(...)` or `with Popen(...) as p`."""
    if isinstance(parent, (ast.Assign, ast.AnnAssign)) and parent.value is call:
        targets = parent.targets if isinstance(parent, ast.Assign) else [parent.target]
        return _dotted(targets[0]) if len(targets) == 1 else None
    if isinstance(parent, ast.withitem) and parent.context_expr is call and parent.optional_vars is not None:
        return _dotted(parent.optional_vars)
    return None


def _waits_timed(scope: ast.AST, var: str | None) -> bool:
    """A Popen is timed when its scope calls var.communicate/var.wait with a timeout."""
    return var is not None and any(
        isinstance(n, ast.Call) and isinstance(n.func, ast.Attribute) and n.func.attr in WAIT_POS
        and _dotted(n.func.value) == var and _has_timeout(n, WAIT_POS[n.func.attr]) for n in ast.walk(scope))


def python_untimed(source: str) -> list[tuple[str, int, str]]:
    """(category, line, name) for each untimed call; raises SyntaxError."""
    tree = ast.parse(source)
    names = _aliases(tree)
    found = []

    def visit(node: ast.AST, scope: ast.AST) -> None:
        for child in ast.iter_child_nodes(node):
            inner = child if isinstance(child, (ast.FunctionDef, ast.AsyncFunctionDef)) else scope
            if isinstance(child, ast.Call):
                dotted = _dotted(child.func)
                root, _, rest = (dotted or "").partition(".")
                full = names.get(root, "") + ("." + rest if rest else "") if root in names else None
                rule = CALLS.get(full or "")
                if rule:
                    cat, pos, kind = rule
                    untimed = (kind == "never" or (kind == "popen" and not _waits_timed(scope, _bound_name(node, child)))
                               or (kind == "kw" and not _has_timeout(child, pos)))
                    if untimed:
                        found.append((cat, child.lineno, full))
            visit(child, inner)

    visit(tree, tree)
    return found


def _is_fetch_list_text(source: str, start: int, end: int) -> bool:
    """True when the FETCH_RE hit source[start:end] is the exact string "fetch(" standing alone.

    Alone means: the same quote (", ' or `) right before `fetch` and right
    after `(`; before the opening quote only spaces/tabs back to line start,
    `[` or `,`; after the closing quote only spaces/tabs, then `,`, `]` or line
    end. That is a list item, a function argument or a string alone on its
    line, as in a list of forbidden imports (PR 441). A direct fetch( call
    never passes: in code, a name glued right after a closing quote is a
    syntax error.

    Known limit: the check is a heuristic against calls left without a
    timeout, not a guard against code built from strings on purpose. Such a
    string is not counted even when it is later joined into code and run
    (["fetch(", u, ")"].join("") to eval, format(..., "fetch(", u), or the
    string alone on a line with `+ u` on the next); main counts it. Everything
    else is counted as on main, including the string after `(`, `=` or an
    operator, or followed by `)`, `+`, `.` or `;`.
    """
    quote = source[start - 1:start]
    if source[start:end] != "fetch(" or quote not in ("\"", "'", "`") or source[end:end + 1] != quote:
        return False
    line_start = source.rfind("\n", 0, start) + 1
    line_end = source.find("\n", end)
    before = source[line_start:start - 1].rstrip(" \t")[-1:]
    after = source[end + 1:len(source) if line_end < 0 else line_end].lstrip(" \t")[:1]
    return before in ("", "[", ",") and after in ("", ",", "]")


def script_untimed(source: str) -> list[tuple[str, int, str]]:
    """Grep heuristic for TS/JS: a fetch( call whose argument list has no `signal`.

    A hit that is the exact string "fetch(" standing alone (_is_fetch_list_text)
    is text, not a call, and is not counted.
    """
    found = []
    for m in FETCH_RE.finditer(source):
        if _is_fetch_list_text(source, m.start(), m.end()):
            continue
        line_start = source.rfind("\n", 0, m.start()) + 1
        if source[line_start:m.start()].lstrip().startswith(("//", "*", "/*")):
            continue
        depth, i = 0, m.end() - 1
        while i < len(source) and i < m.end() + 4000:
            depth += {"(": 1, ")": -1}.get(source[i], 0)
            if depth == 0:
                break
            i += 1
        after = source[i + 1:i + 40].lstrip()
        if after.startswith("{") or after.startswith(":"):  # a definition, not a call
            continue
        if "signal" not in source[m.end():i]:
            found.append(("http", source.count("\n", 0, m.start()) + 1, "fetch"))
    return found


# --------------------------------------------------------------------------
# Statements per function (RB-19, the second cap in Del 2 rule 6). A statement
# is an ast.stmt node in the function's body, counted through if/for/while/
# try/with/match blocks. A nested def or class counts as one statement here
# and is measured as its own function.

_SCOPES = (ast.FunctionDef, ast.AsyncFunctionDef, ast.ClassDef)


def _statements(node: ast.AST) -> int:
    total = 0
    for child in ast.iter_child_nodes(node):
        if isinstance(child, _SCOPES):
            total += 1
        elif isinstance(child, ast.stmt):
            total += 1 + _statements(child)
        elif not isinstance(child, ast.expr):  # except handlers, match cases
            total += _statements(child)
    return total


def function_sizes(source: str) -> list[tuple[str, int, int]]:
    """(name, line, statements) for every function and method; raises SyntaxError."""
    return [(n.name, n.lineno, _statements(n)) for n in ast.walk(ast.parse(source))
            if isinstance(n, (ast.FunctionDef, ast.AsyncFunctionDef))]


# --------------------------------------------------------------------------
# Shared predicates. score-repo-baseline.py imports these.

def load_rules(path: str) -> dict:
    try:
        with open(path, encoding="utf-8") as fh:
            blocks = BLOCK_RE.findall(fh.read())
        data = json.loads(blocks[0]) if len(blocks) == 1 else None
    except (OSError, ValueError) as e:
        raise ToolError(f"kan ikke lese reglene i {path}: {e}")
    if not data:
        raise ToolError(f"{path}: fant ikke nøyaktig én ```json repo-baseline-blokk")
    return data


def param(rules: dict, req_id: str) -> dict:
    return next((k.get("parametre", {}) for k in rules["krav"] if k["id"] == req_id), {})


def code_files(files: list[str], modes: dict[str, str], defs: dict) -> list[str]:
    exts = {e.lower() for v in defs["språk"].values() for e in v}
    skip = set(defs["unntatte_kataloger"])
    return [f for f in files
            if os.path.splitext(f)[1].lower() in exts and ".min." not in f.rsplit("/", 1)[-1]
            and not skip & set(f.split("/")[:-1]) and modes.get(f) != "120000"]


def root_code(root_files: list[str], defs: dict, exempt_globs: list[str]) -> list[str]:
    """RB-04c: root files with a code extension; HTML entry pages and tool configs are exempt."""
    entry = {e.lower() for e in defs["språk"].get("HTML", [])}
    code = {e.lower() for v in defs["språk"].values() for e in v} - entry
    return [f for f in root_files if os.path.splitext(f)[1].lower() in code
            and not any(fnmatch.fnmatchcase(f, g) for g in exempt_globs)]


def is_test(path: str, dirs: list[str], globs: list[str]) -> bool:
    """RB-08: a test directory in the path or a test file name."""
    return bool(set(dirs) & set(path.split("/")[:-1])) or any(
        fnmatch.fnmatchcase(path.rsplit("/", 1)[-1], g) for g in globs)


def line_count(path: str) -> int | None:
    try:
        with open(path, "rb") as fh:
            data = fh.read()
    except OSError:
        return None
    return data.count(b"\n") + (1 if data and not data.endswith(b"\n") else 0)


def over_cap(root: str, files: list[str], cap: int) -> tuple[list[tuple[str, int]], list[str], dict]:
    """(files over cap with their line count, unreadable files, all line counts)."""
    counts, unknown = {}, []
    for f in files:
        n = line_count(os.path.join(root, f))
        if n is None:
            unknown.append(f)
        else:
            counts[f] = n
    return sorted(((f, n) for f, n in counts.items() if n > cap), key=lambda x: -x[1]), unknown, counts


def functions_over(root: str, files: list[str], defs: dict, cap: int) -> tuple[list[tuple[str, int]], list[str]]:
    """Python functions with more than `cap` statements as ("file:line name", n), most first; unparsed files."""
    py = {e.lower() for e in defs["språk"].get("Python", [])}
    hits, bad = [], []
    for f in files:
        if os.path.splitext(f)[1].lower() not in py:
            continue
        try:
            with open(os.path.join(root, f), encoding="utf-8", errors="replace") as fh:
                sizes = function_sizes(fh.read())
        except (OSError, SyntaxError, ValueError, RecursionError):
            bad.append(f)
            continue
        hits += [(f"{f}:{line} {name}", n) for name, line, n in sizes if n > cap]
    return sorted(hits, key=lambda x: -x[1]), bad


def untimed_calls(root: str, files: list[str], defs: dict) -> tuple[list[tuple[str, str, int, str]], list[str], int]:
    """(category, file, line, name) per untimed call; unparsed or unreadable files; files measured."""
    py = {e.lower() for e in defs["språk"].get("Python", [])}
    js = {e.lower() for lang in ("TypeScript", "JavaScript") for e in defs["språk"].get(lang, [])}
    calls, bad, measured = [], [], 0
    for f in files:
        ext = os.path.splitext(f)[1].lower()
        if ext not in py | js:
            continue
        try:
            with open(os.path.join(root, f), encoding="utf-8", errors="replace") as fh:
                src = fh.read()
            hits = python_untimed(src) if ext in py else script_untimed(src)
        except (OSError, SyntaxError, ValueError, RecursionError):
            bad.append(f)
            continue
        measured += 1
        calls += [(c, f, line, name) for c, line, name in hits]
    return calls, bad, measured


# --------------------------------------------------------------------------
# The measurement.

def tracked(repo: str, untracked: bool = False) -> tuple[list[str], dict[str, str], str]:
    def git(*args: str) -> subprocess.CompletedProcess:
        env = {**os.environ, "GIT_OPTIONAL_LOCKS": "0", "GIT_TERMINAL_PROMPT": "0"}
        return subprocess.run(["git", "-C", repo, *args], stdin=subprocess.DEVNULL, capture_output=True,
                              text=True, env=env, timeout=GIT_TIMEOUT)
    try:
        top = git("rev-parse", "--show-toplevel")
        if top.returncode != 0 or os.path.realpath(top.stdout.strip()) != os.path.realpath(repo):
            raise ToolError(f"{repo}: ikke roten av et git-arbeidstre")
        ls = git("ls-files", "-s", "-z")
        head = git("rev-parse", "HEAD")
        new = git("ls-files", "-o", "--exclude-standard", "-z") if untracked else None
    except (OSError, subprocess.TimeoutExpired) as e:
        raise ToolError(f"git feilet i {repo}: {e}")
    if ls.returncode != 0:
        raise ToolError(f"{repo}: git ls-files feilet: {ls.stderr.strip()}")
    files, modes = [], {}
    for entry in ls.stdout.split("\0"):
        info, _, path = entry.partition("\t")
        if path and info.split(" ", 1)[0] != "160000":
            files.append(path)
            modes[path] = info.split(" ", 1)[0]
    for path in (new.stdout.split("\0") if new is not None and new.returncode == 0 else []):
        if path:  # not yet added: what the agent wrote this session
            files.append(path)
            modes[path] = "120000" if os.path.islink(os.path.join(repo, path)) else "100644"
    return files, modes, head.stdout.strip() if head.returncode == 0 else ""


def read_kpi(repo: str) -> dict | None:
    """fitness/kpi.json: {"<navn>": <tall>} or {"<navn>": {"verdi": <tall>, ...}}."""
    path = os.path.join(repo, "fitness", "kpi.json")
    if not os.path.exists(path):
        return None
    try:
        with open(path, encoding="utf-8") as fh:
            data = json.load(fh)
        out = {k: (v.get("verdi") if isinstance(v, dict) else v) for k, v in data.items()}
    except (OSError, ValueError, AttributeError) as e:
        raise ToolError(f"{path}: {e}")
    if not all(isinstance(v, (int, float)) and not isinstance(v, bool) for v in out.values()):
        raise ToolError(f"{path}: hver KPI må ha et tall")
    return out


def measure(repo: str, rules: dict, untracked: bool = False) -> dict:
    defs = rules["definisjoner"]
    cap = int(param(rules, "RB-19").get("fil_linjer_tak", 0))
    fcap = int(param(rules, "RB-19").get("funksjon_setninger_tak", 0))
    if cap <= 0 or fcap <= 0:
        raise ToolError("RB-19 mangler parameteren fil_linjer_tak eller funksjon_setninger_tak i reglene")
    files, modes, head = tracked(repo, untracked)
    roots = sorted(f for f in files if "/" not in f)
    code = code_files(files, modes, defs)
    over, unknown, counts = over_cap(repo, code, cap)
    calls, bad, _ = untimed_calls(repo, code, defs)
    long_funcs, _ = functions_over(repo, code, defs, fcap)
    t = param(rules, "RB-08")
    test_lines = sum(n for f, n in counts.items() if is_test(f, t.get("kataloger", []), t.get("filmønstre", [])))
    total = sum(counts.values())
    shims = []
    for f in code:
        try:
            with open(os.path.join(repo, f), encoding="utf-8", errors="replace") as fh:
                if SHIM_RE.search(fh.read()):
                    shims.append(f)
        except OSError:
            pass
    biggest = max(counts.items(), key=lambda x: x[1], default=("", 0))
    root_code_hits = root_code(roots, defs, param(rules, "RB-04c").get("unntak", []))
    metrics = {
        "root_files": len(roots),
        "root_code_files": len(root_code_hits),
        "files_over_cap": len(over),
        "functions_over_cap": len(long_funcs),
        "max_file_lines": biggest[1],
        "untimed_calls": {c: sum(1 for x in calls if x[0] == c) for c in CATEGORIES},
        "test_ratio": round(test_lines / total, 3) if total else None,
        "shims": len(shims),
    }
    notes = []
    if unknown:
        notes.append(f"{len(unknown)} kodefiler mangler i arbeidstreet og er ikke talt")
    if bad:
        notes.append(f"{len(bad)} filer kunne ikke leses for kall uten timeout: " + ", ".join(bad[:5]))
    return {
        "verktøy": "fitness-check.py", "repo": os.path.basename(os.path.realpath(repo)), "commit": head,
        "regler": f"REPO-BASELINE.md blokk {rules.get('versjon', '?')}, fil_linjer_tak {cap}, "
                  f"funksjon_setninger_tak {fcap}",
        "metrics": metrics, "output_kpi": read_kpi(repo), "merknader": notes,
        "detaljer": {"max_file": biggest[0], "files_over_cap": [f"{f} ({n})" for f, n in over],
                     "functions_over_cap": [f"{f} ({n})" for f, n in long_funcs],
                     "root_code_files": root_code_hits, "shims": shims,
                     "untimed_calls": [f"{f}:{line} {c} {name}" for c, f, line, name in calls]},
    }


# --------------------------------------------------------------------------
# The baseline. Lower is better for every metric except test_ratio.

HIGHER_IS_BETTER = {"test_ratio"}
WHY = {  # metric -> (rule line, what it would cost)
    "root_files": ("Del 2 regel 4: ingen kode eller data i roten (RB-04b)",
                   "Roten er innholdsfortegnelsen; hver ny løs fil sier til neste agent at rot er greit."),
    "root_code_files": ("Del 2 regel 4: ingen kode eller data i roten (RB-04c)",
                        "Kode i roten har ingen pakke, og uten pakker finnes ingen grense en import-kontrakt kan holde."),
    "files_over_cap": ("Del 2 regel 6: dype moduler, tak på linjer per fil (RB-19)",
                       "En fil over taket må leses i sin helhet før den kan endres trygt, og hver endring blir dyrere."),
    "functions_over_cap": ("Del 2 regel 6: dype moduler, tak på setninger per funksjon (RB-19)",
                           "En funksjon over taket gjør for mye til å testes og endres som én ting."),
    "max_file_lines": ("Del 2 regel 6: dype moduler, tak på linjer per fil (RB-19)",
                       "Den største fila vokser; den blir dyrere å lese og vanskeligere å dele etter sømmer."),
    "untimed_calls": ("Del 2 regel 1: timeout og begrenset retry på hvert kall ut av prosessen (RB-20)",
                      "Ett kall som henger uten timeout stopper jobben og alle jobber som deler prosessen."),
    "test_ratio": ("Del 2 regel 10: test før atferd endres",
                   "Kode uten tester kan ikke endres trygt av neste agent; feilen finnes først i drift."),
    "shims": ("Del 2 regel 4: flytting bak shims er midlertidig",
              "Hver shim er en ekstra vei til samme kode; de skal bli færre, ikke flere."),
}


def flat(metrics: dict) -> dict:
    out = {}
    for k, v in metrics.items():
        if isinstance(v, dict):
            out.update({f"{k}.{c}": n for c, n in v.items()})
        else:
            out[k] = v
    return out


def compare(baseline: dict, report: dict) -> tuple[list[str], list[str]]:
    """(three-line failures, notes). A metric is worse when it moved the wrong way."""
    base, now = flat(baseline.get("metrics", {})), flat(report["metrics"])
    fails, notes = [], []
    for key, value in now.items():
        name = key.split(".", 1)[0]
        if key not in base:
            notes.append(f"MERK: {key} mangler i grunnlinjen og er ikke sammenlignet")
            continue
        old = base[key]
        if value is None or old is None:
            continue
        higher = name in HIGHER_IS_BETTER
        worse = value < old if higher else value > old
        better = value > old if higher else value < old
        if worse:
            rule, cost = WHY[name]
            fails.append(f"REGEL: {rule}\nBRØT: {key} {old} → {value} (grunnlinje → nå)\nKOSTER: {cost}")
        elif better:
            notes.append(f"BEDRE: {key} {old} → {value}; repoets CTO kan stramme grunnlinjen med --write-baseline")
    if not baseline.get("output_kpi"):
        notes.append("MERK: grunnlinjen har ingen output_kpi (RB-24 krever minst én)")
    for kpi, value in (report.get("output_kpi") or {}).items():
        old = (baseline.get("output_kpi") or {}).get(kpi)
        if old is not None:
            notes.append(f"KPI {kpi}: grunnlinje {old}, nå {value} (varsles, sperrer ikke)")
    return fails, notes


def main(argv: list[str]) -> int:
    ap = argparse.ArgumentParser(description="Fitness-sjekk og sperre-grunnlinje (byggestandardens Del 2).")
    ap.add_argument("repo", nargs="?", default=".", help="roten av git-arbeidstreet som måles (standard: .)")
    ap.add_argument("--rules", default=DEFAULT_RULES, help="REPO-BASELINE.md å lese parametrene fra")
    mode = ap.add_mutually_exclusive_group()
    mode.add_argument("--enforce", action="store_true", help="exit 1 når noe er verre enn fitness/baseline.json")
    mode.add_argument("--write-baseline", action="store_true", help="skriv fitness/baseline.json (CTO, i en PR)")
    ap.add_argument("--detaljer", action="store_true", help="ta med fil- og kall-lister i rapporten")
    ap.add_argument("--include-untracked", action="store_true",
                    help="mål også nye filer som ikke er lagt til (Stop-hooken); aldri med --write-baseline")
    a = ap.parse_args(argv)
    try:
        if a.include_untracked and a.write_baseline:
            raise ToolError("--include-untracked kan ikke kombineres med --write-baseline")
        report = measure(a.repo, load_rules(a.rules), a.include_untracked)
        if not a.detaljer:
            report.pop("detaljer")
        target = os.path.join(a.repo, "fitness", "baseline.json")
        if a.write_baseline:
            base = {"verktøy": report["verktøy"], "skrevet": dt.date.today().isoformat(), "commit": report["commit"],
                    "metrics": report["metrics"], "output_kpi": report["output_kpi"] or {}}
            os.makedirs(os.path.dirname(target), exist_ok=True)
            with open(target, "w", encoding="utf-8") as fh:
                json.dump(base, fh, ensure_ascii=False, indent=2)
                fh.write("\n")
            print(f"OK: grunnlinjen skrevet til {target}. Den heves bare av repoets CTO, med begrunnelse i PR-en.")
            if not base["output_kpi"]:
                print("MERK: ingen fitness/kpi.json; grunnlinjen har ingen output_kpi (RB-24 krever minst én)")
            return 0
        if a.enforce:
            try:
                with open(target, encoding="utf-8") as fh:
                    baseline = json.load(fh)
            except (OSError, ValueError) as e:
                raise ToolError(f"--enforce trenger {target}: {e}")
            if not isinstance(baseline, dict) or not isinstance(baseline.get("metrics"), dict):
                raise ToolError(f"{target}: mangler objektet metrics")
            fails, notes = compare(baseline, report)
            for line in notes:
                print(line)
            for block in fails:
                print(block)
            print(f"FITNESS: {'FAIL' if fails else 'PASS'} ({len(fails)} verre enn grunnlinjen)")
            return 1 if fails else 0
        print(json.dumps(report, ensure_ascii=False, indent=2))
        return 0
    except ToolError as e:
        print(f"FEIL: {e}", file=sys.stderr)
        return 2


if __name__ == "__main__":
    sys.exit(main(sys.argv[1:]))
