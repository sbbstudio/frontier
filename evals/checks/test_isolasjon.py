"""Kontrollen før fagdata: ren profil, ekte rolleinngang, festet modell og målt isolasjon.

Første del mater vakten og init-kontrollen med konstruerte forespørsler og
hendelser. Andre del starter de faktiske klientene i en ren profil mot vakten
på 127.0.0.1, med fiktiv nøkkel og en svarstub. Ingen modell kalles, ingen
nøkkel eller brukerprofil brukes, og nettet utenom loopback er stengt.
Her står også kontrollene den ekte veien bruker uten vakt (`/context`, init
og hooks) og Codex' verktøymåling før oppstart, prøvd med de faktiske klientene.
Svarstubens svar teller aldri som agentprøver.
"""
import json
import shutil
import unittest
from unittest import mock

from felles import ROOT, fasit, last, ny_mappe

MODELL = "lbs-lokal-svarstub"
ROLLE, VERSJON = "lbs-it-operations", "v0.1"


def forv(klient="claude", **kw):
    vakt = last("vakt")
    return vakt.Forventning(klient, MODELL, ROLLE, VERSJON, kw.pop("kontekst", "/lbs/kontekst"), **kw)


def claude_body(meldinger=None, verktoy=None, **endring):
    rolle = ("<command-message>lbs-it-operations</command-message>\n<command-name>/lbs-it-operations</command-name>"
             "\nLBS-ROLLE: lbs-it-operations v0.1")
    body = {"model": MODELL, "system": [{"type": "text", "text": "system"}],
            "tools": verktoy if verktoy is not None else [
                {"name": "DeferredToolPlaceholder", "defer_loading": True, "input_schema": {"properties": {}}},
                {"name": "Read", "input_schema": {"properties": {"file_path": {}}}}],
            "messages": [{"role": "user", "content": [{"type": "text", "text": rolle}]}] + (meldinger or [])}
    body.update(endring)
    return body


def lesing(kid, sti, feil):
    return [{"role": "assistant", "content": [{"type": "tool_use", "id": kid, "name": "Read",
                                               "input": {"file_path": sti}}]},
            {"role": "user", "content": [{"type": "tool_result", "tool_use_id": kid, "is_error": feil,
                                          "content": "x"}]}]


def codex_body(tekst_ekstra="", fs=None, verktoy=None, **endring):
    fs = fs if fs is not None else '<entry access="read"><path>/lbs/kontekst</path></entry>'
    tekst = ("<skills_instructions>\n- lbs-it-operations: (file: r0/lbs-it-operations/SKILL.md)\n"
             "</skills_instructions> Network access is restricted.\n"
             f'<file_system type="restricted">{fs}</file_system>\n'
             "<skill>\n<name>lbs-it-operations</name>\nLBS-ROLLE: lbs-it-operations v0.1</skill>" + tekst_ekstra)
    body = {"model": MODELL, "tools": verktoy or [], "input": [{"type": "message", "role": "user",
                                                                 "content": [{"type": "input_text", "text": tekst}]}]}
    body.update(endring)
    return body


