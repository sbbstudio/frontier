"""Gjentakelsesregisteret (K5): teller like fullførte oppgaver og lager én kandidat per par.

Ved øktslutt registreres oppgave-ID, jobbtype, metode og agent privat i
`workspace/memory/gjentakelse.json`. Jobbtype og metode må stå i de lukkede
listene i `agents/_shared/`, og agenten må stå i registeret. Paret jobbtype og
metode gir treff bare når det er eksakt likt. Unike oppgave-ID-er telles, så
en gjenopptatt oppgave teller ikke to ganger. Ved andre unike oppgave lages
én kandidat for paret, og aldri flere. AI Governance vurderer kandidaten i
retro; Rune avgjør. Modulen endrer ingen rolle- eller SOP-filer.
"""
import argparse
import contextlib
import datetime as dt
import fcntl
import json
import sys
from pathlib import Path

import registry


class RepetitionError(Exception):
    def __init__(self, code, message):
        super().__init__(f"{code}: {message}")
        self.code = code


def _liste(root, navn):
    tekst = (Path(root) / "agents" / "_shared" / navn).read_text(encoding="utf-8")
    return {linje.strip() for linje in tekst.splitlines() if linje.strip() and not linje.startswith("#")}


@contextlib.contextmanager
def _laast(ws):
    mappe = Path(ws) / "memory"
    mappe.mkdir(parents=True, exist_ok=True)
    with open(mappe / "gjentakelse.lock", "a+") as f:
        fcntl.flock(f, fcntl.LOCK_EX)
        sti = mappe / "gjentakelse.json"
        data = json.loads(sti.read_text(encoding="utf-8")) if sti.exists() else {"par": {}, "kandidater": []}
        yield data
        tmp = sti.with_suffix(".tmp")
        tmp.write_text(json.dumps(data, ensure_ascii=False, indent=2), encoding="utf-8")
        tmp.replace(sti)


def validate(root, job_type, method, agent):
    """Avviser ukjent jobbtype, metode eller agent med E_UKJENT_VERDI. Brukes også når saken planlegges."""
    if job_type not in _liste(root, "jobbtyper.txt"):
        raise RepetitionError("E_UKJENT_VERDI", "jobbtypen står ikke i den lukkede listen")
    if method not in _liste(root, "metoder.txt"):
        raise RepetitionError("E_UKJENT_VERDI", "metoden står ikke i den lukkede listen")
    if agent not in {r.slug for r in registry.load_register(root)}:
        raise RepetitionError("E_UKJENT_VERDI", "agenten står ikke i registeret")


def record(ws, root, task_id, job_type, method, agent):
    """Registrerer én fullført oppgave og returnerer antall unike oppgaver for paret og antall kandidater.

    Ukjent jobbtype, metode eller agent avvises med E_UKJENT_VERDI før noe lagres.
    Samme oppgave-ID to ganger, for eksempel ved gjenopptakelse, teller én gang.
    """
    validate(root, job_type, method, agent)
    nokkel = f"{job_type}|{method}"
    with _laast(ws) as data:
        par = data["par"].setdefault(nokkel, {"oppgaver": [], "agenter": []})
        if task_id not in par["oppgaver"]:
            par["oppgaver"].append(task_id)
        if agent not in par["agenter"]:
            par["agenter"].append(agent)
        if len(par["oppgaver"]) >= 2 and not any(k["par"] == nokkel for k in data["kandidater"]):
            data["kandidater"].append({"par": nokkel, "jobbtype": job_type, "metode": method,
                                       "oppgaver": par["oppgaver"][:2], "agenter": list(par["agenter"]),
                                       "status": "venter på retro",
                                       "opprettet": dt.datetime.now(dt.timezone.utc).isoformat(timespec="seconds")})
        return {"antall": len(par["oppgaver"]), "kandidater": len(data["kandidater"])}


def candidates(ws):
    sti = Path(ws) / "memory" / "gjentakelse.json"
    return json.loads(sti.read_text(encoding="utf-8"))["kandidater"] if sti.exists() else []


def main(argv=None):
    p = argparse.ArgumentParser(description="Registrerer fullført oppgave ved øktslutt.")
    p.add_argument("--workspace", required=True)
    p.add_argument("--root", default=str(Path(__file__).resolve().parents[1]))
    sub = p.add_subparsers(dest="cmd", required=True)
    r = sub.add_parser("record")
    for f in ("task", "job-type", "method", "agent"):
        r.add_argument(f"--{f}", required=True)
    sub.add_parser("candidates")
    a = p.parse_args(argv)
    try:
        ut = (record(a.workspace, a.root, a.task, a.job_type, a.method, a.agent) if a.cmd == "record"
              else candidates(a.workspace))
    except RepetitionError as feil:
        print(str(feil), file=sys.stderr)
        return 1
    print(json.dumps(ut, ensure_ascii=False, indent=2))
    return 0


if __name__ == "__main__":
    sys.exit(main())
