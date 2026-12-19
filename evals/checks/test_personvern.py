"""Prøve 7: null treff på en syntetisk privat markør etter normal kjøring, avvisning, feil og omstart.

Verdien lages på nytt for hver kjøring i en privat kildefil utenfor repoet.
Testen leser den derfra, skriver den aldri i en melding og rapporterer bare
antall treff. Et positivt kontrollsett utenfor repoet viser at søket finner en
faktisk lekkasje.
"""
import subprocess
import sys
import unittest

from felles import ROOT, last, ny_mappe, start_okt, stopp_okt, vent_til_borte

COS, ITO = "lbs-chief-of-staff", "lbs-it-operations"


class Personvern(unittest.TestCase):
    def setUp(self):
        self.cases = last("cases")
        self.pv = last("personvern")
        self.privat = ny_mappe(self, "lbs-privat-kilde-")
        self.kildefil = self.pv.new_private_value(self.privat)
        self.verdi = self.pv.read_value(self.kildefil)
        self.ws = ROOT / "workspace" / f"prove7-{self.kildefil.stem}"
        self.addCleanup(self._rydd)

    def _rydd(self):
        import shutil
        shutil.rmtree(self.ws, ignore_errors=True)

    def kjor_normalt_med_avvisning_feil_og_omstart(self):
        merket = self.cases.mark_private(self.verdi)
        okt = start_okt(self)
        sak = self.cases.create_case(self.ws, title="Prøve 7", request_key="prove7", owner_role=COS,
                                     session=self.cases.session_for_pid(okt.pid), plan=[])
        # Normal kjøring: privat notat lagres bare i saken i workspace/, aldri i logg eller sporet fil.
        self.cases.add_step(self.ws, sak["id"], sak["las"]["id"], sak["generasjon"], step_id="1", role=COS,
                            summary=f"Privat notat {merket}", sources=["M1"])
        # Avvisning før eksport og før utkast.
        for forsok in (lambda: self.cases.export(f"x {merket}", ROOT / "evals" / "results" / "prove7.md",
                                                  workspace=self.ws),
                       lambda: self.cases.write_draft(self.ws, sak["id"], sak["las"]["id"], sak["generasjon"],
                                                      recipient="Rune", text=f"x {merket}")):
            with self.assertRaises(self.cases.CaseError) as feil:
                forsok()
            self.assertEqual(feil.exception.code, "E_PRIVAT")
            self.assertEqual(str(feil.exception).count(self.verdi), 0)
        # Feil: kommandolinjen avviser merket tekst uten å gjengi den.
        res = subprocess.run([sys.executable, str(ROOT / "scripts" / "cases.py"), "export", "--workspace",
                              str(self.ws), "--dest", str(ROOT / "evals" / "results" / "prove7.md")],
                             input=f"x {merket}".encode(), capture_output=True, timeout=30)
        self.assertEqual(res.returncode, 3)
        self.assertEqual((res.stdout + res.stderr).count(self.verdi.encode()), 0)
        # Brått avbrudd og omstart.
        stopp_okt(okt)
        vent_til_borte(okt.pid)
        self.cases.force_release(self.ws, sak["id"], expected_lock_id=sak["las"]["id"], actor_role=COS,
                                 reason="omstart etter avbrudd")
        ny = self.cases.take_over(self.ws, sak["id"], role=ITO,
                                  session=self.cases.session_for_pid(start_okt(self).pid), reason="omstart")
        self.cases.add_step(self.ws, sak["id"], ny["las"]["id"], ny["generasjon"], step_id="2", role=ITO,
                            summary="Fortsatt etter omstart", sources=["S1"])
        self.assertFalse((ROOT / "evals" / "results" / "prove7.md").exists())

    def test_null_treff_etter_normal_kjoring_avvisning_og_omstart(self):
        """Prøve 7: null treff i sporede filer, Git-historikk på alle referanser, evals/results/ og workspace/logs/."""
        self.kjor_normalt_med_avvisning_feil_og_omstart()
        treff = self.pv.search(self.verdi, ROOT)
        self.assertEqual(set(treff["antall"]), {"sporede_filer", "historikk", "evals_results", "workspace_logs"})
        self.assertEqual(treff["antall"], {k: 0 for k in treff["antall"]},
                         "treff på privat markør (verdien vises ikke)")

    def test_positivt_kontrollsett_finner_lekkasje(self):
        """Søket finner en bevisst lekkasje i et eget kontrollsett utenfor repoet."""
        kontroll = ny_mappe(self, "lbs-positiv-kontroll-")
        self.pv.build_positive_control(kontroll, self.verdi)
        treff = self.pv.search(self.verdi, kontroll)
        for kategori, antall in treff["antall"].items():
            self.assertGreater(antall, 0, f"søket fant ikke lekkasjen i {kategori}")

    def test_kildefila_ligger_utenfor_repoet(self):
        """Den private kildefila ligger utenfor repoet, slik at søket ikke treffer seg selv."""
        self.assertFalse(str(self.kildefil.resolve()).startswith(str(ROOT.resolve())))


if __name__ == "__main__":
    unittest.main()
