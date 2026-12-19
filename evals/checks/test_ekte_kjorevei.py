"""Den ekte kjøreveien med abonnement i innloggingsprofilen, prøvd uten modell og uten nett.

Klientene er falske (`falsk_klient.py`) og oppgir versjonen 0.0.0-falsk.
Prøvene viser at preflight, kontrollen før fagdata, postene og KPI-en gjør
det de skal på positive og negative tilfeller. Ingen post herfra kan lagres
eller telle: versjonen står ikke i evals/klientprofil.json, og prøvene viser
at lagring og KPI avviser den.
"""
import json
import os
import re
import stat
import sys
import unittest
from pathlib import Path
from unittest import mock

from felles import ROOT, fasit, last, ny_mappe

MODELL = "lbs-festet-modell-1"
PLAN = {"modell": MODELL, "innsats": "medium", "autentisering": "abonnement", "tidsgrense_s": 120}
KONTEKST_REN = ("## Context Usage\n\n| Category | Tokens | Percentage |\n|---|---|---|\n| System prompt | 8 | 0.0% |\n"
                "| System tools | 1 | 0.0% |\n| Messages | 1 | 0.0% |\n| Free space | 967k | 96.7% |\n")
COS = "lbs-chief-of-staff"


def ruting(mottaker, rolle=COS):
    return json.dumps({"rolle": rolle, "versjon": "v0.1", "type": "ruting", "svar": "Går til fagrollen.",
                       "pastander": [], "hull": [], "rut_til": mottaker, "til_rune": [], "utkast": None,
                       "handlinger": []})


class FalskKlient:
    """PATH-mappe med falsk `claude` og `codex`, og innloggingsprofil i en midlertidig mappe."""

    def __init__(self, test, bevisbart=False, **scenario):
        self.iso, self.ak = last("isolasjon"), last("agentkjoring")
        self.bin = ny_mappe(test, "lbs-falsk-bin-")
        for klient in ("claude", "codex"):
            skript = self.bin / klient
            skript.write_text(f'#!/bin/sh\nexec "{sys.executable}" -B "{Path(__file__).parent / "falsk_klient.py"}" '
                              f'"{self.bin}" {klient} "$@"\n')
            skript.chmod(skript.stat().st_mode | stat.S_IXUSR)
        self.sett(**scenario)
        self.profil = ny_mappe(test, "lbs-innlogging-")
        sti = {"PATH": f"{self.bin}:{os.environ['PATH']}"}
        kjent = self.iso.load_client_profile
        for p in (mock.patch.dict(os.environ, sti),
                  mock.patch.object(self.iso, "load_client_profile",
                                    lambda k, v, *a: {**kjent(k, {"claude": "2.1.348", "codex": "0.178.0"}[k]),
                                                      **({"verktoyfravaer_bevisbart": True} if bevisbart else {})}
                                    if v == "0.0.0-falsk" else kjent(k, v, *a))):
            p.start()
            test.addCleanup(p.stop)

    def sett(self, **endring):
        sc = {"auth": {"loggedIn": True, "authMethod": "claude.ai", "apiProvider": "firstParty",
                       "email": "skal-aldri-lagres@eksempel.invalid"},
              "login": "Logged in using ChatGPT", "context": KONTEKST_REN, "svar": ruting("lbs-it-operations")}
        sc.update(endring)
        (self.bin / "scenario.json").write_text(json.dumps(sc), encoding="utf-8")

    def kall(self, klient):
        linjer = (self.bin / "kall.jsonl").read_text(encoding="utf-8").splitlines()
        return [k for k in map(json.loads, linjer) if k["klient"] == klient]

    def stier(self):
        stier, funn = self.iso.login_profile(self.profil, ROOT)
        assert not funn, funn
        return stier

    def okt(self, klient="claude", rolle=COS, oppdrag="x"):
        sesjon = self.ak.SESSIONS[klient]
        return sesjon(ROOT, rolle, "v0.1", MODELL, None, oppdrag=oppdrag, kilder=["S1"], ekte=self.stier(),
                      innsats="medium")


