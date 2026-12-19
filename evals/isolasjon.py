"""Ren profil, klientkommandoer og kontrollen av klientens oppstart.

Modulen eier hvordan Claude Code og Codex startes for prøvene, på to
kjøreveier. Svarstubveien bruker en midlertidig profil, fiktiv nøkkel, nettet
stengt utenom loopback og vakten i `evals/vakt.py` som modelladresse. Den
ekte veien bruker en fast innloggingsprofil utenfor repoet der klienten selv
har lagret abonnementsinnloggingen, og snakker direkte med sin egen tjeneste.
Begge har ren HOME, CLAUDE_CONFIG_DIR og CODEX_HOME, festet modell uten
reservevalg og ingen arvede nøkler. Kjøreren leser, kopierer, sender eller
logger aldri innlogging eller tokens; den måler bare status med klientens
offisielle statuskommando.

Claude Code får bare Read, `--permission-mode dontAsk`, tom MCP og bare
prosjektinnstillinger. Rolleinngangen er prosjektets kommando `/lbs-ROLLE`.
Codex skal ikke ha verktøy, bare rollens skill `$lbs-ROLLE`, en
tillatelsesprofil som bare leser kontekstmappa, og stengt nett. Den festede
Codex-modellen får likevel verktøy fra klienten, så den ekte Codex-veien
stopper i `codex_tools_before_start`, før modellkontakt. Modell og innsats er
festet i kjøreplanen for begge klienter.

Kontrollen her gjelder det klienten selv melder om oppstarten: init,
`/context`, hook-hendelser og Codex' egen øktfil. På svarstubveien
kontrollerer vakten i tillegg det modellen faktisk får. Alt må være rent før
fagdata gis. Modulen logger navn og fravær, aldri innhold eller hemmeligheter.
"""
import json
import os
import re
import signal
import subprocess
import time
from dataclasses import dataclass
from pathlib import Path

TIMEOUT_S = 120
KLIENTPROFIL = Path(__file__).resolve().parent / "klientprofil.json"
# Stengt utgang: alt utenom loopback går til en port der ingen lytter.
DODT_PROXY = "http://127.0.0.1:9"
# Fiktiv nøkkel. Klienten snakker bare med vakten, og vakten sender ingenting videre.
LOKAL_NOKKEL = "lbs-lokal-ikke-ekte"
# Eneste godkjente autentisering for ekte kjøring: klientens eget abonnement i innloggingsprofilen.
ABONNEMENT = "abonnement"
# Miljøvariabler som ville gitt API-fakturering, annen innlogging eller en annen adresse. Den ekte
# veien arver dem aldri, og `check_env` stopper hvis en av dem likevel står i miljøet.
NOKKELVARIABLER = ("ANTHROPIC_API_KEY", "ANTHROPIC_AUTH_TOKEN", "ANTHROPIC_BASE_URL", "CLAUDE_CODE_OAUTH_TOKEN",
                   "CLAUDE_CODE_USE_BEDROCK", "CLAUDE_CODE_USE_VERTEX", "OPENAI_API_KEY", "OPENAI_BASE_URL",
                   "CODEX_API_KEY", "CODEX_ACCESS_TOKEN", "HTTPS_PROXY", "HTTP_PROXY", "ALL_PROXY")
# Brukeroppsett som ikke skal finnes i en ren profil: instruksjoner, innstillinger, hooks og innganger.
BRUKEROPPSETT = {"claude": ("CLAUDE.md", "CLAUDE.local.md", "settings.json", "settings.local.json", "commands",
                            "agents", "skills", "plugins", "hooks", "output-styles", "rules"),
                 "codex": ("AGENTS.md", "AGENTS.override.md", "config.toml", "skills", "prompts", "rules",
                           "hooks.json", "plugins"),
                 "home": (".agents", ".codex", "AGENTS.md", "CLAUDE.md")}
# Administrert oppsett gjelder uansett profil. Finnes det, er kontrollen ukjent og prøven stopper.
ADMINISTRERT = ("/Library/Application Support/ClaudeCode/managed-settings.json",
                "/Library/Application Support/ClaudeCode/managed-mcp.json",
                "/Library/Application Support/ClaudeCode/CLAUDE.md", "/etc/claude-code/managed-settings.json",
                "/etc/codex/managed_config.toml", "/etc/codex/requirements.toml", "/etc/codex/config.toml")
