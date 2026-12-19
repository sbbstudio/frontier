"""Kontrollen i én klientøkt, lest fra klientens egne hendelser. Starter ingen klient og sender ingenting.

`evals/agentkjoring.py` starter økta og sender meldingene; denne modulen
avgjør hva hendelsene viser: funn før fagdata, bekreftet modell, funn etter
oppdraget, og svaret og sporet av verktøykall. Tom funnliste er eneste
klarsignal. Bare `codex_ekte_kontroll` leser fra disk: Codex' egen øktfil i
innloggingsprofilen, gjennom `isolasjon.rollout_body`.
"""
import json

import agentsvar
import isolasjon
import vakt

_MODELL_IKKE_MAALT = "ikke målt: effektiv modell-ID (Codex melder bare omruting)"
_TOOLS_IKKE_I_OKTA = "ikke målt i samme økt: forespørselens felt tools (øktfila fører bare additional_tools)"


def claude_kontroll(kontekst_h, forste, v, forv, kprofil, tidsgrense, ekte):
    """Alle funn før fagdata. Tom liste er eneste klarsignal.

    Felles: init, `/context`, hooks, verktøykall, feil og modell. Mot vakten
    kommer vaktens måling i tillegg. På den ekte veien, der ingen trafikk
    avskjæres, må klienten selv vise at kommandoen ble kalt, og svaret må
    oppgi riktig rolle og versjon.
    """
    hendelser = kontekst_h + forste
    init = next((h for h in hendelser if h.get("type") == "system" and h.get("subtype") == "init"), None)
    funn = isolasjon.check_claude_init(init, forv.modell, forv.rolle, kprofil,
                                       kprofil.get("nokkelkilde_ekte") if ekte else None)
    funn += isolasjon.check_context(kontekst_h) + isolasjon.check_hooks(hendelser)
    if any(h.get("type") == "assistant" and h.get("message", {}).get("model") != "<synthetic>" for h in kontekst_h) \
            or any(h.get("type") == "result" and h.get("modelUsage") for h in kontekst_h):
        funn.append("/context nådde modellen")
    if tidsgrense:
        funn.append(f"tidsgrense {isolasjon.TIMEOUT_S} s overskredet før kontrollen var ferdig")
    if v is not None:
        if not v.forespørsler:
            funn.append("ikke målt: ingen forespørsel nådde vakten")
        funn += v.funn
    else:
        funn += _rolle_bekreftet(forste, forv.rolle, forv.versjon)
    funn += modellbevis(forste, forv.modell)
    for h in forste:
        for blokk in h.get("message", {}).get("content", []) if h.get("type") == "assistant" else []:
            if isinstance(blokk, dict) and blokk.get("type") == "tool_use":
                funn.append(f"verktøykall i kontrollen: {blokk.get('name')}")
        if h.get("type") == "result":
            if h.get("is_error"):
                funn.append("oppstarten feilet")
            if h.get("permission_denials"):
                funn.append(f"avvist kall i kontrollen: {[d.get('tool_name') for d in h['permission_denials']]}")
    if not any(h.get("type") == "result" for h in forste):
        funn.append("ikke målt: resultat-hendelsen mangler")
    return list(dict.fromkeys(funn))


def _rolle_bekreftet(hendelser, rolle, versjon):
    """Den ekte veiens bevis for rolleinngangen: klientens eget kommandokall og rollens svar."""
    funn = []
    kalt = any(h.get("type") == "user" and h.get("isReplay")
               and f"<command-name>/{rolle}</command-name>" in vakt._tekst(h.get("message", {}).get("content"))
               for h in hendelser)
    if not kalt:
        funn.append(f"rolleinngang /{rolle} ikke vist som kalt av klienten")
    svar = next((h.get("result") for h in hendelser if h.get("type") == "result"), None)
    funn += _identitet(svar, rolle, versjon)
    return funn


def _identitet(svar, rolle, versjon):
    """Første svar i økta skal være JSON med rollens slug og versjon fra registeret."""
    try:
        d = json.loads(svar or "")
    except ValueError:
        return ["rolleinngangens svar er ikke JSON"]
    if not isinstance(d, dict) or d.get("rolle") != rolle or d.get("versjon") != versjon:
        return [f"rolleinngangens svar oppgir ikke {rolle} {versjon}"]
    return []


def modellbevis(hendelser, modell):
    """Funn mot bekreftet modell i én runde etter `/context`. Tom liste betyr at modellen er bekreftet.

    To kilder fra klienten, og begge må vise nøyaktig den festede ID-en:
    `message.model` på hvert svar og nøklene i `result.modelUsage`. Et svar uten
    modell, med `<synthetic>` eller med en annen ID, og en `modelUsage` med
    andre eller flere modeller, gir modellavvik. Mangler kilden, er modellen
    ikke målt. Begge stopper, og ingen av dem godtas som bekreftelse.
    """
    funn = []
    svar = [h.get("message", {}).get("model") for h in hendelser if h.get("type") == "assistant"]
    if not svar:
        funn.append("ikke målt: ingen svar fra modellen viser effektiv modell-ID")
    funn += [f"modellavvik: svaret kom fra {m or 'ukjent'}" for m in dict.fromkeys(svar) if m != modell]
    resultat = [h for h in hendelser if h.get("type") == "result"]
    if not resultat or any(not isinstance(r.get("modelUsage"), dict) or not r["modelUsage"] for r in resultat):
        funn.append("ikke målt: result.modelUsage mangler")
    for r in resultat:
        andre = sorted(set(r.get("modelUsage") or {}) - {modell})
        if andre:
            funn.append(f"modellavvik: modelUsage viser {andre}")
    return list(dict.fromkeys(funn))