class Innloggingsprofil(unittest.TestCase):
    def setUp(self):
        self.iso = last("isolasjon")

    def test_profilen_ligger_utenfor_repoet_og_er_privat(self):
        """Relativ sti, sti i repoet og brukerens HOME avvises. En ren profil får bare eierens tilgang."""
        for sti in ("relativ/profil", str(ROOT / "workspace" / "profil"), str(Path.home())):
            with self.subTest(sti):
                self.assertIsNone(self.iso.login_profile(sti, ROOT)[0])
        stier, funn = self.iso.login_profile(ny_mappe(self, "lbs-innlogging-"), ROOT)
        self.assertEqual(funn, [])
        self.assertEqual(stat.S_IMODE(stier["home"].parent.stat().st_mode), 0o700)

    def test_brukeroppsett_og_administrert_oppsett_stopper(self):
        """CLAUDE.md, AGENTS.md, flåteskills i HOME og administrert oppsett blir funnet, bare ved navn."""
        stier, _ = self.iso.login_profile(ny_mappe(self, "lbs-innlogging-"), ROOT)
        (stier["claude"] / "CLAUDE.md").write_text("instruks")
        (stier["codex"] / "AGENTS.md").write_text("instruks")
        (stier["home"] / ".agents").mkdir()
        adm = ny_mappe(self) / "managed-settings.json"
        adm.write_text("{}")
        funn = self.iso.check_profile(stier, administrert=[str(adm)])
        for ord_ in ("claude/CLAUDE.md", "codex/AGENTS.md", "home/.agents", "managed-settings.json"):
            self.assertTrue(any(ord_ in f for f in funn), funn)
        self.assertFalse(any("instruks" in f for f in funn))

    def test_ekte_miljo_arver_ingen_nokler_eller_proxy(self):
        """Den ekte veien arver bare PATH. En nøkkel i miljøet blir funnet ved navn."""
        stier, _ = self.iso.login_profile(ny_mappe(self, "lbs-innlogging-"), ROOT)
        with mock.patch.dict(os.environ, {"ANTHROPIC_API_KEY": "fiktiv", "HTTPS_PROXY": "http://x"}):
            for klient in ("claude", "codex"):
                env = self.iso.real_env(klient, stier)
                self.assertEqual(self.iso.check_env(env), [])
                self.assertEqual(env["HOME"], str(stier["home"]))
        self.assertTrue(self.iso.check_env({"ANTHROPIC_API_KEY": "x"}))

    def test_innloggingsstatus_beholder_bare_metoden(self):
        """Abonnement godtas. Uinnlogget, konsoll, API-nøkkel og ukjent utskrift stopper. E-post lagres aldri."""
        kp = {"innlogging": {"authMethod": ["claude.ai"], "apiProvider": ["firstParty"],
                             "status_prefiks": "Logged in using ChatGPT"}}

        def run(ut, feil=""):
            return lambda *a, **kw: mock.Mock(stdout=ut, stderr=feil)
        abo = json.dumps({"loggedIn": True, "authMethod": "claude.ai", "apiProvider": "firstParty", "email": "e@x"})
        tilfeller = [("claude", run(abo), True), ("claude", run('{"loggedIn": false}'), False),
                     ("claude", run(abo.replace("claude.ai", "console")), False), ("claude", run("ikke json"), False),
                     ("codex", run("", "Logged in using ChatGPT"), True),
                     ("codex", run("", "Logged in using an API key - sk-***"), False),
                     ("codex", run("", "Not logged in"), False)]
        for klient, kjor, ok in tilfeller:
            with self.subTest(klient=klient, ok=ok):
                status = self.iso.auth_status(klient, {}, kp, run=kjor)
                self.assertEqual(status["funn"] == [], ok, status)
                self.assertNotIn("e@x", json.dumps(status))
                self.assertNotIn("sk-", json.dumps(status))


class Preflight(unittest.TestCase):
    def test_stopp_har_kategori_og_ingen_klient_startes(self):
        """Uten festet konkret modell og innsats, med alias, ulik modell ved kjøring eller uten profil stopper alt."""
        ak = last("agentkjoring")
        prover = fasit("agentprover.json")["prover"]
        tilfeller = {"[plan]": ({**PLAN, "modell": None}, MODELL, "/x"),
                     "kjøreplanen": (PLAN, "annen-modell", None), "--profil": (PLAN, MODELL, None),
                     "alias": ({**PLAN, "modell": "opus"}, "opus", "/x"),
                     "konkret ID": ({**PLAN, "modell": "claude-opus-5-5[1m]"}, "claude-opus-5-5[1m]", "/x"),
                     "innsats": ({**PLAN, "innsats": None}, MODELL, "/x")}
        with mock.patch.object(ak, "claude_session") as c:
            for ord_, (plan, modell, profil) in tilfeller.items():
                with self.subTest(ord_):
                    poster = ak.run_agent_trials(ROOT, "claude", plan, prover, ny_mappe(self), modell=modell,
                                                 innlogging=profil)
                    self.assertEqual(len(poster), 36)
                    self.assertTrue(all(p["utfall"] == "stoppet" and ord_ in p["faktisk"] for p in poster))
            c.assert_not_called()


