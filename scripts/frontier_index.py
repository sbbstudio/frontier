"""Avledet oppslag for Frontier. Bare saksfilene kan bekrefte en kandidat.

Lesing bruker en uforanderlig SQLite-fil eller leser sakene direkte. Etter
bekreftet arbeid erstattes hele indeksen atomisk. Tapte oppdateringer ved
samtidig skriving gir flere direkte oppslag ved neste lesing.
"""
import datetime as dt
import os
import sqlite3
import stat
import tempfile
from contextlib import closing
from dataclasses import dataclass
from itertools import islice
from pathlib import Path

import cases
from frontier_sources import ROOT, fingerprint, require

LIMIT = 512
UNREADABLE = (cases.CaseError, OSError, TypeError, KeyError, IndexError, ValueError, AttributeError, RecursionError)
INDEX_ERROR = (*UNREADABLE, sqlite3.Error, OverflowError, RuntimeError)
STATUS = {"åpen": "Åpen", "ferdig": "Ferdig", "til_rune": "Til Rune"}


def case_status(case):
    return "Låst" if case["las"] else STATUS[case["status"]]


def _rules():
    """Fest oppslaget til reglene prosessen startet med, også etter oppgradering."""
    names = ("cases.py", "frontier_flow.py", "frontier_index.py",
             "frontier_sources.py", "kontrolldom.py", "registry.py")
    return fingerprint([(ROOT / "scripts" / name).read_text(encoding="utf-8") for name in names])


RULES = _rules()


def _files(workspace):
    """Filmetadata brukes bare til å oppdage endringer. Tiden for arbeidet hentes fra saken."""
    files = {}
    for path in islice((workspace / "cases").glob("*.json"), LIMIT + 1):
        info = path.lstat()
        try:
            require(cases._case_path(workspace, path.stem) == path)
        except cases.CaseError:
            files[path.stem] = None
            continue
        if not stat.S_ISREG(info.st_mode) or info.st_size >= 256_000:
            files[path.stem] = None
            continue
        files[path.stem] = fingerprint([info.st_dev, info.st_ino, info.st_size, info.st_ctime_ns, info.st_mtime_ns])
    return files


@dataclass(frozen=True)
class Entry:
    case_id: str
    status: str
    start: dt.datetime
    end: dt.datetime
    snapshot: str

    def row(self, stamp, basis):
        fields = (self.case_id, stamp, self.status, self.start.isoformat(), self.end.isoformat(), self.snapshot)
        return (*fields, fingerprint([basis, fields]))


def _cached(path, files, basis):
    """Avvis skadede rader. Ingen sti bygges fra verdier i databasen."""
    entries = {}
    try:
        if path.resolve() != path or not path.is_file() or path.stat().st_size > 2_000_000:
            return {}
        url = path.as_uri() + "?mode=ro&immutable=1"
        with closing(sqlite3.connect(url, uri=True, timeout=0)) as db:
            db.execute("PRAGMA trusted_schema=OFF")
            db.execute("PRAGMA query_only=ON")
            db.execute("PRAGMA temp_store=MEMORY")
            db.set_progress_handler(lambda: 1, 100_000)
            query = "SELECT id, stamp, status, earliest, latest, snapshot, checksum FROM work LIMIT ?"
            for row in db.execute(query, (LIMIT + 1,)):
                key, stamp, label, start, end, snapshot, checksum = row
                if not stamp or files.get(key) != stamp or checksum != fingerprint([basis, row[:-1]]):
                    continue
                if label not in (*STATUS.values(), "Låst") or key in entries:
                    return {}
                first, last = dt.datetime.fromisoformat(start), dt.datetime.fromisoformat(end)
                if first <= last and first <= dt.datetime.now(dt.timezone.utc):
                    entries[key] = Entry(key, label, first, last, snapshot)
    except INDEX_ERROR:
        return {}
    return entries


def _publish(path, rows):
    """Bygg i privat nabomappe. En leser kan aldri se en halvferdig database."""
    if path.resolve() != path or path.is_symlink() or (path.exists() and not path.is_file()):
        return
    path.parent.mkdir(parents=True, exist_ok=True)
    with tempfile.TemporaryDirectory(dir=path.parent) as folder:
        target = Path(folder) / path.name
        with closing(sqlite3.connect(target, timeout=0)) as db:
            db.execute("CREATE TABLE work(id TEXT PRIMARY KEY, stamp, status, earliest, latest, snapshot, checksum)")
            db.executemany("INSERT INTO work VALUES (?,?,?,?,?,?,?)", rows)
            db.commit()
        target.chmod(0o600)
        os.replace(target, path)


class CaseIndex:
    def __init__(self, workspace, basis, read):
        self.workspace = workspace
        self.path = workspace / "memory" / "frontier.sqlite3"
        self.basis = fingerprint([RULES, basis])
        self.read = read

    def _entry(self, case_id):
        case = self.read(case_id)
        label = case_status(case)
        if not case["steg"]:
            return None, label
        start, end = cases.work_interval(case)
        return Entry(case_id, label, start, end, fingerprint(case)), label

    def refresh(self, confirmed_id):
        """Etter bekreftet steg eller sluttutfall. Bygg gradvis opp igjen ved tap, uten å blokkere saken."""
        try:
            files = _files(self.workspace)
            if len(files) > LIMIT or not files.get(confirmed_id):
                return
            entries = _cached(self.path, files, self.basis)
            missing = (key for key in files if key != confirmed_id and key not in entries and files[key])
            for key in (confirmed_id, *islice(missing, 8)):
                try:
                    entry, _ = self._entry(key)
                    if entry:
                        entries[key] = entry
                except UNREADABLE:
                    continue
            if files == _files(self.workspace):
                _publish(self.path, [entry.row(files[key], self.basis) for key, entry in entries.items()])
        except INDEX_ERROR:
            return  # Saken er allerede lagret. Neste oppslag kan lese saksfilene.

    def lookup(self, title, counts):
        """Returner manuell liste, mulig kandidat og eventuell grunn til å stoppe.

        Teller bare rangeringen. Kalleren må lese kandidaten på nytt uansett treff.
        """
        files = _files(self.workspace)
        cached = _cached(self.path, files, self.basis)
        ranked, incomplete, uncertain = [], [], False
        for key, stamp in files.items():
            try:
                require(stamp)
                entry = cached.get(key)
                if entry:
                    counts["indexed"] += 1
                else:
                    counts["read"] += 1
                    entry, label = self._entry(key)
                    if not entry:
                        incomplete.append({"id": key, "title": title, "status": label})
                        continue
                ranked.append(entry)
            except UNREADABLE:
                uncertain = True
        ranked.sort(key=lambda entry: entry.start, reverse=True)
        recent = (incomplete + [{"id": e.case_id, "title": title, "status": e.status} for e in ranked])[:12]
        if uncertain or len(files) > LIMIT or files != _files(self.workspace):
            return recent, None, "Kunne ikke bekrefte hele sakshistorikken. Velg sak selv."
        if incomplete:
            return recent, None, "En sak mangler første bekreftede steg. Velg sak selv."
        if not ranked:
            return recent, None, "Ingen tidligere sak. Start en ny sak."
        if any(entry.end >= ranked[0].start for entry in ranked[1:]):
            return recent, None, "Flere saker har samme tidspunkt. Velg sak selv."
        return recent, ranked[0], ""
