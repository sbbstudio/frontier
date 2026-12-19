"""Felles prosjektvalg for lokal server og lesedokument. Valget oppretter ingen filer."""
import re

import cases
from frontier_sources import ROOT, require

DEFAULT = "frontier-lbs"
BASE = ROOT / "workspace" / "frontier"


def project_id(value):
    """En prosjekt-ID er ett kort navn. Ingen konvertering som kan gi to navn for samme mappe."""
    require(isinstance(value, str) and len(value) <= 40 and re.fullmatch(r"[a-z0-9]+(?:-[a-z0-9]+)*", value),
            "Bruk 1–40 små bokstaver a–z eller tall, med enkel bindestrek mellom ord.")
    return value


def workspace(project, case_id=None):
    """Kontroller plassering før bruk. Bare standardprosjektet ser gamle saker uten prosjekt-ID."""
    project_id(project)
    root = BASE if project == DEFAULT else BASE / "projects" / project
    folders = [root, *(root / name for name in ("cases", "logs", "drafts", "memory"))]
    paths = [root / name for name in ("cases/.opprett.lock", "logs/cases.jsonl", "memory/gjentakelse.json",
                                     "memory/gjentakelse.lock", "memory/gjentakelse.tmp")]
    if case_id is not None:
        path = cases._case_path(root, case_id)
        paths.extend([path, path.with_suffix(".lock"), root / "drafts" / f"{case_id}-1.md"])
    require(all(p.resolve() == p and not p.is_symlink() for p in folders + paths),
            "Arbeidsområdet kan ikke inneholde lenker.")
    require(all(not p.exists() or p.is_file() and p.stat().st_nlink == 1 for p in paths))
    if case_id is not None:
        require(not path.exists() or path.stat().st_size < 256_000)
    return root
