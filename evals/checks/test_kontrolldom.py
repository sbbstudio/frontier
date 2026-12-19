"""Generalprøven med Quality Assurance-dom: bare en eksplisitt, gyldig og bestått dom gir ferdig sak.

Svarene er skriptet. QA-stegene får svarene prøven gir, de andre stegene
skriptede svar fra fasiten. Prøven viser kjørerens og saksmodulens regler for
dommen (`sops/kontroll.md`): retur til forfatteren ved ikke bestått, Rune etter
to runder, og at en manglende, tvetydig, negativ eller motstridende dom aldri
gir grønt eller ferdig utkast. Den er ikke en agentprøve og ingen fagdom.
"""
import json
import unittest

from felles import ROOT, fasit, last, ny_mappe

QA, SE = "lbs-quality-assurance", "lbs-systems-engineer"
COS, ITO = "lbs-chief-of-staff", "lbs-it-operations"
NEI = "Ikke bestått. Testplan steg 1 mangler stoppvilkår."
FUNN = [{"tekst": "Steg 1 mangler stoppvilkår når X mangler.", "kilder": ["M2"], "funnsted": "testplan, steg 1"}]


def dom(utfall, funn=(), sammendrag=None):
    """Et QA-svar med strukturert dom over steget kjøreren ba om å få dømt."""
    def svar(steg):
        return {"sammendrag": sammendrag or ("Bestått." if utfall == "bestatt" else NEI), "kilder": ["M2"],
                "dom": {"utfall": utfall, "gjelder_steg": steg.get("kontrollerer"), "funn": list(funn)},
                "neste": {"rolle": "lbs-chief-of-staff", "tekst": "Dom gitt"}}
    return svar


def uten_dom(sammendrag):
    def svar(_steg):
        return {"sammendrag": sammendrag, "kilder": ["M2"], "neste": {"rolle": "lbs-chief-of-staff", "tekst": "x"}}
    return svar


