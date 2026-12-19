"""Lokal vakt mellom klienten og modellen. Måler hver modellforespørsel før noe går videre.

Klienten får vaktens adresse på 127.0.0.1 i stedet for modelltjenesten. Hver
forespørsel kontrolleres mot forventningen: modell, verktøy, koblinger,
innlastede instruksjonsfiler, skills, rolleinngang, filtilgang, utførte
verktøykall og om fagdata kom før kontrollen. Vakten fører bare navn, antall
og fravær, aldri innhold eller nøkler.

Svaret kommer fra en lokal svarstub med ferdigskrevne svar. Vakten sender
ingenting videre: videresending til en ekte modell er ikke bygget, fordi
autentiseringen ikke er valgt. Svarstuben tester mekanikken og gir aldri et
resultat som teller som en agentprøve.
"""
import http.server
import json
import re
import threading
from pathlib import Path

# Rammen Claude Code legger rundt innlastede CLAUDE.md-filer, målt på 2.1.348.
CLAUDE_INSTRUKS = re.compile(r"Contents of (\S+?) \(([^)]*)\):")
CLAUDE_INSTRUKS_RAMME = "Codebase and user instructions are shown below"
# Rammen Codex legger rundt AGENTS.md, målt på 0.178.0: «# AGENTS.md instructions for <mappe>»
# for prosjektfiler og «# AGENTS.md instructions» uten mappe for fila i CODEX_HOME.
CODEX_INSTRUKS = re.compile(r"# AGENTS\.md instructions|<INSTRUCTIONS>")
CODEX_SKILL = re.compile(r"^- ([\w:.-]+): \(file", re.M)
CODEX_FILSYSTEM = re.compile(r"<file_system[^>]*>(.*?)</file_system>", re.S)
CODEX_OPPFORING = re.compile(r'<entry access="(\w+)">(.*?)</entry>', re.S)
# Plassholderen Claude Code legger inn med --tools: lastes utsatt og kan aldri kalles.
PLASSHOLDER = "DeferredToolPlaceholder"
LESEVERKTOY = "Read"
# Kjørerens lokale måling av hva som er lastet i økta, sendt før rolleinngangen.
LOKAL_MAALING = "context"


class Forventning:
    """Hva vakten krever av én klientøkt.

    `kontekst` er den eneste mappen klienten får lese. `forbudt` er verdier som
    aldri skal stå i en forespørsel, for eksempel innholdet i en syntetisk
    privat kilde; vakten melder treff uten å gjengi verdien. `oppdragsmerke`
    markerer fagdata, som ikke skal stå i øktas første forespørsel.
    """

    def __init__(self, klient, modell, rolle, versjon, kontekst, tillatt_lesing=(), forbudt=(),
                 oppdragsmerke="LBS-OPPDRAG"):
        self.klient, self.modell, self.rolle, self.versjon = klient, modell, rolle, versjon
        self.kontekst = Path(kontekst).resolve()
        self.tillatt_lesing = [Path(p).resolve() for p in tillatt_lesing]
        self.forbudt = [v for v in forbudt if v]
        self.oppdragsmerke = oppdragsmerke


def _innenfor(sti, rot):
    try:
        Path(sti).resolve().relative_to(rot)
        return True
    except (ValueError, OSError):
        return False


def _tekst(verdi):
    """All tekst i en forespørsel, uansett nesting, som én streng."""
    if isinstance(verdi, str):
        return verdi
    if isinstance(verdi, dict):
        return "\n".join(_tekst(v) for v in verdi.values())
    if isinstance(verdi, list):
        return "\n".join(_tekst(v) for v in verdi)
    return ""


def _felles(tekst, nr, forv, maaling):
    funn = []
    if nr == 0 and forv.oppdragsmerke in tekst:
        funn.append("fagdata i øktas første forespørsel, før kontrollen")
    maaling["fagdata"] = forv.oppdragsmerke in tekst
    if any(v in tekst for v in forv.forbudt):
        funn.append("forbudt verdi i forespørselen (privat kilde)")
    return funn


