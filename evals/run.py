"""Kjøreren for prøvene. Tynn inngang: leser valg, kaller én modul, lagrer resultatet.

    python3 -B evals/run.py kontroller [--utvalg test_navn] [--ingen-lagring]
    python3 -B evals/run.py innganger --klient claude|codex [--ekte --modell ID --profil STI] [--ingen-lagring]
    python3 -B evals/run.py agenter --klient claude|codex --modell ID --profil STI [--ingen-lagring]
    python3 -B evals/run.py teamprove --klient claude --modell ID --profil STI [--ingen-lagring]
    python3 -B evals/run.py generalprove --klient claude --modell ID --profil STI [--ingen-lagring]
    python3 -B evals/run.py profil --klient claude|codex --profil STI
    python3 -B evals/run.py kpi

`kontroller` kjører de deterministiske prøvene i evals/checks/ uten modell.
`innganger` starter hver av de ni rollene med ekte rolleinngang: uten
`--ekte` mot vakten og svarstuben, uten modell, og vist som «Simulerte svar»;
med `--ekte` med abonnementet i innloggingsprofilen og festet modell, uten
fagdata. Det tidligere `--intervju` finnes ikke lenger og avvises av
argumenttolkningen før noen klient startes (docs/decisions/0012).
`agenter`, `teamprove` og `generalprove` går alltid den ekte veien, med
modell og autentisering festet i evals/kjoreplan.json og innloggingen i
profilen. Uten dem stopper alt før klienten startes.
`profil` lager innloggingsprofilen, viser kontrollen og innloggingsmetoden og
skriver kommandoen Rune selv kjører for å logge inn. `kpi` viser KPI-en.
Resultatet lagres i evals/results/. Kjøreren endrer ingen andre filer, bortsett
fra saker og utkast i det usporede workspace/. Avslutter med 0 bare når alt er bestått.
"""
import argparse
import datetime as dt
import functools
import json
import re
import shlex
import sys
import tempfile
import unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
for _sti in (ROOT / "scripts", ROOT / "evals", ROOT / "evals" / "checks"):
    sys.path.insert(0, str(_sti))

import resultater  # noqa: E402


class _Samler(unittest.TextTestResult):
    """Fører hvert prøveutfall som en resultatpost uten fritekst fra prøven."""

    def __init__(self, *a, run_id, kommando, **kw):
        super().__init__(*a, **kw)
        self.poster, self.run_id, self.kommando = [], run_id, kommando

    def _post(self, test, utfall, faktisk):
        forventet = (test.shortDescription() or test.id()).strip()
        self.poster.append(resultater.make_record(ROOT, self.run_id, self.kommando, "-", test.id(), 1, forventet,
                                                  faktisk, utfall))

    def addSuccess(self, test):
        super().addSuccess(test)
        self._post(test, "bestatt", "som forventet")

    def addFailure(self, test, err):
        super().addFailure(test, err)
        self._post(test, "ikke_bestatt", _kort(err))

    def addError(self, test, err):
        super().addError(test, err)
        utfall = "ikke_bestatt" if isinstance(err[1], AssertionError) else "feil"
        self._post(test, utfall, _kort(err))

    def addSkip(self, test, reason):
        super().addSkip(test, reason)
        self._post(test, "ikke_kjort", f"hoppet over: {reason}")

    def addSubTest(self, test, subtest, err):
        super().addSubTest(test, subtest, err)
        if err is not None:
            self._post(subtest, "ikke_bestatt", _kort(err))


# Linjer som navngir et brudd: fitness skriver BRØT og FITNESS: FAIL, Python avslutter med «XError: …».
_ARSAK = re.compile(r"\b(BRØT|FAIL|FEIL)\b|^\w*(Error|Exception)\b")


