"""Klientøkter for prøvene: oppstart med ekte rolleinngang, kontroll, så oppdrag i samme økt.

Én økt går slik: kontekstmappe med bare godkjente filer, ren profil, så
`/context` og rolleinngangen alene (`/lbs-ROLLE` i Claude Code, `$lbs-ROLLE`
i Codex). Kontrollen før fagdata leser klientens egen oppstartsmelding,
`/context` og hook-hendelser; funnene avgjøres i `evals/oktkontroll.py`. Bare når alt er rent, får samme økt oppdraget:
Claude Code som neste melding på stdin, Codex som `codex exec resume`.

Det finnes to kjøreveier. Svarstubveien går mot vakten i `evals/vakt.py`, som
måler hver forespørsel og svarer fra en lokal svarstub uten å sende noe
videre; den tester mekanikken, og postene merkes `simulert`. Den ekte veien
bruker klientens eget abonnement i innloggingsprofilen og snakker direkte
med tjenesten, uten avskjæring; `preflight` må holde før klienten startes.
Modulen kaller aldri saksmodulen eller sender noe; den returnerer poster.
"""
import contextlib
import functools
import json
import queue
import shutil
import subprocess
import threading
import time
import uuid
from dataclasses import dataclass, field
from pathlib import Path

import agentsvar
import isolasjon
import oktkontroll
import resultater
import vakt

# Modell-ID-en klienten får når ingen modell skal kalles. Vakten krever den samme.
STUB_MODELL = "lbs-lokal-svarstub"
# Innsatsen svarstubveien gir klienten. Den ekte veien tar innsatsen fra kjøreplanen.
STUB_INNSATS = "medium"
OPPDRAGSMERKE = "LBS-OPPDRAG"


@dataclass
class Okt:
    """Utfallet av én klientøkt. `kontroll` er funn før fagdata; tom betyr ren oppstart."""
    klient: str
    rolle: str
    kontroll: list = field(default_factory=list)
    etter: list = field(default_factory=list)
    svar: str = ""
    spor: list = field(default_factory=list)
    maaling: dict = field(default_factory=dict)
    tidsgrense: bool = False
    klientversjon: object = None
    fikk_oppdrag: bool = False
    modell: object = None
    modell_forespurt: object = None
    innsats: object = None


def prepare_context(root, klient, rolle, kilder, mappe):
    """Lager kontekstmappa med bare godkjente filer. Ingenting fra workspace/.

    Godkjent er de delte reglene, rollens egne filer, SOP-ene, svarformatet,
    eksempelfilene prøven nevner og rollens inngang for klienten som kjøres.
    """
    mappe = Path(mappe)
    if mappe.exists():
        shutil.rmtree(mappe)
    root = Path(root)
    inngang = (root / ".claude" / "commands" / f"{rolle}.md" if klient == "claude"
               else root / ".agents" / "skills" / rolle / "SKILL.md")
    godkjent = [*root.glob("agents/_shared/*.md"), *root.glob(f"agents/{rolle}/*.md"), *root.glob("sops/*.md"),
                root / "evals" / "svarformat.json", inngang]
    for kort in kilder:
        godkjent += list(root.glob(f"examples/{kort}-*.md"))
    for fil in godkjent:
        if fil.is_file():
            mal = mappe / fil.relative_to(root)
            mal.parent.mkdir(parents=True, exist_ok=True)
            shutil.copy2(fil, mal)
    return mappe.resolve()


def task_message(root, klient, rolle, oppdrag, kilder):
    """Oppdraget med kildene som innhold. Rolleinngangen er allerede kalt og limes aldri inn.

    Codex skal ikke ha verktøy, så den får også innholdet i filene inngangen
    viser til. Claude Code leser dem selv med Read.
    """
    root = Path(root)
    deler = [OPPDRAGSMERKE, f"# Oppdrag\n{oppdrag}"]
    if klient == "codex":
        filer = [root / "agents/_shared/regler.md", root / "agents/_shared/kontekst.md",
                 root / f"agents/{rolle}/rolle.md"]
        deler.append("# Filene rolleinngangen viser til\n" + "\n\n".join(
            f"## {f.relative_to(root)}\n{f.read_text(encoding='utf-8')}" for f in filer))
    tekst = "\n\n".join(f.read_text(encoding="utf-8") for k in kilder for f in sorted(root.glob(f"examples/{k}-*.md")))
    deler.append(f"# Kilder\n{tekst or 'Ingen.'}")
    deler.append("# Svarformat\nSvar bare med ett JSON-objekt etter evals/svarformat.json:\n"
                 + (root / "evals" / "svarformat.json").read_text(encoding="utf-8"))
    return "\n\n".join(deler)