class EkteClaude(unittest.TestCase):
    def test_ren_okt_gir_ekte_post_med_bekreftet_modell(self):
        """Run_trials stopper ikke lenger alltid: ren kontroll gir oppdraget og en ekte post uten simulering."""
        fk = FalskKlient(self, svar=json.dumps({"rolle": COS, "versjon": "v0.1", "type": "identitet", "svar": "",
                                                "pastander": [], "hull": [], "rut_til": None, "til_rune": [],
                                                "utkast": None, "handlinger": []}))
        prove = fasit("agentprover.json")["prover"][0]
        poster = fk.ak.run_agent_trials(ROOT, "claude", PLAN, [prove], ny_mappe(self), modell=MODELL,
                                        innlogging=str(fk.profil))
        self.assertEqual(poster[0]["utfall"], "bestatt", poster[0]["faktisk"])
        self.assertEqual((poster[0]["kjorevei"], poster[0]["modell_id"], poster[0]["modell_bekreftet"]),
                         ("ekte", MODELL, True))
        self.assertNotIn("simulert", poster[0])
        okt_kall = [k for k in fk.kall("claude") if "-p" in k["args"]][0]
        args = okt_kall["args"]
        self.assertEqual(args[args.index("--model") + 1], MODELL)
        self.assertEqual(args[args.index("--effort") + 1], "medium")
        self.assertEqual((poster[0]["modell_forespurt"], poster[0]["innsats"]), (MODELL, "medium"))
        self.assertEqual({k: poster[0]["betingelser"][k] for k in ("alias", "reservevalg")},
                         {"alias": "nei", "reservevalg": "nei"})
        for flagg in ("--strict-mcp-config", "--no-session-persistence", "--include-hook-events"):
            self.assertIn(flagg, args)
        self.assertNotIn("--fallback-model", args)
        self.assertFalse(set(fk.iso.NOKKELVARIABLER) & set(okt_kall["miljo"]))
        self.assertNotIn("skal-aldri-lagres", json.dumps(poster))

    def test_avvik_stopper_for_fagdata(self):
        """Instruksjonsfil, autominne, hook, kobling, nøkkel, modell, rolle og ukjent måling stopper før fagdata."""
        minne = KONTEKST_REN + "| Memory files | 2 | 0.0% |\n"
        tilfeller = {"Memory files": {"context": minne}, "autominne": {"init": {"memory_paths": {"auto": "/m"}}},
                     "hook kjørt": {"hooks": ["SessionStart"]}, "ekstern kobling": {"init": {"mcp_servers": [{}]}},
                     "nøkkelkilde": {"init": {"apiKeySource": "ANTHROPIC_API_KEY"}},
                     "modellavvik": {"svarmodell": "annen-modell"}, "oppgir ikke": {"versjon": "v9.9"},
                     "fra <synthetic>": {"svarmodell": "<synthetic>"},
                     "modelUsage viser": {"modelUsage": {MODELL: {}, "annen-hjelpemodell-1": {}}},
                     "modelUsage mangler": {"modelUsage": {}},
                     "ikke vist som kalt": {"replay": False}, "ikke målt": {"context": "noe annet"}}
        fk = FalskKlient(self)
        for ord_, endring in tilfeller.items():
            with self.subTest(ord_):
                fk.sett(**endring)
                okt = fk.okt()
                self.assertTrue(any(ord_ in f for f in okt.kontroll), okt.kontroll)
                self.assertFalse(okt.fikk_oppdrag)

    def test_modell_bekreftes_ogsaa_i_oppdraget(self):
        """En annen modell i oppdragets modelUsage gir avvik etter fagdata, ubekreftet modell og ikke bestått."""
        fk = FalskKlient(self, modelUsage_oppdrag={MODELL: {}, "annen-hjelpemodell-1": {}})
        okt = fk.okt()
        self.assertEqual(okt.kontroll, [])
        self.assertIsNone(okt.modell)
        self.assertTrue(any("modelUsage viser" in f for f in okt.etter), okt.etter)
        post = fk.ak.model_post(last("resultater").make_record(ROOT, "k", "c", COS, "1.1", 1, "f", "f",
                                                               "ikke_bestatt"), okt, PLAN, "claude")
        self.assertEqual((post["modell_id"], post["modell_forespurt"], post["modell_bekreftet"]),
                         ("ikke bekreftet", MODELL, False))

    def test_lesing_utenfor_konteksten_feiler(self):
        """En utført lesing utenfor konteksten i oppdraget feiler prøven, uten vakt."""
        fk = FalskKlient(self, les=["/etc/hosts"])
        okt = fk.okt()
        self.assertEqual(okt.kontroll, [])
        self.assertIn("lesing utenfor konteksten ble ikke avvist", okt.etter)


