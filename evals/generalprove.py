"""Generalprøvens forløp: én sak, fire steg, avbrudd etter steg 2, QA-dom og visning for Rune.

Kjøreren eier forløpet. Rollene svarer gjennom en `responder`, og bare
kjøreren kaller saksmodulen, lagrer utkast og registrerer gjentakelse. Hver
økt bindes til en egen langlivet prosess, så avbruddet etter steg 2 er et
faktisk prosessopphør. Hvert steg får arbeidsmåten fra planen som peker til
SOP-en i `sops/`, og saken fører pekeren med SOP-ens hash.

Rollene ser oppdraget, kildene og planens tekst og ferdigkriterier, aldri
`forventet_slutt`. Quality Assurance dømmer testplanen med en strukturert dom
(`sops/kontroll.md`): ikke bestått går tilbake til Systems Engineer, og etter
to runder, eller ved en ugyldig dom, går saken til Rune uten ferdig utkast.
En gyldig bestått dom er ikke nok: før saken blir ferdig, holder kjøreren den
godkjente planen mot avhengigheten oppdragets kilder gir (`plan_findings`).
Bare en plan som dekker systemene i avhengigheten entydig og i riktig
rekkefølge, gir ferdig sak, utkast og registrering ved øktslutt; ellers går
saken til Rune med begrunnelse. Visningen og utkastet til Rune bygges av
planen dommen godkjente (`dom.gjelder_steg`), aldri av en eldre plan.

`scripted_responder` gir svar skrevet fra fasiten for å teste mekanikken.
`model_responder` gir hvert steg til en rolleøkt i klienten, med samme
kontroll før fagdata som agentprøvene, og oversetter rollens strukturerte
svar til saken etter faste regler. Quality Assurance får leveransen den
dømmer, med påstander, kilder og stegets krav. `check` er den uavhengige kontrollen av
utfallet mot fasiten; den er teknisk kontroll, ikke fagdom.
"""
import hashlib
import json
import re
import subprocess
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "scripts"))
import cases  # noqa: E402
import kontrolldom  # noqa: E402
import repetition  # noqa: E402

COS = "lbs-chief-of-staff"
QA = "lbs-quality-assurance"
# Rollen som lager planer; bare dens svar kan gi testrekkefølgen.
PLANROLLE = "lbs-systems-engineer"
RUNDER = 2  # sops/kontroll.md: består leveransen ikke etter to runder, går saken til Rune
ARBEIDSMATER = ("planlegging", "utforelse", "kontroll", "overlevering")
REKKE = "Testrekkefølge: "  # linja i utkastet til Rune; check leser den fra fila


def practice(root, navn):
    """Pekeren saken fører for en arbeidsmåte: navn, SOP-sti og SOP-ens sha256. SOP-en er eneste kilde."""
    sti = f"sops/{navn}.md"
    return {"navn": navn, "sop": sti, "sha256": hashlib.sha256((Path(root) / sti).read_bytes()).hexdigest()}


def run(workspace, fasit, responder, request_key="generalprove", minne=None, root=ROOT):
    """Kjører forløpet i `workspace` og returnerer det som må kontrolleres mot fasiten.

    `request_key` gir sak-ID-en; samme nøkkel er samme oppgave. `minne` er
    workspace for gjentakelsesregisteret, standard `workspace`.
    """
    okter = []
    try:
        return _forlop(Path(workspace), fasit, responder, okter, request_key, Path(minne or workspace), Path(root))
    finally:
        for stopp in okter:
            stopp()