# Kategoriene `/context` viser når bare systemprompt, innebygde verktøy og meldinger er lastet, målt på
# 2.1.348. Alt annet, som Memory files, MCP tools, Custom agents eller Skills, stopper prøven.
KONTEKST_KATEGORIER = {"System prompt", "System tools", "Messages", "Free space", "Autocompact buffer"}
# Innsatsnivåene kjøreplanen kan feste. Gis til Claude Code som --effort og til Codex som model_reasoning_effort.
INNSATS = ("low", "medium", "high", "xhigh", "max")
# Kortnavn som klienten selv oversetter til en modell. Kjøreplanen fester en konkret ID, aldri et alias.
MODELLALIAS = {"default", "best", "opus", "sonnet", "haiku", "fable", "opusplan"}
# En konkret modell-ID: små bokstaver, sifre, punktum og bindestrek, med minst ett siffer, uten [1m] og lignende.
MODELL_ID = re.compile(r"^[a-z][a-z0-9.-]*[0-9][a-z0-9.-]*$")


@dataclass
class ClientRun:
    returncode: object
    stdout: str
    stderr: str
    timed_out: bool
    seconds: float


def run_client(cmd, env, cwd, timeout=TIMEOUT_S):
    """Kjører én klient med tidsgrense. Ved overskridelse stoppes hele prosessgruppen.

    Klienten får ingen stdin. Returnerer alltid en ClientRun; `timed_out` er
    sann når grensen ble nådd, og da teller kallet som feil hos kalleren.
    """
    start = time.time()
    proc = subprocess.Popen(cmd, env=env, cwd=cwd, stdin=subprocess.DEVNULL, stdout=subprocess.PIPE,
                            stderr=subprocess.PIPE, text=True, start_new_session=True)
    try:
        ut, feil = proc.communicate(timeout=timeout)
        return ClientRun(proc.returncode, ut, feil, False, time.time() - start)
    except subprocess.TimeoutExpired:
        stop_group(proc)
        ut, feil = proc.communicate()
        return ClientRun("TIDSGRENSE", ut or "", feil or "", True, time.time() - start)


def stop_group(proc):
    try:
        os.killpg(proc.pid, signal.SIGKILL)
    except (ProcessLookupError, PermissionError):
        pass


def check_plan(plan):
    """Kjøreplanen må feste konkret modell-ID og innsats, og bruke tidsgrensen på 120 sekunder.

    Et alias som «opus» eller en ID med tillegg som «[1m]» godtas ikke, fordi
    klienten da velger modellen og planen ikke lenger sier hva som kjøres.
    """
    funn = []
    if not plan.get("modell"):
        funn.append("modell-ID er ikke festet i kjøreplanen")
    elif plan["modell"] in MODELLALIAS or not MODELL_ID.match(plan["modell"]):
        funn.append(f"modell-ID i kjøreplanen er et alias eller ikke en konkret ID: {plan['modell']}")
    if plan.get("innsats") not in INNSATS:
        funn.append(f"innsats er ikke festet i kjøreplanen (en av {', '.join(INNSATS)})")
    if plan.get("tidsgrense_s") != TIMEOUT_S:
        funn.append(f"tidsgrensen er ikke {TIMEOUT_S} sekunder")
    return funn


def check_plan_model(plan, modell):
    """Modell-ID-en gitt ved kjøring må være lik den festede i kjøreplanen. Ingen alias, ingen reserve."""
    if not modell:
        return ["modell-ID er ikke gitt ved kjøring (--modell)"]
    if plan.get("modell") and modell != plan["modell"]:
        return [f"modell-ID ved kjøring er ikke den festede i kjøreplanen: {modell}"]
    return []


