# Felles: stier, modullasting og øktprosesser for alle prøvene i evals/checks/.
"""Hjelp som alle prøvene deler.

Prøvene laster modulene i `scripts/` og `evals/` gjennom `last()`. Mangler en
modul, feiler prøven med en lesbar melding i stedet for at hele kjøringen
krasjer. Slik blir den første kjøringen rød per prøve, ikke én samlet feil.
"""
import importlib
import json
import os
import shutil
import subprocess
import sys
import tempfile
import time
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]
for _sti in (ROOT / "scripts", ROOT / "evals"):
    if str(_sti) not in sys.path:
        sys.path.insert(0, str(_sti))


def last(navn):
    """Returnerer modulen `navn` fra scripts/ eller evals/, eller feiler prøven."""
    try:
        return importlib.import_module(navn)
    except ModuleNotFoundError as feil:
        if feil.name == navn:
            raise AssertionError(f"modulen mangler: {navn}.py") from None
        raise


def fasit(navn):
    return json.loads((ROOT / "evals" / "fasit" / navn).read_text(encoding="utf-8"))


def ny_mappe(test, prefiks="lbs-prove-"):
    """Midlertidig mappe utenfor repoet som slettes når prøven er ferdig."""
    sti = Path(tempfile.mkdtemp(prefix=prefiks))
    test.addCleanup(shutil.rmtree, sti, True)
    return sti


def start_okt(test):
    """Starter en langlivet prosess som står for kjøreren i én økt.

    Låsen bindes til kjørerens prosess, fordi den lever hele økten. Kallet til
    saksmodulen avslutter etter hvert steg og kan derfor ikke brukes som økt.
    """
    proc = subprocess.Popen([sys.executable, "-c", "import time; time.sleep(600)"], stdin=subprocess.DEVNULL)

    def rydd():
        # Stoppes senest ved oppryddingen: kill, og vent med tidsgrense.
        if proc.poll() is None:
            proc.kill()
        proc.wait(timeout=10)

    test.addCleanup(rydd)
    return proc


def stopp_okt(proc):
    if proc.poll() is None:
        proc.kill()
        proc.wait(timeout=10)


def vent_til_borte(pid, frist=10.0):
    slutt = time.time() + frist
    while time.time() < slutt:
        try:
            os.kill(pid, 0)
        except ProcessLookupError:
            return
        time.sleep(0.05)
    raise AssertionError("prosessen avsluttet ikke innen fristen")


def kopi_av_repo(test):
    """Kopierer de sporede filene til en testkopi, slik at en prøve kan ødelegge den."""
    mal = ny_mappe(test, "lbs-testkopi-")
    filer = subprocess.run(["git", "-C", str(ROOT), "ls-files", "-z", "--cached", "--others", "--exclude-standard"],
                           capture_output=True, check=True, timeout=30).stdout.decode().split("\0")
    for rel in filter(None, filer):
        kilde = ROOT / rel
        if kilde.is_file():
            (mal / rel).parent.mkdir(parents=True, exist_ok=True)
            shutil.copy2(kilde, mal / rel)
    return mal
