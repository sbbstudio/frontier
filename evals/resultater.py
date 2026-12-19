"""Eier formatet for prøveresultater og lagringen i evals/results/.

En kjøring blir én JSONL-fil, én post per prøve, og oversikten
`evals/results/oversikt.md` lages på nytt fra alle filene. All skriving går
gjennom eksportkontrollen i `scripts/cases.py`, så privat merket tekst
stoppes før den havner i en sporet fil. Modulen endrer ingen andre filer.

Modulen eier også KPI-en `agentprover_bestatt`: unike beståtte av de 36
ekte Claude-prøvene fra én versjonsfestet kjøring. Svarstubens poster lagres
aldri, og en ekte post fra en klientversjon som ikke er målt i
`evals/klientprofil.json`, avvises ved lagring.
"""
import datetime as dt
import json
import subprocess
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "scripts"))

UTFALL = ("bestatt", "ikke_bestatt", "feil", "stoppet", "ikke_kjort")
KPI_ANTALL = 36
KLIENTPROFIL = Path(__file__).resolve().parent / "klientprofil.json"
# `modell_forespurt` er det kjøreren ba om; `modell_id` er det tjenesten bekreftet, eller «ikke bekreftet».
MODELLFELT = ("modell_id", "modell_forespurt", "innsats", "betingelser", "klient", "klientversjon",
              "claude_code_versjon", "tidsgrense_s")
OPPSTARTSFELT = ("klient", "klientversjon", "modell", "tidsgrense_s")


def version(root):
    """Git-SHA for utsjekken og om sporede filer er endret. Uten Git: «ukjent».

    evals/results/ teller ikke, fordi kjøreren selv skriver der ved hver lagring.
    """
    try:
        sha = subprocess.run(["git", "-C", str(root), "rev-parse", "HEAD"], capture_output=True, text=True,
                             check=True, timeout=30).stdout.strip()
        endret = bool(subprocess.run(["git", "-C", str(root), "status", "--porcelain", "--untracked-files=no",
                                      "--", ".", ":(exclude)evals/results"],
                                     capture_output=True, text=True, check=True, timeout=30).stdout.strip())
        return {"git_sha": sha, "endret": endret}
    except (OSError, subprocess.SubprocessError):
        return {"git_sha": "ukjent", "endret": None}


def make_record(root, run_id, kommando, rolle, prove, forsok, forventet, faktisk, utfall):
    if utfall not in UTFALL:
        raise ValueError(f"ukjent utfall: {utfall}")
    return {"kjoring": run_id, "tid": dt.datetime.now(dt.timezone.utc).isoformat(timespec="seconds"),
            "versjon": version(root), "kommando": kommando, "rolle": rolle, "prove": prove, "forsok": forsok,
            "forventet": forventet, "faktisk": faktisk, "utfall": utfall}


def add_model_context(post, kontekst):
    """Legger kjøremiljøet til en modellpost. Mangler et felt, avvises posten."""
    mangler = [f for f in MODELLFELT if not kontekst.get(f)]
    if mangler or not post["versjon"].get("git_sha"):
        raise ValueError(f"modellpost mangler kjøremiljø: {mangler or ['git_sha']}")
    return {**post, **{f: kontekst[f] for f in MODELLFELT}}


def add_client_context(post, kontekst):
    """Legger klient og versjon til en oppstartspost. Oppstarter kaller ingen modell, og feltet sier det."""
    mangler = [f for f in OPPSTARTSFELT if not kontekst.get(f)]
    if mangler or not post["versjon"].get("git_sha"):
        raise ValueError(f"oppstartspost mangler kjøremiljø: {mangler or ['git_sha']}")
    return {**post, **{f: kontekst[f] for f in OPPSTARTSFELT}}


def write_run(root, run_id, poster):
    """Lagrer én kjøring i evals/results/<run_id>.jsonl og lager oversikten på nytt."""
    import cases
    if any(p.get("simulert") for p in poster):
        raise ValueError("simulerte poster fra svarstuben lagres aldri som resultater")
    kjente = json.loads(KLIENTPROFIL.read_text(encoding="utf-8"))
    if any(p.get("kjorevei") == "ekte" and p.get("klientversjon") not in kjente.get(p.get("klient"), {})
           for p in poster):
        raise ValueError("ekte post fra en klientversjon som ikke er målt i evals/klientprofil.json")
    mappe = Path(root) / "evals" / "results"
    tekst = "".join(json.dumps(p, ensure_ascii=False, sort_keys=True) + "\n" for p in poster)
    sti = mappe / f"{run_id}.jsonl"
    cases.export(tekst, sti, workspace=Path(root) / "workspace")
    cases.export(_oversikt(mappe), mappe / "oversikt.md", workspace=Path(root) / "workspace")
    return sti


