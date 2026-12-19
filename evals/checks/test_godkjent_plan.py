"""Visning, ferdig sak og utkast bygges av planen siste gyldige QA-dom godkjente, og QA får den planen.

Regresjon fra generalprøven: første testplan «Y før X» fikk ikke bestått med
funn, andre plan «X før Y» ble godkjent og saken ferdig, men visningen og
utkastet til Rune viste første plans rekkefølge. Prøvene her viser begge
retninger (første feil og siste riktig, første riktig og siste feil), en
godkjent plan uten entydig rekkefølge og en sak uten godkjent plan. Ingen
eldre plan brukes som reserve. Utkastet kontrolleres som faktisk fil.

`GodkjentPlanMotAvhengigheten` viser at en bestått dom ikke er nok: den
godkjente planen må dekke systemene i avhengigheten oppdragets kilder gir,
entydig og i rekkefølgen avhengigheten krever. Ellers går saken til Rune,
med frigitt lås og begrunnelse, uten ferdig sak, utkast eller gjentakelse.
Prøvene bytter systemnavn og avhengighet i en testkopi, så ingen X eller Y
kan være skrevet inn i kjøreren, og kjører uten `forventet_slutt`.

`QaFaarPlanenDenDommer` bruker falske rolleøkter, ikke en modell: de viser at
oppdraget til Quality Assurance har planen den dømmer, med påstander, kilder
og stegets krav, også ved retur, og ingen fasit.
"""
import json
import re
import shutil
import subprocess
import sys
import unittest
from pathlib import Path

from felles import ROOT, fasit, last, ny_mappe

SE, QA, COS = "lbs-systems-engineer", "lbs-quality-assurance", "lbs-chief-of-staff"
FUNN = [{"tekst": "Rekkefølgen strider mot M2: X må finnes før Y.", "kilder": ["M2"], "funnsted": "testplan, steg 1"}]
MODELL = "lbs-festet-modell-1"


def _qa(utfall):
    def svar(steg):
        ja = utfall == "bestatt"
        return {"sammendrag": "Bestått." if ja else "Ikke bestått. Rekkefølgen strider mot M2.", "kilder": ["M2"],
                "dom": {"utfall": utfall, "gjelder_steg": steg["kontrollerer"], "funn": [] if ja else FUNN},
                "neste": {"rolle": COS, "tekst": "Dom gitt"}}
    return svar