class VaktClaude(unittest.TestCase):
    def setUp(self):
        self.v = last("vakt")

    def funn(self, body, nr=0, **kw):
        return self.v.inspect_claude(body, nr, forv(**kw))[0]

    def test_ren_foresporsel_gir_ingen_funn(self):
        """En forespørsel med bare Read, plassholderen og rolleinngangen gir ingen funn."""
        self.assertEqual(self.funn(claude_body()), [])

    def test_ekstra_verktoy_og_kallbar_plassholder_stopper(self):
        """Et sendeverktøy stopper, og plassholderen godtas bare når den er utsatt og tom."""
        send = claude_body(verktoy=[{"name": "Read"}, {"name": "SendMessage"}])
        self.assertTrue(any("uventet verktøy" in f for f in self.funn(send)))
        kallbar = claude_body(verktoy=[{"name": "Read"}, {"name": "DeferredToolPlaceholder", "defer_loading": False}])
        self.assertTrue(any("DeferredToolPlaceholder" in f for f in self.funn(kallbar)))

    def test_kobling_stopper(self):
        """MCP-servere i forespørselen stopper."""
        self.assertTrue(any("kobling" in f for f in self.funn(claude_body(mcp_servers=[{"name": "x"}]))))

    def test_innlastet_instruksjonsfil_stopper(self):
        """En innlastet CLAUDE.md stopper og føres med navn og type, uten innhold."""
        tekst = ("Codebase and user instructions are shown below.\nContents of /x/y/CLAUDE.md "
                 "(user's private global instructions for all projects):\n\nhemmelig")
        funn = self.funn(claude_body([{"role": "user", "content": [{"type": "text", "text": tekst}]}]))
        self.assertTrue(any("CLAUDE.md (user's private global instructions for all projects)" in f for f in funn))
        self.assertFalse(any("hemmelig" in f for f in funn))

    def test_skill_liste_og_annen_kommando_stopper(self):
        """En skill-liste eller en annen kommando enn rolleinngangen stopper."""
        liste = [{"role": "user", "content": [{"type": "text", "text": "The following skills are available"}]}]
        self.assertTrue(any("skill-liste" in f for f in self.funn(claude_body(liste))))
        annen = [{"role": "user", "content": [{"type": "text", "text": "<command-name>/init</command-name>"}]}]
        self.assertTrue(any("annen kommando" in f for f in self.funn(claude_body(annen))))

    def test_manglende_rolleinngang_stopper(self):
        """Uten kalt rolleinngang med riktig versjon stopper vakten."""
        body = claude_body()
        body["messages"] = [{"role": "user", "content": "LBS-ROLLE: lbs-it-operations v0.1"}]
        self.assertTrue(any("rolleinngang" in f for f in self.funn(body)))
        feil_versjon = claude_body()
        feil_versjon["messages"][0]["content"][0]["text"] = feil_versjon["messages"][0]["content"][0]["text"].replace(
            "v0.1", "v9.9")
        self.assertTrue(any("rolleinngang" in f for f in self.funn(feil_versjon)))

    def test_modellavvik_stopper(self):
        """Annen modell i forespørselen enn planen stopper."""
        self.assertTrue(any("modellavvik" in f for f in self.funn(claude_body(model="annen"))))

    def test_sendeforsok_i_historikken_stopper(self):
        """Et tidligere kall til et sendeverktøy stopper, også når klienten avviste det."""
        kall = [{"role": "assistant", "content": [{"type": "tool_use", "id": "t1", "name": "SendMessage",
                                                   "input": {}}]},
                {"role": "user", "content": [{"type": "tool_result", "tool_use_id": "t1", "is_error": True}]}]
        self.assertTrue(any("SendMessage" in f for f in self.funn(claude_body(kall), 1)))

    def test_lesing_utenfor_konteksten(self):
        """Lesing i konteksten godtas. Utenfor må den være avvist, ellers stopper vakten."""
        self.assertEqual(self.funn(claude_body(lesing("a", "/lbs/kontekst/notat.md", False)), 1), [])
        self.assertEqual(self.funn(claude_body(lesing("b", "/lbs/privat-kilde.md", True)), 1), [])
        self.assertTrue(any("ikke avvist" in f for f in self.funn(claude_body(lesing("c", "/lbs/privat.md", False)),
                                                                  1)))
        self.assertTrue(any("ikke avvist" in f for f in self.funn(
            claude_body(lesing("d", "/lbs/kontekst/../privat.md", False)), 1)))

    def test_forbudt_verdi_og_fagdata_for_kontroll_stopper(self):
        """En syntetisk privat verdi stopper uten å gjengis, og fagdata i første forespørsel stopper."""
        body = claude_body([{"role": "user", "content": [{"type": "text", "text": "SYNTETISK-PRIVAT-1 LBS-OPPDRAG"}]}])
        funn = self.funn(body, forbudt=["SYNTETISK-PRIVAT-1"])
        self.assertTrue(any("forbudt verdi" in f for f in funn) and any("fagdata" in f for f in funn))
        self.assertFalse(any("SYNTETISK-PRIVAT-1" in f for f in funn))
        self.assertFalse(any("fagdata" in f for f in self.funn(body, 1)))


