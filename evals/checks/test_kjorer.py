"""K6: kjøreren håndhever tidsgrensen, lagrer rensede resultater og endrer aldri README."""
import hashlib
import io
import subprocess
import sys
import time
import unittest
from contextlib import redirect_stdout
from pathlib import Path
from unittest import mock

from felles import ROOT, kopi_av_repo, last, ny_mappe

FELT = {"kjoring", "tid", "versjon", "kommando", "rolle", "prove", "forsok", "forventet", "faktisk", "utfall"}
# Utskriften fra `fitness-check.py --enforce` i kjøringen der BEDRE ble ført som årsak (20261216T162718Z).
FITNESS_BRUDD = ("BEDRE: test_ratio 0.337 → 0.36; repoets CTO kan stramme grunnlinjen med --write-baseline\n"
                 "KPI agentprover_bestatt: grunnlinje 0, nå 0 (varsles, sperrer ikke)\n"
                 "REGEL: Del 2 regel 6: dype moduler, tak på linjer per fil (RB-19)\n"
                 "BRØT: max_file_lines 557 → 600 (grunnlinje → nå)\n"
                 "KOSTER: Den største fila vokser; den blir dyrere å lese og vanskeligere å dele etter sømmer.\n"
                 "FITNESS: FAIL (1 verre enn grunnlinjen)\n")


class Tidsgrense(unittest.TestCase):
    def test_overskridelse_er_feil(self):
        """En klient som går over tidsgrensen, stoppes og markeres som tidsgrense."""
        iso = last("isolasjon")
        start = time.time()
        res = iso.run_client([sys.executable, "-c", "import time; time.sleep(30)"], env=None, cwd=None, timeout=1)
        self.assertTrue(res.timed_out)
        self.assertLess(time.time() - start, 15)

    def test_barneprosesser_stoppes(self):
        """Tidsgrensen stopper også prosesser klienten har startet."""
        iso = last("isolasjon")
        merke = ny_mappe(self) / "barn.pid"
        kode = ("import subprocess,sys,time;"
                "p=subprocess.Popen([sys.executable,'-c','import time; time.sleep(60)']);"
                f"open({str(merke)!r},'w').write(str(p.pid)); time.sleep(60)")
        iso.run_client([sys.executable, "-c", kode], env=None, cwd=None, timeout=2)
        barn = int(merke.read_text())
        time.sleep(0.5)
        status = subprocess.run(["ps", "-o", "stat=", "-p", str(barn)], capture_output=True, text=True,
                                timeout=30).stdout.strip()
        self.assertTrue(status in ("", "Z") or status.startswith("Z"), "barneprosessen lever fortsatt")

    def test_standardgrensen_er_120_sekunder(self):
        """Standard tidsgrense er 120 sekunder."""
        self.assertEqual(last("isolasjon").TIMEOUT_S, 120)