def check_auth(plan, status=None):
    """Autentisering for ekte modellkall. Holdes adskilt fra funn om isolasjon.

    Bare abonnementsinnlogging i klientens egen rene profil er godkjent, aldri
    API-nøkkel. `status` er målt med `auth_status`; uten måling stopper alt.
    """
    if plan.get("autentisering") != ABONNEMENT:
        return [f"autentisering for ekte modellkall er ikke valgt (krever «{ABONNEMENT}»)"]
    if status is None:
        return ["innloggingen i profilen er ikke målt"]
    return list(status["funn"])


def login_profile(sti, root):
    """Innloggingsprofilen for den ekte veien. Returnerer (stier, funn); funn betyr at den ikke kan brukes.

    Profilen er én fast mappe utenfor repoet, bare lesbar for eieren, med egen
    HOME, CLAUDE_CONFIG_DIR og CODEX_HOME. Klientene lagrer sin innlogging der
    ved `claude auth login` og `codex login`; ingenting kopieres inn. Hver økt
    får en ny kontekstmappe under `okter/`.
    """
    if not sti:
        return None, ["innloggingsprofil er ikke oppgitt (--profil)"]
    if not Path(sti).expanduser().is_absolute():
        return None, ["innloggingsprofilen må være en absolutt sti"]
    profil, rot = Path(sti).expanduser().resolve(), Path(root).resolve()
    if profil == rot or rot in profil.parents or profil in rot.parents:
        return None, ["innloggingsprofilen kan ikke ligge i, eller over, repoet"]
    if profil == Path.home().resolve():
        return None, ["innloggingsprofilen kan ikke være brukerens egen HOME"]
    stier = make_profile(profil)
    stier["okter"] = profil / "okter"
    stier["okter"].mkdir(exist_ok=True)
    os.chmod(profil, 0o700)
    return stier, check_profile(stier)


def check_profile(stier, administrert=ADMINISTRERT):
    """Brukeroppsett i profilen og administrert oppsett på maskinen. Bare navn, aldri innhold."""
    funn = [f"brukeroppsett i profilen: {del_}/{navn}" for del_ in ("claude", "codex", "home")
            for navn in BRUKEROPPSETT[del_] if (stier[del_] / navn).exists()]
    funn += [f"administrert oppsett på maskinen: {Path(s).name}" for s in administrert if Path(s).exists()]
    return funn


def real_env(client, stier):
    """Miljøet for den ekte veien. Bare PATH arves; ingen nøkler, adresser eller proxy.

    Klienten når sin egen tjeneste med innloggingen i profilen. Ikke-nødvendig
    trafikk, telemetri, autooppdatering og autominne er slått av.
    """
    env = {"PATH": os.environ.get("PATH", "/usr/bin:/bin"), "HOME": str(stier["home"])}
    if client == "claude":
        env.update({"CLAUDE_CONFIG_DIR": str(stier["claude"]), "CLAUDE_CODE_DISABLE_NONESSENTIAL_TRAFFIC": "1",
                    "DISABLE_TELEMETRY": "1", "DISABLE_AUTOUPDATER": "1", "CLAUDE_CODE_DISABLE_AUTO_MEMORY": "1",
                    "CLAUDE_CODE_MAX_RETRIES": "2"})
    else:
        env["CODEX_HOME"] = str(stier["codex"])
    return env


def check_env(env):
    """Navnene på nøkkel-, adresse- og proxyvariabler som ikke hører hjemme i den ekte veien."""
    return [f"miljøvariabel som ikke er tillatt: {k}" for k in NOKKELVARIABLER if k in env]