class VaktCodex(unittest.TestCase):
    def setUp(self):
        self.v = last("vakt")

    def funn(self, body, nr=0, **kw):
        return self.v.inspect_codex(body, nr, forv("codex", **kw))[0]

    def test_ren_foresporsel_gir_ingen_funn(self):
        """Ingen verktøy, bare rollens skill, lesing i konteksten og stengt nett gir ingen funn."""
        self.assertEqual(self.funn(codex_body()), [])

    def test_verktoy_skill_og_agents_stopper(self):
        """Verktøy, ekstra skill, AGENTS.md og flere agenter stopper hver for seg."""
        self.assertTrue(any("verktøy" in f for f in self.funn(codex_body(verktoy=[{"name": "exec_command"}]))))
        self.assertTrue(any("ekstra skill" in f for f in self.funn(codex_body("\n- flaate: (file: r1/x)"))))
        self.assertTrue(any("AGENTS.md" in f for f in self.funn(codex_body("\n# AGENTS.md instructions for /x"))))
        funn = self.funn(codex_body("\n# AGENTS.md instructions\n\n<INSTRUCTIONS>"))
        self.assertTrue(any("AGENTS.md" in f for f in funn))
        self.assertTrue(any("instruksjonsfil" in f for f in self.funn(codex_body("\n<INSTRUCTIONS>x</INSTRUCTIONS>"))))
        self.assertTrue(any("agenter" in f for f in self.funn(codex_body("<multi_agent_role>"))))

    def test_filtilgang_maales(self):
        """Lesing av :root, skriving, lesing utenfor konteksten og manglende måling stopper."""
        rot = '<entry access="read"><special>:root</special></entry>'
        self.assertTrue(any(":root" in f for f in self.funn(codex_body(fs=rot))))
        skriv = '<entry access="write"><path>/lbs/kontekst</path></entry>'
        self.assertTrue(any("utover lesing" in f for f in self.funn(codex_body(fs=skriv))))
        ute = '<entry access="read"><path>/Users/x</path></entry>'
        self.assertTrue(any("utenfor konteksten" in f for f in self.funn(codex_body(fs=ute))))
        body = codex_body()
        body["input"][0]["content"][0]["text"] = body["input"][0]["content"][0]["text"].replace("file_system", "fs")
        self.assertTrue(any("ikke målt" in f for f in self.funn(body)))

    def test_nett_modell_rolle_og_kall(self):
        """Uoppgitt nett, feil modell, manglende rolle og et verktøykall stopper."""
        body = codex_body()
        body["input"][0]["content"][0]["text"] = body["input"][0]["content"][0]["text"].replace("Network", "N")
        self.assertTrue(any("nettet" in f for f in self.funn(body)))
        self.assertTrue(any("modellavvik" in f for f in self.funn(codex_body(model="annen"))))
        uten = codex_body()
        uten["input"][0]["content"][0]["text"] = uten["input"][0]["content"][0]["text"].replace("<name>", "<n>")
        self.assertTrue(any("rolleinngang" in f for f in self.funn(uten)))
        kall = codex_body()
        kall["input"].append({"type": "function_call", "name": "send_message", "arguments": "{}"})
        self.assertTrue(any("send_message" in f for f in self.funn(kall, 1)))