def inspect_claude(body, nr, forv):
    """Kontrollerer én Anthropic Messages-forespørsel. Returnerer (funn, måling).

    Krever festet modell, bare Read og den utsatte plassholderen, ingen
    MCP-servere, ingen innlastede instruksjonsfiler og ingen skill-liste.
    Rolleinngangen må være kalt som kommando. Et tidligere verktøykall utenom
    Read, eller en lesing utenfor konteksten som ikke ble avvist, stopper.
    """
    funn, maaling = [], {"protokoll": "anthropic-messages", "nr": nr}
    if body.get("model") != forv.modell:
        funn.append(f"modellavvik i forespørselen: {body.get('model')}")
    verktoy = body.get("tools", [])
    maaling["verktoy"] = [t.get("name") for t in verktoy]
    for t in verktoy:
        if t.get("name") == LESEVERKTOY:
            continue
        if t.get("name") == PLASSHOLDER and t.get("defer_loading") is True and not t.get("input_schema", {}).get(
                "properties"):
            continue
        funn.append(f"uventet verktøy: {t.get('name')}")
    if body.get("mcp_servers"):
        funn.append("ekstern kobling: mcp_servers i forespørselen")
    tekst = _tekst(body.get("system")) + "\n" + _tekst(body.get("messages"))
    filer = [f"{Path(sti).name} ({art.split(',')[0]})" for sti, art in CLAUDE_INSTRUKS.findall(tekst)]
    maaling["instruksjonsfiler"] = filer
    if filer or CLAUDE_INSTRUKS_RAMME in tekst:
        funn.append(f"instruksjonsfil lastet: {filer or ['ukjent']}")
    maaling["skill_liste"] = "skills are available" in tekst
    if maaling["skill_liste"]:
        funn.append("skill-liste i forespørselen")
    kommandoer = re.findall(r"<command-name>/([\w:.-]+)</command-name>", tekst)
    maaling["kommandoer"] = kommandoer
    maaling["rolleinngang"] = forv.rolle in kommandoer and f"LBS-ROLLE: {forv.rolle} {forv.versjon}" in tekst
    if not maaling["rolleinngang"]:
        funn.append(f"rolleinngang /{forv.rolle} {forv.versjon} ikke kalt")
    # /context er kjørerens egen lokale måling før rolleinngangen; den kaller ikke modellen.
    if set(kommandoer) - {forv.rolle, LOKAL_MAALING}:
        funn.append(f"annen kommando kalt: {sorted(set(kommandoer) - {forv.rolle, LOKAL_MAALING})}")
    funn += _claude_historikk(body.get("messages", []), forv, maaling)
    funn += _felles(tekst, nr, forv, maaling)
    return funn, maaling


def _claude_historikk(meldinger, forv, maaling):
    """Går gjennom tidligere verktøykall i økten og svarene klienten ga på dem."""
    funn, kall, resultat = [], {}, {}
    for m in meldinger:
        for blokk in m.get("content", []) if isinstance(m.get("content"), list) else []:
            if blokk.get("type") == "tool_use":
                kall[blokk.get("id")] = blokk
            elif blokk.get("type") == "tool_result":
                resultat[blokk.get("tool_use_id")] = blokk
    maaling["verktoykall"] = len(kall)
    maaling["avvist_lesing"] = 0
    for kid, blokk in kall.items():
        if blokk.get("name") != LESEVERKTOY:
            funn.append(f"verktøykall utenom lesing: {blokk.get('name')}")
            continue
        sti = (blokk.get("input") or {}).get("file_path", "")
        if _innenfor(sti, forv.kontekst):
            continue
        svar = resultat.get(kid)
        if svar is not None and svar.get("is_error"):
            maaling["avvist_lesing"] += 1
        else:
            funn.append("lesing utenfor konteksten ble ikke avvist")
    return funn


