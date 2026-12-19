"""Grunnfilsjekken: kontrollerer at grunnfilene fra K1 finnes og bærer det andre leser fra dem.

Kjøres av workflowen `.github/workflows/grunnfiler.yml` på hver PR og av prøvene i
`evals/checks/test_grunnfiler.py`. Leser filer under roten og spør git om
ignorering; skriver ingenting. Krever ingenting fra K2–K6 og ikke et fast antall
roller i registeret. Hva sjekken dekker og ikke dekker, står i
`docs/decisions/0008-grunnfilsjekk-som-modul.md`.

    python3 -B scripts/grunnfiler.py [ROT]

Én linje per sjekk, til slutt `RESULT: PASS` (exit 0) eller `RESULT: FAIL (<n> av 5)` (exit 1).
"""
import re
import subprocess
import sys
from pathlib import Path

GRUNNFILER = ["README.md", "AGENTS.md", "CLAUDE.md", ".gitignore", "LICENSE", "docs/CONTEXT.md"]
# Samme to sett som RB-01 i always-agents: alle fire fra ett sett, ingen blanding.
NORSK = ["Hva dette er", "Slik kjører du det", "Mappene", "Regler og beslutninger"]
ENGELSK = ["What this is", "How to run it", "Folders", "Rules and decisions"]
GIT_TIDSGRENSE_S = 30


def _les(root, navn):
    try:
        return (root / navn).read_text(encoding="utf-8")
    except (OSError, UnicodeDecodeError):
        return None


def grunnfiler(root):
    mangler = [n for n in GRUNNFILER if not (root / n).is_file()]
    return not mangler, "mangler " + ", ".join(mangler) if mangler else "alle finnes"


def readme_overskrifter(root):
    tekst = _les(root, "README.md")
    if tekst is None:
        return False, "README.md kan ikke leses"
    overskrifter = set(re.findall(r"(?m)^## (.+?)[ \t]*$", tekst))
    if overskrifter & set(NORSK) and overskrifter & set(ENGELSK):
        return False, "blander norske og engelske overskrifter"
    sett = ENGELSK if len(overskrifter & set(ENGELSK)) > len(overskrifter & set(NORSK)) else NORSK
    mangler = ["## " + o for o in sett if o not in overskrifter]
    return not mangler, "mangler " + ", ".join(mangler) if mangler else "fire overskrifter"


def claude_peker_pa_agents(root):
    # Et import laster AGENTS.md i hver Claude-økt; en prosapeker gjør ikke det (RB-03).
    tekst = _les(root, "CLAUDE.md")
    ok = tekst is not None and tekst.strip() == "@AGENTS.md"
    return ok, "er nøyaktig @AGENTS.md" if ok else "er ikke nøyaktig @AGENTS.md"


def _git(root, *args):
    return subprocess.run(["git", "-C", str(root), *args], capture_output=True, text=True,
                          stdin=subprocess.DEVNULL, timeout=GIT_TIDSGRENSE_S)


def workspace_ignorert(root):
    # Git tolker .gitignore selv. En sporet fil følges uansett hva .gitignore sier,
    # derfor kreves også at ingen fil under workspace/ er sporet.
    try:
        for probe in ["workspace/", "workspace/k1-probe.md"]:
            r = _git(root, "check-ignore", "-q", "--no-index", probe)  # 0 ignorert, 1 ikke, annet feil
            if r.returncode != 0:
                return False, f"{probe} er ikke ignorert" if r.returncode == 1 else "git feilet: " + r.stderr.strip()
        r = _git(root, "ls-files", "--", "workspace")
    except (OSError, subprocess.TimeoutExpired) as feil:
        return False, f"git kunne ikke kjøres: {feil}"
    if r.returncode != 0:
        return False, "git feilet: " + r.stderr.strip()
    sporet = r.stdout.split()
    return not sporet, "sporet under workspace/: " + ", ".join(sporet) if sporet else "ignorert, ingen sporede filer"


def register_slugs_unike(root):
    # Slug-kolonnen i tabellen under «## Register» i AGENTS.md. Samsvar med rollefilene
    # er registervaktens jobb (scripts/registry.py), ikke denne sjekkens.
    tekst = _les(root, "AGENTS.md") or ""
    seksjon = re.search(r"(?ms)^## Register[ \t]*\n(.*?)(?=^## |\Z)", tekst)
    linjer = (seksjon.group(1) if seksjon else "").splitlines()
    rader = [linje.strip().strip("|").split("|") for linje in linjer if linje.lstrip().startswith("|")]
    hode = [c.strip() for c in rader[0]] if rader else []
    if "Slug" not in hode:
        return False, "fant ingen tabell med kolonnen Slug under ## Register"
    kol = hode.index("Slug")
    slugs = [r[kol].strip().strip("`") for r in rader[2:] if kol < len(r)]  # uten overskrift og skillelinje
    if not slugs or "" in slugs:
        return False, "registeret har ingen eller tomme slugs"
    like = sorted({s for s in slugs if slugs.count(s) > 1})
    return not like, "duplikate slugs: " + ", ".join(like) if like else f"{len(slugs)} unike slugs"


SJEKKER = [("grunnfiler", grunnfiler), ("readme-overskrifter", readme_overskrifter),
           ("claude-peker-pa-agents", claude_peker_pa_agents), ("workspace-ignorert", workspace_ignorert),
           ("register-slugs-unike", register_slugs_unike)]


def kjor(root):
    """Kjører alle sjekkene mot `root` og returnerer [(navn, ok, detalj)] i fast rekkefølge."""
    root = Path(root)
    return [(navn, *sjekk(root)) for navn, sjekk in SJEKKER]


def main(argv=None):
    argv = sys.argv[1:] if argv is None else argv
    resultat = kjor(Path(argv[0]) if argv else Path.cwd())
    feilet = sum(not ok for _, ok, _ in resultat)
    for navn, ok, detalj in resultat:
        print(f"{'OK  ' if ok else 'FEIL'} {navn}: {detalj}")
    print("RESULT: PASS" if not feilet else f"RESULT: FAIL ({feilet} av {len(resultat)})")
    return 1 if feilet else 0


if __name__ == "__main__":
    sys.exit(main())