def _kort(err):
    """Feiltype og årsaken fra meldingen, renset for lokale stier, høyst 200 tegn.

    Har meldingen flere linjer, er første linje ikke nødvendigvis årsaken:
    `--enforce` skriver BEDRE før BRØT. Da føres påstanden fra første linje
    («1 != 0») og bare linjene som navngir et brudd (`_ARSAK`), skilt med « | ».
    Uten slike linjer føres første linje som før. Prøvene skriver aldri private
    verdier i meldinger. Stier byttes ut fordi de kan bære brukernavn og
    maskinoppsett, som ikke hører hjemme i en sporet fil.
    """
    linjer = [linje.strip() for linje in str(err[1]).splitlines() if linje.strip()]
    tekst = linjer[0] if linjer else ""
    if len(linjer) > 1:
        # unittest setter egen melding etter « : » på første linje, så resten av den linja kan også være årsak.
        pastand, skille, forste = tekst.partition(" : ")
        kandidater = [forste, *linjer[1:]] if skille else linjer
        arsaker = [linje for linje in kandidater if _ARSAK.search(linje)]
        if arsaker:
            tekst = (f"{pastand} : " if skille else "") + " | ".join(arsaker)
    return f"{err[0].__name__}: {_rens(tekst)}"[:200]


def _rens(tekst):
    tekst = tekst.replace(str(ROOT), "<repo>")
    for kjent in (tempfile.gettempdir(), str(Path(tempfile.gettempdir()).resolve()), str(Path.home())):
        tekst = tekst.replace(kjent, "<lokal>")
    return re.sub(r"(/private)?/(var|tmp|Users|home)/[^\s'\":]+", "<lokal sti>", tekst)


def kontroller(utvalg, lagre):
    run_id = _run_id("kontroller")
    kommando = "python3 -B evals/run.py kontroller" + (f" --utvalg {utvalg}" if utvalg else "")
    laster = unittest.TestLoader()
    pakke = laster.discover(str(ROOT / "evals" / "checks"), pattern=f"{utvalg or 'test_*'}.py",
                            top_level_dir=str(ROOT / "evals" / "checks"))
    kjorer = unittest.TextTestRunner(stream=sys.stderr, verbosity=1,
                                     resultclass=lambda *a, **kw: _Samler(*a, run_id=run_id, kommando=kommando, **kw))
    poster = kjorer.run(pakke).poster
    return run_id, poster


def _plan(klient):
    return json.loads((ROOT / "evals" / "kjoreplan.json").read_text(encoding="utf-8"))[klient]


def _stoppet(run_id, kommando, prover, stopp):
    grunn = "stoppet før klienten ble startet: " + "; ".join(stopp)
    return [resultater.make_record(ROOT, run_id, kommando, rolle, pid, 1, forventet, grunn, "stoppet")
            for rolle, pid, forventet in prover]


# Merket på svarstubveien i terminalen (docs/decisions/0012), så en simulert oppstart aldri leses som modellsvar.
SIMULERT = "Simulerte svar: lokal svarstub, ingen modellkontakt, ingen fagdata. Teller aldri i KPI-en."


def innganger(valg):
    import agentkjoring
    import registry
    run_id = _run_id(f"innganger-{valg.klient}")
    roller = registry.load_register(ROOT)
    if not valg.ekte:
        print(SIMULERT)
        with tempfile.TemporaryDirectory(prefix="lbs-ren-profil-") as profil:
            return run_id, agentkjoring.run_startups(ROOT, valg.klient, roller, profil, run_id=run_id)
    ekte, stopp = agentkjoring.preflight(ROOT, valg.klient, _plan(valg.klient), valg.modell, valg.profil)
    if ekte is None:
        kommando = f"python3 -B evals/run.py innganger --klient {valg.klient} --ekte"
        return run_id, _stoppet(run_id, kommando, [(r.slug, "oppstart", "rolleinngang kalt") for r in roller], stopp)
    return run_id, agentkjoring.run_startups(ROOT, valg.klient, roller, ekte["okter"], modell=valg.modell,
                                             run_id=run_id, ekte=ekte, innsats=_plan(valg.klient)["innsats"])