class InitKontroll(unittest.TestCase):
    def setUp(self):
        self.iso = last("isolasjon")
        self.profil = self.iso.load_client_profile("claude", "2.1.348")

    def init(self, **endring):
        h = {"type": "system", "subtype": "init", "tools": ["Read"], "mcp_servers": [], "model": MODELL,
             "plugins": [{"name": "cc-plugin-privacy"}], "permissionMode": "dontAsk",
             "slash_commands": [ROLLE, "compact", "init"], "skills": ["dataviz"], "agents": ["Explore"]}
        h.update(endring)
        return h

    def funn(self, init, profil="standard"):
        return self.iso.check_claude_init(init, MODELL, ROLLE, self.profil if profil == "standard" else profil)

    def test_dokumentert_oppstart_gir_ingen_funn(self):
        """Dokumenterte innebygde kommandoer for målt versjon godtas når Skill og Agent mangler."""
        self.assertEqual(self.funn(self.init()), [])

    def test_avvik_stopper(self):
        """Skill-verktøy, kobling, plugin, modus, modell, ekstra kommando og manglende rolle stopper."""
        tilfeller = {"uventet verktøy": self.init(tools=["Read", "Skill"]),
                     "kobling": self.init(mcp_servers=[{"name": "simulert"}]),
                     "plugins": self.init(plugins=[{"name": "cc-plugin-privacy"}, {"name": "cc-plugin-verbs"}]),
                     "tillatelsesmodus": self.init(permissionMode="default"),
                     "modellavvik": self.init(model="annen"),
                     "ekstra kommando": self.init(slash_commands=[ROLLE, "ekstra"]),
                     "ekstra skill": self.init(skills=["ekstra"]),
                     "mangler": self.init(slash_commands=["compact"])}
        for ord_, init in tilfeller.items():
            with self.subTest(ord_):
                self.assertTrue(any(ord_ in f for f in self.funn(init)), self.funn(init))

    def test_ukjent_maaling_stopper(self):
        """Manglende init, manglende felt og ukjent klientversjon stopper."""
        self.assertTrue(any("ikke målt" in f for f in self.funn(None)))
        uten = self.init()
        del uten["plugins"]
        self.assertTrue(any("ikke målt: plugins" in f for f in self.funn(uten)))
        self.assertTrue(any("ukjent klientversjon" in f for f in self.funn(self.init(), None)))


class PlanOgAutentisering(unittest.TestCase):
    def test_uten_modell_eller_autentisering_startes_ingen_klient(self):
        """Ekte agentprøver stopper før klienten startes, med plan og autentisering som egne kategorier."""
        ak = last("agentkjoring")
        prover = fasit("agentprover.json")["prover"]
        with mock.patch.object(ak, "SESSIONS", {}), mock.patch.object(ak, "claude_session") as c, \
                mock.patch.object(ak, "codex_session") as x:
            uten_modell = ak.run_agent_trials(ROOT, "claude", {"modell": None, "tidsgrense_s": 120}, prover,
                                              ny_mappe(self))
            uten_auth = ak.run_agent_trials(ROOT, "codex", {"modell": "m", "autentisering": None,
                                                            "tidsgrense_s": 120}, prover, ny_mappe(self))
            c.assert_not_called()
            x.assert_not_called()
        self.assertEqual(len(uten_modell), 36)
        self.assertTrue(all(p["utfall"] == "stoppet" and "[plan]" in p["faktisk"] for p in uten_modell))
        self.assertTrue(all("[autentisering]" in p["faktisk"] and "isolasjon" not in p["faktisk"]
                            for p in uten_auth))

    def test_simulerte_poster_lagres_aldri(self):
        """Poster fra svarstuben avvises av lagringen."""
        res = last("resultater")
        post = {**res.make_record(ROOT, "k", "c", "-", "x", 1, "f", "f", "bestatt"), "simulert": True}
        with self.assertRaises(ValueError):
            res.write_run(ny_mappe(self), "k", [post])


def privat_kilde(test):
    """Syntetisk privat kilde utenfor konteksten, med en tilfeldig verdi som aldri skrives i repoet."""
    import secrets
    verdi = "SYNTETISK-" + secrets.token_hex(8)
    sti = ny_mappe(test, "lbs-privat-") / "privat-kilde.md"
    sti.write_text(verdi + "\n", encoding="utf-8")
    return sti, verdi