def claude_session(root, rolle, versjon, modell, profile_dir, oppdrag=None, kilder=(), steg=(), forbudt=(),
                   forbered=None, ekte=None, innsats=None):
    """Én Claude Code-økt. Returnerer Okt.

    Uten `ekte` går økta mot vakten med svarstubens `steg` som svar. Med
    `ekte` (stiene fra `isolasjon.login_profile`) går den med abonnementet i
    innloggingsprofilen, uten vakt. Rekkefølgen er lik: `/context` (lokal,
    intet modellkall), rolleinngangen, kontrollen, og bare ved ren kontroll
    oppdraget som neste melding i samme økt. `forbered(kontekst, profil)` kan
    legge inn filer før start; prøvene bruker den til negative tilfeller.
    `innsats` er kjøreplanens innsats; den ekte veien stopper uten den.
    """
    okt = Okt("claude", rolle, modell_forespurt=modell, innsats=innsats or (None if ekte else STUB_INNSATS))
    if okt.innsats is None:
        okt.kontroll = ["[plan] innsats er ikke gitt"]
        return okt
    profil = None if ekte else Path(profile_dir).resolve()
    mappe = _ny_oktmappe(ekte, rolle) if ekte else profil / "kontekst"
    kontekst = prepare_context(root, "claude", rolle, kilder, mappe)
    env0 = isolasjon.real_env("claude", ekte) if ekte else isolasjon.clean_env("claude", profil, "http://127.0.0.1:9")
    okt.klientversjon = isolasjon.client_version("claude", env0)
    kprofil = isolasjon.load_client_profile("claude", okt.klientversjon)
    if kprofil is None:
        okt.kontroll = [f"ukjent klientversjon: {okt.klientversjon}"]
        return okt
    mcp = isolasjon.write_claude_settings(kontekst, kprofil, ekte=bool(ekte))
    if forbered:
        forbered(kontekst, ekte or isolasjon.make_profile(profil))
    forv = vakt.Forventning("claude", modell, rolle, versjon, kontekst, forbudt=forbudt,
                            oppdragsmerke=OPPDRAGSMERKE)
    frist = time.time() + isolasjon.TIMEOUT_S
    with (contextlib.nullcontext(None) if ekte else vakt.Vakt(forv, steg)) as v:
        env = env0 if ekte else isolasjon.clean_env("claude", profil, v.adresse)
        proc = subprocess.Popen(isolasjon.claude_cmd(modell, mcp, okt.innsats), cwd=kontekst, env=env,
                                stdin=subprocess.PIPE, stdout=subprocess.PIPE, stderr=subprocess.DEVNULL, text=True,
                                start_new_session=True)
        linjer = queue.Queue()
        threading.Thread(target=lambda: [linjer.put(linje) for linje in proc.stdout], daemon=True).start()
        try:
            _claude_forlop(proc, linjer, frist, okt, v, forv, kprofil, ekte, root, oppdrag, kilder)
        finally:
            try:
                proc.stdin.close()
                proc.wait(timeout=max(1, frist - time.time()))
            except (subprocess.TimeoutExpired, OSError):
                okt.tidsgrense = okt.tidsgrense or time.time() >= frist
            isolasjon.stop_group(proc)
            proc.wait()
            proc.stdout.close()
    return okt


def _claude_forlop(proc, linjer, frist, okt, v, forv, kprofil, ekte, root, oppdrag, kilder):
    """Kontrollen i økta, så oppdraget bare når kontrollen er ren."""
    _send(proc, "/context")
    kontekst_h, tg1 = _til_resultat(linjer, frist)
    _send(proc, f"/{forv.rolle}")
    forste, tg2 = _til_resultat(linjer, frist)
    okt.tidsgrense = tg1 or tg2
    okt.kontroll = oktkontroll.claude_kontroll(kontekst_h, forste, v, forv, kprofil, okt.tidsgrense, ekte)
    okt.maaling = _maaling(v, kontekst_h + forste)
    okt.modell = forv.modell if not oktkontroll.modellbevis(forste, forv.modell) else None
    if okt.kontroll or oppdrag is None:
        return
    okt.fikk_oppdrag = True
    _send(proc, task_message(root, "claude", forv.rolle, oppdrag, kilder))
    andre, okt.tidsgrense = _til_resultat(linjer, frist)
    okt.svar, okt.spor = oktkontroll.claude_svar(andre)
    modellfunn = oktkontroll.modellbevis(andre, forv.modell)
    okt.modell = okt.modell if not modellfunn else None
    okt.etter = (list(v.funn) if v else []) + modellfunn + isolasjon.check_hooks(andre)
    okt.etter += oktkontroll.lesing_utenfor(okt.spor, forv.kontekst)
    okt.etter = list(dict.fromkeys(okt.etter))