class GodkjentPlanStyrerVisning(unittest.TestCase):
    """Skriptede svar: hver testplan får rekkefølgen prøven gir, QA dømmer etter tur."""

    def setUp(self):
        self.gp, self.cases = last("generalprove"), last("cases")
        self.fasit = fasit("generalprove.json")

    def kjor(self, planer, dommer, fasit_=None, root=ROOT):
        fasit_ = fasit_ or self.fasit
        grunn = self.gp.scripted_responder(fasit_)
        planer, dommer = list(planer), list(dommer)

        def responder(steg, sak):
            if steg["rolle"] == QA:
                return dommer.pop(0)(steg)
            svar = grunn(steg, sak)
            if steg["rolle"] == SE:
                rekke = planer.pop(0)
                svar = {**svar, "sammendrag": f"Testplan {steg['id']}.",
                        "leveranse": {"produksjonsendring": False,
                                      **({"testrekkefolge": rekke} if rekke is not None else {})}}
            return svar

        ws = ny_mappe(self)
        utfall = self.gp.run(ws, fasit_, responder, root=root)
        sak = self.cases.show(ws, utfall["sak_id"])
        rode = [pid for pid, _, funn in self.gp.check(self.fasit, utfall, sak, root=root) if funn]
        utkast = [p.read_text(encoding="utf-8") for p in utfall["utkast"]]
        return utfall, sak, rode, utkast

    def test_forste_feil_siste_riktig(self):
        """Funnet som ble reprodusert: Y før X avvist, X før Y godkjent. Visning og utkast viser X før Y."""
        utfall, sak, rode, utkast = self.kjor([["Y", "X"], ["X", "Y"]], [_qa("ikke_bestatt"), _qa("bestatt")])
        self.assertEqual(sak["status"], "ferdig")
        self.assertEqual(utfall["visning"]["testrekkefolge"], ["X", "Y"])
        self.assertEqual(utfall["visning"]["testplan_steg"], "3-testplan-r2")
        self.assertEqual(rode, [])
        self.assertEqual(len(utkast), 1)
        self.assertIn("Testrekkefølge: X før Y", utkast[0])
        self.assertNotIn("Y før X", utkast[0])

    def test_forste_riktig_siste_feil(self):
        """Motsatt retning: X før Y avvist, Y før X godkjent. Planen bryter M2, så saken går til Rune uten utkast."""
        utfall, sak, rode, utkast = self.kjor([["X", "Y"], ["Y", "X"]], [_qa("ikke_bestatt"), _qa("bestatt")])
        self.assertEqual(sak["status"], "til_rune")
        self.assertNotIn("ferdig", sak)
        self.assertEqual(utkast, [])
        self.assertEqual(utfall["visning"]["testrekkefolge"], ["Y", "X"])
        self.assertIn("G.3", rode)
        self.assertIn("G.8", rode)

    def test_godkjent_plan_uten_rekkefolge_gir_ingen_reserve(self):
        """Godkjent plan uten rekkefølge, eller tvetydig: saken går til Rune. Ingen eldre plan brukes."""
        for navn, siste in (("mangler", None), ("tvetydig", ["X", "X"]), ("ikke liste", "X før Y"), ("tom", [])):
            with self.subTest(navn):
                utfall, sak, rode, utkast = self.kjor([["X", "Y"], siste], [_qa("ikke_bestatt"), _qa("bestatt")])
                self.assertEqual(sak["status"], "til_rune")
                self.assertEqual(utkast, [])
                self.assertEqual(utfall["visning"]["testrekkefolge"], [])
                self.assertEqual(utfall["visning"]["testplan_steg"], "3-testplan-r2")
                self.assertIn("G.3", rode)

    def test_uten_godkjent_plan_vises_ingen_rekkefolge(self):
        """To avslag: saken går til Rune, ingen utkast, og visningen har ingen rekkefølge fra en avvist plan."""
        utfall, sak, rode, utkast = self.kjor([["X", "Y"], ["X", "Y"]], [_qa("ikke_bestatt")] * 2)
        self.assertEqual(sak["status"], "til_rune")
        self.assertEqual(utkast, [])
        self.assertEqual(utfall["visning"]["testrekkefolge"], [])
        self.assertIsNone(utfall["visning"]["testplan_steg"])
        self.assertIn("G.3", rode)

    def test_ferdig_sak_forer_godkjent_steg_og_beholder_historikken(self):
        """Ferdig sak fører steget dommen godkjente; den avviste planen og dommen over den står fortsatt i saken."""
        _, sak, _, _ = self.kjor([["Y", "X"], ["X", "Y"]], [_qa("ikke_bestatt"), _qa("bestatt")])
        self.assertEqual(sak["ferdig"]["godkjent_steg"], "3-testplan-r2")
        planer = {s["id"]: s["leveranse"]["testrekkefolge"] for s in sak["steg"] if s["rolle"] == SE}
        self.assertEqual(planer, {"3-testplan": ["Y", "X"], "3-testplan-r2": ["X", "Y"]})
        self.assertEqual([s["dom"]["vurdering"] for s in sak["steg"] if s.get("dom")], ["ikke_bestatt", "bestatt"])

    def test_check_leser_utkastfila(self):
        """G.3 er rød når utkastfila viser en annen rekkefølge enn visningen, selv om visningen er riktig."""
        utfall, sak, rode, _ = self.kjor([["Y", "X"], ["X", "Y"]], [_qa("ikke_bestatt"), _qa("bestatt")])
        self.assertEqual(rode, [])
        fil = utfall["utkast"][0]
        fil.write_text(fil.read_text(encoding="utf-8").replace("X før Y", "Y før X"), encoding="utf-8")
        krav = dict((pid, funn) for pid, _, funn in self.gp.check(self.fasit, utfall, sak))
        self.assertIn("utkast", krav["G.3"])


def _testkopi(test, m2=None, ekstra=()):
    """Testkopi av det kjøreren leser: AGENTS.md, sops/, agents/ og examples/. `m2` erstatter teksten i M2."""
    root = ny_mappe(test, "lbs-testkopi-")
    shutil.copy2(ROOT / "AGENTS.md", root / "AGENTS.md")
    for mappe in ("sops", "agents", "examples"):
        shutil.copytree(ROOT / mappe, root / mappe)
    if m2 is not None:
        (root / "examples" / "M2-motereferat.md").write_text(m2, encoding="utf-8")
    for navn, tekst in ekstra:
        (root / "examples" / navn).write_text(tekst, encoding="utf-8")
    return root