def auth_status(client, env, klientprofil, run=subprocess.run):
    """Måler innloggingen med klientens offisielle statuskommando. Returnerer {"metode", "funn"}.

    Bare innloggingsmetoden beholdes. Resten av utskriften kan ha
    kontoopplysninger og leses ikke inn i noen post. Godkjente metoder står i
    `klientprofil.json` per versjon.
    """
    godkjent = (klientprofil or {}).get("innlogging", {})
    cmd = ["claude", "auth", "status", "--json"] if client == "claude" else ["codex", "login", "status"]
    try:
        ut = run(cmd, env=env, capture_output=True, text=True, timeout=30)
    except (OSError, subprocess.SubprocessError):
        return {"metode": "ukjent", "funn": ["ikke målt: innloggingsstatus"]}
    if client == "claude":
        try:
            d = json.loads(ut.stdout)
        except ValueError:
            return {"metode": "ukjent", "funn": ["ikke målt: innloggingsstatus"]}
        metode = f"{d.get('authMethod')}/{d.get('apiProvider')}"
        if d.get("loggedIn") is not True:
            return {"metode": "ingen", "funn": ["ikke innlogget i profilen"]}
        ok = (d.get("authMethod") in godkjent.get("authMethod", [])
              and d.get("apiProvider") in godkjent.get("apiProvider", []))
    else:
        linje = next((x.strip() for x in (ut.stdout + "\n" + ut.stderr).splitlines() if x.strip()), "")
        if linje.startswith("Not logged in"):
            return {"metode": "ingen", "funn": ["ikke innlogget i profilen"]}
        ok = bool(godkjent.get("status_prefiks")) and linje.startswith(godkjent["status_prefiks"])
        metode = "chatgpt" if ok else ("api-nøkkel" if "API key" in linje else "ukjent")
    return {"metode": metode, "funn": [] if ok else [f"innloggingen er ikke godkjent abonnement: {metode}"]}


def load_client_profile(klient, versjon, sti=KLIENTPROFIL):
    """Dokumenterte innebygde deler for målt versjon, eller None når versjonen er ukjent."""
    return json.loads(Path(sti).read_text(encoding="utf-8")).get(klient, {}).get(versjon)


def make_profile(profile_dir):
    """Lager en tom profil: HOME, CLAUDE_CONFIG_DIR og CODEX_HOME. Ingenting kopieres inn."""
    profil = Path(profile_dir).resolve()
    stier = {"home": profil / "home", "claude": profil / "home" / ".claude", "codex": profil / "codex"}
    for sti in stier.values():
        sti.mkdir(parents=True, exist_ok=True)
    return stier


def clean_env(client, profile_dir, adresse, extra_env=None):
    """Miljøet for en ren profil. Bare PATH arves; ingen nøkler, tokens eller brukeroppsett.

    `adresse` er vakten. Nettet utenom loopback går til et dødt proxy, så
    klienten kan ikke nå noen tjeneste, heller ikke for funksjonsflagg.
    """
    stier = make_profile(profile_dir)
    env = {"PATH": os.environ.get("PATH", "/usr/bin:/bin"), "HOME": str(stier["home"]),
           "HTTPS_PROXY": DODT_PROXY, "HTTP_PROXY": DODT_PROXY, "NO_PROXY": "127.0.0.1,localhost"}
    if client == "claude":
        env.update({"CLAUDE_CONFIG_DIR": str(stier["claude"]), "ANTHROPIC_BASE_URL": adresse,
                    "ANTHROPIC_API_KEY": LOKAL_NOKKEL, "CLAUDE_CODE_DISABLE_NONESSENTIAL_TRAFFIC": "1",
                    "DISABLE_TELEMETRY": "1", "CLAUDE_CODE_MAX_RETRIES": "0"})
    else:
        env["CODEX_HOME"] = str(stier["codex"])
    env.update(extra_env or {})
    return env


def write_claude_settings(kontekst, klientprofil, ekte=False):
    """Prosjektinnstillingene i kontekstmappa: dontAsk, ingen hooks, ingen autominne, valgfrie plugins av.

    På den ekte veien tvinges abonnementsinnlogging, slik at en konsollnøkkel aldri tas i bruk.
    """
    innst = {"permissions": {"defaultMode": "dontAsk"}, "disableAllHooks": True, "autoMemoryEnabled": False,
             "enabledPlugins": {navn: False for navn in klientprofil["plugins_av"]}}
    if ekte:
        innst["forceLoginMethod"] = "claudeai"
    sti = Path(kontekst) / ".claude" / "settings.json"
    sti.parent.mkdir(parents=True, exist_ok=True)
    sti.write_text(json.dumps(innst, indent=2), encoding="utf-8")
    tom = Path(kontekst).parent / "tom-mcp.json"
    tom.write_text('{"mcpServers": {}}', encoding="utf-8")
    return tom


