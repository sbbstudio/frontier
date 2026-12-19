# 0006 · Målt isolasjon med lokal vakt og ekte rolleinnganger

## Dato

16.12.2026. Erstatter avsnittene om klientflagg, måling og konsekvens i [0004](0004-prover-foer-agenter-og-isolasjon.md). Valget om prøver før agenter i 0004 står. Punktet om videresending fra vakten under «Konsekvens» er erstattet av [0010](0010-ekte-kjorevei-med-abonnement.md); vakten og svarstuben står som offline-prøve.

## Valg

Klientene snakker med en lokal vakt på 127.0.0.1 (`evals/vakt.py`) i stedet for modelltjenesten. Vakten kontrollerer hver modellforespørsel før noe går videre: modell, verktøy, koblinger, innlastede instruksjonsfiler, skills, rolleinngang, filtilgang, tidligere verktøykall og om fagdata kom før kontrollen. Den fører bare navn, antall og fravær. Svaret kommer fra en lokal svarstub. Vakten sender ingenting videre.

Rolleinngangen er ekte. Claude Code får `/lbs-ROLLE` som første melding, Codex får `$lbs-ROLLE`. Kjøreren limer aldri inn teksten fra inngangen. Oppdraget kommer i samme økt bare etter at både klientens oppstartsmelding og vaktens måling er rene. Claude Code får det som neste melding på stdin. Codex får det som `codex exec resume` i samme tråd.

Claude Code startes uten `--bare`, `--restricted` og `--disable-slash-commands`, fordi alle tre skjuler prosjektets kommandoer. I stedet gjelder `--tools Read`, `--permission-mode dontAsk`, `--strict-mcp-config` med tom MCP, `--setting-sources project`, ren HOME og CLAUDE_CONFIG_DIR, fiktiv nøkkel og stengt nett utenom loopback. Prosjektinnstillingene skrives i kontekstmappa: `dontAsk`, `disableAllHooks` og de tre valgfrie innebygde pluginene av.

Codex startes med ren HOME og CODEX_HOME, `--ignore-user-config`, `skills.bundled.enabled=false`, de målte funksjonene av (blant dem apps, browser_use, computer_use, hooks, plugins, shell_tool og unified_exec), nettsøk av, spørreverktøyet av, og tillatelsesprofilen `lbs` som bare leser kontekstmappa og har nettet stengt. `--sandbox read-only` brukes ikke.

`evals/klientprofil.json` dokumenterer de innebygde delene per målt klientversjon. Ukjent versjon stopper.

## Målt 16.12.2026

Uten modell og uten innlogging, i ren profil, med fiktiv nøkkel og nettet stengt utenom loopback:

- Claude Code 2.1.348: med `--bare` eller `--restricted` mangler `/lbs-ROLLE` blant kommandoene. Uten dem kalles kommandoen, og rolleteksten står i forespørselen.
- Forespørselen har verktøyene `Read` og `DeferredToolPlaceholder`. Plassholderen er utsatt, har tomt skjema og beskrives av klienten som et verktøy som aldri skal kalles. Vakten godtar den bare slik.
- En CLAUDE.md i kontekstmappa havner i forespørselen som «Contents of … (project instructions …)», og vakten stopper. Det er den positive kontrollen. En CLAUDE.md i ren HOME havner ikke der med `--setting-sources project`. Det er den negative kontrollen.
- Claude Code laster ikke CLAUDE.md fra mapper under sin egen midlertidige mappe (`/private/tmp/claude-<uid>`). Forrige måling fikk derfor ingen positiv kontroll. Prøvene bruker systemets midlertidige mappe.
- I `dontAsk` virker Read i kontekstmappa. Read av en syntetisk privat kilde utenfor blir avvist, og verdien når ikke vakten.
- `cc-plugin-privacy` er kategori security («Blocks your email as a client ID») og lar seg ikke slå av med prosjektinnstillinger. Den beholdes, fordi oppdraget forbyr å svekke sikkerhetskontroller. De tre andre innebygde pluginene slås av.
- Init viser de innebygde kommandoene, skillsene og agentene i `klientprofil.json`. Verktøyene Skill og Agent mangler, så modellen kan ikke bruke dem. Kontrollen godtar bare disse og stopper ved alt annet.
- Codex 0.178.0: `codex exec` mot en lokal leverandør (`wire_api="responses"`) starter uten innlogging. `$lbs-ROLLE` blir lagt inn som `<skill>` med rolleteksten.
- Med `--sandbox read-only` viser forespørselen lesing av `:root`. Uten flagget og med profilen `lbs` er lesingen avgrenset til kontekstmappa og en midlertidig mappe under CODEX_HOME/tmp, og nettet er oppgitt som stengt.
- Med alle valgene får Codex ingen verktøy. `unified_exec` står fortsatt som på i `codex features list`, men verken `exec_command` eller noe annet verktøy står i forespørselen.
- AGENTS.md i CODEX_HOME får rammen `# AGENTS.md instructions` uten mappenavn, og AGENTS.md i kontekstmappa får `# AGENTS.md instructions for <mappe>`. Den første ble oversett av vakten til den positive kontrollen viste det. Søket er rettet.
- `codex debug prompt-input` viser andre verktøy enn `codex exec`. Kontrollen bygger derfor på den faktiske forespørselen fra `codex exec`.

## Alternativer

- Beholde `--bare` og lime inn rolleinngangen: avvist. Kravet er at kommandoen kalles.
- Stole på flaggene uten måling: avvist. Flagg alene er ikke bevis, og målingen fant to avvik fra det flaggene lover.
- Måle i en egen prosess før økten: avvist. Kontrollen skal gjelde økten som får oppdraget.
- Slå av `cc-plugin-privacy` med `--settings`: avvist, fordi det svekker en sikkerhetskontroll.
- Gi Codex skallverktøyet for å lese kontekstfilene: avvist. Specen forbyr kjørbare modellhandlinger. Kjøreren gir innholdet i stedet.

## Begrunnelse

Specen krever at en ukjent kontroll stopper prøven. Den tidligere kontrollen kunne aldri måle instruksjonsfiler og stoppet derfor alltid. Vakten måler det modellen faktisk ville fått. Positive og negative kontroller viser at målingen finner det den skal.

## Konsekvens

- `python3 -B evals/run.py innganger --klient claude|codex` starter hver av de ni rollene i klienten og lagrer resultatet. Ingen modell kalles. Resultatet viser at riktig rolle startes i ren profil. Det sier ingenting om modellens svar.
- Ekte agentprøver stopper fortsatt før klienten startes. `kjoreplan.json` har ingen modell og ingen autentisering, og vakten kan ikke sende videre. Stoppet føres som `[plan]` eller `[autentisering]`, adskilt fra `[isolasjon]`.
- Svarstubens svar lagres aldri som resultater. `resultater.write_run` avviser poster merket `simulert`.
- Når Rune har valgt autentisering, må videresending fra vakten bygges og testes før første ekte prøve. Den må kontrollere hver forespørsel som før.

## Kilde

Spec 0073 «Always Awake LBS · v0.2 · godkjent intervjuomfang», 16.12.2026: «K2», «K6 og prøve 4» og «Før fagdata gis til hver klient», med Design Review GO fra IRIS Principal Engineer, tilfelle 4–8. Målingene er gjort av IRIS Engineer 16.12.2026. Testene står i `evals/checks/test_isolasjon.py`.