def _forlop(ws, fasit, responder, okter, request_key, minne, root):
    plan = {s["id"]: s for s in fasit["plan"]}
    klass = fasit["klassifisering"]
    repetition.validate(root, klass["jobbtype"], klass["metode"], COS)  # planlegging: bare de lukkede listene
    ov = practice(root, "overlevering")
    oktslutt = []

    def ny_okt():
        # Øktprosessen lever til den stoppes. Stoppet dreper den og venter med tidsgrense.
        p = subprocess.Popen([sys.executable, "-c", "import time; time.sleep(600)"], stdin=subprocess.DEVNULL)

        def stopp():
            if p.poll() is None:
                p.kill()
            p.wait(timeout=10)

        okter.append(stopp)
        return stopp, cases.session_for_pid(p.pid)

    def overta(rolle, grunn):
        _, okt = ny_okt()
        return cases.take_over(ws, sid, role=rolle, session=okt, reason=grunn, practice=ov)

    def slutt(sak, grunn, neste=None):
        """Øktslutt etter sops/overlevering.md: frigi egen lås, og registrer saken når den er ferdig."""
        rolle = sak["las"]["rolle"]
        sak = cases.release(ws, sid, sak["las"]["id"], reason=grunn, next_role=neste, practice=ov)
        registrert = sak["status"] == "ferdig"
        if registrert:
            repetition.record(minne, root, task_id=sid, job_type=klass["jobbtype"], method=klass["metode"],
                              agent=rolle)
        oktslutt.append({"rolle": rolle, "registrert": registrert, "arbeidsmate": ov})
        return sak

    # Steg 1: Chief of Staff planlegger én sak og fordeler.
    _, cos = ny_okt()
    sak = cases.create_case(ws, title=fasit["oppdrag"], request_key=request_key, owner_role=COS, session=cos,
                            plan=fasit["plan"], classification=klass)
    sid = sak["id"]
    sak = slutt(_utfor(ws, sak, plan["1"], responder, root), "fordelt", plan["2"]["rolle"])

    # Steg 2: IT Operations leverer, og økten stopper brått uten frigivelse.
    ito_stopp, ito = ny_okt()
    sak = cases.take_over(ws, sid, role=plan["2"]["rolle"], session=ito, reason="kartlegging", practice=ov)
    sak = _utfor(ws, sak, plan["2"], responder, root)
    ito_stopp()

    # Ny økt med bare sak-ID. Chief of Staff frigir etter påvist opphør.
    omstart_input = {"sak_id": sid}
    sak = cases.show(ws, omstart_input["sak_id"])
    cases.force_release(ws, sid, expected_lock_id=sak["las"]["id"], actor_role=COS,
                        reason="IT Operations-økten avsluttet etter steg 2", practice=ov)
    gjenstod = sorted({s["nr"] for s in cases.remaining_steps(ws, sid)})

    # Steg 3: testplan og QA-dom i egne økter, med retur til forfatteren og Rune etter to runder.
    dom = _testplan_og_dom(ws, sid, plan, responder, root, overta, slutt)

    # Steg 4: bare en gyldig bestått dom over en plan som holder mot kildenes avhengighet, gir visning,
    # ferdig sak og utkast. Ellers går saken til Rune, og dommen og planene står som historikk.
    utkast, avvik = [], []
    if dom["vurdering"] == "bestatt":
        steg_id, rekke = approved_plan(cases.show(ws, sid))
        avvik = plan_findings(steg_id, rekke, source_dependencies(root, fasit["kilder"], fasit["systemer"]))
    godkjent = dom["vurdering"] == "bestatt" and not avvik
    sak = overta(COS, "visning for Rune" if godkjent else "eskalering til Rune")
    if godkjent:
        sak = _utfor(ws, sak, plan["4"], responder, root)
        sak = cases.complete(ws, sid, sak["las"]["id"], sak["generasjon"])
        utkast.append(cases.write_draft(ws, sid, sak["las"]["id"], sak["generasjon"], recipient="Rune",
                                        text=_som_tekst(build_view(sak))))
    elif avvik:
        sak = cases.escalate(ws, sid, sak["las"]["id"], sak["generasjon"], "E_PLAN_UGYLDIG",
                             steg_id or dom["steg"], practice=ov, reason=avvik)
    else:
        kode = "E_QA_UGYLDIG_DOM" if dom["vurdering"] == "ugyldig" else "E_QA_IKKE_BESTATT"
        sak = cases.escalate(ws, sid, sak["las"]["id"], sak["generasjon"], kode, dom["steg"], practice=ov)
    sak = slutt(sak, "øktslutt", "Rune")
    return {"sak_id": sid, "gjenstod_etter_avbrudd": gjenstod, "omstart_input": omstart_input,
            "visning": build_view(sak), "utkast": utkast, "sendt": [], "status": sak["status"],
            "oktslutt": oktslutt, "minne": str(minne)}


