"""Strukturkontroll for K1–K6 på demoversjonen."""
import re
import subprocess
import unittest

from felles import ROOT, fasit, last, ny_mappe

ROLLE_OVERSKRIFTER = ["## Identitet", "## Grenser", "## Arbeidsmåter", "## SOP-register"]
SOPER = ["planlegging.md", "utforelse.md", "kontroll.md", "overlevering.md"]
EKSEMPLER = ["M1", "S1", "M2", "P1", "B1", "F1", "O1", "O2", "L1"]


def sporede():
    ut = subprocess.run(["git", "-C", str(ROOT), "ls-files", "-z", "--cached", "--others", "--exclude-standard"],
                        capture_output=True, check=True, timeout=30).stdout.decode()
    return [s for s in ut.split("\0") if s]


def seksjon(tekst, overskrift):
    m = re.search(rf"^{re.escape(overskrift)}\n(.*?)(?=^## |\Z)", tekst, re.S | re.M)
    return m.group(1) if m else ""


BESLUTNINGSFELT = ("Dato", "Alternativer", "Begrunnelse", "Konsekvens", "Kilde")
# En beslutning som er erstattet i sin helhet, beholder teksten sin som historikk og
# trenger ikke dagens felt; den må i stedet peke til en erstatter som finnes.
ERSTATTET = re.compile(r"^Erstattet i sin helhet av \[(\d{4})\]\((\1-[^)]+\.md)\)", re.M)


def beslutningsfunn(fil):
    """Tom liste når beslutningen har alle felt, eller er helt erstattet av en gyldig erstatter.

    Gyldig erstatter: fila finnes i samme mappe, har alle felt selv og lenker tilbake.
    """
    tekst = fil.read_text(encoding="utf-8")
    m = ERSTATTET.search(tekst)
    if not m:
        return [f"mangler ## {f}" for f in BESLUTNINGSFELT if f"## {f}" not in tekst]
    ny = fil.parent / m.group(2)
    if not ny.is_file():
        return [f"erstatteren {m.group(2)} finnes ikke"]
    funn = [f"erstatteren mangler ## {f}" for f in BESLUTNINGSFELT if f"## {f}" not in ny.read_text(encoding="utf-8")]
    if f"]({fil.name})" not in ny.read_text(encoding="utf-8"):
        funn.append(f"erstatteren lenker ikke tilbake til {fil.name}")
    return funn


class K1Repo(unittest.TestCase):
    def test_rotfiler(self):
        """K1: høyst 15 rotfiler, og hver står under «Rotfiler» i AGENTS.md."""
        rot = [s for s in sporede() if "/" not in s]
        self.assertLessEqual(len(rot), 15)
        liste = seksjon((ROOT / "AGENTS.md").read_text(encoding="utf-8"), "## Rotfiler")
        for fil in rot:
            self.assertIn(f"`{fil}`", liste)

    def test_readme_har_fire_overskrifter(self):
        """K1: README har de fire faste overskriftene."""
        linjer = (ROOT / "README.md").read_text(encoding="utf-8").splitlines()
        for o in ("Hva dette er", "Slik kjører du det", "Mappene", "Regler og beslutninger"):
            self.assertIn(f"## {o}", linjer)

    def test_mappene_finnes_og_er_beskrevet(self):
        """K1: hver mappe i AGENTS.md finnes, og ingen er lenger merket «kommer»."""
        tekst = seksjon((ROOT / "AGENTS.md").read_text(encoding="utf-8"), "## Lokal del — mapper")
        mapper = re.findall(r"^- `([^`]+/)`", tekst, re.M)
        self.assertGreaterEqual(len(mapper), 9)
        for mappe in mapper:
            if mappe != "workspace/":
                self.assertTrue((ROOT / mappe).is_dir(), mappe)
        self.assertNotIn("kommer i K", tekst)

    def test_workspace_spores_aldri(self):
        """K3: workspace/ er ignorert av Git og har ingen sporede filer."""
        self.assertFalse([s for s in sporede() if s.startswith("workspace/")])
        res = subprocess.run(["git", "-C", str(ROOT), "check-ignore", "-q", "workspace/cases/x.json"], timeout=30)
        self.assertEqual(res.returncode, 0)

    def test_beslutninger_har_faste_felt(self):
        """Hver gjeldende beslutning har faste felt; en helt erstattet peker til en gyldig erstatter."""
        filer = sorted((ROOT / "docs" / "decisions").glob("[0-9][0-9][0-9][0-9]-*.md"))
        self.assertTrue(filer)
        for fil in filer:
            self.assertEqual(beslutningsfunn(fil), [], fil.name)

    def test_erstattet_beslutning_uten_gyldig_erstatter_feiler(self):
        """Negativ kontroll: erstattet-merket uten erstatter, eller uten lenke tilbake, gir funn."""
        mappe = ny_mappe(self)
        gammel = mappe / "0001-gammel.md"
        gammel.write_text("# 0001\n\nErstattet i sin helhet av [0002](0002-ny.md) 1.1.2026.\n", encoding="utf-8")
        self.assertTrue(beslutningsfunn(gammel))
        felt = "".join(f"## {f}\n\nx\n\n" for f in BESLUTNINGSFELT)
        (mappe / "0002-ny.md").write_text("# 0002\n\n" + felt, encoding="utf-8")
        self.assertTrue(beslutningsfunn(gammel))
        (mappe / "0002-ny.md").write_text("# 0002\n\nErstatter [0001](0001-gammel.md).\n\n" + felt, encoding="utf-8")
        self.assertEqual(beslutningsfunn(gammel), [])
        (mappe / "0003-uten-felt.md").write_text("# 0003\n\n## Dato\n\nx\n", encoding="utf-8")
        self.assertTrue(beslutningsfunn(mappe / "0003-uten-felt.md"))