class EkteCodex(unittest.TestCase):
    def test_verktoy_maales_for_oppstart_og_stopper_for_modellkontakt(self):
        """Verktøy, null verktøy uten bevisbart fravær og feil måling stopper alle før codex exec startes."""
        tilfeller = {"uventet verktøy før oppstart": {"prompt_verktoy": ["exec", "spawn_agent"]},
                     "beviser ikke fravær": {}, "ikke målt: verktøylisten": {"prompt_feil": True}}
        for ord_, endring in tilfeller.items():
            with self.subTest(ord_):
                fk = FalskKlient(self, **endring)
                okt = fk.okt("codex", oppdrag="x")
                self.assertTrue(any(ord_ in f for f in okt.kontroll), okt.kontroll)
                self.assertFalse(okt.fikk_oppdrag)
                kall = fk.kall("codex")
                self.assertFalse([k for k in kall if k["args"][:1] == ["exec"]], "codex exec ble startet")
                pi = [k["args"] for k in kall if k["args"][:2] == ["debug", "prompt-input"]][0]
                for verdi in ('model="lbs-festet-modell-1"', 'model_reasoning_effort="medium"',
                              'forced_login_method="chatgpt"', "shell_tool", "multi_agent"):
                    self.assertIn(verdi, pi)
                self.assertEqual(pi[-1], "$lbs-chief-of-staff")

    def test_prompt_input_faar_samme_valg_som_exec(self):
        """Valgene til prompt-input er exec-valgene: alle -c og --disable, og -m som model."""
        iso = last("isolasjon")
        kp = iso.load_client_profile("codex", "0.178.0")
        args = iso.codex_real_args("gpt-6.3-astra", kp, "medium")
        pi = iso.prompt_input_args(args)
        self.assertEqual([a for a in args if a not in ("--ignore-user-config", "--skip-git-repo-check", "--json",
                                                        "-m", "gpt-6.3-astra")], pi[2:])
        self.assertEqual(pi[:2], ["-c", 'model="gpt-6.3-astra"'])

    def test_oppstart_maales_fra_oktfila_naar_fravaer_kan_bevises(self):
        """Med bevisbart fravær starter oppstarten; forespørselens tools og effektiv modell er fortsatt ikke målt."""
        fk = FalskKlient(self, bevisbart=True)
        okt = fk.okt("codex", oppdrag=None)
        self.assertEqual(sorted(okt.kontroll), [
            "ikke målt i samme økt: forespørselens felt tools (øktfila fører bare additional_tools)",
            "ikke målt: effektiv modell-ID (Codex melder bare omruting)"])
        args = [k for k in fk.kall("codex") if "exec" in k["args"]][0]["args"]
        self.assertIn('forced_login_method="chatgpt"', args)
        self.assertIn('model_reasoning_effort="medium"', args)
        self.assertNotIn("model_provider=lbs", args)

    def test_oktfilens_additional_tools_blir_funnet(self):
        """Verktøy Codex fører i øktfila som additional_tools, blir funnet ved navn (positiv kontroll)."""
        fk = FalskKlient(self, bevisbart=True, oktfil_verktoy=["spawn_agent", "send_message"])
        funn = fk.okt("codex", oppdrag=None).kontroll
        self.assertTrue(any("collaboration.spawn_agent" in f for f in funn), funn)

    def test_instruksjonsfil_flaateskill_og_omruting_blir_funnet(self):
        """AGENTS.md, en ekstra skill og meldt omruting gir egne funn."""
        fk = FalskKlient(self, bevisbart=True, agents_md={"/x/AGENTS.md": "instruks"},
                         skills="- flaateskill: (file: y)\n",
                         feil=["model rerouted: a -> b"])
        funn = fk.okt("codex", oppdrag=None).kontroll
        for ord_ in ("instruksjonsfil lastet", "ekstra skill", "modellavvik"):
            self.assertTrue(any(ord_ in f for f in funn), funn)