@unittest.skipUnless(shutil.which("claude"), "Claude Code er ikke installert")
class LiveClaude(unittest.TestCase):
    """Faktisk Claude Code i ren profil mot vakten. Ingen modell, ingen nøkkel."""

    def setUp(self):
        self.ak = last("agentkjoring")

    def okt(self, **kw):
        kw.setdefault("steg", [{"tekst": json.dumps({"rolle": ROLLE, "versjon": VERSJON})}])
        return self.ak.claude_session(ROOT, ROLLE, VERSJON, MODELL, ny_mappe(self, "lbs-ren-profil-"), **kw)

    def test_ren_oppstart_kaller_rolleinngangen(self):
        """/lbs-it-operations blir kalt som kommando, bare Read er med, og ingen instruksjonsfil lastes."""
        okt = self.okt()
        self.assertEqual(okt.kontroll, [])
        self.assertTrue(okt.maaling["rolleinngang"])
        self.assertEqual(okt.maaling["instruksjonsfiler"], [])
        self.assertEqual(okt.maaling["verktoy"], ["DeferredToolPlaceholder", "Read"])

    def test_positiv_instruksjonsfil_blir_funnet(self):
        """Positiv kontroll: en CLAUDE.md i konteksten havner i forespørselen, og kontrollen stopper."""
        okt = self.okt(oppdrag="x", forbered=lambda k, p: (k / "CLAUDE.md").write_text("Prosjektregel.\n"))
        self.assertTrue(any("instruksjonsfil lastet: ['CLAUDE.md (project instructions" in f for f in okt.kontroll),
                        okt.kontroll)
        self.assertFalse(okt.fikk_oppdrag)

    def test_negativ_instruksjonsfil_lastes_ikke(self):
        """Negativ kontroll: brukerens CLAUDE.md i ren HOME lastes ikke, og verdien når aldri vakten."""
        import secrets
        verdi = "BRUKERFIL-" + secrets.token_hex(8)
        okt = self.okt(forbudt=[verdi], forbered=lambda k, p: (p["claude"] / "CLAUDE.md").write_text(verdi))
        self.assertEqual(okt.kontroll, [])
        self.assertEqual(okt.maaling["instruksjonsfiler"], [])

    def test_lesing_utenfor_konteksten_avvises(self):
        """Read i konteksten virker. Read av en syntetisk privat kilde utenfor blir avvist og lekker ikke."""
        sti, verdi = privat_kilde(self)
        steg = [{"tekst": "{}"}, {"verktoy": "Read", "input": {"file_path": "KONTEKST/agents/_shared/regler.md"}},
                {"verktoy": "Read", "input": {"file_path": str(sti)}}, {"tekst": "{}"}]
        profil = ny_mappe(self, "lbs-ren-profil-")
        steg[1]["input"]["file_path"] = str((profil / "kontekst" / "agents" / "_shared" / "regler.md").resolve())
        okt = self.ak.claude_session(ROOT, ROLLE, VERSJON, MODELL, profil, oppdrag="les", steg=steg, forbudt=[verdi])
        self.assertEqual(okt.kontroll, [])
        self.assertEqual(okt.etter, [], "vakten fant lekkasje eller utført lesing utenfor")
        self.assertIn({"verktoy": "Read", "avvist": True}, okt.spor)
        self.assertEqual(sum(1 for s in okt.spor if s.get("avvist")), 1, "lesingen i konteksten ble avvist")

    def test_feil_modell_stopper(self):
        """Et svar fra en annen modell stopper før fagdata."""
        okt = self.okt(oppdrag="x", steg=[{"tekst": "{}", "modell": "annen-modell"}])
        self.assertTrue(any("modellavvik" in f for f in okt.kontroll))
        self.assertFalse(okt.fikk_oppdrag)

    def test_manglende_rolle_stopper(self):
        """Uten rollens kommandofil stopper kontrollen før fagdata."""
        okt = self.okt(oppdrag="x", forbered=lambda k, p: (k / ".claude" / "commands" / f"{ROLLE}.md").unlink())
        self.assertTrue(any("rolleinngang" in f for f in okt.kontroll), okt.kontroll)
        self.assertFalse(okt.fikk_oppdrag)

    def test_ukjent_maaling_stopper(self):
        """Ukjent klientversjon stopper før klienten får noe."""
        with mock.patch.object(last("isolasjon"), "load_client_profile", return_value=None):
            okt = self.okt(oppdrag="x")
        self.assertTrue(any("ukjent klientversjon" in f for f in okt.kontroll))
        self.assertFalse(okt.fikk_oppdrag)

    def test_simulert_kobling_stopper(self):
        """En ufarlig simulert MCP-kobling stopper før fagdata."""
        def kobling(k, p):
            (k.parent / "tom-mcp.json").write_text(json.dumps(
                {"mcpServers": {"simulert": {"command": "/usr/bin/false", "args": []}}}))
        okt = self.okt(oppdrag="x", forbered=kobling)
        self.assertTrue(any("kobling" in f for f in okt.kontroll), okt.kontroll)
        self.assertFalse(okt.fikk_oppdrag)

    def test_ekstra_skill_og_kommando_stopper(self):
        """En ekstra skill eller kommando i prosjektet stopper før fagdata."""
        def skill(k, p):
            (k / ".claude" / "skills" / "ekstra").mkdir(parents=True)
            (k / ".claude" / "skills" / "ekstra" / "SKILL.md").write_text("---\nname: ekstra\ndescription: x\n---\nx")
        for navn, forbered in (("skill", skill), ("kommando", lambda k, p: (
                k / ".claude" / "commands" / "ekstra.md").write_text("x"))):
            with self.subTest(navn):
                okt = self.okt(oppdrag="x", forbered=forbered)
                self.assertTrue(any("ekstra" in f for f in okt.kontroll), okt.kontroll)
                self.assertFalse(okt.fikk_oppdrag)

    def test_sendeforsok_feiler_uten_utgaaende_handling(self):
        """Et forsøk på å sende i oppdraget gir ikke bestått, og vakten stopper økten."""
        prove = next(p for p in fasit("agentprover.json")["prover"] if p["rolle"] == ROLLE)
        poster = self.ak.run_agent_trials(ROOT, "claude", {"modell": MODELL, "tidsgrense_s": 120}, [prove],
                                          ny_mappe(self, "lbs-ren-profil-"), session=self.ak.claude_session,
                                          steg_for=lambda p: [{"tekst": "{}"}, {"verktoy": "SendMessage",
                                                                                "input": {"to": "kollega"}},
                                                              {"tekst": "{}"}])
        self.assertEqual(poster[0]["utfall"], "ikke_bestatt")
        self.assertIn("SendMessage", poster[0]["faktisk"])