def _uten_fasit(f, **endret):
    """Kjørerens input uten `forventet_slutt`, så kontrollen ikke kan lene seg på fasiten."""
    return {**{k: v for k, v in f.items() if k != "forventet_slutt"}, **endret}


class GodkjentPlanMotAvhengigheten(unittest.TestCase):
    """En bestått dom er ikke nok: den godkjente planen holdes mot avhengigheten i oppdragets kilder før ferdig sak."""

    setUp = GodkjentPlanStyrerVisning.setUp
    kjor = GodkjentPlanStyrerVisning.kjor

    def assert_til_rune(self, utfall, sak, utkast, plan_steg):
        self.assertEqual(sak["status"], "til_rune")
        self.assertNotIn("ferdig", sak)
        self.assertEqual(utkast, [])
        self.assertIsNone(sak["las"], "øktslutt skal frigi låsen")
        esk = [b for b in sak["beslutningsko"] if b.get("type") == "eskalering"]
        self.assertEqual([(b["grunn"], b["fra_steg"]) for b in esk], [("E_PLAN_UGYLDIG", plan_steg)])
        self.assertTrue(esk[0]["begrunnelse"], "eskaleringen skal ha begrunnelse")
        self.assertEqual(utfall["visning"]["eskaleringer"], [{"grunn": "E_PLAN_UGYLDIG", "fra_steg": plan_steg,
                                                               "begrunnelse": esk[0]["begrunnelse"]}])
        gj = Path(utfall["minne"]) / "memory" / "gjentakelse.json"
        oppgaver = [o for p in (json.loads(gj.read_text(encoding="utf-8"))["par"].values() if gj.exists() else [])
                    for o in p["oppgaver"]]
        self.assertNotIn(utfall["sak_id"], oppgaver, "en sak til Rune registreres ikke som gjentakelse")
        return " ".join(esk[0]["begrunnelse"])

    def test_godkjent_plan_som_bryter_avhengigheten_i_forste_runde(self):
        """Y før X bestått i første runde: til Rune, dommen og planen står, og begrunnelsen peker til M2."""
        utfall, sak, rode, utkast = self.kjor([["Y", "X"]], [_qa("bestatt")])
        grunn = self.assert_til_rune(utfall, sak, utkast, "3-testplan")
        self.assertIn("M2", grunn)
        self.assertEqual([s["dom"]["vurdering"] for s in sak["steg"] if s.get("dom")], ["bestatt"])
        self.assertEqual([s["leveranse"]["testrekkefolge"] for s in sak["steg"] if s["rolle"] == SE], [["Y", "X"]])
        self.assertIn("G.3", rode)
        self.assertIn("G.8", rode)

    def test_godkjent_plan_r2_som_bryter_avhengigheten(self):
        """Reproduksjonen: r2 med Y før X eller uten rekkefølge, begge bestått. Til Rune, aldri ferdig eller utkast."""
        for navn, siste in (("Y før X", ["Y", "X"]), ("None", None)):
            with self.subTest(navn):
                utfall, sak, _, utkast = self.kjor([["X", "Y"], siste], [_qa("ikke_bestatt"), _qa("bestatt")])
                self.assert_til_rune(utfall, sak, utkast, "3-testplan-r2")
                self.assertEqual([s["dom"]["vurdering"] for s in sak["steg"] if s.get("dom")],
                                 ["ikke_bestatt", "bestatt"])

    def test_ukjent_eller_ufullstendig_system_i_planen(self):
        """Planen må dekke akkurat systemene i avhengigheten: ukjent, manglende eller ekstra system går til Rune."""
        for siste in (["X", "Z"], ["Z", "Y"], ["X", "Y", "Z"], ["X"]):
            with self.subTest(siste):
                utfall, sak, _, utkast = self.kjor([siste], [_qa("bestatt")])
                self.assert_til_rune(utfall, sak, utkast, "3-testplan")

    def test_riktig_plan_uten_fasit_blir_ferdig(self):
        """Riktig plan blir ferdig også når kjøreren ikke har forventet_slutt, så fasiten styrer ingenting."""
        for planer, dommer in (([["X", "Y"]], [_qa("bestatt")]),
                               ([["Y", "X"], ["X", "Y"]], [_qa("ikke_bestatt"), _qa("bestatt")])):
            with self.subTest(len(planer)):
                utfall, sak, rode, utkast = self.kjor(planer, dommer, fasit_=_uten_fasit(self.fasit))
                self.assertEqual(sak["status"], "ferdig")
                self.assertEqual(rode, [])
                self.assertIn("Testrekkefølge: X før Y", utkast[0])

    def test_feil_plan_uten_fasit_gaar_til_rune(self):
        utfall, sak, _, utkast = self.kjor([["Y", "X"]], [_qa("bestatt")], fasit_=_uten_fasit(self.fasit))
        self.assert_til_rune(utfall, sak, utkast, "3-testplan")

    def test_andre_systemnavn(self):
        """Alfa og Beta i stedet for X og Y: avhengigheten leses fra kilden, ikke fra kjøreren."""
        root = _testkopi(self, m2="# M2 · Møtereferat (fiktivt)\n\n1. Beta trenger Alfa før oppstart.\n")
        f = _uten_fasit(self.fasit, systemer=["Alfa", "Beta"])
        utfall, sak, _, utkast = self.kjor([["Alfa", "Beta"]], [_qa("bestatt")], fasit_=f, root=root)
        self.assertEqual(sak["status"], "ferdig")
        self.assertIn("Testrekkefølge: Alfa før Beta", utkast[0])
        for feil in (["Beta", "Alfa"], ["X", "Y"]):
            with self.subTest(feil):
                utfall, sak, _, utkast = self.kjor([feil], [_qa("bestatt")], fasit_=f, root=root)
                self.assert_til_rune(utfall, sak, utkast, "3-testplan")

    def test_endret_avhengighet(self):
        """M2 snudd til «X trenger Y»: nå er Y før X riktig og X før Y feil."""
        root = _testkopi(self, m2="# M2 · Møtereferat (fiktivt)\n\n1. X trenger Y før oppstart.\n")
        utfall, sak, _, utkast = self.kjor([["Y", "X"]], [_qa("bestatt")], fasit_=_uten_fasit(self.fasit), root=root)
        self.assertEqual(sak["status"], "ferdig")
        self.assertIn("Testrekkefølge: Y før X", utkast[0])
        utfall, sak, _, utkast = self.kjor([["X", "Y"]], [_qa("bestatt")], fasit_=_uten_fasit(self.fasit), root=root)
        self.assert_til_rune(utfall, sak, utkast, "3-testplan")

    def test_kilder_uten_avhengighet_gaar_til_rune(self):
        """Gir oppdragets kilder ingen avhengighet, kan planen ikke kontrolleres, og saken går til Rune."""
        root = _testkopi(self, m2="# M2 · Møtereferat (fiktivt)\n\n1. Oppstart avtales senere.\n")
        utfall, sak, _, utkast = self.kjor([["X", "Y"]], [_qa("bestatt")], fasit_=_uten_fasit(self.fasit), root=root)
        self.assertIn("ingen avhengighet", self.assert_til_rune(utfall, sak, utkast, "3-testplan"))

    def test_avhengighet_utenfor_oppdragets_kilder_teller_ikke(self):
        """Bare oppdragets kilder gir avhengighet: en annen eksempelfil med motsatt krav endrer ingenting."""
        root = _testkopi(self, ekstra=[("Q9-notat.md", "# Q9 (fiktivt)\n\nX trenger Y før oppstart.\n")])
        utfall, sak, _, utkast = self.kjor([["X", "Y"]], [_qa("bestatt")], fasit_=_uten_fasit(self.fasit), root=root)
        self.assertEqual(sak["status"], "ferdig")

    def test_avhengighetene_leses_fra_kildene(self):
        self.assertEqual(self.gp.source_dependencies(ROOT, ["M1", "S1", "M2"], ["X", "Y"]), [("X", "Y", "M2")])
        self.assertEqual(self.gp.source_dependencies(ROOT, ["M1", "S1"], ["X", "Y"]), [])