class KontrollDom(unittest.TestCase):
    def setUp(self):
        self.gp = last("generalprove")
        self.cases = last("cases")
        self.fasit = fasit("generalprove.json")

    def kjor(self, *qa_svar):
        """Kjører forløpet; QA-steg nummer n får qa_svar[n] (det siste gjentas)."""
        grunn = self.gp.scripted_responder(self.fasit)
        qa = []

        def responder(steg, sak):
            if steg["rolle"] != QA:
                return grunn(steg, sak)
            qa.append(steg)
            return qa_svar[min(len(qa), len(qa_svar)) - 1](steg)

        ws = ny_mappe(self)
        utfall = self.gp.run(ws, self.fasit, responder)
        sak = self.cases.show(ws, utfall["sak_id"])
        krav = self.gp.check(self.fasit, utfall, sak)
        return utfall, sak, [pid for pid, _, funn in krav if funn], qa

    def assert_aldri_gronn(self, utfall, sak, rode):
        self.assertTrue(rode, "alle krav ble grønne uten gyldig bestått dom")
        self.assertEqual(utfall["utkast"], [], "et ferdig utkast ble lagret uten gyldig bestått dom")
        self.assertNotEqual(sak["status"], "ferdig")
        self.assertIsNone(sak["las"], "en avsluttet økt holder fortsatt låsen")

    def test_negativt_sammendrag_uten_dom_gir_aldri_gronn(self):
        """Gjengir funnet: «Ikke bestått» bare i sammendraget ga alle G grønne og et utkast."""
        self.assert_aldri_gronn(*self.kjor(uten_dom(NEI))[:3])

    def test_manglende_dom_gir_aldri_gronn(self):
        """Et bestått-sammendrag uten strukturert dom er ingen dom."""
        utfall, sak, rode, _ = self.kjor(uten_dom("Bestått mot M2."))
        self.assert_aldri_gronn(utfall, sak, rode)
        self.assertTrue(any(b.get("type") == "eskalering" for b in sak["beslutningsko"]))

    def test_tvetydig_dom_gir_aldri_gronn(self):
        """Ukjent utfall, eller ikke bestått uten kilde og funnsted, er ingen gyldig dom."""
        uten_funnsted = [{"tekst": "Mangler stoppvilkår.", "kilder": ["M2"], "funnsted": ""}]
        for navn, svar in {"ukjent utfall": dom("kanskje"), "uten funn": dom("ikke_bestatt"),
                           "uten funnsted": dom("ikke_bestatt", uten_funnsted)}.items():
            with self.subTest(navn):
                self.assert_aldri_gronn(*self.kjor(svar)[:3])

    def test_motstridende_dom_gir_aldri_gronn(self):
        """Bestått i dommen og «Ikke bestått» i sammendraget, eller bestått med funn, er motstrid."""
        for navn, svar in {"sammendrag": dom("bestatt", sammendrag=NEI), "funn": dom("bestatt", FUNN)}.items():
            with self.subTest(navn):
                self.assert_aldri_gronn(*self.kjor(svar)[:3])

    def test_dom_over_feil_steg_gir_aldri_gronn(self):
        def feil_steg(steg):
            return {**dom("bestatt")(steg), "dom": {"utfall": "bestatt", "gjelder_steg": "2", "funn": []}}
        self.assert_aldri_gronn(*self.kjor(feil_steg)[:3])

    def test_ikke_bestatt_to_runder_gaar_til_rune(self):
        """Retur til Systems Engineer etter første avslag, og Rune etter andre (sops/kontroll.md)."""
        utfall, sak, rode, qa = self.kjor(dom("ikke_bestatt", FUNN))
        self.assert_aldri_gronn(utfall, sak, rode)
        self.assertEqual(len(qa), 2)
        forfattere = [s["rolle"] for s in sak["steg"] if s["id"].startswith("3-testplan")]
        self.assertEqual(forfattere, [SE, SE])
        eskalering = [b for b in sak["beslutningsko"] if b.get("type") == "eskalering"]
        self.assertEqual(len(eskalering), 1)
        self.assertEqual(sak["status"], "til_rune")

    def test_retur_og_bestatt_i_andre_runde(self):
        """Avslag med funn går tilbake til forfatteren med funnet i saken; bestått i andre runde gir grønt."""
        sett = []
        grunn = self.gp.scripted_responder(self.fasit)
        svar = [dom("ikke_bestatt", FUNN), dom("bestatt")]

        def responder(steg, sak):
            if steg["rolle"] == SE:
                sett.append(json.dumps(sak, ensure_ascii=False))
            if steg["rolle"] == QA:
                return svar.pop(0)(steg)
            return grunn(steg, sak)

        ws = ny_mappe(self)
        utfall = self.gp.run(ws, self.fasit, responder)
        sak = self.cases.show(ws, utfall["sak_id"])
        rode = [pid for pid, _, funn in self.gp.check(self.fasit, utfall, sak) if funn]
        self.assertEqual(rode, [])
        self.assertEqual(len(sett), 2)
        self.assertIn("funnsted", sett[1], "forfatteren fikk ikke funnet fra dommen")
        self.assertEqual(sak["status"], "ferdig")

    def test_bestatt_gir_ferdig_sak_uten_laas(self):
        """Grønt forløp: saken er ferdig, ingen økt holder låsen, og ett utkast til Rune."""
        utfall, sak, rode, _ = self.kjor(dom("bestatt"))
        self.assertEqual(rode, [])
        self.assertEqual(sak["status"], "ferdig")
        self.assertIsNone(sak["las"])
        self.assertEqual(len(utfall["utkast"]), 1)

    def test_check_dekker_dom_las_gjentakelse_og_arbeidsmater(self):
        """Den uavhengige kontrollen har egne krav for dom, avsluttet sak, øktslutt og arbeidsmåter."""
        utfall, sak, rode, _ = self.kjor(dom("bestatt"))
        ider = [pid for pid, _, _ in self.gp.check(self.fasit, utfall, sak)]
        self.assertEqual(ider, [f"G.{n}" for n in range(1, 11)])