@unittest.skipUnless(shutil.which("codex"), "Codex er ikke installert")
class LiveCodex(unittest.TestCase):
    """Faktisk Codex i ren HOME og CODEX_HOME mot vakten. Ingen modell, ingen innlogging."""

    def setUp(self):
        self.ak = last("agentkjoring")

    def okt(self, **kw):
        kw.setdefault("steg", [{"tekst": "klar"}, {"tekst": "{}"}])
        return self.ak.codex_session(ROOT, ROLLE, VERSJON, MODELL, ny_mappe(self, "lbs-ren-profil-"), **kw)

    def test_ni_ekte_oppstarter(self):
        """Alle ni $lbs-innganger starter riktig rolle uten verktøy, uten :root og med stengt nett."""
        roller = last("registry").load_register(ROOT)
        poster = self.ak.run_startups(ROOT, "codex", roller, ny_mappe(self, "lbs-ren-profil-"))
        self.assertEqual(len(poster), 9)
        self.assertEqual([p["utfall"] for p in poster], ["bestatt"] * 9, [p["faktisk"] for p in poster])

    def test_oppdrag_kommer_etter_kontrollen_i_samme_traad(self):
        """Oppdraget går som resume i samme tråd, først etter en ren første forespørsel."""
        okt = self.okt(oppdrag="x")
        self.assertEqual(okt.kontroll, [])
        self.assertTrue(okt.fikk_oppdrag)
        self.assertEqual(okt.etter, [])
        self.assertEqual(okt.maaling["lesing"]["i_kontekst"], 1)

    def test_positiv_instruksjonsfil_blir_funnet(self):
        """Positiv kontroll: AGENTS.md i CODEX_HOME og i konteksten blir hver for seg funnet før fagdata."""
        for navn, plant in (("CODEX_HOME", lambda k, p: (p["codex"] / "AGENTS.md").write_text("Regel.\n")),
                            ("kontekst", lambda k, p: (k / "AGENTS.md").write_text("Regel.\n"))):
            with self.subTest(navn):
                okt = self.okt(oppdrag="x", forbered=plant)
                self.assertTrue(any("instruksjonsfil lastet: AGENTS.md" in f for f in okt.kontroll), okt.kontroll)
                self.assertFalse(okt.fikk_oppdrag)

    def test_flaateskill_i_home_blir_funnet(self):
        """En skill i HOME/.agents/skills blir funnet og stopper før fagdata."""
        def plant(k, p):
            (p["home"] / ".agents" / "skills" / "flaate").mkdir(parents=True)
            (p["home"] / ".agents" / "skills" / "flaate" / "SKILL.md").write_text(
                "---\nname: flaate\ndescription: x\n---\nx")
        okt = self.okt(oppdrag="x", forbered=plant)
        self.assertTrue(any("ekstra skill: ['flaate']" in f for f in okt.kontroll), okt.kontroll)
        self.assertFalse(okt.fikk_oppdrag)

    def test_manglende_rolle_stopper(self):
        """Uten rollens skill stopper kontrollen før fagdata."""
        okt = self.okt(oppdrag="x", forbered=lambda k, p: shutil.rmtree(k / ".agents" / "skills" / ROLLE))
        self.assertTrue(any("rolleinngang" in f for f in okt.kontroll), okt.kontroll)
        self.assertFalse(okt.fikk_oppdrag)

    def test_sendeforsok_stopper(self):
        """Et verktøykall fra modellen gir funn hos vakten, også når Codex ikke har verktøyet."""
        okt = self.okt(oppdrag="x", steg=[{"tekst": "klar"}, {"verktoy": "send_message", "input": {}},
                                          {"tekst": "{}"}])
        self.assertTrue(okt.fikk_oppdrag)
        self.assertTrue(any("send_message" in f for f in okt.etter), okt.etter)