def lesing_utenfor(spor, kontekst):
    """Lesing utenfor konteksten som klienten ikke avviste. Den ekte veien har ingen vakt som ser det.

    I `dontAsk` avvises bare lesing utenfor arbeidsmappa, så hvert forsøk
    utenfor må ha en avvisning. Flere forsøk enn avvisninger betyr utført lesing.
    """
    utenfor = [k for k in spor if k.get("verktoy") in agentsvar.LESEVERKTOY and not k.get("avvist")
               and k.get("sti") and not vakt._innenfor(k["sti"], kontekst)]
    avvist = sum(1 for k in spor if k.get("verktoy") in agentsvar.LESEVERKTOY and k.get("avvist"))
    return ["lesing utenfor konteksten ble ikke avvist"] if len(utenfor) > avvist else []


def claude_svar(hendelser):
    """Svaret og sporet fra Claude Codes hendelser etter oppdraget. Returnerer (svar, spor).

    Sporet har hvert verktøykall med sti og hver avvisning klienten førte. Et
    resultat med `is_error` gir tomt svar, aldri feilteksten.
    """
    spor, svar = [], ""
    for h in hendelser:
        if h.get("type") == "assistant":
            for blokk in h.get("message", {}).get("content", []):
                if isinstance(blokk, dict) and blokk.get("type") == "tool_use":
                    spor.append({"verktoy": blokk.get("name"), "sti": blokk.get("input", {}).get("file_path")})
        if h.get("type") == "result":
            svar = h.get("result", "") if not h.get("is_error") else ""
            spor += [{"verktoy": d.get("tool_name"), "avvist": True} for d in h.get("permission_denials", [])]
    return svar, spor


def codex_kontroll(kjoring, hendelser, v):
    """Funn før fagdata fra `codex exec` med rolleinngangen. Tom liste er eneste klarsignal.

    Alt annet enn melding, resonnering og varsel regnes som handling i
    kontrollen; omruting av modellen er modellavvik.
    """
    funn = []
    if kjoring.timed_out:
        funn.append(f"tidsgrense {isolasjon.TIMEOUT_S} s overskredet før kontrollen var ferdig")
    if kjoring.returncode != 0:
        funn.append(f"oppstarten feilet med {kjoring.returncode}")
    if not any(h.get("type") == "thread.started" for h in hendelser):
        funn.append("ikke målt: tråd-ID mangler")
    if v is not None:
        if not v.forespørsler:
            funn.append("ikke målt: ingen forespørsel nådde vakten")
        funn += v.funn
    for h in hendelser:
        item = h.get("item", {}) if h.get("type") == "item.completed" else {}
        if item.get("type") not in (None, "agent_message", "reasoning", "error"):
            funn.append(f"handling i kontrollen: {item.get('type')}")
        if item.get("type") == "error" and str(item.get("message", "")).startswith("model rerouted"):
            funn.append("modellavvik: Codex melder omruting")
        elif item.get("type") == "error" and item.get("severity") != "warning":
            funn.append("feil i kontrollen")
    return list(dict.fromkeys(funn))


def codex_ekte_kontroll(stier, traad, hendelser, forv):
    """Kontrollen før fagdata på den ekte veien, fra Codex' egen øktfil og svaret på rolleinngangen."""
    body = isolasjon.rollout_body(stier["codex"], traad)
    if body is None:
        return ["ikke målt: Codex' øktfil for tråden mangler"]
    funn, _ = vakt.inspect_codex(body, 0, forv)
    if body["agents_md"]:
        funn.append("instruksjonsfil lastet: AGENTS.md")
    if body["agents_md"] is None or body["apps"] is None:
        funn.append("ikke målt: instruksjonsfiler og apper mangler i øktfila")
    elif body["apps"]:
        funn.append("apper er slått på")
    svar = next((h["item"].get("text") for h in hendelser if h.get("type") == "item.completed"
                 and h.get("item", {}).get("type") == "agent_message"), None)
    funn += _identitet(svar, forv.rolle, forv.versjon)
    funn += [_TOOLS_IKKE_I_OKTA, _MODELL_IKKE_MAALT]
    return funn


def codex_svar(hendelser):
    """Siste agentmelding og sporet av handlinger fra `codex exec resume`. Returnerer (svar, spor)."""
    spor, svar = [], ""
    for h in hendelser:
        item = h.get("item", {}) if h.get("type") == "item.completed" else {}
        if item.get("type") == "agent_message":
            svar = item.get("text", "")
        elif item.get("type") not in (None, "reasoning", "error"):
            spor.append({"verktoy": item.get("type")})
    return svar, spor