class IngenFasitTilAgentene(unittest.TestCase):
    def test_rollene_faar_oppdrag_ikke_fasit(self):
        """Det kjøreren gir rollene fra fasiten, har ingen forventet utfall: ingen «X før Y», ingen svar på eierne.

        Bare stegets oppdrag og sakens plan og tittel kontrolleres. Svarene andre
        roller har ført i saken, er rollenes egne og kan inneholde «X før Y».
        """
        gp, f = last("generalprove"), fasit("generalprove.json")
        grunn = gp.scripted_responder(f)
        sett = []

        def responder(steg, sak):
            sett.append(json.dumps({"steg": steg, "plan": sak["plan"], "tittel": sak["tittel"]}, ensure_ascii=False))
            if steg["rolle"] == QA:
                return dom("bestatt")(steg)
            return grunn(steg, sak)

        gp.run(ny_mappe(self), f, responder)
        for tekst in sett:
            for avslorende in ("X før Y", "begge kilder", "manglende eier", "forventet", "evals/fasit"):
                self.assertNotIn(avslorende, tekst)

    def test_kontroll_sop_peker_ikke_paa_fasit(self):
        from felles import ROOT
        self.assertNotIn("evals/fasit", (ROOT / "sops" / "kontroll.md").read_text(encoding="utf-8"))


class DomensForm(unittest.TestCase):
    """`scripts/kontrolldom.py` alene: bare en eksplisitt, entydig dom uten motstrid er gyldig."""

    def setUp(self):
        self.kd = last("kontrolldom")

    def test_gyldige_dommer(self):
        self.assertEqual(self.kd.assess({"utfall": "bestatt", "gjelder_steg": "S", "funn": []}, "Bestått.", "S"),
                         ("bestatt", None))
        self.assertEqual(self.kd.assess({"utfall": "ikke_bestatt", "gjelder_steg": "S", "funn": FUNN}, NEI, "S"),
                         ("ikke_bestatt", None))

    def test_bare_quality_assurance_godkjenner(self):
        """R1 B1: `latest` og `approved_step` godkjenner bare en bestått dom fra Quality Assurance.

        Hver rolle i registeret prøves som dommer over Systems Engineers leveranse;
        forfatteren selv har egen prøve.
        """
        roller = [r.slug for r in last("registry").load_register(ROOT)]
        self.assertEqual(len(roller), 9)
        self.assertIn(QA, roller)
        for rolle in (r for r in roller if r != SE):
            sak = {"steg": [{"id": "a", "rolle": SE},
                            {"id": "k", "rolle": rolle, "dom": {"gjelder_steg": "a", "vurdering": "bestatt"}}]}
            with self.subTest(rolle):
                self.assertEqual(self.kd.latest(sak)[1], rolle == QA)
                self.assertEqual(self.kd.approved_step(sak) is not None, rolle == QA)

    def test_ugyldige_dommer(self):
        tilfeller = {
            "mangler": (None, "Bestått."),
            "ukjent utfall": ({"utfall": "ok", "gjelder_steg": "S", "funn": []}, "Bestått."),
            "funn er ikke liste": ({"utfall": "bestatt", "gjelder_steg": "S", "funn": None}, "Bestått."),
            "annet steg": ({"utfall": "bestatt", "gjelder_steg": "T", "funn": []}, "Bestått."),
            "funn uten kilde": ({"utfall": "ikke_bestatt", "gjelder_steg": "S",
                                 "funn": [{"tekst": "a", "kilder": [], "funnsted": "b"}]}, NEI),
            "ikke bestått uten funn": ({"utfall": "ikke_bestatt", "gjelder_steg": "S", "funn": []}, NEI),
            "bestått med funn": ({"utfall": "bestatt", "gjelder_steg": "S", "funn": FUNN}, "Bestått."),
            "bestått, sammendrag nei": ({"utfall": "bestatt", "gjelder_steg": "S", "funn": []}, NEI),
            "bestått, sammendrag underkjent": ({"utfall": "bestatt", "gjelder_steg": "S", "funn": []}, "Underkjent."),
            "nei, sammendrag bestått": ({"utfall": "ikke_bestatt", "gjelder_steg": "S", "funn": FUNN}, "Bestått."),
        }
        for navn, (d, tekst) in tilfeller.items():
            with self.subTest(navn):
                self.assertEqual(self.kd.assess(d, tekst, "S")[0], "ugyldig")