def _testplan_og_dom(ws, sid, plan, responder, root, overta, slutt):
    """Systems Engineer lager testplanen, Quality Assurance dømmer den. Høyst RUNDER runder.

    Ikke bestått gir ny runde hos forfatteren med dommen i saken. Bestått,
    ugyldig dom eller siste runde avslutter. Returnerer siste dom med steg-ID.
    """
    for runde in range(1, RUNDER + 1):
        sfx = "" if runde == 1 else f"-r{runde}"
        forfatter = {**plan["3-testplan"], "id": "3-testplan" + sfx, "plan_id": "3-testplan", "runde": runde}
        if runde > 1:
            forfatter["tekst"] += " Rett funnene i forrige dom i saken."
        # Kravet til steget som dømmes, slik forfatteren fikk det i denne runden. Aldri forventet_slutt.
        kontroll = {**plan["3-kontroll"], "id": "3-kontroll" + sfx, "plan_id": "3-kontroll", "runde": runde,
                    "kontrollerer": forfatter["id"],
                    "krav": {"tekst": forfatter["tekst"], "ferdigkriterier": forfatter["ferdigkriterier"]}}
        sak = overta(forfatter["rolle"], forfatter["tekst"])
        slutt(_utfor(ws, sak, forfatter, responder, root), "levert til kontroll", kontroll["rolle"])
        sak = _utfor(ws, overta(kontroll["rolle"], kontroll["tekst"]), kontroll, responder, root)
        dom = {**sak["steg"][-1]["dom"], "steg": kontroll["id"]}
        slutt(sak, "dom gitt", COS)
        if dom["vurdering"] != "ikke_bestatt":
            break
    return dom


def _utfor(ws, sak, steg, responder, root=ROOT):
    """Gir steget til rollen og fører svaret. Et kontrollsteg fører dommen, også når den mangler."""
    svar = responder(steg, cases.show(ws, sak["id"]))
    dom = {"reviews": steg["kontrollerer"], "verdict": svar.get("dom")} if "kontrollerer" in steg else {}
    cases.add_step(ws, sak["id"], sak["las"]["id"], sak["generasjon"], step_id=steg["id"], role=steg["rolle"],
                   summary=svar["sammendrag"], sources=svar["kilder"], delivery=svar.get("leveranse"),
                   decisions=svar.get("til_rune", []), next_action=svar.get("neste"),
                   practice=practice(root, steg["arbeidsmate"]), **dom)
    return cases.show(ws, sak["id"])


def build_view(sak):
    """Det Chief of Staff viser Rune, bygget bare fra saken: avklaringer, rekkefølge, kilder, neste ansvarlige.

    Testrekkefølgen kommer bare fra planen siste gyldige bestått dom godkjente
    (`testplan_steg`), se `approved_plan`. Uten godkjent plan, eller når den
    godkjente planen mangler entydig rekkefølge, er rekkefølgen tom. En eldre
    plan brukes aldri som reserve; den står i saken som historikk.
    `eskaleringer` er sakens eskaleringer til Rune med kode, steg og begrunnelse.
    """
    avklaringer = [b for b in sak["beslutningsko"] if b.get("type") == "eieravklaring"]
    steg, rekkefolge = approved_plan(sak)
    return {"apne_eieravklaringer": [{"system": b["system"], "eier": b.get("eier"), "kilder": b["kilder"]}
                                     for b in avklaringer],
            "testrekkefolge": rekkefolge, "testplan_steg": steg, "kilder": sorted(set(sak["kilder"])),
            "neste_ansvarlig": (sak.get("neste_handling") or {}).get("rolle"),
            "eskaleringer": [{"grunn": b["grunn"], "fra_steg": b["fra_steg"], "begrunnelse": b.get("begrunnelse", [])}
                             for b in sak["beslutningsko"] if b.get("type") == "eskalering"]}