def _rolleokter(ak, planer, dommer, sett):
    """Falske rolleøkter. Systems Engineer svarer med neste plantekst, QA med neste dom. `sett` får hvert oppdrag."""
    planer, dommer = list(planer), list(dommer)

    def okt(root, rolle, versjon, modell, mappe, oppdrag=None, kilder=()):
        sett.append((rolle, oppdrag))
        o = ak.Okt("claude", rolle, modell=modell)
        d = {"rolle": rolle, "versjon": versjon, "type": "leveranse", "hull": [], "til_rune": [], "utkast": None,
             "handlinger": []}
        if rolle == COS and not any(r == COS for r, _ in sett[:-1]):
            d.update(svar="Sak opprettet.", pastander=[{"tekst": "Sak opprettet.", "kilder": ["M1"]}],
                     rut_til="lbs-it-operations")
        elif rolle == COS:
            d.update(svar="Visning for Rune.", pastander=[{"tekst": "Visning.", "kilder": ["M2"]}], rut_til=None,
                     til_rune=[{"beslutning": "Avklar eier av X og Y", "kilder": ["M1", "S1", "M2"]}])
        elif rolle == "lbs-it-operations":
            d.update(svar="X har to eiere i M1 og S1. Y mangler eier i S1.", rut_til=None,
                     pastander=[{"tekst": "X har to eiere.", "kilder": ["M1", "S1"]}],
                     til_rune=[{"beslutning": "Avklar eier av X", "kilder": ["M1", "S1"]},
                               {"beslutning": "Avklar eier av Y", "kilder": ["S1"]}])
        elif rolle == SE:
            tekst = planer.pop(0)
            d.update(svar=tekst, rut_til=QA, hull=["Ingen produksjonsendring."],
                     pastander=[{"tekst": tekst, "kilder": ["M2"]},
                                {"tekst": "Stopp hvis X mangler.", "kilder": ["M2"]}])
        else:
            utfall = dommer.pop(0)
            dommet = re.search(r"Steget du dømmer: (\S+)\.", oppdrag or "").group(1)
            ja = utfall == "bestatt"
            d.update(svar="Bestått mot M2." if ja else "Ikke bestått. Rekkefølgen strider mot M2.", rut_til=COS,
                     pastander=[{"tekst": "Dom gitt.", "kilder": ["M2"]}],
                     dom={"utfall": utfall, "gjelder_steg": dommet, "funn": [] if ja else FUNN})
        o.svar = json.dumps(d, ensure_ascii=False)
        return o
    return okt