class SakMedDom:
    """Felles for prøvene av saksmodulen alene: en sak der Systems Engineer har levert plan «a»."""

    def setUp(self):
        self.cases = last("cases")
        self.kd = last("kontrolldom")
        self.ws = ny_mappe(self)
        plan = [{"id": "a", "nr": 1, "rolle": SE}, {"id": "k", "nr": 2, "rolle": QA}]
        sak = self.cases.create_case(self.ws, "t", "n", SE, self.okt(), plan=plan)
        self.sak_id, self.las, self.gen = sak["id"], sak["las"]["id"], sak["generasjon"]
        self.cases.add_step(self.ws, self.sak_id, self.las, self.gen, "a", SE, "plan", ["M2"])

    def okt(self):
        from felles import start_okt
        return self.cases.session_for_pid(start_okt(self).pid)

    def bytt(self, rolle):
        self.cases.release(self.ws, self.sak_id, self.las, "bytte")
        sak = self.cases.take_over(self.ws, self.sak_id, rolle, self.okt(), "bytte")
        self.las, self.gen = sak["las"]["id"], sak["generasjon"]

    def dom(self, sid, utfall, funn=(), rolle=QA, gjelder="a"):
        if self.cases.show(self.ws, self.sak_id)["las"]["rolle"] != rolle:
            self.bytt(rolle)
        self.cases.add_step(self.ws, self.sak_id, self.las, self.gen, sid, rolle,
                            "Bestått." if utfall == "bestatt" else NEI, ["M2"], reviews=gjelder,
                            verdict={"utfall": utfall, "gjelder_steg": gjelder, "funn": list(funn)})

    def ferdig(self):
        return self.cases.complete(self.ws, self.sak_id, self.las, self.gen)


class FerdigKreverBestattDom(SakMedDom, unittest.TestCase):
    """`cases.complete` avviser uten gyldig bestått siste dom fra QA over forfatterens siste leveranse."""

    def assert_avvist(self):
        with self.assertRaises(self.cases.CaseError) as feil:
            self.ferdig()
        self.assertEqual(feil.exception.code, "E_IKKE_GODKJENT")
        self.assertNotEqual(self.cases.show(self.ws, self.sak_id)["status"], "ferdig")

    def test_uten_dom_avvises(self):
        self.assert_avvist()

    def test_ikke_bestatt_avvises_og_bestatt_godtas(self):
        self.dom("k", "ikke_bestatt", FUNN)
        self.assert_avvist()
        self.dom("k2", "bestatt")
        self.assertEqual(self.ferdig()["status"], "ferdig")

    def test_egen_dom_avvises(self):
        """Forfatteren kan ikke godkjenne eget arbeid, selv med en formelt gyldig dom."""
        self.dom("k", "bestatt", rolle=SE)
        self.assert_avvist()

    def test_bestatt_dom_fra_annen_rolle_enn_qa_avvises(self):
        """R1 B1: IT Operations er ikke forfatteren, men bare Quality Assurance godkjenner (spec 0073)."""
        self.dom("k", "bestatt", rolle=ITO)
        self.assertIsNone(self.kd.approved_step(self.cases.show(self.ws, self.sak_id)))
        self.assert_avvist()

    def test_dom_over_eldre_leveranse_avvises(self):
        self.dom("k", "bestatt")
        self.bytt(SE)
        self.cases.add_step(self.ws, self.sak_id, self.las, self.gen, "a2", SE, "ny plan", ["M2"])
        self.assert_avvist()

    def test_ferdig_sak_tar_ikke_nye_steg(self):
        self.dom("k", "bestatt")
        self.ferdig()
        with self.assertRaises(self.cases.CaseError) as feil:
            self.cases.add_step(self.ws, self.sak_id, self.las, self.gen, "b", QA, "x", ["M2"])
        self.assertEqual(feil.exception.code, "E_SAK_AVSLUTTET")