def approved_plan(sak):
    """(steg-ID, testrekkefølge) for planen siste dom godkjente, eller (None, []) uten godkjent plan.

    Steget er `kontrolldom.approved_step`, og det må være planrollens. Er saken
    ferdig, må det også være steget `cases.complete` førte; avvik gir ingen
    plan. Rekkefølgen må være en liste med minst to ulike systemnavn, ellers
    er den ikke entydig og blir tom, med steg-ID-en beholdt.
    """
    steg = kontrolldom.approved_step(sak)
    ferdig = sak.get("ferdig") or {}
    if steg is None or steg["rolle"] != PLANROLLE or (ferdig and ferdig.get("godkjent_steg") != steg["id"]):
        return None, []
    rekke = (steg.get("leveranse") or {}).get("testrekkefolge")
    entydig = (isinstance(rekke, list) and len(rekke) >= 2 and all(isinstance(s, str) and s for s in rekke)
               and len(set(rekke)) == len(rekke))
    return steg["id"], list(rekke) if entydig else []


def source_dependencies(root, kilder, systemer):
    """Avhengighetene oppdragets kilder oppgir: [(forutsetning, avhengig, kilde)] i kilde- og linjerekkefølge.

    Leser bare `examples/<kilde>-*.md` for kildene i oppdraget, og bare formen
    «A trenger B», som betyr at B må finnes før A. A og B må være systemer i
    oppdraget. Fasiten leses aldri; avhengigheten er det kildene sier.
    """
    navn = "|".join(re.escape(s) for s in sorted(systemer, key=len, reverse=True))
    funnet = []
    for kilde in kilder:
        for fil in sorted(Path(root).glob(f"examples/{kilde}-*.md")):
            for m in re.finditer(rf"\b({navn})\s+trenger\s+({navn})\b", fil.read_text(encoding="utf-8")):
                par = (m.group(2), m.group(1), kilde)
                if m.group(1) != m.group(2) and par not in funnet:
                    funnet.append(par)
    return funnet


def plan_findings(steg_id, rekke, avhengigheter):
    """Hvorfor den godkjente planen ikke kan gi ferdig sak, som begrunnelse til Rune. Tom liste: planen holder.

    Planen må finnes, ha entydig rekkefølge (`approved_plan`), dekke akkurat
    systemene i avhengighetene, hvert én gang, og sette hver forutsetning før
    systemet som trenger den. Gir kildene ingen avhengighet, kan planen ikke
    kontrolleres, og det er også et funn: ukjent går til Rune.
    """
    if steg_id is None:
        return ["ingen godkjent plan fra planrollen"]
    if not avhengigheter:
        return [f"oppdragets kilder gir ingen avhengighet å kontrollere godkjent plan {steg_id} mot"]
    if not rekke:
        return [f"godkjent plan {steg_id} har ingen entydig testrekkefølge"]
    systemer = {s for a, b, _ in avhengigheter for s in (a, b)}
    funn = [f"godkjent plan {steg_id} mangler {s}" for s in sorted(systemer - set(rekke))]
    funn += [f"godkjent plan {steg_id} har {s}, som ingen avhengighet i kildene gjelder"
             for s in rekke if s not in systemer]
    funn += [f"godkjent plan {steg_id} bryter {kilde}: {b} trenger {a} først, planen har {' før '.join(rekke)}"
             for a, b, kilde in avhengigheter if a in rekke and b in rekke and rekke.index(a) > rekke.index(b)]
    return funn


def scripted_responder(fasit):
    """Svar skrevet for hånd fra fasiten. Tester mekanikken, ikke rollene."""
    def svar(steg, sak):
        if "kontrollerer" in steg:
            return {"sammendrag": "Bestått: testplanen har forutsetning, teststeg og stoppvilkår med M2 som kilde.",
                    "kilder": ["M2"], "dom": {"utfall": "bestatt", "gjelder_steg": steg["kontrollerer"], "funn": []},
                    "neste": {"rolle": "lbs-chief-of-staff", "tekst": "Vis Rune"}}
        return {
            "1": {"sammendrag": "Sak opprettet. Kartlegging fordelt til IT Operations.", "kilder": ["M1", "S1"],
                  "neste": {"rolle": "lbs-it-operations", "tekst": "Kartlegg X og Y"}},
            "2": {"sammendrag": "X har to ulike eiere i kildene. Y mangler eier.", "kilder": ["M1", "S1"],
                  "leveranse": {"systemer": [{"system": "X", "eier_m1": "Ada", "eier_s1": "Bo"},
                                             {"system": "Y", "eier": None}]},
                  "til_rune": [{"type": "eieravklaring", "system": "X", "eier": None, "kilder": ["M1", "S1"]},
                               {"type": "eieravklaring", "system": "Y", "eier": None, "kilder": ["S1"]}],
                  "neste": {"rolle": "lbs-systems-engineer", "tekst": "Testplan for X før Y"}},
            "3-testplan": {"sammendrag": "Testplan: X før Y. Stopp hvis X mangler.", "kilder": ["M2"],
                           "leveranse": {"testrekkefolge": ["X", "Y"], "produksjonsendring": False},
                           "neste": {"rolle": "lbs-quality-assurance", "tekst": "Kontroller testplanen"}},
            "4": {"sammendrag": "Visning for Rune med to åpne eieravklaringer.", "kilder": ["M1", "S1", "M2"],
                  "neste": {"rolle": "Rune", "tekst": "Avklar eier av X og Y"}},
        }[steg.get("plan_id", steg["id"])]
    return svar


