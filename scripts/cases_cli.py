"""Tolker argumentene til cases.py. Kalleren leverer saksmodulen slik at kommandoene bruker samme API."""
import argparse
import json
import sys


def _parser():
    p = argparse.ArgumentParser(prog="cases.py", description="Saksmodulen. Kalles bare av kjøreren.")
    p.add_argument("--json", action="store_true", help="(standard) svar som JSON")
    sub = p.add_subparsers(dest="cmd", required=True)

    def ny(navn, *felt):
        s = sub.add_parser(navn)
        s.add_argument("--workspace", required=True)
        for f in felt:
            s.add_argument(f"--{f}", required=f not in ("plan", "next-role", "sources", "delivery"))
        return s

    ny("create", "title", "request-key", "role", "session-pid", "plan")
    ny("show", "case")
    ny("remaining", "case")
    ny("step", "case", "lock", "generation", "step", "role", "summary", "sources", "delivery")
    ny("release", "case", "lock", "reason", "next-role")
    ny("force-release", "case", "lock", "role", "reason")
    ny("take-over", "case", "role", "session-pid", "reason")
    ny("draft", "case", "lock", "generation", "recipient")
    ny("export", "dest")
    return p


def run(cases, argv):
    """Kommandolinjen. Returnerer avslutningskoden; tekst fra stdin brukes for utkast og eksport."""
    try:
        a = _parser().parse_args(argv)
    except SystemExit as e:
        return 2 if e.code else 0
    try:
        ws = a.workspace
        if a.cmd == "create":
            ut = cases.create_case(ws, a.title, a.request_key, a.role, cases._session_arg(a.session_pid),
                                   json.loads(a.plan) if a.plan else ())
        elif a.cmd == "show":
            ut = cases.show(ws, a.case)
        elif a.cmd == "remaining":
            ut = cases.remaining_steps(ws, a.case)
        elif a.cmd == "step":
            ut = cases.add_step(ws, a.case, a.lock, int(a.generation), a.step, a.role, a.summary,
                                json.loads(a.sources or "[]"), json.loads(a.delivery) if a.delivery else None)
        elif a.cmd == "release":
            ut = cases.release(ws, a.case, a.lock, a.reason, a.next_role)
        elif a.cmd == "force-release":
            ut = cases.force_release(ws, a.case, a.lock, a.role, a.reason)
        elif a.cmd == "take-over":
            ut = cases.take_over(ws, a.case, a.role, cases._session_arg(a.session_pid), a.reason)
        elif a.cmd == "draft":
            ut = str(cases.write_draft(ws, a.case, a.lock, int(a.generation), a.recipient, sys.stdin.read()))
        else:
            ut = str(cases.export(sys.stdin.read(), a.dest, ws))
    except cases.CaseError as feil:
        print(str(feil), file=sys.stderr)
        return cases.EXIT.get(feil.code, 1)
    print(json.dumps(ut, ensure_ascii=False, indent=2))
    return 0
