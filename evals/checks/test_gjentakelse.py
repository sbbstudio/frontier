"""K5: gjentakelse gir én kandidat ved andre like fullførte oppgave, og aldri flere per par."""
import json
import unittest

from felles import ROOT, fasit, last, ny_mappe

ITO = "lbs-it-operations"


class Gjentakelse(unittest.TestCase):
    def setUp(self):
        self.rep = last("repetition")
        self.ws = ny_mappe(self)

    def reg(self, oppgave, jobbtype="systemkartlegging", metode="kildesammenstilling"):
        return self.rep.record(self.ws, ROOT, task_id=oppgave, job_type=jobbtype, method=metode, agent=ITO)

    def test_en_to_og_gjenopptatt_andre(self):
        """Én, to og gjenopptatt andre oppgave gir null, én og fortsatt én kandidat."""
        self.assertEqual(self.reg("O1")["kandidater"], 0)
        self.assertEqual(self.reg("O2")["kandidater"], 1)
        gjen = self.reg("O2")
        self.assertEqual(gjen["kandidater"], 1)
        self.assertEqual(gjen["antall"], 2)

    def test_ulik_metode_gir_ingen_treff(self):
        """Samme jobbtype med ulik metode gir ingen kandidat."""
        self.reg("O1")
        svar = self.reg("O2", metode="intervju")
        self.assertEqual(svar["kandidater"], 0)
        self.assertEqual(svar["antall"], 1)

    def test_tredje_like_gir_ikke_ny_kandidat(self):
        """Én kandidat per par, også ved tredje like oppgave."""
        for oppgave in ("O1", "O2", "O3"):
            svar = self.reg(oppgave)
        self.assertEqual(svar["kandidater"], 1)
        self.assertEqual(len(self.rep.candidates(self.ws)), 1)

    def test_ukjent_verdi_avvises(self):
        """Ukjent jobbtype, metode eller agent avvises."""
        for kwargs in ({"jobbtype": "finnes-ikke"}, {"metode": "finnes-ikke"}):
            with self.assertRaises(self.rep.RepetitionError) as feil:
                self.reg("O9", **kwargs)
            self.assertEqual(feil.exception.code, "E_UKJENT_VERDI")
        with self.assertRaises(self.rep.RepetitionError):
            self.rep.record(self.ws, ROOT, task_id="O9", job_type="systemkartlegging",
                            method="kildesammenstilling", agent="lbs-finnes-ikke")

    def test_kandidat_venter_paa_retro(self):
        """Kandidaten venter på vurdering i retro og har parets oppgave-ID-er."""
        self.reg("O1")
        self.reg("O2")
        kandidat = self.rep.candidates(self.ws)[0]
        self.assertEqual(kandidat["status"], "venter på retro")
        self.assertEqual(kandidat["oppgaver"], ["O1", "O2"])

    def test_listene_ligger_i_shared(self):
        """De to lukkede listene ligger i agents/_shared/."""
        self.assertTrue((ROOT / "agents" / "_shared" / "jobbtyper.txt").is_file())
        self.assertTrue((ROOT / "agents" / "_shared" / "metoder.txt").is_file())


class GjentakelseIForlopet(unittest.TestCase):
    """K5 ende til ende: øktslutt i generalprøven registrerer bare fullførte saker, én gang per sak-ID."""

    def setUp(self):
        self.gp, self.rep, self.cases = last("generalprove"), last("repetition"), last("cases")
        self.fasit = fasit("generalprove.json")
        self.minne = ny_mappe(self)

    def kjor(self, nokkel, qa_bestatt=True):
        grunn = self.gp.scripted_responder(self.fasit)

        def responder(steg, sak):
            svar = grunn(steg, sak)
            if steg["rolle"] == "lbs-quality-assurance" and not qa_bestatt:
                svar = {**svar, "sammendrag": "Ikke bestått.",
                        "dom": {"utfall": "ikke_bestatt", "gjelder_steg": steg.get("kontrollerer"),
                                "funn": [{"tekst": "Mangler stoppvilkår.", "kilder": ["M2"],
                                          "funnsted": "testplan, steg 1"}]}}
            return svar

        ws = ny_mappe(self)
        utfall = self.gp.run(ws, self.fasit, responder, request_key=nokkel, minne=self.minne)
        return utfall, self.cases.show(ws, utfall["sak_id"])

    def par(self):
        sti = self.minne / "memory" / "gjentakelse.json"
        return json.loads(sti.read_text(encoding="utf-8"))["par"] if sti.exists() else {}

    def test_to_like_omstart_og_aapen_sak(self):
        """Én sak gir null kandidater, to like gir én, omstart av samme sak teller ikke, åpen sak teller ikke."""
        jobb = self.fasit["klassifisering"]
        nokkel = f"{jobb['jobbtype']}|{jobb['metode']}"
        forste, _ = self.kjor("oppdrag-1")
        self.assertEqual(self.rep.candidates(self.minne), [])
        self.kjor("oppdrag-2")
        self.assertEqual(len(self.rep.candidates(self.minne)), 1)
        self.kjor("oppdrag-2")  # omstart av samme oppgave: samme sak-ID
        self.assertEqual(len(self.rep.candidates(self.minne)), 1)
        self.assertEqual(len(self.par()[nokkel]["oppgaver"]), 2)
        self.assertIn(forste["sak_id"], self.par()[nokkel]["oppgaver"])
        _, aapen = self.kjor("oppdrag-3", qa_bestatt=False)
        self.assertNotEqual(aapen["status"], "ferdig")
        self.assertNotIn(aapen["id"], self.par()[nokkel]["oppgaver"])
        self.assertEqual(len(self.rep.candidates(self.minne)), 1)

    def test_gronn_generalprove_registrerer_oktslutt(self):
        """Uten eget minne registrerer øktslutten i sakens workspace."""
        ws = ny_mappe(self)
        utfall = self.gp.run(ws, self.fasit, self.gp.scripted_responder(self.fasit))
        data = json.loads((ws / "memory" / "gjentakelse.json").read_text(encoding="utf-8"))
        self.assertEqual([o for p in data["par"].values() for o in p["oppgaver"]], [utfall["sak_id"]])


if __name__ == "__main__":
    unittest.main()
