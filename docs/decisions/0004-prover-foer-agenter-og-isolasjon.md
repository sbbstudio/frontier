# 0004 · Prøver før agenter, og stopp av modellprøvene

Avsnittene om klientflagg, måling og konsekvens er erstattet av [0006](0006-maalt-isolasjon-og-ekte-innganger.md). Valget om prøver før agenter står.

## Dato

16.12.2026.

## Valg

Eksempler, fasit, rubrikk, svarformat, kjøreren og de deterministiske prøvene ble committet før rollefilene, og første kjøring ble lagret rød. Kjøreren kjører modellprøver bare etter kontrollen før fagdata. Claude Code startes med `--bare`, ren HOME og konfigurasjonsmappe, `--model` uten reservevalg, `--tools Read`, `--restricted`, `--strict-mcp-config` med tom MCP, `--setting-sources project` og `--disable-slash-commands`. Codex startes med ren HOME og CODEX_HOME, `--ignore-user-config` og `--sandbox read-only`. Tidsgrensen er 120 sekunder for hele prosessgruppen.

Målt 16.12.2026 uten fagdata, med ren profil og nettet stengt via et dødt proxy: Claude Code 2.1.348 viste bare `Read`, ingen MCP-servere og autentiseringskilde `none`, og svarte «Not logged in». Fire innebygde plugins med hooks ble lastet. Klienten viser ikke hvilke instruksjonsfiler som ble lastet. Codex 0.178.0 i ren CODEX_HOME var ikke innlogget, og `apps` og `browser_use` var slått på som standard. Kontrollen stopper derfor alle modellprøver.

## Alternativer

- Bruke den vanlige innloggingen: avvist. Den tar med brukerens konfigurasjon, koblinger og instruksjonsfiler.
- Kopiere nøkler eller konfigurasjon inn i den rene profilen: avvist av oppdraget.
- Rapportere prøvene som bestått på skriptede svar: avvist. Skriptede svar tester bare mekanikken.

## Begrunnelse

Spec-en krever at en ukjent kontroll stopper prøven. Uten godkjent autentisering og uten måling av instruksjonsfiler kan ingen modellprøve telle.

## Konsekvens

De 36 agentprøvene, teamprøve 5 og generalprøven med agenter er ikke kjørt. Kjøreplanen `evals/kjoreplan.json` har ingen festet modell. Under `--bare` oppdager Claude Code ikke prosjektets kommandoer, så kjøreren gir rolleinngangens innhold direkte. Om det oppfyller kravet om å kalle hver kommando eksplisitt, må avklares av spec-eier. Første lagrede kjøring hadde lokale stier i to feilmeldinger. Den ble ikke committet, rensingen ble rettet, og kjøringen ble gjort på nytt.

## Kilde

Spec 0073 «Always Awake LBS · v0.2 · godkjent intervjuomfang», godkjent av Rune 16.12.2026, med Design Review GO fra IRIS Principal Engineer: «K6», «K6 og prøve 4» og «Før fagdata gis til hver klient», og Design Review tilfelle 4–8. Målingen er gjort av IRIS Engineer 16.12.2026.
