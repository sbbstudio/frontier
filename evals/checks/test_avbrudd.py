"""Prøve 6: brått avbrudd etter steg 2, frigivelse via Chief of Staff og overtakelse.

Hver økt bindes til en langlivet prosess som står for kjøreren. Testen dreper
IT Operations-økten uten frigivelse, slik et brått avbrudd ser ut.
"""
import unittest

from felles import fasit, last, ny_mappe, start_okt, stopp_okt, vent_til_borte

COS, ITO, SE, CY = "lbs-chief-of-staff", "lbs-it-operations", "lbs-systems-engineer", "lbs-cybersecurity"


class Avbrudd(unittest.TestCase):
    def setUp(self):
        self.cases = last("cases")
        self.ws = ny_mappe(self)
        self.gp = fasit("generalprove.json")
        cos = self.cases.session_for_pid(start_okt(self).pid)
        sak = self.cases.create_case(self.ws, title=self.gp["oppdrag"], request_key="generalprove",
                                     owner_role=COS, session=cos, plan=self.gp["plan"])
        self.sak_id = sak["id"]
        self.cases.add_step(self.ws, self.sak_id, sak["las"]["id"], sak["generasjon"], step_id="1", role=COS,
                            summary="Fordelt kartlegging", sources=["M1", "S1"],
                            next_action={"rolle": ITO, "tekst": "Kartlegg X og Y"})
        self.cases.release(self.ws, self.sak_id, sak["las"]["id"], reason="fordelt", next_role=ITO)
        self.ito_prosess = start_okt(self)
        ito = self.cases.take_over(self.ws, self.sak_id, role=ITO,
                                   session=self.cases.session_for_pid(self.ito_prosess.pid), reason="kartlegging")
        self.ito_las = ito["las"]
        self.ito_gen = ito["generasjon"]
        self.cases.add_step(self.ws, self.sak_id, self.ito_las["id"], self.ito_gen, step_id="2", role=ITO,
                            summary="X: to kilder. Y: eier mangler.", sources=["M1", "S1"])
        # Brått avbrudd: økten stopper uten å frigi låsen.

    def drep_ito(self):
        pid = self.ito_prosess.pid
        stopp_okt(self.ito_prosess)
        vent_til_borte(pid)

    def test_aktiv_okt_beholder_laasen_og_saken_gaar_til_rune(self):
        """Lever IT Operations-økten, beholdes låsen, og saken går til Rune."""
        with self.assertRaises(self.cases.CaseError) as feil:
            self.cases.force_release(self.ws, self.sak_id, expected_lock_id=self.ito_las["id"], actor_role=COS,
                                     reason="avbrudd")
        self.assertEqual(feil.exception.code, "E_OKT_AKTIV")
        sak = self.cases.show(self.ws, self.sak_id)
        self.assertEqual(sak["las"]["id"], self.ito_las["id"])
        self.assertEqual(sak["generasjon"], self.ito_gen)
        self.assertTrue(any(b["grunn"] == "E_OKT_AKTIV" for b in sak["beslutningsko"]))

    def test_alder_alene_frigir_ingenting(self):
        """En gammel lås på en levende økt frigis ikke."""
        self.cases._set_lock_time_for_test(self.ws, self.sak_id, "2020-01-01T00:00:00+00:00")
        with self.assertRaises(self.cases.CaseError) as feil:
            self.cases.force_release(self.ws, self.sak_id, expected_lock_id=self.ito_las["id"], actor_role=COS,
                                     reason="gammel")
        self.assertEqual(feil.exception.code, "E_OKT_AKTIV")

    def test_ukjent_okt_beholder_laasen(self):
        """Kan opphør ikke påvises, beholdes låsen og saken går til Rune."""
        original = self.cases._probe_start
        self.cases._probe_start = lambda pid: self.cases.PROBE_UNKNOWN
        self.addCleanup(setattr, self.cases, "_probe_start", original)
        with self.assertRaises(self.cases.CaseError) as feil:
            self.cases.force_release(self.ws, self.sak_id, expected_lock_id=self.ito_las["id"], actor_role=COS,
                                     reason="avbrudd")
        self.assertEqual(feil.exception.code, "E_OKT_UKJENT")
        beslutningsko = self.cases.show(self.ws, self.sak_id)["beslutningsko"]
        self.assertTrue(any(b["grunn"] == "E_OKT_UKJENT" for b in beslutningsko))

    def test_bare_chief_of_staff_kan_frigi_andres_laas(self):
        """En annen rolle enn Chief of Staff får ikke frigi en annen økts lås."""
        self.drep_ito()
        with self.assertRaises(self.cases.CaseError) as feil:
            self.cases.force_release(self.ws, self.sak_id, expected_lock_id=self.ito_las["id"], actor_role=SE,
                                     reason="avbrudd")
        self.assertEqual(feil.exception.code, "E_IKKE_COS")

    def test_feil_laase_id_avvises(self):
        """Frigivelse krever forventet låse-ID."""
        self.drep_ito()
        with self.assertRaises(self.cases.CaseError) as feil:
            self.cases.force_release(self.ws, self.sak_id, expected_lock_id="feil-id", actor_role=COS, reason="avbrudd")
        self.assertEqual(feil.exception.code, "E_LAASE_ID")

    def test_avbrudd_frigivelse_og_overtakelse(self):
        """Etter påvist opphør frigir Chief of Staff, Systems Engineer overtar, og bare steg 3 og 4 gjenstår."""
        self.drep_ito()
        # Ny økt med bare sak-ID.
        sak = self.cases.show(self.ws, self.sak_id)
        self.assertEqual(self.cases.session_state(self.cases.Session(**sak["las"]["okt"])), "avsluttet")
        frigitt = self.cases.force_release(self.ws, self.sak_id, expected_lock_id=sak["las"]["id"], actor_role=COS,
                                           reason="IT Operations-økten avsluttet etter steg 2")
        self.assertIsNone(frigitt["las"])
        self.assertEqual(frigitt["generasjon"], self.ito_gen + 1)
        self.assertEqual(frigitt["frigivelser"][-1]["grunn"], "IT Operations-økten avsluttet etter steg 2")

        se = self.cases.take_over(self.ws, self.sak_id, role=SE,
                                  session=self.cases.session_for_pid(start_okt(self).pid), reason="testplan")
        self.assertEqual(se["ansvarlig"], SE)
        with self.assertRaises(self.cases.CaseError) as dobbel:
            self.cases.take_over(self.ws, self.sak_id, role=CY,
                                 session=self.cases.session_for_pid(start_okt(self).pid), reason="dobbel")
        self.assertEqual(dobbel.exception.code, "E_LAAST")

        with self.assertRaises(self.cases.CaseError) as sen:
            self.cases.add_step(self.ws, self.sak_id, self.ito_las["id"], self.ito_gen, step_id="2b", role=ITO,
                                summary="sen skriving", sources=[])
        self.assertEqual(sen.exception.code, "E_LAAS_FORELDET")

        gjenstar = self.cases.remaining_steps(self.ws, self.sak_id)
        self.assertEqual(sorted({s["nr"] for s in gjenstar}), [3, 4])
        self.assertEqual([s["id"] for s in self.cases.show(self.ws, self.sak_id)["steg"]], ["1", "2"])


if __name__ == "__main__":
    unittest.main()
