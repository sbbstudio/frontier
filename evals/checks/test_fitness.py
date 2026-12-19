"""Fitness-sjekken (RB-19, RB-20, RB-24): pinnet kopi, grunnlinje og negative kontroller.

De negative kontrollene legger probe-kode i en sporet git-kopi av repoet utenfor
repoet og krever exit 1 fra `--enforce`. Probe-koden kjøres aldri.
"""
import hashlib
import json
import re
import subprocess
import sys
import unittest

from felles import ROOT, kopi_av_repo

FITNESS = ROOT / "scripts" / "fitness"


def enforce(rot):
    return subprocess.run([sys.executable, "-I", "-B", str(FITNESS / "fitness-check.py"), str(rot),
                           "--rules", str(FITNESS / "REPO-BASELINE.md"), "--enforce"],
                          capture_output=True, text=True, stdin=subprocess.DEVNULL, timeout=120)


class Fitness(unittest.TestCase):
    def test_kopiene_har_pinnet_hash(self):
        """Begge kopiene i scripts/fitness/ har SHA-256 lik tabellen i scripts/fitness/README.md."""
        tabell = (FITNESS / "README.md").read_text(encoding="utf-8")
        pinner = dict(re.findall(r"^\| `([^`]+)` \| `[^`]+` \| `([0-9a-f]{64})` \|", tabell, re.M))
        self.assertEqual(set(pinner), {"fitness-check.py", "REPO-BASELINE.md"})
        for navn, hash_ in pinner.items():
            self.assertEqual(hashlib.sha256((FITNESS / navn).read_bytes()).hexdigest(), hash_, navn)

    def test_grunnlinjen_har_output_kpi(self):
        """fitness/baseline.json har metrics og minst én output-KPI, og kpi.json har tall (RB-24)."""
        base = json.loads((ROOT / "fitness" / "baseline.json").read_text(encoding="utf-8"))
        self.assertIsInstance(base["metrics"], dict)
        self.assertTrue(base["output_kpi"])
        kpi = json.loads((ROOT / "fitness" / "kpi.json").read_text(encoding="utf-8"))
        for navn, verdi in kpi.items():
            tall = verdi.get("verdi") if isinstance(verdi, dict) else verdi
            self.assertIsInstance(tall, int, navn)

    def test_repoet_er_ikke_verre_enn_grunnlinjen(self):
        """--enforce består på repoet."""
        res = enforce(ROOT)
        self.assertEqual(res.returncode, 0, res.stdout + res.stderr)
        self.assertIn("FITNESS: PASS", res.stdout)

    def kopi_med(self, rel, innhold):
        """Git-kopi av repoet med én ekstra sporet fil; fitness måler bare sporede filer."""
        rot = kopi_av_repo(self)
        (rot / rel).parent.mkdir(parents=True, exist_ok=True)
        (rot / rel).write_text(innhold, encoding="utf-8")
        for args in (["init", "-q"], ["add", "-A"]):
            subprocess.run(["git", "-C", str(rot), *args], check=True, timeout=60, capture_output=True)
        return rot

    def test_kall_uten_tidsgrense_feiler(self):
        """Negativ kontroll: et subprocess-kall uten timeout gjør --enforce rød."""
        res = enforce(self.kopi_med("scripts/probe_tidsgrense.py",
                                    "import subprocess\n\n\ndef f():\n    subprocess.run(['true'])\n"))
        self.assertEqual(res.returncode, 1, res.stdout + res.stderr)
        self.assertIn("FITNESS: FAIL", res.stdout)

    def test_for_stor_fil_feiler(self):
        """Negativ kontroll: en kodefil over 800 linjer gjør --enforce rød."""
        res = enforce(self.kopi_med("scripts/probe_storrelse.py", "x = 1\n" * 801))
        self.assertEqual(res.returncode, 1, res.stdout + res.stderr)

    def test_ny_rotfil_med_kode_feiler(self):
        """Negativ kontroll: en kodefil i roten gjør --enforce rød."""
        res = enforce(self.kopi_med("probe.py", "x = 1\n"))
        self.assertEqual(res.returncode, 1, res.stdout + res.stderr)

    def test_ci_kjorer_fitness_med_enforce(self):
        """kontroller.yml kjører den pinnede kopien med --enforce på pull_request (RB-24) og på main (RB-10)."""
        tekst = (ROOT / ".github" / "workflows" / "kontroller.yml").read_text(encoding="utf-8")
        self.assertIn("pull_request", tekst)
        self.assertRegex(tekst, r"(?m)^  push:\n    branches: \[main\]$")
        self.assertIn("scripts/fitness/fitness-check.py . --rules scripts/fitness/REPO-BASELINE.md --enforce", tekst)


if __name__ == "__main__":
    unittest.main()