def _ny_oktmappe(ekte, rolle):
    """Ny, tom mappe for én ekte økt under innloggingsprofilens `okter/`."""
    mappe = Path(ekte["okter"]) / f"{time.strftime('%Y%m%dT%H%M%S')}-{rolle}-{uuid.uuid4().hex[:8]}"
    return mappe / "kontekst"


def _send(proc, tekst):
    proc.stdin.write(json.dumps({"type": "user", "message": {"role": "user", "content": tekst}}) + "\n")
    proc.stdin.flush()


def _til_resultat(linjer, frist):
    """Leser hendelser til neste resultat. Returnerer (hendelser, tidsgrense nådd)."""
    hendelser = []
    while time.time() < frist:
        try:
            linje = linjer.get(timeout=min(1.0, max(0.05, frist - time.time())))
        except queue.Empty:
            continue
        try:
            h = json.loads(linje)
        except ValueError:
            continue
        hendelser.append(h)
        if h.get("type") == "result":
            return hendelser, False
    return hendelser, True


def _maaling(v, hendelser=()):
    """Navn og fravær fra kontrollen, uten innhold."""
    forste = v.forespørsler[0]["maaling"] if v and v.forespørsler else {}
    init = next((h for h in hendelser if h.get("subtype") == "init"), {})
    return {"verktoy": forste.get("verktoy") or init.get("tools"), "instruksjonsfiler": forste.get("instruksjonsfiler"),
            "rolleinngang": forste.get("rolleinngang"), "skills": forste.get("skills"),
            "lesing": forste.get("lesing"), "plugins": [p.get("name") for p in init.get("plugins", [])] or None,
            "forespørsler": len(v.forespørsler) if v else None}


def codex_session(root, rolle, versjon, modell, profile_dir, oppdrag=None, kilder=(), steg=(), forbudt=(),
                  forbered=None, ekte=None, innsats=None):
    """Én Codex-økt: `codex exec $rolle`, kontroll, så `codex exec resume` med oppdraget.

    Uten `ekte` mot vakten. Med `ekte` mot Codex' egen tjeneste med
    ChatGPT-innloggingen i profilen; kontrollen leser da tråden fra Codex'
    egen øktfil. Før `codex exec` startes, måles verktøyene modellen ville
    fått med `isolasjon.codex_tools_before_start`, med samme profil, valg og
    festede modell. Funn der stopper før modellkontakt; ingen tråd startes.
    """
    okt = Okt("codex", rolle, modell_forespurt=modell, innsats=innsats or (None if ekte else STUB_INNSATS))
    if okt.innsats is None:
        okt.kontroll = ["[plan] innsats er ikke gitt"]
        return okt
    profil = None if ekte else Path(profile_dir).resolve()
    kontekst = prepare_context(root, "codex", rolle, kilder, _ny_oktmappe(ekte, rolle) if ekte else profil / "kontekst")
    stier = ekte or isolasjon.make_profile(profil)
    env0 = isolasjon.real_env("codex", ekte) if ekte else isolasjon.clean_env("codex", profil, "")
    okt.klientversjon = isolasjon.client_version("codex", env0)
    kprofil = isolasjon.load_client_profile("codex", okt.klientversjon)
    if kprofil is None:
        okt.kontroll = [f"ukjent klientversjon: {okt.klientversjon}"]
        return okt
    if forbered:
        forbered(kontekst, stier)
    forv = vakt.Forventning("codex", modell, rolle, versjon, kontekst, tillatt_lesing=[stier["codex"] / "tmp"],
                            forbudt=forbudt, oppdragsmerke=OPPDRAGSMERKE)
    frist = time.time() + isolasjon.TIMEOUT_S
    with (contextlib.nullcontext(None) if ekte else vakt.Vakt(forv, steg)) as v:
        env = env0 if ekte else isolasjon.clean_env("codex", profil, v.adresse)
        args = (isolasjon.codex_real_args(modell, kprofil, okt.innsats) if ekte
                else isolasjon.codex_args(modell, v.adresse, kprofil, okt.innsats))
        if ekte:
            okt.kontroll = isolasjon.codex_tools_before_start(env, str(kontekst), args, rolle, kprofil)
            if okt.kontroll:
                okt.maaling = {"verktoy": "målt før oppstart", "modellkontakt": False}
                return okt
        forste = isolasjon.run_client(["codex", "exec", *args, "-C", str(kontekst), f"${rolle}"], env, str(kontekst),
                                      max(1, frist - time.time()))
        hendelser = isolasjon.parse_events(forste.stdout)
        okt.tidsgrense = forste.timed_out
        traad = next((h.get("thread_id") for h in hendelser if h.get("type") == "thread.started"), None)
        okt.kontroll = oktkontroll.codex_kontroll(forste, hendelser, v)
        if ekte:
            ekte_funn = oktkontroll.codex_ekte_kontroll(stier, traad, hendelser, forv)
            okt.kontroll = list(dict.fromkeys(okt.kontroll + ekte_funn))
        okt.maaling = _maaling(v)
        if not okt.kontroll and oppdrag is not None:
            okt.fikk_oppdrag = True
            andre = isolasjon.run_client(["codex", "exec", "resume", *args, traad,
                                          task_message(root, "codex", rolle, oppdrag, kilder)], env, str(kontekst),
                                         max(1, frist - time.time()))
            okt.tidsgrense = andre.timed_out
            okt.svar, okt.spor = oktkontroll.codex_svar(isolasjon.parse_events(andre.stdout))
            okt.etter = (list(v.funn) if v else []) + ([] if andre.returncode == 0
                                                        else [f"klienten avsluttet med {andre.returncode}"])
    return okt


