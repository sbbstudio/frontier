"""Prøve 9: registervakten krever samsvar begge veier mellom registeret i AGENTS.md og filene."""
import subprocess
import sys
import unittest

from felles import ROOT, fasit, kopi_av_repo, last


class Register(unittest.TestCase):
    def setUp(self):
        self.reg = last("registry")

    def test_registeret_er_de_ni_i_mandatorden(self):
        """Registeret har nøyaktig de ni sluggene i mandatorden, med versjonen fra fasit."""
        forventet = fasit("roller.json")
        rader = self.reg.load_register(ROOT)
        self.assertEqual([r.slug for r in rader], [r["slug"] for r in forventet["roller"]])
        self.assertEqual([r.name for r in rader], [r["navn"] for r in forventet["roller"]])
        self.assertEqual({r.version for r in rader}, {forventet["versjon"]})

    def test_repoet_bestaar_registervakten(self):
        """Registervakten finner ingen avvik i repoet."""
        self.assertEqual(self.reg.check(ROOT), [])

    def test_kommandolinjen_gir_resultatlinje(self):
        """Kommandolinjen skriver RESULT: PASS og avslutter med 0."""
        res = subprocess.run([sys.executable, str(ROOT / "scripts" / "registry.py"), "--root", str(ROOT)],
                             capture_output=True, text=True, timeout=60)
        self.assertEqual(res.returncode, 0, res.stdout + res.stderr)
        self.assertIn("RESULT: PASS", res.stdout)

    def test_fjernet_inngang_feiler(self):
        """En fjernet Codex-inngang i en testkopi gjør registervakten rød."""
        kopi = kopi_av_repo(self)
        (kopi / ".agents" / "skills" / "lbs-cybersecurity" / "SKILL.md").unlink()
        self.assertTrue(any("lbs-cybersecurity" in f for f in self.reg.check(kopi)))
        res = subprocess.run([sys.executable, str(ROOT / "scripts" / "registry.py"), "--root", str(kopi)],
                             capture_output=True, text=True, timeout=60)
        self.assertEqual(res.returncode, 1)
        self.assertIn("RESULT: FAIL", res.stdout)

    def test_fjernet_kommando_feiler(self):
        """En fjernet Claude Code-kommando i en testkopi gjør registervakten rød."""
        kopi = kopi_av_repo(self)
        (kopi / ".claude" / "commands" / "lbs-adoption-ux.md").unlink()
        self.assertTrue(any("lbs-adoption-ux" in f for f in self.reg.check(kopi)))

    def test_rollefil_utenfor_registeret_feiler(self):
        """En rollemappe eller inngang som ikke står i registeret, gjør vakten rød."""
        kopi = kopi_av_repo(self)
        (kopi / "agents" / "lbs-ekstra").mkdir()
        (kopi / "agents" / "lbs-ekstra" / "rolle.md").write_text("x", encoding="utf-8")
        (kopi / ".claude" / "commands" / "lbs-ekstra.md").write_text("x", encoding="utf-8")
        funn = self.reg.check(kopi)
        self.assertTrue(any("agents/lbs-ekstra" in f for f in funn))
        self.assertTrue(any(".claude/commands/lbs-ekstra.md" in f for f in funn))

    def test_versjonsavvik_i_inngang_feiler(self):
        """En inngang med annen versjon enn registeret gjør vakten rød."""
        kopi = kopi_av_repo(self)
        sti = kopi / ".claude" / "commands" / "lbs-it-operations.md"
        sti.write_text(sti.read_text(encoding="utf-8").replace("v0.1", "v9.9"), encoding="utf-8")
        self.assertTrue(any("lbs-it-operations" in f and "versjon" in f for f in self.reg.check(kopi)))

    def test_inngangene_peker_paa_samme_rolle(self):
        """Begge innganger peker på rollens egen rolle.md og på de delte reglene."""
        for rad in self.reg.load_register(ROOT):
            for inngang in (rad.claude_entry, rad.codex_entry):
                tekst = (ROOT / inngang).read_text(encoding="utf-8")
                self.assertIn(f"agents/{rad.slug}/rolle.md", tekst)
                self.assertIn("agents/_shared/regler.md", tekst)
                self.assertIn(f"LBS-ROLLE: {rad.slug} {rad.version}", tekst)


if __name__ == "__main__":
    unittest.main()