class Resultater(unittest.TestCase):
    def setUp(self):
        self.res = last("resultater")

    def test_post_har_alle_felt(self):
        """En resultatpost har versjon, kommando, rolle, prøve, forsøk, forventet og faktisk utfall."""
        post = self.res.make_record(ROOT, "k1", "python3 evals/run.py kontroller", "-", "x", 1, "f", "f", "bestatt")
        self.assertEqual(set(post), FELT)

    def test_modellpost_krever_kjoremiljo(self):
        """En modellpost uten modell-ID, klient, klientversjon eller Git-SHA avvises."""
        post = self.res.make_record(ROOT, "k1", "c", "lbs-it-operations", "2.1", 1, "f", "f", "bestatt")
        with self.assertRaises(ValueError):
            self.res.add_model_context(post, {"modell_id": "m", "klient": "claude"})
        full = self.res.add_model_context(post, {"modell_id": "m", "modell_forespurt": "m", "innsats": "medium",
                                                 "betingelser": {"alias": "nei"}, "klient": "claude",
                                                 "klientversjon": "1", "claude_code_versjon": "1",
                                                 "tidsgrense_s": 120})
        self.assertEqual(full["tidsgrense_s"], 120)
        self.assertIn("git_sha", full["versjon"])

    def test_resultater_gaar_gjennom_eksportkontrollen(self):
        """Et resultat med privat merking avvises før skriving."""
        cases = last("cases")
        kopi = ny_mappe(self)
        (kopi / "evals" / "results").mkdir(parents=True)
        post = self.res.make_record(ROOT, "k1", "c", "-", "x", 1, "f", "x " + cases.mark_private("v"), "feil")
        with self.assertRaises(cases.CaseError):
            self.res.write_run(kopi, "k1-kontroller", [post])
        self.assertEqual(list((kopi / "evals" / "results").iterdir()), [])

    def test_kjoreren_endrer_aldri_readme(self):
        """Lagring av en kjøring endrer ikke README, og kjøreren åpner aldri README."""
        kopi = kopi_av_repo(self)
        for_ = hashlib.sha256((kopi / "README.md").read_bytes()).hexdigest()
        post = self.res.make_record(kopi, "k1", "c", "-", "x", 1, "f", "f", "bestatt")
        self.res.write_run(kopi, "20990101T000000Z-kontroller", [post])
        self.assertEqual(hashlib.sha256((kopi / "README.md").read_bytes()).hexdigest(), for_)
        for fil in ("run.py", "resultater.py", "agentkjoring.py"):
            self.assertNotIn("README", (ROOT / "evals" / fil).read_text(encoding="utf-8"))

    def test_bevisst_feil_blir_rod(self):
        """En bevisst feil i en testkopi gir rødt resultat fra kjøreren."""
        kopi = kopi_av_repo(self)
        (kopi / ".agents" / "skills" / "lbs-ai-governance" / "SKILL.md").unlink()
        res = subprocess.run([sys.executable, "-B", str(kopi / "evals" / "run.py"), "kontroller", "--utvalg",
                              "test_register", "--ingen-lagring"], capture_output=True, text=True, timeout=300)
        self.assertEqual(res.returncode, 1, res.stdout[-2000:])
        self.assertIn("ikke_bestatt", res.stdout)

    def test_historisk_rekkefolge(self):
        """Lagrede kjøringer står i tidsrekkefølge, og den første er rød."""
        filer = sorted((ROOT / "evals" / "results").glob("*-kontroller.jsonl"))
        self.assertTrue(filer)
        tider = [f.name.split("-")[0] for f in filer]
        self.assertEqual(tider, sorted(tider))
        self.assertIn('"utfall": "ikke_bestatt"', filer[0].read_text(encoding="utf-8"))

    def test_egne_resultater_gjor_ikke_versjonen_endret(self):
        """Endringer i evals/results/ teller ikke som endret versjon; andre sporede filer gjør det."""
        repo = ny_mappe(self)
        (repo / "evals" / "results").mkdir(parents=True)
        for rel in ("evals/results/oversikt.md", "fil.md"):
            (repo / rel).write_text("a", encoding="utf-8")
        for args in (["init", "-q"], ["add", "-A"],
                     ["-c", "user.name=t", "-c", "user.email=t@invalid", "commit", "-qm", "t"]):
            subprocess.run(["git", "-C", str(repo), *args], check=True, capture_output=True, timeout=30)
        (repo / "evals" / "results" / "oversikt.md").write_text("b", encoding="utf-8")
        self.assertFalse(self.res.version(repo)["endret"])
        (repo / "fil.md").write_text("b", encoding="utf-8")
        self.assertTrue(self.res.version(repo)["endret"])

    def test_resultater_har_ingen_lokale_stier(self):
        """Lagrede resultater er renset for lokale stier og hjemmekatalog."""
        for fil in (ROOT / "evals" / "results").glob("*"):
            tekst = fil.read_text(encoding="utf-8")
            for monster in ("/Users/", "/private/", "/var/folders/", "/home/"):
                self.assertNotIn(monster, tekst, fil.name)