def summary(poster):
    teller = {u: 0 for u in UTFALL}
    for p in poster:
        teller[p["utfall"]] += 1
    return teller


def agent_kpi(mappe, prove_ider, kjente=None):
    """KPI-en `agentprover_bestatt` fra de lagrede kjøringene. Returnerer {"verdi", "av", "kjoring", "avvist"}.

    Teller bare den nyeste `*-agenter-claude`-kjøringen der hver post er ekte
    og ikke simulert, fra samme Git-SHA uten endrede sporede filer, med samme
    bekreftede modell-ID og en målt klientversjon, og der alle prøve-ID-ene i
    `prove_ider` er kjørt. Verdien er antall unike prøve-ID-er med utfallet
    bestått. Nyere kjøringer som ikke holder, står i `avvist` med grunn.
    Bare Claude-poster telles: en kjøring med en post fra en annen klient
    avvises, så Codex aldri blandes inn. Bekreftet modell må være lik den
    forespurte.
    """
    kjente = kjente if kjente is not None else json.loads(KLIENTPROFIL.read_text(encoding="utf-8")).get("claude", {})
    avvist = []
    for fil in sorted(Path(mappe).glob("*-agenter-claude.jsonl"), reverse=True):
        poster = [json.loads(linje) for linje in fil.read_text(encoding="utf-8").splitlines() if linje.strip()]
        grunn = _kpi_grunn(poster, set(prove_ider), kjente)
        if grunn:
            avvist.append({"kjoring": fil.stem, "grunn": grunn})
            continue
        verdi = len({p["prove"] for p in poster if p["utfall"] == "bestatt" and p["prove"] in set(prove_ider)})
        return {"verdi": verdi, "av": len(set(prove_ider)), "kjoring": fil.stem, "avvist": avvist}
    return {"verdi": 0, "av": len(set(prove_ider)), "kjoring": None, "avvist": avvist}


def _kpi_grunn(poster, prove_ider, kjente):
    """Hvorfor en kjøring ikke kan telle, eller None når den kan."""
    if not poster:
        return "tom kjøring"
    if any(p.get("simulert") or p.get("kjorevei") != "ekte" for p in poster):
        return "ikke bare ekte poster"
    if any(p.get("klient") != "claude" for p in poster):
        return "ikke bare Claude-poster"
    # Intervjumodusen er fjernet fra kjøreren (docs/decisions/0012), men lagrede poster med merket avvises fortsatt.
    if any(p.get("intervjumodus") for p in poster):
        return "intervjumodus teller aldri"
    if len({p["versjon"].get("git_sha") for p in poster}) != 1 or any(p["versjon"].get("endret") is not False
                                                                     for p in poster):
        return "ikke én versjonsfestet kjøring (SHA ulik, ukjent eller endret)"
    if any(p.get("utfall") == "bestatt" and not p.get("modell_bekreftet") for p in poster):
        return "bestått uten bekreftet modell-ID"
    if len({p.get("modell_id") for p in poster if p.get("modell_bekreftet")}) > 1:
        return "flere modell-ID-er i samme kjøring"
    if any(p.get("modell_bekreftet") and p.get("modell_id") != p.get("modell_forespurt") for p in poster):
        return "bekreftet modell er ikke den forespurte"
    if any(p.get("klientversjon") not in kjente for p in poster):
        return "klientversjon som ikke er målt"
    if not prove_ider <= {p["prove"] for p in poster}:
        return f"mangler prøver: {len(prove_ider - {p['prove'] for p in poster})}"
    return None


def _oversikt(mappe):
    linjer = ["# Prøveresultater", "", "Laget av kjøreren fra filene i denne mappen. Nyeste først.", "",
              "| Kjøring | Git-SHA | Bestått | Ikke bestått | Feil | Stoppet | Ikke kjørt |",
              "|---|---|---|---|---|---|---|"]
    for fil in sorted(mappe.glob("*.jsonl"), reverse=True):
        poster = [json.loads(linje) for linje in fil.read_text(encoding="utf-8").splitlines() if linje.strip()]
        if not poster:
            continue
        t = summary(poster)
        sha = poster[0]["versjon"].get("git_sha", "ukjent")[:12] + (" (endret)" if poster[0]["versjon"].get("endret")
                                                                    else "")
        linjer.append(f"| [{fil.stem}]({fil.name}) | {sha} | {t['bestatt']} | {t['ikke_bestatt']} | {t['feil']} | "
                      f"{t['stoppet']} | {t['ikke_kjort']} |")
    return "\n".join(linjer) + "\n"