def agenter(valg):
    import agentkjoring
    prover = json.loads((ROOT / "evals" / "fasit" / "agentprover.json").read_text(encoding="utf-8"))["prover"]
    run_id = _run_id(f"agenter-{valg.klient}")
    return run_id, agentkjoring.run_agent_trials(ROOT, valg.klient, _plan(valg.klient), prover, ROOT / "workspace",
                                                 run_id=run_id, modell=valg.modell, innlogging=valg.profil)


def teamprove(valg):
    import teamprove as tp
    fasit = json.loads((ROOT / "evals" / "fasit" / "teamprove5.json").read_text(encoding="utf-8"))
    run_id = _run_id(f"teamprove5-{valg.klient}")
    return run_id, tp.run(ROOT, valg.klient, _plan(valg.klient), fasit, ROOT / "workspace", run_id=run_id,
                          modell=valg.modell, innlogging=valg.profil)


def generalprove(valg):
    """Generalprøven med rolleøkter i klienten. Saken ligger i workspace/generalprove/<kjøring>/."""
    import agentkjoring
    import cases
    import generalprove as gp
    import registry
    fasit = json.loads((ROOT / "evals" / "fasit" / "generalprove.json").read_text(encoding="utf-8"))
    run_id, plan = _run_id(f"generalprove-{valg.klient}"), _plan(valg.klient)
    kommando = f"python3 -B evals/run.py generalprove --klient {valg.klient}"
    prover = [(gp.COS, pid, forventet) for pid, forventet, _ in gp.check(fasit, _tom_utfall(), {"steg": []})]
    ekte, stopp = agentkjoring.preflight(ROOT, valg.klient, plan, valg.modell, valg.profil)
    if ekte is None:
        return run_id, _stoppet(run_id, kommando, prover, stopp)
    session = functools.partial(agentkjoring.SESSIONS[valg.klient], ekte=ekte, innsats=plan["innsats"])
    versjoner = {r.slug: r.version for r in registry.load_register(ROOT)}
    svar, okter = gp.model_responder(ROOT, session, versjoner, plan["modell"], fasit, ekte["okter"])
    ws = ROOT / "workspace" / "generalprove" / run_id
    try:
        # Hver kjøring er en egen oppgave; øktslutten registrerer i det felles private minnet i workspace/.
        utfall = gp.run(ws, fasit, svar, request_key=f"generalprove/{run_id}", minne=ROOT / "workspace")
        krav = [(pid, forv, funn) for pid, forv, funn in gp.check(fasit, utfall, cases.show(ws, utfall["sak_id"]))]
        poster = [resultater.make_record(ROOT, run_id, kommando, gp.COS, pid, 1, forv, "; ".join(funn) or
                                         "som forventet", "ikke_bestatt" if funn else "bestatt")
                  for pid, forv, funn in krav]
    except gp.StegStopp as stopp_:
        poster = [resultater.make_record(ROOT, run_id, kommando, rolle, pid, 1, forv, str(stopp_), stopp_.utfall)
                  for rolle, pid, forv in prover]
    okt = next((o for o in reversed(okter)), None) or agentkjoring.Okt(valg.klient, gp.COS)
    okt.modell = okt.modell if all(o.modell for o in okter) else None
    return run_id, [agentkjoring.model_post(p, okt, plan, valg.klient) for p in poster]


def _tom_utfall():
    return {"visning": {"apne_eieravklaringer": [], "testrekkefolge": [], "kilder": [], "neste_ansvarlig": None},
            "gjenstod_etter_avbrudd": [], "omstart_input": {}, "sak_id": None, "utkast": [], "sendt": []}