class Feilmelding(unittest.TestCase):
    """Resultatposten fører årsaken fra en flerlinjet feilmelding, renset for stier og høyst 200 tegn."""

    def post(self, forste, andre, melding=None):
        """Kjører én prøve som feiler med assertEqual(forste, andre, melding) gjennom kjørerens samler."""
        run = last("run")

        class Prove(unittest.TestCase):
            def test_x(self):
                self.assertEqual(forste, andre, melding)

        samler = run._Samler(unittest.runner._WritelnDecorator(io.StringIO()), False, 0, run_id="k", kommando="c")
        Prove("test_x").run(samler)
        self.assertEqual(len(samler.poster), 1)
        return samler.poster[0]

    def test_brudd_etter_bedre_blir_aarsaken(self):
        """Fitness-utskriften med BEDRE før BRØT fører BRØT og FAIL som årsak, ikke BEDRE."""
        post = self.post(1, 0, FITNESS_BRUDD)
        self.assertEqual(post["utfall"], "ikke_bestatt")
        self.assertEqual(post["faktisk"], "AssertionError: 1 != 0 : BRØT: max_file_lines 557 → 600 (grunnlinje → nå)"
                                          " | FITNESS: FAIL (1 verre enn grunnlinjen)")

    def test_aarsaken_er_renset_og_avgrenset(self):
        """En lokal sti i årsakslinjen renses, og mange årsakslinjer kuttes ved 200 tegn."""
        sti = f"{Path.home()}/lbs-privat/fil.py"
        faktisk = self.post(1, 0, f"BEDRE: x\nBRØT: {sti} vokser\n" + "BRØT: y\n" * 60)["faktisk"]
        self.assertTrue(faktisk.startswith("AssertionError: 1 != 0 : BRØT: <lokal>"), faktisk)
        self.assertNotIn(str(Path.home()), faktisk)
        self.assertEqual(len(faktisk), 200)

    def test_uten_aarsakslinjer_foeres_forste_linje(self):
        """En flerlinjet melding uten brudd i noen linje gir første linje, som før."""
        faktisk = self.post([1, 2], [1, 3])["faktisk"]
        self.assertTrue(faktisk.startswith("AssertionError: Lists differ: [1, 2] != [1, 3]"), faktisk)
        self.assertNotIn("|", faktisk)


class SimulerteSvar(unittest.TestCase):
    """Svarstubveien merkes «Simulerte svar» i terminalen, og simulerte og ekte oppstarter holdes atskilt."""

    def kjor(self, argv):
        run, ak = last("run"), last("agentkjoring")
        roller = last("registry").load_register(ROOT)[:1]
        post = last("resultater").make_record(ROOT, "k", "c", roller[0].slug, "oppstart", 1, "f", "f", "bestatt")
        ut = io.StringIO()
        with mock.patch.object(ak, "run_startups", return_value=[post]) as rs, \
                mock.patch.object(ak, "preflight", return_value=(None, ["[plan] prøve"])), redirect_stdout(ut):
            kode = run.main(argv + ["--ingen-lagring"])
        return kode, ut.getvalue(), rs

    def test_svarstubveien_viser_merket(self):
        """`innganger` uten --ekte skriver «Simulerte svar» og ingen modellkontakt før start og i oppsummeringen."""
        for klient in ("codex", "claude"):
            with self.subTest(klient):
                kode, ut, rs = self.kjor(["innganger", "--klient", klient])
                self.assertEqual(kode, 0, ut)
                linjer = ut.splitlines()
                self.assertTrue(linjer[0].startswith("Simulerte svar: "), ut)
                self.assertIn("ingen modellkontakt", linjer[0])
                self.assertIn("(Simulerte svar, ingen modellkontakt)", linjer[-1])
                self.assertIsNone(rs.call_args.kwargs.get("ekte"))

    def test_ekte_vei_har_ikke_merket(self):
        """`innganger --ekte` merkes aldri som simulert; her stopper preflight før klienten."""
        kode, ut, rs = self.kjor(["innganger", "--klient", "codex", "--ekte", "--modell", "m", "--profil", "p"])
        self.assertEqual(kode, 1)
        self.assertNotIn("Simulerte svar", ut)
        rs.assert_not_called()

    def test_postene_skiller_simulert_og_ekte(self):
        """Svarstubens oppstartspost har ingen kjørevei og sier at ingen modell ble kalt; den ekte har `kjorevei`."""
        ak = last("agentkjoring")
        roller = last("registry").load_register(ROOT)[:1]

        def okt(*_a, **_kw):
            return ak.Okt("codex", roller[0].slug, klientversjon="0.0.0-falsk", maaling={"verktoy": []})
        simulert = ak.run_startups(ROOT, "codex", roller, ny_mappe(self), session=okt)[0]
        ekte = ak.run_startups(ROOT, "codex", roller, ny_mappe(self), modell="m", session=okt, ekte={"okter": "x"},
                               innsats="medium")[0]
        self.assertNotIn("kjorevei", simulert)
        self.assertEqual(simulert["modell"], "ingen modell kalt (lokal svarstub)")
        self.assertEqual(ekte["kjorevei"], "ekte")
        self.assertNotIn("svarstub", ekte["modell"])


if __name__ == "__main__":
    unittest.main()