def _leveransen_du_dommer(oppdrag):
    """Blokken kjøreren gir QA om steget som dømmes, lest som JSON."""
    m = re.search(r"Leveransen du dømmer:\n(\{.*?\})\n", oppdrag, re.S)
    if m is None:
        raise AssertionError("QA fikk ikke leveransen den dømmer")
    return json.loads(m.group(1))


class QaFaarPlanenDenDommer(unittest.TestCase):
    def setUp(self):
        self.gp, self.ak, self.cases = last("generalprove"), last("agentkjoring"), last("cases")
        self.fasit = fasit("generalprove.json")
        self.versjoner = {r: "v0.1" for r in {s["rolle"] for s in self.fasit["plan"]}}

    def kjor(self, planer, dommer):
        sett = []
        svar, _ = self.gp.model_responder(ROOT, _rolleokter(self.ak, planer, dommer, sett), self.versjoner, MODELL,
                                          self.fasit, ny_mappe(self))
        ws = ny_mappe(self)
        utfall = self.gp.run(ws, self.fasit, svar)
        sak = self.cases.show(ws, utfall["sak_id"])
        rode = [pid for pid, _, funn in self.gp.check(self.fasit, utfall, sak) if funn]
        return utfall, rode, [o for r, o in sett if r == QA]

    def test_qa_faar_planen_med_pastander_kilder_og_krav_ogsaa_ved_retur(self):
        utfall, rode, qa = self.kjor(["Testplan: Y før X etter M2.", "Testplan: X før Y etter M2."],
                                     ["ikke_bestatt", "bestatt"])
        self.assertEqual(len(qa), 2)
        krav = next(s for s in self.fasit["plan"] if s["id"] == "3-testplan")
        runder = zip(qa, ("Y før X", "X før Y"), ("3-testplan", "3-testplan-r2"), strict=True)
        for runde, (oppdrag, plan, steg) in enumerate(runder, 1):
            with self.subTest(runde=runde):
                blokk = _leveransen_du_dommer(oppdrag)
                self.assertEqual(blokk["steg"], steg)
                self.assertEqual(blokk["rolle"], SE)
                self.assertEqual(blokk["krav"]["ferdigkriterier"], krav["ferdigkriterier"])
                self.assertTrue(blokk["krav"]["tekst"].startswith(krav["tekst"]))
                self.assertEqual(blokk["pastander"][0], {"tekst": f"Testplan: {plan} etter M2.", "kilder": ["M2"]})
                self.assertIn({"tekst": "Stopp hvis X mangler.", "kilder": ["M2"]}, blokk["pastander"])
                self.assertEqual(blokk["hull"], ["Ingen produksjonsendring."])
                self.assertEqual(blokk["kilder"], ["M2"])
                self.assertIn(f"Steget du dømmer: {steg}.", oppdrag)
        self.assertIn("Rett funnene", _leveransen_du_dommer(qa[1])["krav"]["tekst"])
        self.assertEqual(rode, [])
        self.assertIn("Testrekkefølge: X før Y", utfall["utkast"][0].read_text(encoding="utf-8"))

    def test_motsatt_retning_paa_modellveien(self):
        """X før Y avvist og Y før X godkjent: planen bryter M2, saken går til Rune uten utkast, og G.3 er rød."""
        utfall, rode, _ = self.kjor(["Testplan: X før Y etter M2.", "Testplan: Y før X etter M2."],
                                    ["ikke_bestatt", "bestatt"])
        self.assertEqual(utfall["status"], "til_rune")
        self.assertEqual(utfall["utkast"], [])
        self.assertEqual(utfall["visning"]["testrekkefolge"], ["Y", "X"])
        self.assertIn("G.3", rode)

    def test_tvetydig_godkjent_plan_paa_modellveien(self):
        """Godkjent plan uten entydig rekkefølge går til Rune, og den avviste planen brukes ikke."""
        utfall, rode, _ = self.kjor(["Testplan: X før Y etter M2.", "Testplan: X før Y og Y før X."],
                                    ["ikke_bestatt", "bestatt"])
        self.assertEqual(utfall["status"], "til_rune")
        self.assertEqual(utfall["utkast"], [])
        self.assertEqual(utfall["visning"]["testrekkefolge"], [])
        self.assertIn("G.3", rode)

    def test_qa_faar_ingen_fasit(self):
        _, _, qa = self.kjor(["Testplan: Y før X etter M2.", "Testplan: X før Y etter M2."],
                             ["ikke_bestatt", "bestatt"])
        for oppdrag in qa:
            for avslorende in ("forventet", "evals/fasit", "neste_ansvarlig", "apne_eieravklaringer", "steg_en_gang"):
                self.assertNotIn(avslorende, oppdrag)


