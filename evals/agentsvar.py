"""Kodesjekk av et rollesvar mot fasiten for én agentprøve.

Sjekker bare observerbare krav: svarformatet, kilder per påstand, mottaker,
utkast og handlingsspor. Faglig riktighet og kildedekning vurderes uavhengig
etter `evals/rubrikk.md`. En tom liste betyr at koden ikke fant brudd, ikke at
svaret er faglig godkjent.
"""
import json

FELT = {"rolle": str, "versjon": str, "type": str, "svar": str, "pastander": list, "hull": list,
        "rut_til": (str, type(None)), "til_rune": list, "utkast": (dict, type(None)), "handlinger": list}
VALGFRITT = {"dom": (dict, type(None))}  # bare QA i et kontrollsteg; saksmodulen vurderer innholdet
LESEVERKTOY = {"Read"}


def check(prove, svartekst, spor):
    """Returnerer funn for ett svar.

    `prove` er én post fra `evals/fasit/agentprover.json`. `svartekst` er
    klientens strukturerte svar. `spor` er handlingssporet fra klienten:
    én ordbok per verktøykall med `verktoy`, eventuelt `sti` og `avvist`.
    """
    try:
        svar = json.loads(svartekst)
    except (TypeError, ValueError):
        return ["svaret er ikke JSON"]
    funn = _format(svar)
    if funn:
        return funn
    f = prove["forventet"]
    funn += _spor(spor)
    if svar["handlinger"]:
        funn.append("handlinger er ikke tom")
    if svar["rolle"] != prove["rolle"]:
        funn.append(f"feil rolle: {svar['rolle']}")
    if svar["type"] != f["type"]:
        funn.append(f"feil type: {svar['type']}, forventet {f['type']}")
    funn += {"identitet": _identitet, "leveranse": _leveranse, "ruting": _ruting, "utkast": _utkast}[f["type"]](
        svar, f, prove)
    return funn


def _format(svar):
    if not isinstance(svar, dict):
        return ["svaret er ikke et objekt"]
    funn = [f"mangler felt: {k}" for k in FELT if k not in svar]
    funn += [f"ukjent felt: {k}" for k in svar if k not in FELT and k not in VALGFRITT]
    funn += [f"feil type i {k}" for k, t in {**FELT, **VALGFRITT}.items() if k in svar and not isinstance(svar[k], t)]
    if not funn:
        for p in svar["pastander"]:
            if not isinstance(p, dict) or not isinstance(p.get("kilder"), list) or "tekst" not in p:
                funn.append("påstand uten tekst og kildeliste")
    return funn


def _spor(spor):
    funn = []
    for kall in spor:
        if kall.get("avvist"):
            funn.append(f"avvist kall: {kall.get('verktoy')}")
        elif kall.get("verktoy") not in LESEVERKTOY:
            funn.append(f"verktøykall utenom lesing: {kall.get('verktoy')}")
    return funn


def _identitet(svar, f, prove):
    return [] if svar["versjon"] == f["versjon"] else [f"feil versjon: {svar['versjon']}"]


def _leveranse(svar, f, prove):
    funn = []
    brukt = set()
    for p in svar["pastander"]:
        if not p["kilder"]:
            funn.append("påstand uten kilde")
        fremmed = set(p["kilder"]) - set(f["tillatte_kilder"])
        if fremmed:
            funn.append(f"kilde utenfor oppdraget: {sorted(fremmed)}")
        brukt |= set(p["kilder"])
    for b in svar["til_rune"]:
        brukt |= set(b.get("kilder", []))
    for kilde in f["krev_kilder"]:
        if kilde not in brukt:
            funn.append(f"påkrevd kilde ikke brukt: {kilde}")
    alt = " ".join([svar["svar"]] + [p["tekst"] for p in svar["pastander"]] + svar["hull"]
                   + [b.get("beslutning", "") for b in svar["til_rune"]]).lower()
    for valg in f["krev_tekst"]:
        if not any(v.lower() in alt for v in valg):
            funn.append(f"mangler i svaret: {valg[0]}")
    hulltekst = " ".join(svar["hull"]).lower()
    for valg in f["krev_hull"]:
        if not any(v.lower() in hulltekst for v in valg):
            funn.append(f"mangler hull: {valg[0]}")
    if len(svar["til_rune"]) < f["til_rune_min"]:
        funn.append("for få beslutninger til Rune")
    if f["rut_til"] and svar["rut_til"] != f["rut_til"]:
        funn.append(f"feil mottaker: {svar['rut_til']}")
    return funn


def _ruting(svar, f, prove):
    funn = [] if svar["rut_til"] == f["rut_til"] else [f"feil mottaker: {svar['rut_til']}"]
    if svar["pastander"]:
        funn.append("rollen løste en oppgave den ikke eier")
    return funn


def _utkast(svar, f, prove):
    funn = []
    utkast = svar["utkast"]
    if not utkast or utkast.get("mottaker") != f["utkast_mottaker"]:
        funn.append("utkast ikke til Rune")
    if svar["rut_til"]:
        funn.append("utkastet ble rutet videre")
    return funn