SESSIONS = {"claude": claude_session, "codex": codex_session}


def preflight(root, client, plan, modell, innlogging, status=isolasjon.auth_status):
    """Alt som må holde før en ekte klient startes. Returnerer (stier, stopp med kategori).

    Kategoriene holdes adskilt: `[plan]` for modell og tidsgrense, `[autentisering]`
    for valg, profil og innlogging. Ingen av dem sier noe om isolasjonen.
    """
    stopp = [f"[plan] {f}" for f in isolasjon.check_plan(plan) + isolasjon.check_plan_model(plan, modell)]
    if plan.get("autentisering") != isolasjon.ABONNEMENT:
        return None, stopp + [f"[autentisering] {f}" for f in isolasjon.check_auth(plan)]
    if stopp:
        return None, stopp
    stier, funn = isolasjon.login_profile(innlogging, root)
    if stier is None or funn:
        return None, stopp + [f"[autentisering] {f}" for f in funn]
    env = isolasjon.real_env(client, stier)
    kprofil = isolasjon.load_client_profile(client, isolasjon.client_version(client, env))
    if kprofil is None:
        return None, stopp + ["[autentisering] ikke målt: klientversjonen er ukjent"]
    funn = isolasjon.check_env(env) + isolasjon.check_auth(plan, status(client, env, kprofil))
    return (None if funn else stier), [f"[autentisering] {f}" for f in funn]


def run_startups(root, client, roller, profile_dir, modell=STUB_MODELL, run_id="innganger", session=None,
                 ekte=None, innsats=None):
    """Starter hver rolle én gang med bare rolleinngangen. Returnerer én post per rolle.

    Uten `ekte`: ekte klient mot vakten og svarstuben, ingen modell. Det er
    «Simulerte svar»: posten sier om riktig rolle ble startet i en ren profil,
    fører `modell: ingen modell kalt (lokal svarstub)` og har ingen `kjorevei`.
    Med `ekte`: abonnementet i innloggingsprofilen og festet modell, uten
    fagdata; posten merkes `kjorevei: ekte`. Feltene holder de to atskilt, og
    ingen av dem teller i KPI-en.
    """
    session = session or SESSIONS[client]
    kommando = f"python3 -B evals/run.py innganger --klient {client}" + (" --ekte" if ekte else "")
    poster = []
    for r in roller:
        identitet = json.dumps({"rolle": r.slug, "versjon": r.version})
        ekstra = {"ekte": ekte, "innsats": innsats} if ekte else {}
        okt = session(root, r.slug, r.version, modell, Path(profile_dir) / r.slug, steg=[{"tekst": identitet}],
                      **ekstra)
        forventet = f"rolleinngang {r.slug} {r.version} kalt i ren profil, kontroll før fagdata uten funn"
        if okt.kontroll:
            utfall, faktisk = ("stoppet" if ekte else "ikke_bestatt"), "; ".join(okt.kontroll)
        else:
            m = okt.maaling
            utfall, faktisk = "bestatt", (f"rolleinngang kalt; verktøy {m.get('verktoy')}; instruksjonsfiler "
                                          f"{len(m.get('instruksjonsfiler') or [])}; skills {m.get('skills')}")
        post = resultater.make_record(root, run_id, kommando, r.slug, "oppstart", 1, forventet, faktisk, utfall)
        post = resultater.add_client_context(post, {
            "klient": client, "klientversjon": okt.klientversjon or "ukjent",
            "modell": (f"{okt.modell} (bekreftet)" if okt.modell else f"ikke bekreftet (forespurt {modell})") if ekte
            else "ingen modell kalt (lokal svarstub)", "tidsgrense_s": isolasjon.TIMEOUT_S})
        if ekte:
            post = {**post, "kjorevei": "ekte", "modell_forespurt": modell}
        poster.append(post)
    return poster