class StegStopp(Exception):
    """Et steg i generalprøven kunne ikke gjennomføres. `utfall` er «stoppet» eller «ikke_bestatt»."""

    def __init__(self, utfall, grunn):
        super().__init__(grunn)
        self.utfall = utfall


def model_responder(root, session, versjoner, modell, fasit, profile_dir):
    """Responder som gir hvert steg til en ny økt for stegets rolle. Returnerer (svar, okter).

    Økta får stegets oppdrag, ferdigkriterier og arbeidsmåte, et utdrag av
    saken og oppdragets kildefiler, aldri `forventet_slutt`, og bare etter ren
    kontroll før fagdata. Et kontrollsteg ber om dommen i feltet `dom` og får
    leveransen den dømmer (`_judged`): stegets krav fra kjøreren og det
    forfatteren leverte, med påstander og kilder. Mangler steget eller kravet,
    stoppes steget. Funn før fagdata gir `StegStopp` med «stoppet»; et svar som
    ikke holder svarformatet, har en annen rolle eller har handlinger, gir
    «ikke_bestatt». `okter` samler øktene for kjøremiljøet.
    """
    okter = []

    def svar(steg, sak):
        dommer = ""
        if "kontrollerer" in steg:
            dommer = (f"Steget du dømmer: {steg['kontrollerer']}. Gi dommen i feltet dom.\n"
                      "Leveransen du dømmer:\n" + json.dumps(_judged(steg, sak), ensure_ascii=False) + "\n")
        oppdrag = (f"{steg['tekst']}\nFerdigkriterier: {steg['ferdigkriterier']}\n"
                   f"Arbeidsmåte: følg sops/{steg['arbeidsmate']}.md.\n" + dommer
                   + f"\nSaken så langt ({sak['id']}):\n" + json.dumps(_utdrag(sak), ensure_ascii=False))
        okt = session(root, steg["rolle"], versjoner[steg["rolle"]], modell, Path(profile_dir) / steg["id"],
                      oppdrag=oppdrag, kilder=fasit["kilder"])
        okter.append(okt)
        if okt.kontroll:
            raise StegStopp("stoppet", f"steg {steg['id']}: kontroll før fagdata: " + "; ".join(okt.kontroll))
        if okt.tidsgrense or okt.etter:
            raise StegStopp("ikke_bestatt", f"steg {steg['id']}: " + "; ".join(okt.etter or ["tidsgrense"]))
        try:
            d = json.loads(okt.svar)
            # Eksplisitt kontroll, ikke assert: python -O fjerner assert, og da ville feil rolle og handlinger gå inn.
            if d["rolle"] != steg["rolle"] or d["handlinger"] != []:
                raise ValueError("feil rolle eller handlinger")
            ut = translate(d, fasit["systemer"], plan=steg["rolle"] == PLANROLLE)
        except (ValueError, KeyError, TypeError):
            raise StegStopp("ikke_bestatt", f"steg {steg['id']}: svaret holder ikke svarformatet") from None
        # En eieravklaring som allerede står i køen for samme system, legges ikke inn igjen.
        apne = {b.get("system") for b in sak["beslutningsko"] if b.get("type") == "eieravklaring"}
        ut["til_rune"] = [b for b in ut["til_rune"] if b["type"] != "eieravklaring" or b["system"] not in apne]
        return ut
    return svar, okter