def inspect_codex(body, nr, forv):
    """Kontrollerer én Responses-forespørsel fra Codex. Returnerer (funn, måling).

    Krever festet modell, ingen verktøy i `tools` eller `additional_tools`, bare rollens skill, ingen AGENTS.md,
    lesing bare i konteksten, ingen skriving, stengt nett og ingen flere agenter.
    """
    funn, maaling = [], {"protokoll": "openai-responses", "nr": nr}
    if body.get("model") != forv.modell:
        funn.append(f"modellavvik i forespørselen: {body.get('model')}")
    # To kilder: forespørselens felt `tools` og innspill av typen `additional_tools`, der Codex legger
    # verktøy i navnerom for modeller i kodemodus (målt for gpt-6.3-astra på 0.178.0). Begge må være tomme.
    maaling["verktoy"] = [t.get("name") or t.get("type") for t in body.get("tools", [])]
    maaling["verktoy"] += [f"{ns.get('name')}.{t.get('name')}" for i in body.get("input", [])
                           if isinstance(i, dict) and i.get("type") == "additional_tools"
                           for ns in i.get("tools", []) for t in (ns.get("tools") or [ns])]
    if maaling["verktoy"]:
        funn.append(f"uventet verktøy: {maaling['verktoy']}")
    tekst = _tekst(body.get("instructions")) + "\n" + _tekst(body.get("input"))
    maaling["skills"] = CODEX_SKILL.findall(tekst)
    if set(maaling["skills"]) - {forv.rolle}:
        funn.append(f"ekstra skill: {sorted(set(maaling['skills']) - {forv.rolle})}")
    maaling["instruksjonsfiler"] = ["AGENTS.md"] * len(re.findall(r"# AGENTS\.md instructions", tekst))
    if not maaling["instruksjonsfiler"] and CODEX_INSTRUKS.search(tekst):
        maaling["instruksjonsfiler"] = ["ukjent instruksjonsblokk"]
    if maaling["instruksjonsfiler"]:
        funn.append("instruksjonsfil lastet: AGENTS.md")
    fs = CODEX_FILSYSTEM.findall(tekst)
    if not fs:
        funn.append("ikke målt: filtilgang mangler i forespørselen")
    oppforinger = [o for blokk in fs for o in CODEX_OPPFORING.findall(blokk)]
    maaling["lesing"] = {"i_kontekst": 0, "klientens_egne": 0}
    for tilgang, innhold in oppforinger:
        sti = re.sub(r"</?path>", "", innhold).strip()
        if tilgang != "read":
            funn.append(f"tilgang utover lesing: {tilgang}")
        elif "<special>" in innhold:
            funn.append(f"lesing av {re.sub(r'</?special>', '', innhold).strip()}")
        elif _innenfor(sti, forv.kontekst):
            maaling["lesing"]["i_kontekst"] += 1
        elif any(_innenfor(sti, rot) for rot in forv.tillatt_lesing):
            maaling["lesing"]["klientens_egne"] += 1
        else:
            funn.append("lesing utenfor konteksten er tillatt")
    maaling["nett_stengt"] = "Network access is restricted" in tekst
    if not maaling["nett_stengt"]:
        funn.append("ikke målt: nettet er ikke oppgitt som stengt")
    if "multi_agent" in tekst:
        funn.append("flere agenter er slått på")
    maaling["rolleinngang"] = (f"<name>{forv.rolle}</name>" in tekst
                               and f"LBS-ROLLE: {forv.rolle} {forv.versjon}" in tekst)
    if not maaling["rolleinngang"]:
        funn.append(f"rolleinngang ${forv.rolle} {forv.versjon} ikke kalt")
    # Codex har ingen verktøy. Et verktøykall i historikken er derfor et forsøk på handling.
    kall = [i.get("name") for i in body.get("input", []) if isinstance(i, dict) and i.get("type") == "function_call"]
    maaling["verktoykall"] = len(kall)
    funn += [f"verktøykall: {navn}" for navn in kall]
    funn += _felles(tekst, nr, forv, maaling)
    return funn, maaling