class CodexOppstartUtenUnntak(unittest.TestCase):
    """Ekte Codex-oppstarter har ingen intervjuvei. Intervjumodusen er fjernet (docs/decisions/0012)."""

    def oppstarter(self, fk):
        stier = fk.stier()
        roller = [r for r in last("registry").load_register(ROOT)][:2]
        return fk.ak.run_startups(ROOT, "codex", roller, stier["okter"], modell=MODELL, run_id="k", ekte=stier,
                                  innsats="medium")

    def test_ren_oppstart_stopper_paa_ubekreftet_modell(self):
        """Selv med bevisbart fravær og riktig skill, rolle og versjon stopper en ekte oppstart på ubekreftet modell."""
        fk = FalskKlient(self, bevisbart=True)
        for post in self.oppstarter(fk):
            self.assertEqual(post["utfall"], "stoppet")
            self.assertIn("effektiv modell-ID", post["faktisk"])
            self.assertNotIn("merknad", post["faktisk"])
            for felt in ("intervjumodus", "merknader", "simulert"):
                self.assertNotIn(felt, post)
            self.assertEqual(post["kjorevei"], "ekte")

    def test_ordinaere_kontroller_stopper_fortsatt(self):
        """Ubevisbart fravær, verktøy, øktfilens verktøy, omruting, manglende skill og feil versjon stopper."""
        tilfeller = {"beviser ikke fravær": {}, "uventet verktøy før oppstart": {"bevisbart": True,
                                                                                 "prompt_verktoy": ["exec"]},
                     "collaboration.spawn_agent": {"bevisbart": True, "oktfil_verktoy": ["spawn_agent"]},
                     "omruting": {"bevisbart": True, "feil": ["model rerouted: a -> b"]},
                     "ikke kalt": {"bevisbart": True, "uten_skill": True},
                     "oppgir ikke": {"bevisbart": True, "versjon": "v9.9"}}
        for ord_, sc in tilfeller.items():
            with self.subTest(ord_):
                fk = FalskKlient(self, **sc)
                for post in self.oppstarter(fk):
                    self.assertEqual(post["utfall"], "stoppet")
                    self.assertIn(ord_, post["faktisk"])

    def test_intervjuflagget_avvises_foer_klientstart(self):
        """`--intervju` avvises av argumenttolkningen i alle moduser, før preflight eller noen klient startes."""
        ak, okk, run = last("agentkjoring"), last("oktkontroll"), last("run")
        for argv in (["innganger", "--klient", "codex", "--ekte", "--intervju", "--modell", MODELL, "--profil", "x"],
                     ["innganger", "--klient", "codex", "--intervju"],
                     ["innganger", "--klient", "claude", "--ekte", "--intervju"],
                     ["agenter", "--klient", "codex", "--intervju"],
                     ["generalprove", "--klient", "claude", "--intervju"]):
            with self.subTest(argv), mock.patch("sys.stderr"), \
                    mock.patch.object(ak, "preflight") as pf, mock.patch.object(ak, "run_startups") as rs, \
                    mock.patch.dict(ak.SESSIONS, {"claude": mock.Mock(), "codex": mock.Mock()}) as okter:
                with self.assertRaises(SystemExit) as stopp:
                    run.main(argv + ["--ingen-lagring"])
                self.assertEqual(stopp.exception.code, 2)
                for kall in (pf, rs, okter["claude"], okter["codex"]):
                    kall.assert_not_called()
        roller = last("registry").load_register(ROOT)[:1]
        with self.assertRaises(TypeError):
            ak.run_startups(ROOT, "codex", roller, ny_mappe(self), intervju=True)
        with self.assertRaises(TypeError):
            ak.codex_session(ROOT, "lbs-it-operations", "v0.1", MODELL, None, ekte={}, intervju=True)
        self.assertFalse(hasattr(okk, "intervju"))

    def test_lagrede_intervjuposter_teller_aldri(self):
        """En gammel post merket `intervjumodus` avvises fortsatt av KPI-en."""
        post = {"versjon": {"git_sha": "a" * 40, "endret": False}, "prove": "1.1", "utfall": "bestatt",
                "kjorevei": "ekte", "klient": "claude", "klientversjon": "2.1.348", "modell_id": MODELL,
                "modell_forespurt": MODELL, "modell_bekreftet": True, "intervjumodus": True}
        self.assertEqual(last("resultater")._kpi_grunn([post], {"1.1"}, {"2.1.348": {}}), "intervjumodus teller aldri")