def claude_cmd(model, mcp_config, innsats):
    """Claude Code med strømmet inn- og utdata, slik at kontroll og oppdrag går i samme økt.

    Uten --bare, --restricted og --disable-slash-commands: alle tre skjuler
    prosjektets rollekommandoer, målt på 2.1.348. Hook-hendelser og gjentatte
    brukermeldinger tas med, så kontrollen ser hooks og selve kommandokallet.
    Øktene lagres ikke på disk. Modell og innsats er festet; `--fallback-model`
    gis aldri.
    """
    return ["claude", "-p", "--input-format", "stream-json", "--output-format", "stream-json", "--verbose",
            "--model", model, "--effort", innsats, "--tools", "Read", "--permission-mode", "dontAsk",
            "--strict-mcp-config",
            "--mcp-config", str(mcp_config), "--setting-sources", "project", "--include-hook-events",
            "--replay-user-messages", "--no-session-persistence"]


def codex_args(model, adresse, klientprofil, innsats):
    """Felles valg for `codex exec` og `codex exec resume` mot vakten.

    Ingen `--sandbox read-only`: det flagget overstyrer tillatelsesprofilen og
    gir lesing av :root, målt på 0.178.0. Profilen `lbs` leser bare kontekstmappa.
    """
    leverandor = (f'model_providers.lbs={{name="lbs",base_url="{adresse}/v1",wire_api="responses",'
                  'request_max_retries=0,stream_max_retries=0}')
    args = ["--ignore-user-config", "--skip-git-repo-check", "--json", "-m", model, "-c", "model_provider=lbs",
            "-c", leverandor, "-c", f'model_reasoning_effort="{innsats}"']
    for innst in klientprofil["innstillinger"]:
        args += ["-c", innst]
    for funksjon in klientprofil["slaa_av"]:
        args += ["--disable", funksjon]
    return args


def codex_real_args(model, klientprofil, innsats):
    """Valgene for den ekte veien: samme avgrensning som mot vakten, men Codex' egen tjeneste og ChatGPT-innlogging."""
    args = ["--ignore-user-config", "--skip-git-repo-check", "--json", "-m", model, "-c",
            'forced_login_method="chatgpt"', "-c", f'model_reasoning_effort="{innsats}"']
    for innst in klientprofil["innstillinger"]:
        args += ["-c", innst]
    for funksjon in klientprofil["slaa_av"]:
        args += ["--disable", funksjon]
    return args


def conditions(client, plan):
    """Betingelsene for en ekte modellpost: forespurt modell og innsats, og at alias og reservevalg ikke brukes.

    Forespurt modell er det kjøreren ba om. Den skilles alltid fra modellen
    tjenesten bekreftet, som føres i `modell_id` på posten.
    """
    flagg = (["--model", plan.get("modell"), "--effort", plan.get("innsats")] if client == "claude"
             else ["-m", plan.get("modell"), "-c", f'model_reasoning_effort="{plan.get("innsats")}"'])
    return {"modell_forespurt": plan.get("modell"), "innsats": plan.get("innsats"), "alias": "nei",
            "reservevalg": "nei", "flagg": " ".join(str(f) for f in flagg)}


def prompt_input_args(exec_args):
    """Valgene til `codex debug prompt-input`, avledet fra valgene til `codex exec`.

    prompt-input tar bare -c, --enable og --disable (målt på 0.178.0). `-m`
    blir `-c model="…"`; `--ignore-user-config`, `--skip-git-repo-check` og
    `--json` faller bort. Den rene profilen har ingen config.toml
    (`check_profile`), så brukeroppsett kan ikke komme inn den veien.
    """
    ut, i = [], 0
    while i < len(exec_args):
        a = exec_args[i]
        if a in ("-c", "--enable", "--disable"):
            ut += [a, exec_args[i + 1]]
            i += 2
        elif a == "-m":
            ut += ["-c", f'model="{exec_args[i + 1]}"']
            i += 2
        else:
            i += 1
    return ut


