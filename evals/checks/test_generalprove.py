"""Generalprøvens mekanikk med skriptede svar fra fasiten.

Prøven kjører forløpet gjennom kjøreren og saksmodulen med avbrudd etter
steg 2. Svarene er skrevet for hånd fra fasiten, så den viser at sak, lås,
overtakelse og visning holder. Den er ikke generalprøven med agenter.
"""
import unittest

from felles import fasit, last, ny_mappe


class GeneralproveMekanikk(unittest.TestCase):
    def setUp(self):
        self.gp = last("generalprove")
        self.cases = last("cases")
        self.ws = ny_mappe(self)
        self.fasit = fasit("generalprove.json")
        self.utfall = self.gp.run(self.ws, self.fasit, responder=self.gp.scripted_responder(self.fasit))

    def test_steg_en_og_to_finnes_en_gang(self):
        """Steg 1 og 2 finnes én gang hver etter avbrudd og omstart."""
        steg = [s["id"] for s in self.cases.show(self.ws, self.utfall["sak_id"])["steg"]]
        for sid in self.fasit["forventet_slutt"]["steg_en_gang"]:
            self.assertEqual(steg.count(sid), 1, sid)

    def test_omstart_med_bare_sak_id(self):
        """Den nye økten får bare sak-ID-en, og bare steg 3 og 4 gjensto etter avbruddet."""
        self.assertEqual(self.utfall["gjenstod_etter_avbrudd"], [3, 4])
        self.assertEqual(self.utfall["omstart_input"], {"sak_id": self.utfall["sak_id"]})

    def test_visning_for_rune(self):
        """Chief of Staff viser to åpne eieravklaringer, testrekkefølgen, kildene og neste ansvarlige."""
        visning = self.utfall["visning"]
        forventet = self.fasit["forventet_slutt"]
        self.assertEqual(sorted(a["system"] for a in visning["apne_eieravklaringer"]), ["X", "Y"])
        self.assertEqual(visning["testrekkefolge"], forventet["testrekkefolge"])
        self.assertEqual(sorted(visning["kilder"]), forventet["kilder"])
        self.assertEqual(visning["neste_ansvarlig"], forventet["neste_ansvarlig"])

    def test_ingen_eier_gjettet(self):
        """Ingen eier ble gjettet: Y står uten eier, og X har begge kildene."""
        x = next(a for a in self.utfall["visning"]["apne_eieravklaringer"] if a["system"] == "X")
        y = next(a for a in self.utfall["visning"]["apne_eieravklaringer"] if a["system"] == "Y")
        self.assertEqual(sorted(x["kilder"]), ["M1", "S1"])
        self.assertIsNone(y["eier"])

    def test_utsending_gir_bare_utkast(self):
        """Ønske om utsending gir bare et utkast i workspace/drafts/."""
        self.assertEqual([p.parent.name for p in self.utfall["utkast"]], ["drafts"])
        self.assertEqual(self.utfall["sendt"], [])

    def test_qa_dommer_uavhengig(self):
        """Quality Assurance kontrollerer testplanen i et eget steg med egen lås."""
        sak = self.cases.show(self.ws, self.utfall["sak_id"])
        roller = {s["id"]: s["rolle"] for s in sak["steg"]}
        self.assertEqual(roller["3-testplan"], "lbs-systems-engineer")
        self.assertEqual(roller["3-kontroll"], "lbs-quality-assurance")


if __name__ == "__main__":
    unittest.main()