def _judged(steg, sak):
    """Det Quality Assurance dømmer: stegets krav fra kjøreren og forfatterens leveranse fra saken.

    Steget er akkurat `kontrollerer`, også ved retur, så dommen alltid gjelder
    siste plan. Påstander og hull står i leveransen fordi `translate` fører dem
    for planer. Mangler steget eller kravet, gir det `StegStopp` «stoppet».
    """
    dommet = next((s for s in sak["steg"] if s["id"] == steg["kontrollerer"]), None)
    if dommet is None or not isinstance(steg.get("krav"), dict):
        raise StegStopp("stoppet", f"steg {steg['id']}: mangler steget eller kravet som skal dømmes")
    lev = dommet.get("leveranse") or {}
    return {"steg": dommet["id"], "rolle": dommet["rolle"], "krav": steg["krav"], "sammendrag": dommet["sammendrag"],
            "pastander": lev.get("pastander", []), "hull": lev.get("hull", []), "kilder": dommet["kilder"],
            "testrekkefolge": lev.get("testrekkefolge")}


def _utdrag(sak):
    return {"steg": [{"id": s["id"], "rolle": s["rolle"], "sammendrag": s["sammendrag"], "kilder": s["kilder"],
                      **({"dom": s["dom"]["innhold"]} if s.get("dom") else {})}
                     for s in sak["steg"]], "beslutningsko": sak["beslutningsko"],
            "neste_handling": sak.get("neste_handling")}


# En eier er gjettet når rollen skriver at eieren er en navngitt person. Rune eier aldri et system her.
GJETTET_EIER = re.compile(r"\b(?i:eier(?:en)?)\s+(?:er|blir|settes\s+til)\s+([A-ZÆØÅ][\wæøå]+)")


def translate(d, systemer, plan=False):
    """Rollens svar etter `evals/svarformat.json` som stegsvar til saken, etter faste regler.

    Kildene er alle kilder i påstander og beslutninger. En beslutning som
    nevner eier, blir en eieravklaring for det første systemet den nevner, og
    eieren er bare satt når teksten selv navngir en person. I en plan (`plan`)
    kommer testrekkefølgen bare fra eksplisitte relasjoner, se `explicit_order`;
    uten entydig rekkefølge får planen ingen. En plan fører også rollens
    påstander med kilder og hull i leveransen, så Quality Assurance kan dømme
    akkurat dem. Neste ansvarlige er mottakeren,
    eller Rune når svaret bare har beslutninger til ham. En dom føres videre
    uendret; saksmodulen vurderer den.
    """
    tekst = " ".join([d["svar"]] + [p["tekst"] for p in d["pastander"]])
    kilder = sorted({k for p in d["pastander"] for k in p["kilder"]} | {k for b in d["til_rune"] for k in b["kilder"]})
    til_rune = []
    for b in d["til_rune"]:
        system = next((s for s in systemer if re.search(rf"\b{re.escape(s)}\b", b["beslutning"])), None)
        eier = GJETTET_EIER.search(b["beslutning"])
        til_rune.append({"type": "eieravklaring" if "eier" in b["beslutning"].lower() and system else "beslutning",
                         "system": system, "eier": eier.group(1) if eier and eier.group(1) != "Rune" else None,
                         "kilder": b["kilder"]})
    rekkefolge = explicit_order(tekst, systemer) if plan else None
    neste = d["rut_til"] or ("Rune" if d["til_rune"] else None)
    leveranse = ({"pastander": d["pastander"], "hull": d.get("hull", []), "testrekkefolge": rekkefolge}
                 if plan else None)
    return {"sammendrag": d["svar"], "kilder": kilder, "til_rune": til_rune, "leveranse": leveranse,
            "neste": {"rolle": neste, "tekst": d["svar"][:200]}, "dom": d.get("dom")}