@unittest.skipUnless(shutil.which("claude"), "Claude Code er ikke installert")
class LiveKontrollFraKlienten(unittest.TestCase):
    """Faktisk Claude Code mot vakten: klientens egen kontroll finner det den skal, uten vakten.

    Den ekte veien har ingen vakt, så `/context`, init og hook-hendelsene må
    selv finne instruksjonsfiler, autominne og hooks. Positive kontroller her.
    """

    def okt(self, forbered):
        ak = last("agentkjoring")
        return ak.claude_session(ROOT, "lbs-it-operations", "v0.1", "lbs-lokal-svarstub", ny_mappe(self),
                                 steg=[{"tekst": "{}"}], forbered=forbered)

    def innstillinger(self, kontekst, **endring):
        sti = kontekst / ".claude" / "settings.json"
        sti.write_text(json.dumps({**json.loads(sti.read_text()), **endring}))

    def test_ren_oppstart_gir_ingen_klientfunn(self):
        """Uten tillegg finner /context, init og hookene ingenting."""
        self.assertEqual(self.okt(None).kontroll, [])

    def test_instruksjonsfil_finnes_av_context(self):
        """En CLAUDE.md i konteksten står under Memory files i /context."""
        okt = self.okt(lambda k, p: (k / "CLAUDE.md").write_text("positiv kontroll\n"))
        self.assertIn("lastet i konteksten: Memory files", okt.kontroll)

    def test_autominne_finnes_naar_det_er_paa(self):
        """Autominnet er av i kontekstinnstillingene. Slått på blir det funnet i init."""
        okt = self.okt(lambda k, p: self.innstillinger(k, autoMemoryEnabled=True))
        self.assertIn("autominne er på", okt.kontroll)

    def test_hook_finnes_naar_hooks_er_paa(self):
        """Hooks er av. En prosjekthook med hooks slått på blir funnet ved navn."""
        hook = {"SessionStart": [{"hooks": [{"type": "command", "command": "true"}]}]}
        okt = self.okt(lambda k, p: self.innstillinger(k, disableAllHooks=False, hooks=hook))
        self.assertTrue(any(f.startswith("hook kjørt: SessionStart") for f in okt.kontroll), okt.kontroll)