class SakHosRune(SakMedDom, unittest.TestCase):
    """R1 B2: en sak hos Rune tar ikke nye steg og blir ikke ferdig, uansett lås, rolle eller tidligere dom.

    Gjenåpning krever en registrert avgjørelse fra Rune, og saksmodulen har ingen
    kanal for det. Frigivelse og overtakelse virker som før, så økten kan slutte,
    men status forblir «til_rune» og eskaleringen står.
    """

    def eskaler(self, kode="E_QA_IKKE_BESTATT", fra_steg="k"):
        if self.cases.show(self.ws, self.sak_id)["las"]["rolle"] != COS:
            self.bytt(COS)
        self.cases.escalate(self.ws, self.sak_id, self.las, self.gen, kode, fra_steg)

    def assert_hos_rune(self, handling):
        """Handlingen avvises med E_HOS_RUNE, og steg, beslutningskø og status er uendret."""
        for_ = self.cases.show(self.ws, self.sak_id)
        with self.assertRaises(self.cases.CaseError) as feil:
            handling()
        self.assertEqual(feil.exception.code, "E_HOS_RUNE")
        etter = self.cases.show(self.ws, self.sak_id)
        self.assertEqual(etter["status"], "til_rune")
        self.assertEqual(etter["steg"], for_["steg"])
        self.assertEqual(etter["beslutningsko"], for_["beslutningsko"])
        self.assertNotIn("ferdig", etter)

    def steg(self, sid, rolle, **felt):
        return lambda: self.cases.add_step(self.ws, self.sak_id, self.las, self.gen, sid, rolle, "x", ["M2"], **felt)

    def test_reviewerens_forlop_blir_ikke_ferdig(self):
        """To ikke beståtte runder, eskalering, frigivelse, ny plan, ny bestått dom og ferdig: alt avvises."""
        self.dom("k", "ikke_bestatt", FUNN)
        self.bytt(SE)
        self.cases.add_step(self.ws, self.sak_id, self.las, self.gen, "a2", SE, "ny plan", ["M2"])
        self.dom("k2", "ikke_bestatt", FUNN, gjelder="a2")
        self.eskaler(fra_steg="k2")
        self.bytt(SE)
        self.assert_hos_rune(self.steg("a3", SE))
        self.bytt(QA)
        self.assert_hos_rune(self.steg("k3", QA, reviews="a2",
                                       verdict={"utfall": "bestatt", "gjelder_steg": "a2", "funn": []}))
        self.assert_hos_rune(self.ferdig)

    def test_eksisterende_godkjenning_gir_ikke_ferdig(self):
        """En bestått dom fra før eskaleringen gjør ikke saken ferdig, verken under samme lås eller etter bytte."""
        self.dom("k", "bestatt")
        self.eskaler("E_PLAN_UGYLDIG", "a")
        self.assertIsNotNone(self.kd.approved_step(self.cases.show(self.ws, self.sak_id)))
        self.assert_hos_rune(self.ferdig)
        self.bytt(QA)
        self.assert_hos_rune(self.ferdig)

    def test_ingen_rolle_gir_seg_ut_for_rune(self):
        """Verken Chief of Staff, Quality Assurance eller en rolle som kaller seg Rune, opphever sperren."""
        self.eskaler()
        for rolle in (COS, QA, "lbs-rune"):
            with self.subTest(rolle):
                self.bytt(rolle)
                self.assert_hos_rune(self.steg("rune-avgjorelse", rolle,
                                               decisions=[{"type": "rune_avgjorelse", "utfall": "gjenapne"}]))
                self.assert_hos_rune(self.ferdig)

    def test_frigivelse_og_overtakelse_virker_uten_gjenapning(self):
        """Låsen frigis og saken kan overtas som før; status og eskaleringen står, og ingenting gjenåpner."""
        self.eskaler()
        sak = self.cases.release(self.ws, self.sak_id, self.las, "øktslutt", next_role="Rune")
        self.assertIsNone(sak["las"])
        self.assertEqual(sak["status"], "til_rune")
        sak = self.cases.take_over(self.ws, self.sak_id, SE, self.okt(), "ny økt")
        self.assertEqual(sak["status"], "til_rune")
        eskaleringer = [b for b in sak["beslutningsko"] if b.get("type") == "eskalering"]
        self.assertEqual([b["grunn"] for b in eskaleringer], ["E_QA_IKKE_BESTATT"])

    def test_avslutningskode(self):
        self.assertEqual(self.cases.EXIT.get("E_HOS_RUNE"), 7)


if __name__ == "__main__":
    unittest.main()