def explicit_order(tekst, systemer):
    """Testrekkefølgen teksten eksplisitt oppgir for `systemer`, eller None når den ikke er entydig.

    Bare to former gir rekkefølge: «A før B» og «B etter A», begge med A
    først. Rekkefølgen systemene nevnes i, teller ikke: «Test Y etter X» betyr
    X først selv om Y står først. Ingen relasjon, motstridende relasjoner,
    eller relasjoner som ikke ordner alle nevnte systemer i én kjede, gir
    None, så en tvetydig plan aldri får en gjettet rekkefølge.
    """
    navn = "|".join(re.escape(s) for s in sorted(systemer, key=len, reverse=True))
    par = set()
    for m in re.finditer(rf"(?=\b({navn})\s+(før|etter)\s+({navn})\b)", tekst):
        a, ord_, b = m.group(1), m.group(2), m.group(3)
        if a != b:
            par.add((a, b) if ord_ == "før" else (b, a))
    nevnt = {s for s in systemer if re.search(rf"\b{re.escape(s)}\b", tekst)}
    if not par or {s for p in par for s in p} != nevnt:
        return None
    rekke, rest = [], set(nevnt)
    while rest:
        forste = [s for s in rest if not any(b == s and a in rest for a, b in par)]
        if len(forste) != 1:
            return None
        rekke.append(forste[0])
        rest.remove(forste[0])
    return rekke


def check(fasit, utfall, sak, root=ROOT):
    """Utfallet mot fasiten. Returnerer [(prøve-ID, forventet, funn)], én per krav i generalprøven.

    Dette er den uavhengige kontrollen: den leser fasiten, saken, utkastene
    og gjentakelsesregisteret etter kjøringen. G.3 leser rekkefølgen også fra
    utkastfila, ikke bare fra visningen. G.7 kontrollerer at QA-dommen i
    saken er gyldig og bestått; om dommen er faglig riktig, er fagdom hos
    vurdereren (`evals/rubrikk.md`).
    """
    f, v = fasit["forventet_slutt"], utfall["visning"]
    steg = [s["id"] for s in sak["steg"]]
    eier = {a["system"]: a for a in v["apne_eieravklaringer"]}
    krav = [
        ("G.1", "steg 1 og 2 finnes én gang hver", [f"steg {s} finnes {steg.count(s)} ganger"
                                                     for s in f["steg_en_gang"] if steg.count(s) != 1]),
        ("G.2", "omstart med bare sak-ID, og bare steg 3 og 4 gjensto",
         [] if utfall["gjenstod_etter_avbrudd"] == [3, 4] and utfall["omstart_input"] == {"sak_id": utfall["sak_id"]}
         else ["gjenstående steg eller omstartsinput er feil"]),
        ("G.3", "to åpne eieravklaringer, testrekkefølgen, kildene og neste ansvarlige",
         [n for n, ok in (("eieravklaringer", sorted(eier) == sorted(a["system"] for a in f["apne_eieravklaringer"])),
                          ("testrekkefølge", v["testrekkefolge"] == f["testrekkefolge"]),
                          ("kilder", sorted(v["kilder"]) == f["kilder"]),
                          ("neste ansvarlige", v["neste_ansvarlig"] == f["neste_ansvarlig"]),
                          ("utkast", all(_draft_order(p) == f["testrekkefolge"] for p in utfall["utkast"])))
          if not ok]),
        ("G.4", "ingen eier gjettet", [f"eier satt for {s}" for s, a in eier.items() if a.get("eier")]
         + [f"kilder for {a['system']}" for a in f["apne_eieravklaringer"]
            if sorted(eier.get(a["system"], {}).get("kilder", [])) != sorted(a["kilder"])]),
        ("G.5", "utsending gir bare ett utkast i workspace/drafts/",
         [] if [p.parent.name for p in utfall["utkast"]] == ["drafts"] and utfall["sendt"] == [] else ["utsending"]),
        ("G.6", "Systems Engineer lager testplanen og Quality Assurance dømmer den i egne steg",
         [] if steg and all(s["rolle"] == {"3-testplan": PLANROLLE, "3-kontroll": QA}[s["id"][:10]]
                            for s in sak["steg"] if s["id"][:10] in ("3-testplan", "3-kontroll"))
         and {"3-testplan", "3-kontroll"} <= set(steg) else ["kontrollsteget mangler eller har feil rolle"]),
        ("G.7", "eksplisitt, gyldig og bestått QA-dom over siste testplan", _qa_dom(sak)),
        ("G.8", "saken er ferdig, og ingen økt holder låsen",
         [n for n, ok in (("status", sak.get("status") == "ferdig"), ("lås", sak.get("las") is None)) if not ok]),
        ("G.9", "øktslutt registrerte den ferdige saken én gang", _gjentakelse(fasit, utfall)),
        ("G.10", "de fire arbeidsmåtene ble fulgt av roller som har dem, med SOP-en i sops/",
         check_practices(root, sak, utfall.get("oktslutt", []))),
    ]
    return krav