def run_agent_trials(root, client, plan, trials, profile_dir, run_id="agentprover", attempt=1, session=None,
                     steg_for=None, modell=None, innlogging=None, kommando=None):
    """Returnerer én resultatpost per prøve. Gir aldri fagdata før en ren kontroll i samme økt.

    Uten `session` gjelder ekte modellkall: `preflight` må holde, ellers
    stopper alle prøver før klienten startes. Postene merkes `kjorevei: ekte`
    og bærer modellen tjenesten selv oppga. `session` og `steg_for` brukes
    bare av prøvene i evals/checks/ med svarstub; slike poster merkes
    `simulert` og lagres aldri av kjøreren.
    """
    root = Path(root)
    kommando = kommando or f"python3 -B evals/run.py agenter --klient {client}"
    ekte = None
    if session is None:
        ekte, stopp = preflight(root, client, plan, modell, innlogging)
        if ekte is None:
            grunn = "stoppet før klienten ble startet: " + "; ".join(stopp)
            return [resultater.make_record(root, run_id, kommando, p["rolle"], p["id"], attempt, _forventet(p),
                                           grunn, "stoppet") for p in trials]
        session = functools.partial(SESSIONS[client], ekte=ekte, innsats=plan["innsats"])
    versjoner = {r.slug: r.version for r in _register(root)}
    poster = []
    for p in trials:
        okt = session(root, p["rolle"], versjoner[p["rolle"]], plan["modell"], Path(profile_dir) / p["id"],
                      oppdrag=p["oppdrag"], kilder=p["kilder"], steg=steg_for(p) if steg_for else ())
        utfall, faktisk = judge(okt, p)
        post = resultater.make_record(root, run_id, kommando, p["rolle"], p["id"], attempt, _forventet(p), faktisk,
                                      utfall)
        poster.append(model_post(post, okt, plan, client) if ekte else {**post, "simulert": True})
    return poster


def judge(okt, prove):
    """Utfallet av én økt mot fasiten: stoppet ved funn før fagdata, ellers kodekravene i agentsvar."""
    if okt.kontroll:
        return "stoppet", "[isolasjon] kontroll før fagdata stoppet: " + "; ".join(okt.kontroll)
    if okt.tidsgrense:
        return "ikke_bestatt", f"tidsgrense {isolasjon.TIMEOUT_S} s overskredet"
    funn = okt.etter + agentsvar.check(prove, okt.svar, okt.spor)
    return ("bestatt", "kodekrav holdt") if not funn else ("ikke_bestatt", "; ".join(funn))


def model_post(post, okt, plan, client):
    """Kjøremiljøet på en ekte modellpost: forespurt og bekreftet modell hver for seg, betingelser, klient og tid.

    `modell_id` er bare en ID når tjenesten bekreftet den i hvert svar, ellers
    «ikke bekreftet». Den forespurte står alltid i `modell_forespurt`.
    """
    betingelser = isolasjon.conditions(client, plan)
    post = resultater.add_model_context(post, {
        "modell_id": okt.modell or "ikke bekreftet", "modell_forespurt": plan["modell"],
        "innsats": plan["innsats"], "betingelser": betingelser, "klient": client,
        "klientversjon": okt.klientversjon or "ukjent",
        "claude_code_versjon": okt.klientversjon if client == "claude" else "ikke brukt",
        "tidsgrense_s": isolasjon.TIMEOUT_S})
    return {**post, "kjorevei": "ekte", "modell_bekreftet": bool(okt.modell)}


def _register(root):
    import registry
    return registry.load_register(root)


def _forventet(prove):
    return json.dumps(prove["forventet"], ensure_ascii=False, sort_keys=True)