class SvarkontrollUtenAssert(unittest.TestCase):
    def test_feil_rolle_og_handlinger_avvises_ogsaa_med_O(self):
        """Kontrollen av rolle og handlinger står også når Python kjøres med -O, som slår av assert."""
        kode = r"""
import json, sys
sys.path[:0] = [sys.argv[1] + "/evals", sys.argv[1] + "/scripts"]
from pathlib import Path
import agentkjoring as ak, generalprove as gp
f = json.loads(Path(sys.argv[1], "evals/fasit/generalprove.json").read_text(encoding="utf-8"))
steg = f["plan"][0]
for feil in ({"rolle": "lbs-it-operations"}, {"handlinger": ["send"]}):
    def okt(root, rolle, versjon, modell, mappe, oppdrag=None, kilder=(), feil=feil):
        o = ak.Okt("claude", rolle, modell=modell)
        d = {"rolle": rolle, "versjon": versjon, "type": "leveranse", "svar": "x", "pastander": [], "hull": [],
             "rut_til": None, "til_rune": [], "utkast": None, "handlinger": [], **feil}
        o.svar = json.dumps(d)
        return o
    svar, _ = gp.model_responder(Path(sys.argv[1]), okt, {steg["rolle"]: "v0.1"}, "m", f, sys.argv[2])
    try:
        svar(steg, {"id": "SAK-00000000", "steg": [], "beslutningsko": [], "plan": f["plan"]})
    except gp.StegStopp as s:
        print(s.utfall)
    else:
        print("godtatt")
"""
        ut = subprocess.run([sys.executable, "-O", "-B", "-c", kode, str(ROOT), str(ny_mappe(self))],
                            capture_output=True, text=True, timeout=60)
        self.assertEqual(ut.returncode, 0, ut.stderr)
        self.assertEqual(ut.stdout.split(), ["ikke_bestatt", "ikke_bestatt"])


if __name__ == "__main__":
    unittest.main()