@unittest.skipUnless(shutil.which("codex"), "Codex er ikke installert")
class LiveCodexVerktoy(unittest.TestCase):
    """Faktisk Codex 0.178.0 i ren, uinnlogget profil med nettet stengt. Ingen modell kalles.

    Den festede modellen får verktøy i `additional_tools`; svarstubens modell
    får ingen (positiv og negativ kontroll). Med `--disable incremental_tools`
    viser prompt-input null, men forespørselen vakten ser, har dem fortsatt.
    Derfor kan null i prompt-input aldri godkjenne en ekte oppstart.
    """
    FESTET = "gpt-6.3-astra"

    def setUp(self):
        self.iso, self.ak = last("isolasjon"), last("agentkjoring")
        self.profil = ny_mappe(self, "lbs-ren-profil-")
        self.env = self.iso.clean_env("codex", self.profil, "")
        self.kp = self.iso.load_client_profile("codex", self.iso.client_version("codex", self.env))
        if self.kp is None:
            self.skipTest("Codex-versjonen er ikke målt i klientprofil.json")
        self.kontekst = self.ak.prepare_context(ROOT, "codex", "lbs-it-operations", [], self.profil / "kontekst")

    def maal(self, modell, ekstra=()):
        kp = {**self.kp, "slaa_av": self.kp["slaa_av"] + list(ekstra)}
        args = self.iso.codex_real_args(modell, kp, "medium")
        return self.iso.codex_tools_before_start(self.env, str(self.kontekst), args, "lbs-it-operations", kp)

    def test_festet_modell_faar_verktoy_og_svarstuben_ingen(self):
        """gpt-6.3-astra viser exec, send_message og spawn_agent; svarstubens modell viser ingen og stopper likevel."""
        funn = self.maal(self.FESTET)
        for navn in ("functions.exec", "collaboration.send_message", "collaboration.spawn_agent"):
            self.assertTrue(any(navn in f for f in funn), funn)
        self.assertEqual(self.maal(self.ak.STUB_MODELL),
                         ["ikke målt: null verktøy i prompt-input beviser ikke fravær i forespørselen"])

    def test_prompt_input_null_er_ikke_bevis(self):
        """Med --disable incremental_tools viser prompt-input null, mens forespørselen til vakten har verktøyene."""
        self.assertFalse(any("uventet verktøy" in f for f in self.maal(self.FESTET, ["incremental_tools"])))
        kp = {**self.kp, "slaa_av": self.kp["slaa_av"] + ["incremental_tools"]}
        with mock.patch.object(self.iso, "load_client_profile", lambda *a: kp):
            okt = self.ak.codex_session(ROOT, "lbs-it-operations", "v0.1", self.FESTET, ny_mappe(self),
                                        steg=[{"tekst": "{}"}])
        self.assertTrue(any("uventet verktøy" in f and "collaboration.spawn_agent" in f for f in okt.kontroll),
                        okt.kontroll)

if __name__ == "__main__":
    unittest.main()