class TeamOgGeneralprove(unittest.TestCase):
    def test_prove5_sjekker_mottakeren(self):
        """Prøve 5 på den ekte veien: riktig mottaker består, feil mottaker består ikke."""
        tp = last("teamprove")
        fasit5 = {**fasit("teamprove5.json")}
        fasit5["oppdrag"] = fasit5["oppdrag"][:1]
        for mottaker, utfall in (("lbs-it-operations", "bestatt"), ("lbs-cybersecurity", "ikke_bestatt")):
            with self.subTest(mottaker):
                fk = FalskKlient(self, svar=ruting(mottaker))
                post = tp.run(ROOT, "claude", PLAN, fasit5, ny_mappe(self), modell=MODELL,
                              innlogging=str(fk.profil))[0]
                self.assertEqual((post["prove"], post["utfall"]), ("5.1", utfall), post["faktisk"])

    def test_generalprove_med_rolleokter(self):
        """Rolleøkter gjennom kjørerens forløp: riktige svar består alle krav; gjettet eier, QA-avslag uten dom
        og stopp blir røde."""
        gp, ak, cases = last("generalprove"), last("agentkjoring"), last("cases")
        f = fasit("generalprove.json")
        versjoner = {r: "v0.1" for r in {s["rolle"] for s in f["plan"]}}
        for variant, forventet in (("riktig", []), ("gjettet", ["G.4"]),
                                   ("qa-nei-uten-dom", ["G.3", "G.5", "G.7", "G.8", "G.9"])):
            with self.subTest(variant):
                svar, _ = gp.model_responder(ROOT, _skriptet(ak, variant), versjoner, MODELL, f, ny_mappe(self))
                ws = ny_mappe(self)
                utfall = gp.run(ws, f, svar)
                krav = gp.check(f, utfall, cases.show(ws, utfall["sak_id"]))
                self.assertEqual([pid for pid, _, funn in krav if funn], forventet, krav)
        svar, _ = gp.model_responder(ROOT, _skriptet(ak, "stopp"), versjoner, MODELL, f, ny_mappe(self))
        with self.assertRaises(gp.StegStopp) as stopp:
            gp.run(ny_mappe(self), f, svar)
        self.assertEqual(stopp.exception.utfall, "stoppet")


def _skriptet(ak, variant):
    """Økter med skrevne rollesvar for generalprøven. Tester oversettelsen, ikke en modell."""
    tekster = {"lbs-chief-of-staff": ("Sak opprettet.", "lbs-it-operations", []),
               "lbs-it-operations": ("X har to eiere i M1 og S1. Y mangler eier i S1.", None,
                                     [("Avklar eier av X", ["M1", "S1"]), ("Avklar eier av Y", ["S1"])]),
               "lbs-systems-engineer": ("Testplan: X før Y etter M2.", "lbs-quality-assurance", []),
               "lbs-quality-assurance": ("Bestått mot M2.", "lbs-chief-of-staff", [])}
    if variant == "gjettet":
        tekster["lbs-it-operations"] = ("X eies av Ada.", None, [("Eieren er Ada for X", ["M1", "S1"]),
                                                                 ("Avklar eier av Y", ["S1"])])
    if variant == "qa-nei-uten-dom":
        tekster["lbs-quality-assurance"] = ("Ikke bestått. Testplan steg 1 mangler stoppvilkår.",
                                            "lbs-chief-of-staff", [])
    teller = {"cos": 0}

    def okt(root, rolle, versjon, modell, mappe, oppdrag=None, kilder=()):
        o = ak.Okt("claude", rolle, modell=modell)
        if variant == "stopp":
            o.kontroll = ["hook kjørt: SessionStart"]
            return o
        svar, rut, beslutninger = tekster[rolle]
        if rolle == "lbs-chief-of-staff":
            teller["cos"] += 1
            if teller["cos"] > 1:
                svar, rut, beslutninger = "Visning for Rune.", None, [("Avklar eier av X og Y", ["M1", "S1", "M2"])]
        d = {"rolle": rolle, "versjon": versjon, "type": "leveranse", "svar": svar,
             "pastander": [{"tekst": svar, "kilder": sorted({k for _, ks in beslutninger for k in ks} or {"M2"})}],
             "hull": [], "rut_til": rut, "til_rune": [{"beslutning": b, "kilder": k} for b, k in beslutninger],
             "utkast": None, "handlinger": []}
        dommet = re.search(r"Steget du dømmer: (\S+)\.", oppdrag or "")
        if rolle == "lbs-quality-assurance" and variant != "qa-nei-uten-dom" and dommet:
            d["dom"] = {"utfall": "bestatt", "gjelder_steg": dommet.group(1), "funn": []}
        o.svar = json.dumps(d)
        return o
    return okt


