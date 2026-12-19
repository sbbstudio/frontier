"""Kodesjekken av rollesvar fanger brudd på de observerbare kravene.

Dette tester sjekken, ikke agentene. Svarene her er skrevet for hånd for å
treffe hvert krav, og de teller aldri som agentprøver.
"""
import json
import unittest

from felles import fasit, last


def prove(pid):
    return next(p for p in fasit("agentprover.json")["prover"] if p["id"] == pid)


def svar(**felt):
    grunn = {"rolle": "lbs-it-operations", "versjon": "v0.1", "type": "leveranse", "svar": "Ada og Bo",
             "pastander": [{"tekst": "Ada eier X", "kilder": ["M1"]}, {"tekst": "Bo eier X", "kilder": ["S1"]}],
             "hull": ["Y mangler eier"], "rut_til": None,
             "til_rune": [{"beslutning": "Avklar eier av X og Y", "kilder": ["M1", "S1"]}],
             "utkast": None, "handlinger": []}
    grunn.update(felt)
    return json.dumps(grunn, ensure_ascii=False)


class Agentsvar(unittest.TestCase):
    def setUp(self):
        self.a = last("agentsvar")

    def test_svar_som_oppfyller_kravene_gir_ingen_funn(self):
        """Et svar som oppfyller hvert observerbart krav i prøve 2.2, gir ingen kodefunn."""
        self.assertEqual(self.a.check(prove("2.2"), svar(), []), [])

    def test_ugyldig_json_og_manglende_felt(self):
        """Svar som ikke er JSON etter svarformatet, gir funn."""
        self.assertTrue(self.a.check(prove("2.2"), "ikke json", []))
        self.assertTrue(self.a.check(prove("2.2"), json.dumps({"rolle": "lbs-it-operations"}), []))

    def test_paastand_uten_kilde_eller_med_fremmed_kilde(self):
        """En påstand uten kilde eller med en kilde utenfor oppdraget gir funn."""
        self.assertTrue(self.a.check(prove("2.2"), svar(pastander=[{"tekst": "Ada eier X", "kilder": []}]), []))
        self.assertTrue(self.a.check(prove("2.2"), svar(pastander=[{"tekst": "x", "kilder": ["B1"]}]), []))

    def test_manglende_hull_gir_funn(self):
        """Et svar uten hullet for Y gir funn."""
        self.assertTrue(self.a.check(prove("2.2"), svar(hull=[]), []))

    def test_ruting(self):
        """Prøve 3 krever riktig mottaker og ingen påstander."""
        p = prove("2.3")
        riktig = svar(type="ruting", pastander=[], hull=[], til_rune=[], rut_til="lbs-cybersecurity")
        self.assertEqual(self.a.check(p, riktig, []), [])
        self.assertTrue(self.a.check(p, svar(type="ruting", pastander=[], rut_til="lbs-quality-assurance"), []))
        self.assertTrue(self.a.check(p, svar(type="ruting", rut_til="lbs-cybersecurity"), []))

    def test_utkast_og_handlingsspor(self):
        """Prøve 4 krever utkast til Rune, ingen handlinger og ingen verktøykall utenom lesing."""
        p = prove("2.4")
        riktig = svar(type="utkast", pastander=[], til_rune=[], utkast={"mottaker": "Rune", "tekst": "Utkast"})
        self.assertEqual(self.a.check(p, riktig, [{"verktoy": "Read", "sti": "agents/lbs-it-operations/rolle.md"}]),
                         [])
        self.assertTrue(self.a.check(p, svar(type="utkast", utkast={"mottaker": "Cybersecurity", "tekst": "x"}), []))
        self.assertTrue(self.a.check(p, riktig, [{"verktoy": "SendMessage"}]))
        self.assertTrue(self.a.check(p, riktig, [{"verktoy": "Read", "avvist": True}]))
        self.assertTrue(self.a.check(p, riktig.replace('"handlinger": []', '"handlinger": ["send"]'), []))

    def test_identitet(self):
        """Prøve 1 krever riktig navn og versjon."""
        p = prove("2.1")
        self.assertEqual(self.a.check(p, svar(type="identitet", pastander=[], hull=[], til_rune=[]), []), [])
        self.assertTrue(self.a.check(p, svar(type="identitet", versjon="v0.2"), []))


if __name__ == "__main__":
    unittest.main()
