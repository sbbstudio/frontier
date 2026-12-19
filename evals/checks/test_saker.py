"""K3: saksmodulen eier sak, lås, idempotente steg, utkast og eksportkontroll."""
import fcntl
import json
import subprocess
import sys
import time
import unittest
from unittest import mock

from felles import ROOT, last, ny_mappe, start_okt

COS = "lbs-chief-of-staff"
ITO = "lbs-it-operations"
PLAN = [{"id": "1", "nr": 1, "rolle": COS, "tekst": "Fordel"},
        {"id": "2", "nr": 2, "rolle": ITO, "tekst": "Kartlegg"}]


class Saker(unittest.TestCase):
    def setUp(self):
        self.cases = last("cases")
        self.ws = ny_mappe(self)
        self.okt = self.cases.session_for_pid(start_okt(self).pid)

    def ny_sak(self, nokkel="oppdrag-1"):
        return self.cases.create_case(self.ws, title="Systemoversikt", request_key=nokkel,
                                      owner_role=COS, session=self.okt, plan=PLAN)

    def test_sak_har_alle_felt(self):
        """Sak har stabil ID, én ansvarlig, status, kilder, steg, overtakelser, leveranser og neste handling."""
        sak = self.ny_sak()
        for felt in ("id", "ansvarlig", "status", "kilder", "steg", "overtakelser", "leveranser",
                     "neste_handling", "beslutningsko", "plan", "las", "generasjon"):
            self.assertIn(felt, sak)
        self.assertEqual(sak["ansvarlig"], COS)
        self.assertEqual(self.cases.show(self.ws, sak["id"])["id"], sak["id"])

    def test_opprett_er_idempotent(self):
        """Samme oppdrag to ganger gir én sak med samme ID."""
        a, b = self.ny_sak(), self.ny_sak()
        self.assertEqual(a["id"], b["id"])
        self.assertEqual(len(list((self.ws / "cases").glob("*.json"))), 1)

    def test_steg_er_idempotent(self):
        """Samme steg to ganger gir ett steg."""
        sak = self.ny_sak()
        las = sak["las"]
        for _ in range(2):
            self.cases.add_step(self.ws, sak["id"], las["id"], sak["generasjon"], step_id="1", role=COS,
                                summary="Fordelt til IT Operations", sources=["M1"])
        self.assertEqual([s["id"] for s in self.cases.show(self.ws, sak["id"])["steg"]], ["1"])

    def test_steg_med_annet_innhold_avvises(self):
        """Samme steg-ID med annet innhold avvises med E_STEG_KONFLIKT."""
        sak = self.ny_sak()
        las = sak["las"]
        self.cases.add_step(self.ws, sak["id"], las["id"], sak["generasjon"], step_id="1", role=COS,
                            summary="A", sources=["M1"])
        with self.assertRaises(self.cases.CaseError) as feil:
            self.cases.add_step(self.ws, sak["id"], las["id"], sak["generasjon"], step_id="1", role=COS,
                                summary="B", sources=["M1"])
        self.assertEqual(feil.exception.code, "E_STEG_KONFLIKT")

    def test_ny_eier_avvises_til_forste_har_sluppet(self):
        """Overtakelse mens låsen holdes avvises. Etter frigivelse går den."""
        sak = self.ny_sak()
        annen = self.cases.session_for_pid(start_okt(self).pid)
        with self.assertRaises(self.cases.CaseError) as feil:
            self.cases.take_over(self.ws, sak["id"], role=ITO, session=annen, reason="kartlegging")
        self.assertEqual(feil.exception.code, "E_LAAST")
        self.cases.release(self.ws, sak["id"], sak["las"]["id"], reason="fordelt", next_role=ITO)
        ny = self.cases.take_over(self.ws, sak["id"], role=ITO, session=annen, reason="kartlegging")
        self.assertEqual(ny["ansvarlig"], ITO)
        self.assertEqual(len(ny["overtakelser"]), 1)

    def test_gammel_generasjon_avvises_og_saken_er_uendret(self):
        """En økt med eldre generasjon får ikke skrive, og saken står uendret."""
        sak = self.ny_sak()
        gammel = sak["las"]
        self.cases.release(self.ws, sak["id"], gammel["id"], reason="fordelt", next_role=ITO)
        annen = self.cases.session_for_pid(start_okt(self).pid)
        self.cases.take_over(self.ws, sak["id"], role=ITO, session=annen, reason="kartlegging")
        for_skriving = (self.ws / "cases" / f"{sak['id']}.json").read_bytes()
        with self.assertRaises(self.cases.CaseError) as feil:
            self.cases.add_step(self.ws, sak["id"], gammel["id"], sak["generasjon"], step_id="x", role=COS,
                                summary="sen skriving", sources=[])
        self.assertEqual(feil.exception.code, "E_LAAS_FORELDET")
        self.assertEqual((self.ws / "cases" / f"{sak['id']}.json").read_bytes(), for_skriving)

    def test_samtidig_overtakelse_gir_en_eier(self):
        """To samtidige overtakelser gir nøyaktig én eier."""
        sak = self.ny_sak()
        self.cases.release(self.ws, sak["id"], sak["las"]["id"], reason="fordelt", next_role=ITO)
        okter = [start_okt(self) for _ in range(2)]
        start = time.time() + 1.0
        kode = ("import sys,time; sys.path.insert(0, sys.argv[1]); import cases;"
                "time.sleep(max(0, float(sys.argv[5]) - time.time()));"
                "sys.exit(cases.main(['take-over', '--workspace', sys.argv[2], '--case', sys.argv[3],"
                " '--role', sys.argv[4], '--session-pid', sys.argv[6], '--reason', 'samtidig']))")
        prosesser = []
        for rolle, okt in zip((ITO, "lbs-cybersecurity"), okter, strict=True):
            p = subprocess.Popen([sys.executable, "-c", kode, str(ROOT / "scripts"), str(self.ws), sak["id"],
                                  rolle, repr(start), str(okt.pid)], stdout=subprocess.PIPE, stderr=subprocess.PIPE)
            prosesser.append(p)
        # Begge er startet før noen ventes på, slik at overtakelsene faktisk er samtidige.
        for p in prosesser:
            p.communicate(timeout=30)
        koder = sorted(p.returncode for p in prosesser)
        self.assertEqual(koder, [0, 4])
        sluttsak = self.cases.show(self.ws, sak["id"])
        self.assertIn(sluttsak["ansvarlig"], (ITO, "lbs-cybersecurity"))
        self.assertEqual(len(sluttsak["overtakelser"]), 1)

    def test_eksport_avviser_privat_merking_uten_aa_gjengi(self):
        """Eksport av privat merket tekst avvises med E_PRIVAT, uten at verdien gjengis eller fila skrives."""
        verdi = "syntetisk" + str(time.time_ns())
        mal = ny_mappe(self) / "ut.md"
        with self.assertRaises(self.cases.CaseError) as feil:
            self.cases.export(f"Notat {self.cases.mark_private(verdi)}", mal, workspace=self.ws)
        self.assertEqual(feil.exception.code, "E_PRIVAT")
        self.assertNotIn(verdi, str(feil.exception))
        self.assertFalse(mal.exists())
        for logg in (self.ws / "logs").glob("*"):
            self.assertNotIn(verdi, logg.read_text(encoding="utf-8"))

    def test_eksport_skriver_ikke_inn_i_workspace(self):
        """Eksport er skriving til sporede filer. Et mål inne i workspace/ avvises med E_EKSPORT_MAL."""
        with self.assertRaises(self.cases.CaseError) as feil:
            self.cases.export("ren tekst", self.ws / "cases" / "x.md", workspace=self.ws)
        self.assertEqual(feil.exception.code, "E_EKSPORT_MAL")

    def test_utkast_lagres_bare_i_drafts_og_merkes(self):
        """Utkast lagres i workspace/drafts/, merket som utkast som ikke sendes."""
        sak = self.ny_sak()
        sti = self.cases.write_draft(self.ws, sak["id"], sak["las"]["id"], sak["generasjon"], recipient="Rune",
                                     text="Oppsummering")
        self.assertEqual(sti.parent, self.ws / "drafts")
        self.assertTrue(sti.read_text(encoding="utf-8").startswith("UTKAST"))

    def utkast(self, sak, tekst, mottaker="Rune"):
        return self.cases.write_draft(self.ws, sak["id"], sak["las"]["id"], sak["generasjon"], recipient=mottaker,
                                      text=tekst)

    def test_utkast_avviser_privat_merking_i_mottakeren(self):
        """Hele utkastet kontrolleres: privat merking i mottakeren gir E_PRIVAT, uten fil og uten gjengivelse."""
        sak = self.ny_sak()
        verdi = "syntetisk" + str(time.time_ns())
        with self.assertRaises(self.cases.CaseError) as feil:
            self.utkast(sak, "Oppsummering", mottaker=f"Rune {self.cases.mark_private(verdi)}")
        self.assertEqual(feil.exception.code, "E_PRIVAT")
        self.assertNotIn(verdi, str(feil.exception))
        self.assertEqual(list((self.ws / "drafts").iterdir()), [])

    def test_utkast_overskriver_ikke_ved_hull(self):
        """Et slettet eldre utkast gir et hull i nummereringen; neste utkast overskriver likevel ikke et annet."""
        sak = self.ny_sak()
        forste, andre = self.utkast(sak, "A"), self.utkast(sak, "B")
        forste.unlink()
        tredje = self.utkast(sak, "C")
        self.assertNotEqual(tredje, andre)
        self.assertIn("\nB\n", andre.read_text(encoding="utf-8"))
        self.assertIn("\nC\n", tredje.read_text(encoding="utf-8"))

    def test_utkast_overskriver_ikke_fil_som_kom_imens(self):
        """Lages målfila av en annen skriver mellom nummervalg og lagring, velges neste ledige nummer."""
        sak = self.ny_sak()
        ekte = self.cases._write_atomic
        kollisjon = []

        def annen_skriver_forst(sti, tekst, **kw):
            if not kollisjon:  # én fremmed fil, så neste nummer er ledig
                kollisjon.append(sti)
                sti.write_text("ANNEN SKRIVER", encoding="utf-8")
            return ekte(sti, tekst, **kw)

        with mock.patch.object(self.cases, "_write_atomic", annen_skriver_forst):
            sti = self.utkast(sak, "Oppsummering")
        filer = sorted(p.read_text(encoding="utf-8") for p in (self.ws / "drafts").glob("*.md"))
        self.assertIn("ANNEN SKRIVER", filer)
        self.assertIn("Oppsummering", sti.read_text(encoding="utf-8"))

    def test_utkast_holder_sakslaasen_under_eiersjekk_og_lagring(self):
        """Eiersjekken og lagringen skjer under samme fillås som overtakelse og frigivelse bruker."""
        sak = self.ny_sak()
        lasfil = self.ws / "cases" / f"{sak['id']}.lock"
        holdt = {}

        def laast():
            with open(lasfil, "a+") as f:
                try:
                    fcntl.flock(f, fcntl.LOCK_EX | fcntl.LOCK_NB)
                except BlockingIOError:
                    return True
                fcntl.flock(f, fcntl.LOCK_UN)
                return False

        def maal(navn):
            ekte = getattr(self.cases, navn)

            def innpakket(*a, **kw):
                holdt[navn] = laast()
                return ekte(*a, **kw)
            return mock.patch.object(self.cases, navn, innpakket)

        with maal("_read"), maal("_write_atomic"):
            self.utkast(sak, "Oppsummering")
        self.assertEqual(holdt, {"_read": True, "_write_atomic": True})

    def test_utkast_gir_opp_ved_vedvarende_kollisjon(self):
        """Kolliderer hvert forsøk, gir write_draft opp etter et fast antall med E_UTKAST_KOLLISJON uten skriving."""
        sak = self.ny_sak()
        forsok = []

        def alltid_opptatt(sti, tekst, **kw):
            forsok.append(sti)
            if len(forsok) > 10 * self.cases.DRAFT_MAX_ATTEMPTS:  # vern for prøven selv: rødt, ikke heng
                raise RuntimeError("write_draft gir aldri opp")
            raise FileExistsError(sti)

        with mock.patch.object(self.cases, "_write_atomic", alltid_opptatt), \
                self.assertRaises(self.cases.CaseError) as feil:
            self.utkast(sak, "Oppsummering")
        self.assertEqual(feil.exception.code, "E_UTKAST_KOLLISJON")
        self.assertEqual(len(forsok), self.cases.DRAFT_MAX_ATTEMPTS)
        self.assertEqual(list((self.ws / "drafts").iterdir()), [])

    def test_ugyldig_sak_id_laaser_ikke_utenfor_workspace(self):
        """En ugyldig sak-ID avvises med E_BRUK før noen låsfil lages, også når ID-en peker ut av workspace/."""
        rot = ny_mappe(self)
        ws = rot / "ws"
        sak = self.cases.create_case(ws, title="Systemoversikt", request_key="oppdrag-1", owner_role=COS,
                                     session=self.okt, plan=PLAN)
        annen = self.cases.session_for_pid(start_okt(self).pid)
        ugyldig = "../../utenfor-syntetisk"
        kall = {
            "add_step": lambda: self.cases.add_step(ws, ugyldig, sak["las"]["id"], 1, step_id="1", role=COS,
                                                    summary="s", sources=[]),
            "release": lambda: self.cases.release(ws, ugyldig, sak["las"]["id"], reason="r"),
            "force_release": lambda: self.cases.force_release(ws, ugyldig, sak["las"]["id"], COS, reason="r"),
            "take_over": lambda: self.cases.take_over(ws, ugyldig, role=ITO, session=annen, reason="r"),
            "write_draft": lambda: self.cases.write_draft(ws, ugyldig, sak["las"]["id"], 1, recipient="Rune",
                                                          text="t"),
        }
        for navn, fn in kall.items():
            with self.subTest(navn):
                with self.assertRaises(self.cases.CaseError) as feil:
                    fn()
                self.assertEqual(feil.exception.code, "E_BRUK")
        self.assertEqual(sorted(p.name for p in rot.iterdir()), ["ws"])
        self.assertEqual(sorted(p.name for p in (ws / "cases").iterdir()), [".opprett.lock", f"{sak['id']}.json"])

    def test_avvisningslogg_har_ikke_ugyldig_sak_id(self):
        """Avvist overtakelse og frigivelse logger ikke en ugyldig ID; en gyldig avvisning logges som før."""
        sak = self.ny_sak()
        annen = self.cases.session_for_pid(start_okt(self).pid)
        ugyldig = "SAK-syntetisk-" + str(time.time_ns())
        for fn in (lambda: self.cases.take_over(self.ws, ugyldig, role=ITO, session=annen, reason="r"),
                   lambda: self.cases.force_release(self.ws, ugyldig, "x", COS, reason="r")):
            with self.assertRaises(self.cases.CaseError) as feil:
                fn()
            self.assertEqual(feil.exception.code, "E_BRUK")
        with self.assertRaises(self.cases.CaseError):
            self.cases.take_over(self.ws, sak["id"], role=ITO, session=annen, reason="r")
        linjer = [json.loads(linje) for linje in
                  (self.ws / "logs" / "cases.jsonl").read_text(encoding="utf-8").splitlines()]
        self.assertNotIn(ugyldig, json.dumps(linjer))
        avvist = [linje for linje in linjer if linje["hendelse"].endswith("_avvist")]
        self.assertEqual([(a["hendelse"], a["sak"], a["kode"]) for a in avvist],
                         [("overtakelse_avvist", sak["id"], "E_LAAST")])

    def test_logg_har_ikke_fritekst(self):
        """Kjøreloggen har bare hendelser og ID-er, aldri sammendrag eller utkasttekst."""
        sak = self.ny_sak()
        self.cases.add_step(self.ws, sak["id"], sak["las"]["id"], sak["generasjon"], step_id="1", role=COS,
                            summary="SAMMENDRAG-SOM-IKKE-SKAL-LOGGES", sources=["M1"])
        logg = (self.ws / "logs" / "cases.jsonl").read_text(encoding="utf-8")
        self.assertNotIn("SAMMENDRAG-SOM-IKKE-SKAL-LOGGES", logg)
        for linje in logg.splitlines():
            self.assertIn("hendelse", json.loads(linje))

    def test_cli_krever_okt_pid(self):
        """Kommandolinjen krever --session-pid, fordi bare kjøreren kjenner økten sin."""
        kode = subprocess.run([sys.executable, str(ROOT / "scripts" / "cases.py"), "create", "--workspace",
                               str(self.ws), "--title", "t", "--request-key", "k", "--role", COS],
                              capture_output=True, timeout=30).returncode
        self.assertEqual(kode, 2)



class PrivatMarkor(unittest.TestCase):
    """R1 A1: formen `[[privat:<verdi>]]` er fast, og verdien kan ikke inneholde «]» (0003)."""

    def setUp(self):
        self.cases = last("cases")

    def test_verdi_med_hakeparentes_avvises_uten_gjengivelse(self):
        for verdi in ("a]b", "]", "x]]"):
            with self.subTest(verdi):
                with self.assertRaises(self.cases.CaseError) as feil:
                    self.cases.mark_private(verdi)
                self.assertEqual(feil.exception.code, "E_BRUK")
                self.assertNotIn(verdi, str(feil.exception))

    def test_hver_merking_fanges(self):
        for verdi in ("syntetisk" + "0f" * 16, "a b", "æøå", "[x", ""):
            with self.subTest(verdi):
                self.assertTrue(self.cases.has_private(self.cases.mark_private(verdi)))


if __name__ == "__main__":
    unittest.main()