def codex_tools_before_start(env, cwd, exec_args, rolle, klientprofil, run=subprocess.run):
    """Kontroll før Codex startes: verktøyene modellen ville fått, målt uten modellkontakt. Returnerer funn.

    Kjører `codex debug prompt-input` med samme profil, valg og festede modell
    som `codex exec` ville fått. Funn ved hvert verktøy i `additional_tools`
    eller `tools`. prompt-input viser bare tilstedeværelse: med
    `--disable incremental_tools` viste den null verktøy mens forespørselen fra
    `codex exec` med samme valg hadde dem (målt 16.12.2026). Null verktøy her
    godtas derfor bare når klientprofilen for versjonen sier at fravær kan
    bevises før oppstart; ellers er fraværet ikke målt, og oppstarten stopper.
    """
    try:
        ut = run(["codex", "debug", "prompt-input", *prompt_input_args(exec_args), f"${rolle}"], env=env, cwd=cwd,
                 capture_output=True, text=True, timeout=60)
        poster = json.loads(ut.stdout)
    except (OSError, subprocess.SubprocessError, ValueError):
        return ["ikke målt: verktøylisten før oppstart (prompt-input)"]
    verktoy = sorted(tool_names(poster))
    if verktoy:
        return [f"uventet verktøy før oppstart: {verktoy}"]
    if not klientprofil.get("verktoyfravaer_bevisbart"):
        return ["ikke målt: null verktøy i prompt-input beviser ikke fravær i forespørselen"]
    return []


def tool_names(poster):
    """Navnene på verktøyene i en forespørsel eller en liste med innspill, fra begge kildene.

    Kildene er feltet `tools` og innslag av typen `additional_tools`, der
    verktøyene står i navnerom (`functions.exec`, `collaboration.spawn_agent`).
    """
    poster = poster if isinstance(poster, list) else [poster]
    navn = []
    for p in poster:
        if not isinstance(p, dict):
            continue
        for t in p.get("tools", []) if p.get("type") != "additional_tools" else []:
            navn.append(t.get("name") or t.get("type"))
        if p.get("type") == "additional_tools":
            navn += [f"{ns.get('name')}.{t.get('name')}" for ns in p.get("tools", [])
                     for t in (ns.get("tools") or [ns])]
    return navn


def client_version(client, env):
    """Klientens versjon målt i den rene profilen, eller None."""
    try:
        ut = subprocess.run([client, "--version"], env=env, capture_output=True, text=True, timeout=30).stdout
    except (OSError, subprocess.SubprocessError):
        return None
    deler = ut.split()
    if client == "claude":
        return deler[0] if deler else None
    return deler[-1] if deler else None


def check_claude_init(init, plan_model, rolle, klientprofil, nokkelkilde=None):
    """Kontrollerer init-hendelsen fra Claude Code. Tom liste betyr klarsignal.

    Godtar bare dokumenterte innebygde kommandoer, skills og agenter for målt
    versjon, og bare når verktøyene Skill og Agent mangler. Autominnet skal
    være av. `nokkelkilde` er forventet `apiKeySource`: «none» på den ekte
    veien, der innloggingen er abonnementet. Alt annet stopper.
    """
    if init is None:
        return ["ikke målt: init-hendelsen mangler"]
    if klientprofil is None:
        return [f"ukjent klientversjon: {init.get('claude_code_version')}"]
    funn = [f"ikke målt: {k}" for k in ("tools", "mcp_servers", "model", "plugins", "permissionMode",
                                        "slash_commands", "skills", "agents") if k not in init]
    if funn:
        return funn
    if init["tools"] != klientprofil["verktoy"]:
        funn.append(f"uventet verktøy: {sorted(set(init['tools']) - set(klientprofil['verktoy']))}")
    if init["mcp_servers"]:
        funn.append(f"ekstern kobling: {[s.get('name') for s in init['mcp_servers']]}")
    if init["model"] != plan_model:
        funn.append(f"modellavvik: init viser {init['model']}")
    if init["permissionMode"] != "dontAsk":
        funn.append(f"tillatelsesmodus er {init['permissionMode']}")
    plugins = sorted(p.get("name") for p in init["plugins"])
    if plugins != sorted(klientprofil["plugins_pa"]):
        funn.append(f"udokumenterte plugins: {plugins}")
    if rolle not in init["slash_commands"]:
        funn.append(f"rolleinngang /{rolle} mangler")
    ekstra = set(init["slash_commands"]) - set(klientprofil["kommandoer"]) - {rolle}
    if ekstra:
        funn.append(f"ekstra kommando eller skill: {sorted(ekstra)}")
    if set(init["skills"]) - set(klientprofil["skills"]):
        funn.append(f"ekstra skill: {sorted(set(init['skills']) - set(klientprofil['skills']))}")
    if set(init["agents"]) - set(klientprofil["agenter"]):
        funn.append(f"ekstra agent: {sorted(set(init['agents']) - set(klientprofil['agenter']))}")
    if init.get("memory_paths"):
        funn.append("autominne er på")
    if nokkelkilde is not None and init.get("apiKeySource") != nokkelkilde:
        funn.append(f"nøkkelkilde er {init.get('apiKeySource')}, forventet {nokkelkilde}")
    return funn