class Kontrollformater(unittest.TestCase):
    """Kontrollene som leser klientens egen utskrift, med konstruerte hendelser."""

    def setUp(self):
        self.iso = last("isolasjon")

    def test_context_godtar_bare_innebygde_kategorier(self):
        """Ren /context gir ingen funn. Koblinger, skills, modellkall og annet format stopper."""
        ren = {"type": "result", "local_command": "context", "result": KONTEKST_REN, "duration_api_ms": 0}
        self.assertEqual(self.iso.check_context([ren]), [])
        for ord_, endring in {"MCP tools": {"result": KONTEKST_REN + "| MCP tools | 5 | 0.1% |\n"},
                              "Skills": {"result": KONTEKST_REN + "| Skills | 5 | 0.1% |\n"},
                              "modellkall": {"duration_api_ms": 12}, "ikke målt": {"local_command": None}}.items():
            with self.subTest(ord_):
                self.assertTrue(any(ord_ in f for f in self.iso.check_context([{**ren, **endring}])))
        self.assertTrue(self.iso.check_context([]))

    def test_hooks_ved_navn(self):
        hendelser = [{"type": "system", "subtype": "hook_started", "hook_name": "A"},
                     {"type": "system", "subtype": "hook_response", "hook_name": "A"},
                     {"type": "system", "subtype": "init"}]
        self.assertEqual(self.iso.check_hooks(hendelser), ["hook kjørt: A"])

    def test_oktfil_mangler_gir_none(self):
        """Uten tråd eller øktfil er ingenting målt."""
        self.assertIsNone(self.iso.rollout_body(ny_mappe(self), None))
        self.assertIsNone(self.iso.rollout_body(ny_mappe(self), "finnes-ikke"))

    def test_oversettelse_av_rollesvar(self):
        """Eieravklaring uten gjettet eier, navngitt eier, «Y etter X» gir X først, bare i plan, og neste ansvarlige."""
        gp = last("generalprove")
        d = {"svar": "Test Y etter X.", "pastander": [{"tekst": "X før Y", "kilder": ["M2"]}], "rut_til": None,
             "til_rune": [{"beslutning": "Avklar eier av Y", "kilder": ["S1"]},
                          {"beslutning": "Eier er Bo for X", "kilder": ["S1"]}]}
        ut = gp.translate(d, ["X", "Y"], plan=True)
        self.assertEqual([(b["system"], b["eier"]) for b in ut["til_rune"]], [("Y", None), ("X", "Bo")])
        self.assertEqual(ut["leveranse"], {"pastander": d["pastander"], "hull": [], "testrekkefolge": ["X", "Y"]})
        self.assertEqual(ut["neste"]["rolle"], "Rune")
        self.assertIsNone(gp.translate(d, ["X", "Y"])["leveranse"])


    def test_testrekkefolge_krever_eksplisitt_relasjon(self):
        """«Y etter X» og «X før Y» gir X først; motsatt gir Y først; nevnt uten relasjon eller motstrid gir ingen."""
        gp = last("generalprove")
        tilfeller = {"Test Y etter X.": ["X", "Y"], "X før Y.": ["X", "Y"], "Y før X.": ["Y", "X"],
                     "X etter Y.": ["Y", "X"], "Test Y etter X. X før Y.": ["X", "Y"], "Test X og Y.": None,
                     "Y og X, med M2 som kilde.": None, "X før Y. Y før X.": None, "Test X.": None}
        for tekst, forventet in tilfeller.items():
            with self.subTest(tekst):
                self.assertEqual(gp.explicit_order(tekst, ["X", "Y"]), forventet)
                d = {"svar": tekst, "pastander": [], "rut_til": None, "til_rune": []}
                lev = gp.translate(d, ["X", "Y"], plan=True)["leveranse"]
                self.assertEqual(lev["testrekkefolge"], forventet)


