"""Grunnfilsjekken (scripts/grunnfiler.py): positiv kjøring og de negative kontrollene fra PR #1.

Hver negative kontroll bryter én ting i en git-kopi av grunnfilene utenfor repoet
og krever at nøyaktig den sjekken blir rød, med exit 1 fra kommandolinjen.
"""
import re
import shutil
import subprocess
import sys
import unittest

from felles import ROOT, last, ny_mappe

SKRIPT = ROOT / "scripts" / "grunnfiler.py"


def kjor_cli(rot):
    return subprocess.run([sys.executable, "-B", str(SKRIPT), str(rot)], capture_output=True, text=True,
                          stdin=subprocess.DEVNULL, timeout=60)


class Grunnfiler(unittest.TestCase):
    def setUp(self):
        self.gf = last("grunnfiler")

    def kopi(self):
        """Git-kopi av grunnfilene alene: krever ingenting fra K2–K6."""
        rot = ny_mappe(self, "lbs-grunnfiler-")
        for navn in self.gf.GRUNNFILER:
            (rot / navn).parent.mkdir(parents=True, exist_ok=True)
            shutil.copyfile(ROOT / navn, rot / navn)
        subprocess.run(["git", "-C", str(rot), "init", "-q"], check=True, timeout=30)
        subprocess.run(["git", "-C", str(rot), "add", "-A"], check=True, timeout=30)
        return rot

    def bare_feil(self, rot, navn, detalj):
        """Kommandolinjen gir exit 1, og nøyaktig sjekken `navn` er rød med `detalj`."""
        res = kjor_cli(rot)
        self.assertEqual(res.returncode, 1, res.stdout)
        feil = [linje for linje in res.stdout.splitlines() if linje.startswith("FEIL")]
        self.assertEqual(feil, [f"FEIL {navn}: {detalj}"])
        self.assertIn("RESULT: FAIL (1 av 5)", res.stdout)

    def endre(self, rot, navn, gammel, ny):
        sti = rot / navn
        tekst = sti.read_text(encoding="utf-8")
        self.assertIn(gammel, tekst)
        sti.write_text(tekst.replace(gammel, ny), encoding="utf-8")

    def test_repoet_bestar(self):
        """Grunnfilsjekken består på repoet selv, med fem OK-linjer og exit 0."""
        res = kjor_cli(ROOT)
        self.assertEqual(res.returncode, 0, res.stdout)
        self.assertEqual(len(re.findall(r"(?m)^OK   ", res.stdout)), 5)
        self.assertIn("RESULT: PASS", res.stdout)

    def test_bare_grunnfilene_bestar(self):
        """Grunnfilene alene består; sjekken krever ingenting fra K2–K6."""
        self.assertTrue(all(ok for _, ok, _ in self.gf.kjor(self.kopi())))

    def test_a_ordliste_mangler(self):
        """a: docs/CONTEXT.md slettet gir rød grunnfiler."""
        rot = self.kopi()
        (rot / "docs" / "CONTEXT.md").unlink()
        self.bare_feil(rot, "grunnfiler", "mangler docs/CONTEXT.md")

    def test_b_readme_overskrift_endret(self):
        """b: en endret README-overskrift gir rød readme-overskrifter."""
        rot = self.kopi()
        self.endre(rot, "README.md", "## Mappene\n", "## Mapper\n")
        self.bare_feil(rot, "readme-overskrifter", "mangler ## Mappene")

    def test_c_norsk_og_engelsk_blandet(self):
        """c: norske og engelske overskrifter blandet gir rød readme-overskrifter."""
        rot = self.kopi()
        self.endre(rot, "README.md", "## Mappene\n", "## Folders\n")
        self.bare_feil(rot, "readme-overskrifter", "blander norske og engelske overskrifter")

    def test_d_claude_prosapeker(self):
        """d: CLAUDE.md som prosapeker gir rød claude-peker-pa-agents."""
        rot = self.kopi()
        (rot / "CLAUDE.md").write_text("Les AGENTS.md.\n", encoding="utf-8")
        self.bare_feil(rot, "claude-peker-pa-agents", "er ikke nøyaktig @AGENTS.md")

    def test_e_workspace_ikke_ignorert(self):
        """e: workspace/ kommentert ut i .gitignore gir rød workspace-ignorert."""
        rot = self.kopi()
        self.endre(rot, ".gitignore", "\nworkspace/\n", "\n# workspace/\n")
        self.bare_feil(rot, "workspace-ignorert", "workspace/ er ikke ignorert")

    def test_f_fil_tvunget_sporet(self):
        """f: en fil tvunget sporet under workspace/ gir rød workspace-ignorert."""
        rot = self.kopi()
        (rot / "workspace").mkdir()
        (rot / "workspace" / "sak.md").write_text("syntetisk\n", encoding="utf-8")
        subprocess.run(["git", "-C", str(rot), "add", "-f", "workspace/sak.md"], check=True, timeout=30)
        self.bare_feil(rot, "workspace-ignorert", "sporet under workspace/: workspace/sak.md")

    def test_g_duplikat_slug(self):
        """g: to like slugger i registeret gir rød register-slugs-unike."""
        rot = self.kopi()
        self.endre(rot, "AGENTS.md", "| `lbs-it-operations` |", "| `lbs-chief-of-staff` |")
        self.bare_feil(rot, "register-slugs-unike", "duplikate slugs: lbs-chief-of-staff")

    def test_h_en_rolle_bestar(self):
        """h: et register med én rolle består; antallet roller er fritt."""
        rot = self.kopi()
        tekst = (rot / "AGENTS.md").read_text(encoding="utf-8")
        tekst = re.sub(r"(?m)^\| [2-9] \|.*\n", "", tekst)
        (rot / "AGENTS.md").write_text(tekst, encoding="utf-8")
        self.assertIn("1 unike slugs", dict((n, d) for n, _, d in self.gf.kjor(rot))["register-slugs-unike"])
        self.assertEqual(kjor_cli(rot).returncode, 0)

    def test_i_register_overskrift_mangler(self):
        """i: uten «## Register» gir rød register-slugs-unike."""
        rot = self.kopi()
        self.endre(rot, "AGENTS.md", "## Register\n", "## Roller\n")
        self.bare_feil(rot, "register-slugs-unike", "fant ingen tabell med kolonnen Slug under ## Register")

    def test_j_ti_roller_uten_rollefiler_bestar(self):
        """j: ti roller i registeret uten rollefiler består; rollefilene er registervaktens sak."""
        rot = self.kopi()
        self.endre(rot, "AGENTS.md", "| 9 | Quality Assurance |",
                   "| 10 | Ekstra | `lbs-ekstra` | x | x | x |\n| 9 | Quality Assurance |")
        self.assertIn("10 unike slugs", dict((n, d) for n, _, d in self.gf.kjor(rot))["register-slugs-unike"])
        self.assertEqual(kjor_cli(rot).returncode, 0)

    def test_workflow_kaller_bare_modulen(self):
        """Workflowen grunnfiler.yml kaller bare modulen; ingen sjekklogikk står i YAML."""
        tekst = (ROOT / ".github" / "workflows" / "grunnfiler.yml").read_text(encoding="utf-8")
        self.assertIn("run: python3 -B scripts/grunnfiler.py", tekst)
        self.assertNotIn("shell: python3", tekst)
        self.assertNotIn("import ", tekst)


if __name__ == "__main__":
    unittest.main()