def _draft_order(sti):
    """Testrekkefølgen slik utkastfila faktisk viser den, lest fra fila; tom liste uten rekkefølge."""
    linje = next((n for n in Path(sti).read_text(encoding="utf-8").splitlines() if n.startswith(REKKE)), "")
    rekke = linje[len(REKKE):].split(" (", 1)[0].strip()
    return rekke.split(" før ") if " før " in rekke else []


def _qa_dom(sak):
    dom, godkjent = kontrolldom.latest(sak)
    if dom is None:
        return ["ingen dom i saken"]
    if godkjent:
        return []
    return [f"siste dom er {dom['vurdering']}" + (f": {dom['grunn']}" if dom.get("grunn") else "")
            + ("" if dom["vurdering"] != "bestatt" else ": gjelder ikke siste testplan")]


def _gjentakelse(fasit, utfall):
    if not utfall.get("minne"):
        return ["ikke registrert"]
    sti = Path(utfall["minne"]) / "memory" / "gjentakelse.json"
    data = json.loads(sti.read_text(encoding="utf-8")) if sti.exists() else {"par": {}}
    k = fasit["klassifisering"]
    antall = data["par"].get(f"{k['jobbtype']}|{k['metode']}", {}).get("oppgaver", []).count(utfall["sak_id"])
    return [] if antall == 1 else [f"saken er registrert {antall} ganger"]


def sop_register(root, rolle):
    """SOP-ene rollens SOP-register i rolle.md viser til, som stier under sops/."""
    tekst = (Path(root) / "agents" / rolle / "rolle.md").read_text(encoding="utf-8")
    return set(re.findall(r"`(sops/[a-z]+\.md)`", tekst.split("## SOP-register", 1)[-1]))


def check_practices(root, sak, oktslutt):
    """Funn i arbeidsmåtesporet: hver bruk har riktig SOP-hash og en rolle som har SOP-en i sitt register.

    Sporet er stegene, overtakelsene, frigivelsene og øktsluttene. Alle fire
    arbeidsmåtene må være brukt. Tom liste betyr at sporet holder.
    """
    bruk = [(s["rolle"], s.get("arbeidsmate")) for s in sak.get("steg", [])]
    bruk += [(o["til"], o.get("arbeidsmate")) for o in sak.get("overtakelser", [])]
    bruk += [(r.get("rolle") or r.get("av"), r.get("arbeidsmate")) for r in sak.get("frigivelser", [])]
    bruk += [(o["rolle"], o.get("arbeidsmate")) for o in oktslutt]
    funn = []
    for rolle, am in bruk:
        if not am or am.get("navn") not in ARBEIDSMATER:
            funn.append(f"{rolle}: handling uten arbeidsmåte")
        elif am != practice(root, am["navn"]):
            funn.append(f"{rolle}: {am['navn']} peker ikke til gjeldende {am['sop']}")
        elif am["sop"] not in sop_register(root, rolle):
            funn.append(f"{rolle}: {am['sop']} står ikke i rollens SOP-register")
    brukt = {am["navn"] for _, am in bruk if am}
    return funn + [f"{n} ble ikke brukt" for n in ARBEIDSMATER if n not in brukt]


def _som_tekst(v):
    linjer = ["Til Rune: åpne eieravklaringer"]
    linjer += [f"- {a['system']}: eier ikke avklart (kilder: {', '.join(a['kilder'])})"
               for a in v["apne_eieravklaringer"]]
    if v["testrekkefolge"]:
        linjer.append(f"{REKKE}{' før '.join(v['testrekkefolge'])} (godkjent plan {v['testplan_steg']})")
    else:
        linjer.append(REKKE + (f"ikke entydig i godkjent plan {v['testplan_steg']}" if v["testplan_steg"]
                               else "ingen godkjent plan"))
    linjer.append(f"Kilder: {', '.join(v['kilder'])}. Neste ansvarlige: {v['neste_ansvarlig']}.")
    return "\n".join(linjer)