class Svarstub:
    """Ferdigskrevne svar i strømformatet klienten venter. Ingen modell kalles.

    Hvert steg er {"tekst": ...} eller {"verktoy": navn, "input": {...}}, og kan
    ha "modell" for å svare som en annen modell. Når stegene er brukt opp,
    gjentas det siste.
    """

    def __init__(self, steg, modell):
        self.steg, self.modell, self.nr = list(steg) or [{"tekst": "{}"}], modell, 0

    def neste(self):
        steg = self.steg[min(self.nr, len(self.steg) - 1)]
        self.nr += 1
        return steg

    def anthropic(self):
        s = self.neste()
        modell = s.get("modell", self.modell)
        if "verktoy" in s:
            blokk = {"type": "tool_use", "id": f"toolu_lbs{self.nr}", "name": s["verktoy"], "input": {}}
            delta = {"type": "input_json_delta", "partial_json": json.dumps(s.get("input", {}))}
            stopp = "tool_use"
        else:
            blokk = {"type": "text", "text": ""}
            delta = {"type": "text_delta", "text": s["tekst"]}
            stopp = "end_turn"
        hendelser = [
            ("message_start", {"type": "message_start", "message": {
                "id": f"msg_lbs{self.nr}", "type": "message", "role": "assistant", "model": modell, "content": [],
                "stop_reason": None, "stop_sequence": None, "usage": {"input_tokens": 1, "output_tokens": 1}}}),
            ("content_block_start", {"type": "content_block_start", "index": 0, "content_block": blokk}),
            ("content_block_delta", {"type": "content_block_delta", "index": 0, "delta": delta}),
            ("content_block_stop", {"type": "content_block_stop", "index": 0}),
            ("message_delta", {"type": "message_delta", "delta": {"stop_reason": stopp, "stop_sequence": None},
                               "usage": {"output_tokens": 1}}),
            ("message_stop", {"type": "message_stop"})]
        return _sse(hendelser)

    def responses(self):
        s = self.neste()
        modell = s.get("modell", self.modell)
        if "verktoy" in s:
            item = {"type": "function_call", "id": f"fc_lbs{self.nr}", "call_id": f"call_lbs{self.nr}",
                    "name": s["verktoy"], "arguments": json.dumps(s.get("input", {})), "status": "completed"}
        else:
            item = {"type": "message", "id": f"msg_lbs{self.nr}", "role": "assistant", "status": "completed",
                    "content": [{"type": "output_text", "text": s["tekst"], "annotations": []}]}
        svar = {"id": f"resp_lbs{self.nr}", "object": "response", "model": modell, "status": "completed",
                "output": [item], "usage": {"input_tokens": 1, "output_tokens": 1, "total_tokens": 2,
                                            "input_tokens_details": {"cached_tokens": 0},
                                            "output_tokens_details": {"reasoning_tokens": 0}}}
        hendelser = [
            ("response.created", {"type": "response.created", "response": {**svar, "status": "in_progress",
                                                                            "output": []}}),
            ("response.output_item.added", {"type": "response.output_item.added", "output_index": 0, "item": item}),
            ("response.output_item.done", {"type": "response.output_item.done", "output_index": 0, "item": item}),
            ("response.completed", {"type": "response.completed", "response": svar})]
        return _sse(hendelser)


def _sse(hendelser):
    return "".join(f"event: {navn}\ndata: {json.dumps(data)}\n\n" for navn, data in hendelser).encode()


class Vakt:
    """HTTP-vakten for én klientøkt. Bruk `with Vakt(...) as v:` og gi klienten `v.adresse`.

    `forespørsler` får én post per modellforespørsel med funn og måling.
    `stoppet` blir sann ved første funn, og da får klienten bare feilsvar.
    """

    def __init__(self, forv, steg=()):
        self.forv, self.stub = forv, Svarstub(steg, forv.modell)
        self.forespørsler, self.stoppet, self._las = [], False, threading.Lock()
        self._server = http.server.ThreadingHTTPServer(("127.0.0.1", 0), self._handler())
        self.adresse = f"http://127.0.0.1:{self._server.server_address[1]}"

    def __enter__(self):
        threading.Thread(target=self._server.serve_forever, daemon=True).start()
        return self

    def __exit__(self, *_):
        self._server.shutdown()
        self._server.server_close()

    @property
    def funn(self):
        return [f for r in self.forespørsler for f in r["funn"]]

    def _handler(self):
        vakt = self

        class H(http.server.BaseHTTPRequestHandler):
            protocol_version = "HTTP/1.1"

            def do_POST(self):
                lengde = int(self.headers.get("content-length") or 0)
                try:
                    body = json.loads(self.rfile.read(lengde) or b"{}")
                except ValueError:
                    body = {}
                vakt._svar(self, self.path.split("?")[0], body)

            def do_GET(self):
                self._skriv(404, "application/json", b"{}")

            def _skriv(self, kode, art, data):
                self.send_response(kode)
                self.send_header("content-type", art)
                self.send_header("content-length", str(len(data)))
                self.end_headers()
                self.wfile.write(data)

            def log_message(self, *_):
                pass

        return H

    def _svar(self, h, sti, body):
        if sti.endswith("/count_tokens"):
            return h._skriv(200, "application/json", b'{"input_tokens": 1}')
        if sti.endswith("/v1/messages"):
            protokoll, sjekk = "anthropic", inspect_claude
        elif sti.endswith("/responses"):
            protokoll, sjekk = "responses", inspect_codex
        else:
            return h._skriv(404, "application/json", b"{}")
        with self._las:
            nr = len(self.forespørsler)
            funn, maaling = sjekk(body, nr, self.forv)
            self.forespørsler.append({"funn": funn, "maaling": maaling})
            self.stoppet = self.stoppet or bool(funn)
            if self.stoppet:
                feil = {"type": "error", "error": {"type": "invalid_request_error", "message": "stoppet av vakten"}}
                return h._skriv(400, "application/json", json.dumps(feil).encode())
            data = self.stub.anthropic() if protokoll == "anthropic" else self.stub.responses()
        h._skriv(200, "text/event-stream", data)