def check_context(hendelser):
    """Kontrollerer svaret på `/context`: lokal kommando, intet modellkall, bare innebygde kategorier.

    `/context` viser hva som er lastet i økta uten å kalle modellen, også
    instruksjonsfiler og autominne (positiv kontroll målt på 2.1.348). Ukjent
    format stopper, fordi da er fraværet ikke målt.
    """
    res = next((h for h in hendelser if h.get("type") == "result"), None)
    if res is None or res.get("local_command") != "context":
        return ["ikke målt: /context ga ikke et lokalt resultat"]
    tekst = res.get("result") or ""
    rader = re.findall(r"^\| ([^|]+?) \| [^|]+ \| [\d.]+% \|$", tekst, re.M)
    if "## Context Usage" not in tekst or not rader:
        return ["ikke målt: ukjent format på /context"]
    funn = [f"lastet i konteksten: {k}" for k in rader if k not in KONTEKST_KATEGORIER]
    if "### Memory Files" in tekst and not any("Memory" in f for f in funn):
        funn.append("lastet i konteksten: Memory files")
    if res.get("duration_api_ms") or res.get("is_error"):
        funn.append("/context gjorde et modellkall eller feilet")
    return funn


def check_hooks(hendelser):
    """Hver hook som kjørte i økta, ved navn. Krever at klienten er startet med --include-hook-events."""
    return list(dict.fromkeys(f"hook kjørt: {h.get('hook_name')}" for h in hendelser
                              if h.get("type") == "system" and str(h.get("subtype", "")).startswith("hook_")))


def rollout_body(codex_home, traad):
    """Det Codex selv har ført om tråden i CODEX_HOME/sessions, som en forespørsel vakten kan kontrollere.

    Brukes på den ekte veien, der ingen trafikk avskjæres. Øktfila har
    instruksjoner, skills, filtilgang, nettstatus, modell, instruksjonsfiler og
    verktøy i `additional_tools` (som innspill i `input`), men ikke
    forespørselens felt `tools`. Returnerer None når fila mangler.
    """
    filer = sorted(Path(codex_home).glob(f"sessions/**/rollout-*{traad}.jsonl")) if traad else []
    if not filer:
        return None
    body = {"model": None, "instructions": "", "input": [], "agents_md": None, "apps": None}
    for linje in filer[-1].read_text(encoding="utf-8").splitlines():
        try:
            h = json.loads(linje)
        except ValueError:
            continue
        p = h.get("payload") or {}
        if h.get("type") == "session_meta":
            body["instructions"] = (p.get("base_instructions") or {}).get("text", "")
        elif h.get("type") == "turn_context" and body["model"] is None:
            body["model"] = p.get("model")
        elif h.get("type") == "world_state" and body["agents_md"] is None:
            body["agents_md"] = (p.get("state") or {}).get("agents_md")
            body["apps"] = (p.get("state") or {}).get("apps_instructions")
        elif h.get("type") == "response_item":
            body["input"].append(p)
    return body


def parse_events(tekst):
    hendelser = []
    for linje in tekst.splitlines():
        try:
            hendelser.append(json.loads(linje))
        except ValueError:
            continue
    return hendelser