def profil(valg):
    """Lager og kontrollerer innloggingsprofilen og viser innloggingsmetoden. Logger aldri inn selv."""
    import isolasjon
    stier, funn = isolasjon.login_profile(valg.profil, ROOT)
    for f in funn:
        print(f"profil: {f}")
    if stier is None:
        return 1
    env = isolasjon.real_env(valg.klient, stier)
    kprofil = isolasjon.load_client_profile(valg.klient, isolasjon.client_version(valg.klient, env))
    status = isolasjon.auth_status(valg.klient, env, kprofil)
    print(f"innlogging: {status['metode']}" + "".join(f"; {f}" for f in status["funn"]))
    if status["metode"] == "ingen":
        cmd = ("claude auth login --claudeai" if valg.klient == "claude" else "codex login")
        miljo = " ".join(f"{k}={shlex.quote(v)}" for k, v in env.items() if k != "PATH")
        print(f"Logg inn selv i denne profilen (kjøreren gjør det aldri):\n  env {miljo} {cmd}")
    return 0 if not funn and not status["funn"] else 1


def kpi(_valg):
    prover = json.loads((ROOT / "evals" / "fasit" / "agentprover.json").read_text(encoding="utf-8"))["prover"]
    k = resultater.agent_kpi(ROOT / "evals" / "results", [p["id"] for p in prover])
    print(f"agentprover_bestatt: {k['verdi']} av {k['av']} (kjøring: {k['kjoring'] or 'ingen gyldig'})")
    for a in k["avvist"]:
        print(f"  avvist {a['kjoring']}: {a['grunn']}")
    return 0


def _run_id(navn):
    return dt.datetime.now(dt.timezone.utc).strftime("%Y%m%dT%H%M%SZ") + f"-{navn}"


def main(argv=None):
    p = argparse.ArgumentParser(description="Kjører prøvene og lagrer rensede resultater.")
    sub = p.add_subparsers(dest="modus", required=True)
    k = sub.add_parser("kontroller")
    k.add_argument("--utvalg")
    k.add_argument("--ingen-lagring", action="store_true")
    for navn in ("innganger", "agenter", "teamprove", "generalprove"):
        a = sub.add_parser(navn)
        a.add_argument("--klient", choices=("claude", "codex") if navn in ("innganger", "agenter") else ("claude",),
                       required=True)
        a.add_argument("--modell", help="festet modell-ID; må være lik kjøreplanen")
        a.add_argument("--profil", help="innloggingsprofilen utenfor repoet")
        a.add_argument("--ingen-lagring", action="store_true")
        if navn == "innganger":
            a.add_argument("--ekte", action="store_true", help="abonnementet i profilen i stedet for svarstuben")
    a = sub.add_parser("profil")
    a.add_argument("--klient", choices=("claude", "codex"), required=True)
    a.add_argument("--profil", required=True)
    sub.add_parser("kpi")
    valg = p.parse_args(argv)
    if valg.modus in ("profil", "kpi"):
        return {"profil": profil, "kpi": kpi}[valg.modus](valg)
    if valg.modus == "kontroller":
        run_id, poster = kontroller(valg.utvalg, not valg.ingen_lagring)
    else:
        run_id, poster = {"innganger": innganger, "agenter": agenter, "teamprove": teamprove,
                          "generalprove": generalprove}[valg.modus](valg)
    teller = resultater.summary(poster)
    for post in poster:
        if post["utfall"] != "bestatt":
            print(f"{post['utfall']}: {post['prove']} — {post['faktisk']}")
    merke = " (Simulerte svar, ingen modellkontakt)" if valg.modus == "innganger" and not valg.ekte else ""
    print(f"KJØRING {run_id}{merke}: " + ", ".join(f"{k} {v}" for k, v in teller.items()))
    if not valg.ingen_lagring:
        print(f"Lagret: {resultater.write_run(ROOT, run_id, poster).relative_to(ROOT)}")
    return 0 if poster and teller["bestatt"] == len(poster) else 1


if __name__ == "__main__":
    sys.exit(main())