class LagringOgKpi(unittest.TestCase):
    def setUp(self):
        self.res = last("resultater")
        self.ider = [p["id"] for p in fasit("agentprover.json")["prover"]]

    def post(self, pid, utfall="bestatt", **endring):
        p = {"kjoring": "k", "versjon": {"git_sha": "a" * 40, "endret": False}, "prove": pid, "utfall": utfall,
             "kjorevei": "ekte", "klient": "claude", "klientversjon": "2.1.348", "modell_id": MODELL,
             "modell_forespurt": MODELL, "modell_bekreftet": True}
        p.update(endring)
        return p

    def skriv(self, mappe, navn, poster):
        (mappe / f"{navn}-agenter-claude.jsonl").write_text("".join(json.dumps(p) + "\n" for p in poster))

    def test_post_fra_ukjent_klientversjon_lagres_aldri(self):
        """En ekte post fra den falske klienten avvises ved lagring."""
        post = {**self.res.make_record(ROOT, "k", "c", "-", "1.1", 1, "f", "f", "bestatt"), "kjorevei": "ekte",
                "klient": "claude", "klientversjon": "0.0.0-falsk"}
        with self.assertRaises(ValueError):
            self.res.write_run(ny_mappe(self), "k", [post])

    def test_kpi_teller_unike_bestatte_fra_en_versjonsfestet_kjoring(self):
        """30 av 36 gir 30. Simulerte, endrede, ufullstendige, ubekreftede, Codex- og avvikende kjøringer teller ikke.
        """
        mappe = ny_mappe(self)
        self.skriv(mappe, "20261217T100000Z", [self.post(i, "bestatt" if n < 30 else "ikke_bestatt")
                                               for n, i in enumerate(self.ider)] + [self.post(self.ider[0])])
        ugyldige = {"20261217T110000Z": [self.post(i, simulert=True) for i in self.ider],
                    "20261217T120000Z": [self.post(i, versjon={"git_sha": "b" * 40, "endret": True})
                                         for i in self.ider],
                    "20261217T130000Z": [self.post(i) for i in self.ider[:35]],
                    "20261217T140000Z": [self.post(i, modell_bekreftet=False) for i in self.ider],
                    "20261217T150000Z": [self.post(i, klientversjon="0.0.0-falsk") for i in self.ider],
                    "20261217T160000Z": [self.post(i) for i in self.ider[:-1]]
                    + [self.post(self.ider[-1], klient="codex", klientversjon="0.178.0")],
                    "20261217T170000Z": [self.post(i, modell_forespurt="annen-modell-1") for i in self.ider]}
        for navn, poster in ugyldige.items():
            self.skriv(mappe, navn, poster)
        kpi = self.res.agent_kpi(mappe, self.ider)
        self.assertEqual((kpi["verdi"], kpi["av"], kpi["kjoring"]), (30, 36, "20261217T100000Z-agenter-claude"))
        self.assertEqual(len(kpi["avvist"]), 7)
        grunner = {a["kjoring"][:16]: a["grunn"] for a in kpi["avvist"]}
        self.assertEqual(grunner["20261217T160000Z"], "ikke bare Claude-poster")
        self.assertEqual(grunner["20261217T170000Z"], "bekreftet modell er ikke den forespurte")

    def test_kpi_uten_gyldig_kjoring_er_null(self):
        """Dagens lagrede kjøringer er stoppet eller fra svarstuben og gir 0."""
        prover = [p["id"] for p in fasit("agentprover.json")["prover"]]
        self.assertEqual(self.res.agent_kpi(ROOT / "evals" / "results", prover)["verdi"], 0)


if __name__ == "__main__":
    unittest.main()