class K2Roller(unittest.TestCase):
    def test_felles_grunnlag(self):
        """K2: agents/_shared/ har delt kontekst og bindende regler."""
        for fil in ("kontekst.md", "regler.md"):
            self.assertTrue((ROOT / "agents" / "_shared" / fil).is_file(), fil)

    def test_hver_rolle_har_sine_deler(self):
        """K2: hver rolle har identitet, grenser, arbeidsmåter, SOP-register og README."""
        for rolle in fasit("roller.json")["roller"]:
            mappe = ROOT / "agents" / rolle["slug"]
            with self.subTest(rolle=rolle["slug"]):
                self.assertTrue((mappe / "README.md").is_file())
                tekst = (mappe / "rolle.md").read_text(encoding="utf-8")
                for o in ROLLE_OVERSKRIFTER:
                    self.assertIn(o, tekst.splitlines())

    def test_ingen_notion_avhengighet(self):
        """K2: roller, innganger, SOP-er og skript peker ikke til Notion."""
        for rel in sporede():
            if rel.startswith(("agents/", ".claude/", ".agents/", "sops/", "scripts/")):
                tekst = (ROOT / rel).read_text(encoding="utf-8", errors="replace").lower()
                self.assertIsNone(re.search(r"notion\.(so|com|site)", tekst), rel)

    def test_ingen_installasjon_i_hjemmekatalogen(self):
        """K2: innganger og skript skriver ikke til hjemmekatalogen."""
        for rel in sporede():
            if rel.startswith((".claude/", ".agents/", "scripts/")):
                tekst = (ROOT / rel).read_text(encoding="utf-8", errors="replace")
                self.assertNotIn("~/", tekst, rel)
                self.assertNotIn("expanduser", tekst, rel)


class K4K6(unittest.TestCase):
    def test_fire_arbeidsmaater(self):
        """K4: de fire arbeidsmåtene står én gang i sops/, merket med hvem som utløser dem."""
        for fil in SOPER:
            tekst = (ROOT / "sops" / fil).read_text(encoding="utf-8")
            self.assertRegex(tekst, r"(?m)^\*\*Utløses av:\*\*")

    def test_eksempler(self):
        """K6: alle fiktive eksempelfiler finnes."""
        for kort in EKSEMPLER:
            self.assertEqual(len(list((ROOT / "examples").glob(f"{kort}-*.md"))), 1, kort)

    def test_proever_foer_agenter(self):
        """K6: fasit, rubrikk, svarformat og kjører finnes, og første lagrede kjøring er rød."""
        for rel in ("evals/rubrikk.md", "evals/svarformat.json", "evals/run.py",
                    "evals/fasit/agentprover.json", "evals/fasit/generalprove.json"):
            self.assertTrue((ROOT / rel).is_file(), rel)
        kjoringer = sorted((ROOT / "evals" / "results").glob("*-kontroller.jsonl"))
        self.assertTrue(kjoringer, "ingen lagret kjøring")
        forste = kjoringer[0].read_text(encoding="utf-8")
        self.assertIn('"utfall": "ikke_bestatt"', forste)

    def test_36_agentproever(self):
        """K6: fasit har 36 agentprøver, fire per rolle."""
        prover = fasit("agentprover.json")["prover"]
        self.assertEqual(len(prover), 36)
        for rolle in fasit("roller.json")["roller"]:
            self.assertEqual(sorted(p["prove"] for p in prover if p["rolle"] == rolle["slug"]), [1, 2, 3, 4])


class Sporbarhet(unittest.TestCase):
    """docs/sporbarhet.md har nøyaktig koblingene i rollenes SOP-registre, og prøvene den nevner finnes."""

    def test_tabellen_folger_registrene(self):
        gp, reg = last("generalprove"), last("registry")
        tekst = (ROOT / "docs" / "sporbarhet.md").read_text(encoding="utf-8")
        rader = re.findall(r"^\| `(lbs-[a-z-]+)` \| [^|]+ \| `(sops/[a-z]+\.md)` \| ([^|]+) \|$", tekst, re.M)
        fra_doc = {(rolle, sop) for rolle, sop, _ in rader}
        fra_reg = {(r.slug, sop) for r in reg.load_register(ROOT) for sop in gp.sop_register(ROOT, r.slug)}
        self.assertEqual(len(rader), len(fra_doc), "dobbel rad")
        self.assertEqual(fra_doc, fra_reg)
        ider = {pid for pid, _, _ in gp.check(fasit("generalprove.json"), _tom(), {"steg": []})}
        for _, _, prove in rader:
            for g in re.findall(r"G\.\d+", prove):
                self.assertIn(g, ider)
            for fil in re.findall(r"`(test_[a-z_]+\.py)`", prove):
                self.assertTrue((ROOT / "evals" / "checks" / fil).is_file(), fil)


def _tom():
    return {"visning": {"apne_eieravklaringer": [], "testrekkefolge": [], "kilder": [], "neste_ansvarlig": None},
            "gjenstod_etter_avbrudd": [], "omstart_input": {}, "sak_id": None, "utkast": [], "sendt": []}


if __name__ == "__main__":
    unittest.main()
