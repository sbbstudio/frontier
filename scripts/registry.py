"""Registervakten: krever samsvar begge veier mellom registeret i AGENTS.md og rollefilene.

Registeret er tabellen under «## Register» i AGENTS.md, og den er eneste kilde
for slug, navn, versjon, mappe og innganger. Vakten leser bare den tabellen;
IRIS-rollene lenger ned i AGENTS.md vedlikeholder repoet og er ikke del av
registeret. Vakten skriver ingenting.

    python3 -B scripts/registry.py [--root STI]   →  RESULT: PASS|FAIL …, kode 0|1
"""
import argparse
import re
import sys
from dataclasses import dataclass
from pathlib import Path

ROLLE_OVERSKRIFTER = ("## Identitet", "## Grenser", "## Arbeidsmåter", "## SOP-register")


@dataclass(frozen=True)
class Row:
    nr: int
    name: str
    slug: str
    version: str
    folder: str
    claude_entry: str
    codex_entry: str


def load_register(root):
    """Radene i registertabellen, i rekkefølgen de står."""
    tekst = (Path(root) / "AGENTS.md").read_text(encoding="utf-8")
    m = re.search(r"^## Register\n(.*?)(?=^## |\Z)", tekst, re.S | re.M)
    rader = []
    for linje in (m.group(1) if m else "").splitlines():
        celler = [c.strip().strip("`") for c in linje.strip().strip("|").split("|")]
        if len(celler) == 7 and celler[0].isdigit():
            rader.append(Row(int(celler[0]), *celler[1:]))
    return rader


def _frontmatter(tekst):
    m = re.match(r"^---\n(.*?)\n---\n", tekst, re.S)
    if not m:
        return {}
    return {k.strip(): v.strip() for k, _, v in (linje.partition(":") for linje in m.group(1).splitlines()) if v}


def check(root):
    """Returnerer avvik som tekst. Tom liste betyr samsvar begge veier."""
    root = Path(root)
    rader = load_register(root)
    if not rader:
        return ["registeret i AGENTS.md har ingen rader"]
    funn = []
    slugger = [r.slug for r in rader]
    funn += [f"{s}: står flere ganger i registeret" for s in sorted({s for s in slugger if slugger.count(s) > 1})]
    for r in rader:
        funn += _sjekk_rad(root, r)
    kjente = set(slugger)
    for mappe in sorted((root / "agents").glob("*/")) if (root / "agents").is_dir() else []:
        if mappe.name != "_shared" and mappe.name not in kjente:
            funn.append(f"agents/{mappe.name}/ står ikke i registeret")
    for fil in sorted((root / ".claude" / "commands").glob("*.md")) if (root / ".claude" / "commands").is_dir() else []:
        if fil.stem not in kjente:
            funn.append(f".claude/commands/{fil.name} står ikke i registeret")
    for mappe in sorted((root / ".agents" / "skills").glob("*/")) if (root / ".agents" / "skills").is_dir() else []:
        if mappe.name not in kjente:
            funn.append(f".agents/skills/{mappe.name}/ står ikke i registeret")
    return funn


def _sjekk_rad(root, r):
    funn = []
    if not re.fullmatch(r"lbs-[a-z0-9]+(-[a-z0-9]+)*", r.slug):
        funn.append(f"{r.slug}: sluggen følger ikke formen lbs-rolle")
    forventet = {"mappe": (r.folder, f"agents/{r.slug}/"),
                 "Claude Code-inngang": (r.claude_entry, f".claude/commands/{r.slug}.md"),
                 "Codex-inngang": (r.codex_entry, f".agents/skills/{r.slug}/SKILL.md")}
    for hva, (faktisk, rett) in forventet.items():
        if faktisk != rett:
            funn.append(f"{r.slug}: {hva} er {faktisk}, forventet {rett}")
    rolle = root / "agents" / r.slug / "rolle.md"
    for sti in (rolle, root / "agents" / r.slug / "README.md", root / r.claude_entry, root / r.codex_entry):
        if not sti.is_file():
            funn.append(f"{r.slug}: mangler {sti.relative_to(root)}")
    if rolle.is_file():
        tekst = rolle.read_text(encoding="utf-8")
        fm = _frontmatter(tekst)
        if fm.get("slug") != r.slug or fm.get("navn") != r.name:
            funn.append(f"{r.slug}: rolle.md har annen slug eller annet navn enn registeret")
        if fm.get("versjon") != r.version:
            funn.append(f"{r.slug}: rolle.md har versjon {fm.get('versjon')}, registeret {r.version}")
        for o in ROLLE_OVERSKRIFTER:
            if o not in tekst.splitlines():
                funn.append(f"{r.slug}: rolle.md mangler {o}")
    for inngang in (r.claude_entry, r.codex_entry):
        sti = root / inngang
        if not sti.is_file():
            continue
        tekst = sti.read_text(encoding="utf-8")
        if f"LBS-ROLLE: {r.slug} {r.version}" not in tekst:
            funn.append(f"{r.slug}: {inngang} har ikke navn og versjon {r.version} fra registeret")
        if f"agents/{r.slug}/rolle.md" not in tekst:
            funn.append(f"{r.slug}: {inngang} peker ikke på agents/{r.slug}/rolle.md")
    codex = root / r.codex_entry
    if codex.is_file() and _frontmatter(codex.read_text(encoding="utf-8")).get("name") != r.slug:
        funn.append(f"{r.slug}: {r.codex_entry} har annet name enn sluggen")
    return funn


def main(argv=None):
    p = argparse.ArgumentParser(description="Registervakten for LBS-rollene.")
    p.add_argument("--root", default=str(Path(__file__).resolve().parents[1]))
    a = p.parse_args(argv)
    funn = check(a.root)
    for f in funn:
        print(f"AVVIK: {f}")
    if funn:
        print(f"RESULT: FAIL registry: {len(funn)} avvik")
        return 1
    print(f"RESULT: PASS registry: {len(load_register(a.root))} roller, register og filer samsvarer begge veier")
    return 0


if __name__ == "__main__":
    sys.exit(main())
