# 0010 · Ekte kjørevei med abonnement i egen innloggingsprofil

## Dato

16.12.2026. Punktene «Modell», «Codex» og oversettelsen av testrekkefølgen er erstattet av [0011](0011-festet-modell-og-verktoykilder.md). Erstatter punktet om videresending fra vakten under «Konsekvens» i [0006](0006-maalt-isolasjon-og-ekte-innganger.md). Vakten og svarstuben i 0006 står som offline-prøve.

## Valg

Ekte modellkall går gjennom de offisielle klientene, Claude Code og Codex CLI, med klientens eget abonnement. Ingen API-nøkkel, ingen vakt i trafikken og ingen uoffisielle endepunkter. Kjøreren leser, kopierer, sender eller logger aldri innlogging eller tokens.

- **Innloggingsprofil.** Én fast mappe utenfor repoet, oppgitt med `--profil`, bare lesbar for eieren, med egen HOME, CLAUDE_CONFIG_DIR og CODEX_HOME. Rune logger inn selv med `claude auth login --claudeai` og `codex login` i den profilen. `run.py profil` lager mappa, kontrollerer den og skriver kommandoen; den logger aldri inn. Profilen avvises i eller over repoet, i brukerens HOME og med brukeroppsett i seg (CLAUDE.md, AGENTS.md, innstillinger, hooks, skills, flåteskills i HOME). Administrert oppsett på maskinen stopper også.
- **Innloggingen** måles med `claude auth status --json` og `codex login status`. Bare metoden beholdes; resten av utskriften, som kan ha kontoopplysninger, leses ikke inn i noen post. Godkjent er `claude.ai`/`firstParty` og «Logged in using ChatGPT», ført i `evals/klientprofil.json`. Claude Code får i tillegg `forceLoginMethod: "claudeai"`, Codex `forced_login_method="chatgpt"`. Miljøet arver bare PATH, og `check_env` stopper på nøkkel-, adresse- og proxyvariabler.
- **Modell.** Kjøreplanen fester modell-ID per klient, og samme ID må gis ved kjøring med `--modell`. Ingen `--fallback-model`. Effektiv modell er ID-en tjenesten selv oppgir i hvert svar; alle svar må oppgi den festede.
- **Kontroll før fagdata i samme økt, Claude Code.** Første melding er `/context`, som er lokal og ikke kaller modellen. Den viser hva som er lastet, også instruksjonsfiler og autominne. Bare de innebygde kategoriene godtas. Init kontrolleres som før, og i tillegg at autominnet er av og at nøkkelkilden er `none`. `--include-hook-events` gjør hver hook synlig, og én hook stopper. Så kalles rolleinngangen. `--replay-user-messages` viser at klienten selv kalte `/lbs-ROLLE`, og svaret må oppgi rollens slug og versjon. Øktene lagres ikke på disk (`--no-session-persistence`). Lesing utenfor konteksten som ikke ble avvist, feiler prøven.
- **Codex.** Oppstarten måles fra Codex' egen øktfil i CODEX_HOME: instruksjoner, skills, filtilgang, nettstatus, AGENTS.md og apper, med vaktens kontroll på innholdet. Øktfila fører ikke verktøylisten, og Codex melder bare omruting, ikke modellen tjenesten brukte. Begge er derfor «ikke målt», og den ekte Codex-veien stopper alltid før fagdata. Codex-oppstarter rapporteres separat og teller ikke i KPI-en.
- **KPI.** `agentprover_bestatt` er antall unike beståtte av de 36 ekte Claude-prøvene fra én versjonsfestet kjøring: nyeste `*-agenter-claude` der alle poster er ekte, fra samme Git-SHA uten endrede sporede filer, med samme bekreftede modell-ID, målt klientversjon og alle 36 prøve-ID-er. `python3 -B evals/run.py kpi` viser verdien og hvorfor nyere kjøringer ble avvist.
- **Prøve 5 og generalprøven** kjøres på samme vei: `run.py teamprove` med de åtte entydige oppdragene, og `run.py generalprove`, der hvert steg er en ny rolleøkt og rollens svar oversettes til saken etter faste regler i `evals/generalprove.py`.

## Målt 16.12.2026

Uten innlogging og uten modell, Claude Code 2.1.348 og Codex 0.178.0, i ren profil med nettet stengt utenom loopback:

- `claude auth status --json` i ren profil: ikke innlogget, metode `none`, leverandør `firstParty`. `codex login status`: «Not logged in».
- `/context` som første melding ga lokalt resultat uten forespørsel til vakten. Med CLAUDE.md i konteksten sto «Memory files» og fila i tabellen (positiv kontroll); uten sto ingen av delene.
- Autominnet er på som standard: init har `memory_paths`, og en MEMORY.md i autominnemappa står som «AutoMem» i `/context`. Med `autoMemoryEnabled: false` mangler begge.
- `--include-hook-events` viste `hook_started` og `hook_response` for en prosjekthook når hooks var på, og ingen når `disableAllHooks` var sann. `cc-plugin-privacy` ga ingen hook-hendelser i noen av modusene; den er fortsatt lastet.
- `--replay-user-messages` viste `<command-name>/lbs-ROLLE</command-name>` for rolleinngangen.
- Codex melder «model rerouted: A -> B» når tjenesten oppgir en annen modell i `openai-model`, og ingenting når den oppgir samme eller ingen. Øktfila fører den forespurte modellen.

Ikke målt, fordi begge profilene er utlogget: verdien `authMethod` og statusteksten for innlogget abonnement, om claude.ai-koblinger følger med innloggingen (kontrollen stopper på dem), hvilke kategorier `/context` viser med ekte modell, og svartiden mot 120 sekunder.

## Alternativer

- Videresende fra vakten til tjenesten: avvist. Vakten ville fått innloggingen og måtte avskjære ekte trafikk.
- API-nøkkel: avvist. Rune har godkjent abonnementene, ikke API-fakturering.
- Måle isolasjonen i en egen prosess før økten: avvist som i 0006. Kontrollen skal gjelde økten som får oppdraget.
- Godta «ingen omruting meldt» som bekreftet modell i Codex: ikke valgt. Det er fravær av melding, ikke en måling; avgjøres av Rune eller CTO.
- Slå av `cc-plugin-privacy`: avvist som i 0006.

## Begrunnelse

Specen krever målt isolasjon i samme økt før fagdata, ekte rollekommandoer, begrenset lesing, ingen koblinger og bekreftet modell-ID, og at ukjent kontroll stopper. Den ekte veien kan ikke bruke vakten uten å avskjære trafikk og se innloggingen. Klientens egne utskrifter dekker de samme målingene for Claude Code, med positive kontroller. For Codex finnes ikke målingene, så den stopper.

## Konsekvens

- `run.py agenter`, `teamprove` og `generalprove` går alltid den ekte veien. Uten festet modell, `--modell`, profil eller godkjent innlogging stopper alt før klienten startes, med kategoriene `[plan]` og `[autentisering]`.
- `run.py innganger` uten `--ekte` er uendret offline mot vakten. Med `--ekte` starter rollene med abonnement og festet modell, uten fagdata.
- Svarstubens poster merkes `simulert` og lagres aldri. Ekte poster fra en klientversjon som ikke står i `evals/klientprofil.json`, lagres aldri. Prøvene av den ekte veien bruker falske klienter med versjonen 0.0.0-falsk og viser at begge vern holder.
- Generalprøvens saker ligger i det usporede `workspace/generalprove/<kjøring>/`.
- Oversettelsen av rollesvar i generalprøven er mekanisk: testrekkefølgen er systemene i den rekkefølgen planen nevner dem. Kodesjekken erstatter ikke den uavhengige vurderingen etter `evals/rubrikk.md`.

## Kilde

Spec 0073 «Always Awake LBS · v0.2 · godkjent intervjuomfang», 16.12.2026: «K6», «K6 og prøve 4» og «Før fagdata gis til hver klient», med Design Review GO, tilfelle 4–8. Oppdraget fra IRIS COO 16.12.2026: Rune har godkjent eksisterende abonnementer i egne isolerte profiler, ingen API-fakturering, ingen avlesning av tokens og ingen avskjæring; KPI-en er unike beståtte av 36 ekte Claude-prøver fra én versjonsfestet kjøring. Målingene er gjort av IRIS Engineer 16.12.2026. Testene står i `evals/checks/test_ekte_kjorevei.py`; prøvene av klientens egen kontroll med faktisk Claude Code (`LiveKontrollFraKlienten`) står i `evals/checks/test_isolasjon.py`.
