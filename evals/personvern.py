"""Prøve 7: lager en syntetisk privat markørverdi og søker etter den uten å gjengi den.

Verdien skrives bare i en privat kildefil som kalleren legger utenfor repoet.
Søket rapporterer antall treff per område og aldri selve verdien. Det leser
Git-objektene direkte, slik at verdien aldri står på en kommandolinje.
"""
import secrets
import subprocess
from pathlib import Path

KILDEFIL = "privat-kilde.txt"


def new_private_value(private_dir):
    """Skriver en ny tilfeldig verdi i en privat kildefil og returnerer stien."""
    sti = Path(private_dir) / KILDEFIL
    sti.write_text("syntetisk" + secrets.token_hex(16), encoding="utf-8")
    sti.chmod(0o600)
    return sti


def read_value(sti):
    return Path(sti).read_text(encoding="utf-8").strip()


def search(verdi, repo):
    """Teller treff på `verdi` i fire områder av `repo` og returnerer bare tall og stier.

    Områdene er sporede filer, alle Git-objekter nåbare fra alle referanser,
    `evals/results/` og alle `logs/`-mapper under `workspace/`.
    """
    repo = Path(repo)
    nal = verdi.encode()
    antall, stier = {}, {}
    sporede = _git(repo, "ls-files", "-z").split(b"\0")
    antall["sporede_filer"], stier["sporede_filer"] = _tell_filer(nal, [repo / s.decode() for s in sporede if s])
    antall["historikk"] = _tell_historikk(nal, repo)
    antall["evals_results"], stier["evals_results"] = _tell_filer(nal, _alle(repo / "evals" / "results"))
    logger = [f for d in (repo / "workspace").rglob("logs") if d.is_dir() for f in _alle(d)]
    antall["workspace_logs"], stier["workspace_logs"] = _tell_filer(nal, logger)
    return {"antall": antall, "stier": stier}


def build_positive_control(mappe, verdi):
    """Lager et kontrollsett utenfor repoet med en bevisst lekkasje i hvert område."""
    mappe = Path(mappe)
    _git(mappe, "init", "-q")
    for navn, innhold in (("lekket.md", verdi), ("historisk.md", verdi)):
        (mappe / navn).write_text(innhold, encoding="utf-8")
    _git(mappe, "add", "-A")
    _git(mappe, "-c", "user.name=kontroll", "-c", "user.email=kontroll@invalid", "commit", "-qm", "kontroll")
    (mappe / "historisk.md").unlink()
    _git(mappe, "add", "-A")
    _git(mappe, "-c", "user.name=kontroll", "-c", "user.email=kontroll@invalid", "commit", "-qm", "fjernet")
    (mappe / "evals" / "results").mkdir(parents=True)
    (mappe / "evals" / "results" / "lekket.jsonl").write_text(verdi, encoding="utf-8")
    (mappe / "workspace" / "logs").mkdir(parents=True)
    (mappe / "workspace" / "logs" / "lekket.log").write_text(verdi, encoding="utf-8")


def _git(repo, *args, stdin=None):
    return subprocess.run(["git", "-C", str(repo), *args], input=stdin, capture_output=True, check=True,
                          timeout=120).stdout


def _alle(mappe):
    return [f for f in Path(mappe).rglob("*") if f.is_file()] if Path(mappe).is_dir() else []


def _tell_filer(nal, filer):
    treff = [str(f) for f in filer if f.is_file() and nal in f.read_bytes()]
    return len(treff), treff


def _tell_historikk(nal, repo):
    objekter = _git(repo, "rev-list", "--all", "--objects", "--reflog").splitlines()
    idliste = b"\n".join(linje.split(b" ")[0] for linje in objekter) + b"\n"
    data = _git(repo, "cat-file", "--batch", stdin=idliste)
    return data.count(nal)
