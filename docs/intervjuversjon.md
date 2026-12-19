# Always Awake LBS · intervjuversjonen

[Frontier LBS](../README.md) bygger videre på intervjuversjonen ved `10280d6c5f63476966a2e76feb3d526aeb0cd113`. Dette dokumentet bevarer oppsett, krav og historiske bevis fra den versjonen.

> **Utsatt prøvefase.** Etter beslutningen 17.12.2026 venter tester og evalueringer til den private arbeidsklonen er på plass. Kommandoene nedenfor er referanse for den fasen. Den lokale gjennomgangen har [eget startpunkt](../README.md#slik-kjører-du-det).

## Hva som forelå

De seks kontrollene K1–K6 omfattet rolleinngangene, saksmodulen, de fire felles arbeidsmåtene, gjentakelsesregisteret og de deterministiske prøvene. Begge klientene hadde startet alle ni rolleinngangene i ren profil mot en lokal svarstub. Kjøreveien for abonnement var prøvd med falske klienter. Ingen agentprøve med modell var kjørt, og ingen kjøring var vurdert av IRIS Code Reviewer.

[Resultatoversikten](../evals/results/oversikt.md) viser de rensede kjøringene, nyeste først. [Koblingen til Git-historikken](../evals/sporbarhet.md) forklarer SHA-ene fra før K2–K6 ble integrert. [Sporbarhet fra rolle til prøve](sporbarhet.md) skiller teknisk kontroll, reell agentprøve og fagdom. Disse resultatene gjelder versjonene i oversikten.

## Innganger og modeller

Forutsetningene er Git, Python 3 uten tredjepartspakker og for modellprøvene Claude Code og Codex CLI med eget abonnement. Ingen Notion-tilgang eller API-nøkkel trengs. Fra roten peker Claude Code-kommandoen `/lbs-<rolle>` og Codex-skillen `lbs-<rolle>` til samme rolle og versjon i [registeret](../AGENTS.md#register). `python3 -B scripts/registry.py` kontrollerer samsvar begge veier.

[Abonnementsprofilen](decisions/0010-ekte-kjorevei-med-abonnement.md) ligger utenfor repoet. [Modellvalget](decisions/0011-festet-modell-og-verktoykilder.md) var `claude-opus-5-5` og `gpt-6.3-astra`, begge med innsats `medium`. Profilene var ikke logget inn. [Beslutning 0012](decisions/0012-codex-innganger-med-simulerte-svar.md) fjernet intervjumodusen og beholdt sperren for ekte Codex-oppstarter til fravær av kjørbare verktøy er dokumentert.

## Krav til fremvisning og prøver

- **Claude Code, ekte.** De 36 agentprøvene, teamprøve 5 og generalprøven vises bare fra ekte kjøringer med bekreftet modell. Bare de 36 agentprøvene teller i KPI-en.
- **Codex, «Simulerte svar».** `python3 -B evals/run.py innganger --klient codex` kaller alle ni Codex-inngangene eksplisitt med `$lbs-ROLLE`, i ren profil mot den lokale svarstuben. Vakten kontrollerer rolle og versjon mot registeret. Ingen fagdata, ingen innlogging og ingen modellkontakt. Kjøreren skriver selv «Simulerte svar» og «ingen modellkontakt» i terminalen, først og i oppsummeringslinjen, og resultatet teller aldri i KPI-en.
- **Codex, ekte.** Utsatt til etter intervjuet. Ekte Codex-oppstarter er sperret til fravær av kjørbare verktøy er dokumentert, og vises ikke.

**Prøver.**

- `python3 -B evals/run.py kontroller` kjører de deterministiske prøvene uten modell. Prøvene dekker struktur, register (prøve 9), sak og lås, avbrudd (prøve 6), personvern (prøve 7), gjentakelse, kontrollen før fagdata, kjøreren, kodesjekken av rollesvar og generalprøvens mekanikk med skriptede svar. Det omfatter QA-dommen, retur og Rune etter to runder, ferdig sak, øktslutt med gjentakelse og sporet av de fire arbeidsmåtene. Se [skillet mellom teknisk kontroll, agentprøve og fagdom](sporbarhet.md).
- `python3 -B evals/run.py innganger --klient claude` eller `--klient codex` starter hver av de ni rollene med ekte rolleinngang i ren profil og måler oppstarten mot den lokale vakten. Ingen modell kalles, og svarene kommer fra svarstuben. Kjøreren merker kjøringen «Simulerte svar» i terminalen. Med `--klient codex` er dette Codex-visningen til intervjuet.
- `python3 -B evals/run.py profil --klient claude --profil <sti>` (og `--klient codex`) lager innloggingsprofilen utenfor repoet, kontrollerer den og viser innloggingsmetoden. Er profilen ikke logget inn, skriver den kommandoen du selv kjører for å logge inn med abonnementet. Kjøreren logger aldri inn og leser aldri innloggingen.
- `python3 -B evals/run.py agenter --klient claude --modell <id> --profil <sti>` kjører de 36 agentprøvene med abonnementet i profilen, hver i egen økt etter kontrollen før fagdata. Modell-ID-en må være den festede i `evals/kjoreplan.json`, og innsatsen tas derfra. Uten festet modell, profil eller godkjent innlogging stopper alle prøver før klienten startes. Med `--klient codex` stopper alle prøver før `codex exec`, etter målingen av verktøyene.
- `python3 -B evals/run.py teamprove` og `generalprove` med samme valg kjører prøve 5 (åtte entydige oppdrag) og generalprøven med rolleøkter. `innganger --ekte` med samme valg starter de ni rollene med abonnementet, uten fagdata.
- Intervjumodusen `--intervju` fra `docs/decisions/0011-festet-modell-og-verktoykilder.md` er fjernet (`docs/decisions/0012-codex-innganger-med-simulerte-svar.md`). Kjøreren avviser flagget før noen klient startes, og lagrede poster merket `intervjumodus` teller aldri i KPI-en.
- `python3 -B evals/run.py kpi` viser KPI-en for unike beståtte av de 36 ekte Claude-prøvene fra én versjonsfestet kjøring. Svarstubens svar teller aldri, og Codex-oppstarter rapporteres separat.

## Kodekrav

På hver PR kjører [grunnfilsjekken](../.github/workflows/grunnfiler.yml) og [kontroller](../.github/workflows/kontroller.yml). Prøver som trenger Claude Code eller Codex, hoppes over i CI. Se [beslutning 0009](decisions/0009-kodekrav-i-ci.md) og [grunnlinjen](../fitness/baseline.json). Kommandoene omfatter Ruff 0.17.4.

```bash
python3 -B scripts/grunnfiler.py
python3 -B -m unittest discover -s evals/checks -t evals/checks
ruff check .
python3 -I -B scripts/fitness/fitness-check.py . --rules scripts/fitness/REPO-BASELINE.md --enforce
```
