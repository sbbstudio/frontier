# AGENTS.md — Always Awake LBS

Lokale regler for alle som skriver eller endrer filer i dette repoet, både mennesker og agenter. Felles regler står i byggestandarden i always-agents. Denne fila legger til lokale regler og motsier den aldri. Ved konflikt spør du før du bygger.

## Register

De ni rollene, i mandatorden. Slug, mappe og begge innganger bruker nøyaktig disse navnene. Registeret er eneste kilde for navn, slug og versjon, og fasit for prøve 9: hver rolle her skal ha sine filer, og hver rollefil skal stå her. `python3 -B scripts/registry.py` kontrollerer samsvar begge veier. IRIS-rollene under «Ansvar» vedlikeholder repoet og er ikke del av registeret.

| # | Rolle | Slug | Versjon | Mappe | Claude Code-inngang | Codex-inngang |
|---|---|---|---|---|---|---|
| 1 | Chief of Staff | `lbs-chief-of-staff` | v0.1 | `agents/lbs-chief-of-staff/` | `.claude/commands/lbs-chief-of-staff.md` | `.agents/skills/lbs-chief-of-staff/SKILL.md` |
| 2 | IT Operations | `lbs-it-operations` | v0.1 | `agents/lbs-it-operations/` | `.claude/commands/lbs-it-operations.md` | `.agents/skills/lbs-it-operations/SKILL.md` |
| 3 | Cybersecurity | `lbs-cybersecurity` | v0.1 | `agents/lbs-cybersecurity/` | `.claude/commands/lbs-cybersecurity.md` | `.agents/skills/lbs-cybersecurity/SKILL.md` |
| 4 | Systems Engineer | `lbs-systems-engineer` | v0.1 | `agents/lbs-systems-engineer/` | `.claude/commands/lbs-systems-engineer.md` | `.agents/skills/lbs-systems-engineer/SKILL.md` |
| 5 | Business Intelligence | `lbs-business-intelligence` | v0.1 | `agents/lbs-business-intelligence/` | `.claude/commands/lbs-business-intelligence.md` | `.agents/skills/lbs-business-intelligence/SKILL.md` |
| 6 | Financial Intelligence | `lbs-financial-intelligence` | v0.1 | `agents/lbs-financial-intelligence/` | `.claude/commands/lbs-financial-intelligence.md` | `.agents/skills/lbs-financial-intelligence/SKILL.md` |
| 7 | Adoption & UX | `lbs-adoption-ux` | v0.1 | `agents/lbs-adoption-ux/` | `.claude/commands/lbs-adoption-ux.md` | `.agents/skills/lbs-adoption-ux/SKILL.md` |
| 8 | AI Governance | `lbs-ai-governance` | v0.1 | `agents/lbs-ai-governance/` | `.claude/commands/lbs-ai-governance.md` | `.agents/skills/lbs-ai-governance/SKILL.md` |
| 9 | Quality Assurance | `lbs-quality-assurance` | v0.1 | `agents/lbs-quality-assurance/` | `.claude/commands/lbs-quality-assurance.md` | `.agents/skills/lbs-quality-assurance/SKILL.md` |

Hver rolle har `agents/<slug>/rolle.md` med identitet, grenser, arbeidsmåter og SOP-register, og `agents/<slug>/README.md`. Versjonen står i registeret, i `rolle.md` og i begge innganger, og må være lik alle steder.

## Lokal del — mapper

Nye filer legges i mappene under. Er du usikker på mappen, spør, og legg ikke fila i roten i mellomtiden.

- `docs/` — `docs/systemkart.svg` viser Frontier-saken med A1. `docs/intervjuversjon.md` bevarer oppsett, krav og historiske bevis. `docs/CONTEXT.md` er ordlisten. `docs/sporbarhet.md` knytter rolle, arbeidsmåte, SOP og prøve, og skiller teknisk kontroll, reell agentprøve og fagdom. `docs/decisions/` har de nummererte valgene med dato, alternativer, begrunnelse, konsekvens og kilde, og en oversikt i `docs/decisions/README.md`.
- `.github/` — to workflows som kjører på hver PR med bare lesetilgang, tidsgrense og uten hemmeligheter: `workflows/grunnfiler.yml` kaller grunnfilsjekken (`docs/decisions/0008-grunnfilsjekk-som-modul.md`), og `workflows/kontroller.yml` kjører prøvene, lint og fitness (`docs/decisions/0009-kodekrav-i-ci.md`). Ingen av dem er påkrevd for merge.
- `agents/` — én mappe per rolle med `rolle.md` (identitet, grenser, arbeidsmåter og SOP-register) og README. `agents/_shared/` har den delte konteksten, de bindende reglene og de to lukkede listene for jobbtype og metode.
- `.claude/commands/` — én Claude Code-kommando per rolle, `lbs-<rolle>.md`.
- `.agents/skills/` — én Codex-skill per rolle, `lbs-<rolle>/SKILL.md`.
- `scripts/` — `cases.py` er eneste eier av saksstatus, atomisk lås per sak, frigivelse, overtakelse, idempotente steg, ferdig sak, eskalering, utkast og eksportkontroll. `kontrolldom.py` er eneste eier av hvordan QA-dommen leses og hvilket steg den godkjenner (beslutning 0013 og 0014). Før ferdig sak kontrollerer hver arbeidsflyt godkjent plan mot kildene, i `evals/generalprove.py` eller `scripts/frontier_flow.py` (0015 og 0016). `registry.py` er registervakten. `repetition.py` er gjentakelsesregisteret. `grunnfiler.py` er grunnfilsjekken. `scripts/fitness/` har den pinnede kopien av fitness-sjekken fra always-agents, med opphav i `scripts/fitness/README.md`.
  - `scripts/frontier.py` er lokal server. `scripts/frontier_sources.py` leser roller, SOP-er og godkjente eksempler. `scripts/frontier_flow.py` fordeler handlinger og velger kontekst. `scripts/frontier/` har bare visningen i `index.html`, `frontier.css` og `frontier.js`.
  - `scripts/cases_cli.py` tolker kommandolinjen for `scripts/cases.py`. Saksmodulen beholder ansvaret for alle saksendringer.
  - `scripts/frontier_index.py` rangerer sakene for gjenopptakelse og bygger den lokale indeksen i prosjektets `memory/frontier.sqlite3`. `scripts/frontier_projects.py` validerer prosjekt-ID og avgrenser arbeidsområdet.
  - `scripts/frontier_routes.py` foreslår fordeling ut fra `ruting` i rollefilene, mandatet og SOP-registeret. `scripts/tests/` har funksjonskontroller for fordeling og minne i isolerte arbeidsmapper.
  - `scripts/frontier_resume.py` gir Chief of Staff ett lesedokument fra `Frontier.state()`. Bruk bare valgt ID eller bekreftet `resume.id` og én registrert overleveringsprosedyre. Se [0019](docs/decisions/0019-gjenoppta-med-lite-minne.md).
- `fitness/` — `baseline.json`, sperre-grunnlinjen som bare blir bedre, og `kpi.json` med output-KPI-en. Se `docs/decisions/0009-kodekrav-i-ci.md`.
- `sops/` — de fire felles arbeidsmåtene: planlegging, utførelse, kontroll og overlevering. Hver prosedyre står her én gang.
- `examples/` — fiktive kilder med oversikt i `examples/README.md`. Frontier bruker M1, S1, M2 og en valgfri avklaring A1.
- `evals/` — fasit i `evals/fasit/`, rubrikk, svarformat, kjøreplan, klientprofil, kjører (`evals/run.py`), klientøktene på begge kjøreveier (`evals/agentkjoring.py`), kontrollen i økta lest fra klientens egne hendelser (`evals/oktkontroll.py`), profil, innlogging og kontroll (`evals/isolasjon.py`), den lokale vakten (`evals/vakt.py`), prøve 5 (`evals/teamprove.py`), generalprøven (`evals/generalprove.py`) og de deterministiske prøvene i `evals/checks/`, med falske klienter for den ekte veien i `evals/checks/falsk_klient.py`. `evals/results/` er for lokale resultater. Den offentlige kopien har egen historikk og kjører funksjonskontrollene i scripts/tests/ på GitHub.
- `workspace/` — opprettes ved kjøring. Saker, minne, leveranser, utkast i `workspace/drafts/`, generalprøvens saker i `workspace/generalprove/` og egne kjørelogger i `workspace/logs/`. Mappen spores aldri av Git. Innloggingsprofilen for ekte kjøring ligger aldri her, men i en egen mappe utenfor repoet (`docs/decisions/0010-ekte-kjorevei-med-abonnement.md`).

  - `workspace/frontier/` holder standardprosjektets saker, utkast, minne og logger atskilt fra generalprøven. Andre prosjekter ligger i `workspace/frontier/projects/<prosjekt-ID>/`.

## Frontier LBS

- Behold merkingen «Fiktive data · lokal gjennomgang uten modell». Bruk registeret, rollefilene og SOP-ene direkte. Hold gjennomgangen fri for klientoppstart, fasit og avhengigheter til `evals/`.
- Visning leser bare. Ved handling skal saksmodulen kontrollere revisjonen under fillåsen før overtakelse eller tvungen frigivelse. Ingen automatisk frigivelse av en fremmed lås. Ny eieravklaring føres som eget steg og krever ny plan og QA før utkast.
- «Fortsett siste prosjekt» følger [beslutning 0017](docs/decisions/0017-fortsett-siste-prosjekt.md). Bruk bare kjørerens bekreftede saks-ID i `resume`. Ved tvil må brukeren velge selv. Behold eldre sakers grunnlag ved lesing og videre arbeid. [«Fortsett med …»](docs/decisions/0022-fortsett-med-prosjekt.md) bekrefter valgt prosjekt. Kontroller prosjekt, saks-ID og revisjon mot fersk tilstand før visning.
- SQLite-indeksen er avledet og kun til oppslag. Kontroller valgt sak i saksfilen. Ingen skriving ved lesing. Hold historikk, kildetekster og SOP-innhold utenfor indeksen. Vis bare den aktuelle handlingens utvalg under «Hva får rollen?». Se [beslutning 0018](docs/decisions/0018-indeks-for-gjenopptakelse.md).
- [Prosjektvalg og kildeversjoner](docs/decisions/0020-prosjekter-og-kildeversjoner.md) følger saken. Se aldri i et annet prosjekt etter en reservesak. [Fordel oppdrag](docs/decisions/0021-fordel-oppdrag.md) viser en plan uten saksendring eller lås.
- Lokal funksjonskontroll av Frontier med fiktive data og isolerte arbeidsmapper er tillatt. Kjør `python3.12 -B -m unittest discover -s scripts/tests -v`. Modellprøver og evalueringer holdes utenfor offentlig CI. Behold [intervjuversjonens prøvekrav](docs/intervjuversjon.md).

## Rotfiler

Høyst 15 rotfiler. Hver rotfil står her. En ny rotfil legges til her i samme endring.

- `README.md` — hva repoet er, hvordan det kjøres, mappene og pekere til regler.
- `AGENTS.md` — denne fila: register, mapper, rotfiler, ansvar og lokale regler.
- `CLAUDE.md` — importerer denne fila i Claude Code, slik at Claude Code og Codex leser de samme reglene.
- `.gitignore` — holder `workspace/`, miljøfiler og byggfiler utenfor Git.
- `LICENSE` — MIT-lisensen.
- `ruff.toml` — lintoppsettet for Python-koden. Ruff leser det fra roten; se `docs/decisions/0009-kodekrav-i-ci.md`.

## Ansvar

- **IRIS Engineer** bygger på egen gren og åpner PR. Engineer vedlikeholder lenken i README til siste godkjente resultat.
- **IRIS Code Reviewer** vurderer hver PR uavhengig av forfatteren. Før demo sammenholder Code Reviewer leveransene med de fiktive kildene og fasiten, uavhengig av Engineer og av teamets egen Quality Assurance.
- **IRIS CTO** godkjenner teknisk.
- **IRIS COO** merger etter Code Reviewer og CTO.
- **Agent Manager** eier rollenes mandat og akseptansen av dem, og koordinerer godkjente endringer utenfor LBS-teamet.
- **Rune** godkjenner omfang og alle beslutninger rollene løfter til ham. Rune alene avgjør om repoet deles eller publiseres.

Den som skrev en endring, vurderer, godkjenner eller merger den aldri selv.

## Lokale regler

- Bare fiktive data. Ingen ekte personer, kunder, systemer eller tall.
- Ingen utgående handling. Rollene leverer bare utkast til Rune, aldri utsending, tjenesteutkast eller kontakt med ansatte.
- Ingen Notion-avhengighet. Alt som trengs for å forstå og kjøre teamet, står i repoet.
- Ingen installasjon i hjemmekatalogen. Innganger og konfigurasjon ligger i repoet. Innloggingsprofilen for ekte kjøring er en egen mappe utenfor repoet, med bare klientenes egen innlogging, og kjøreren leser den aldri.
- Private data flyttes aldri inn i repoet, heller ikke tilbake fra en privat arbeidsklone.
- Kjøreren i `evals/` endrer aldri README.
- Til intervjuet vises Codex-inngangene bare mot svarstuben, og hver fremvisning merkes «Simulerte svar»; kjøreren skriver merket selv. Ekte Codex-oppstarter er sperret til fravær av kjørbare verktøy er dokumentert, og har ingen intervjumodus eller annet unntak. Ingen simulering teller i KPI-en. Se `docs/decisions/0012-codex-innganger-med-simulerte-svar.md`.
- Hvert valg som styrer repoet, føres i `docs/decisions/` i samme PR som endringen.
- README, denne fila og `docs/CONTEXT.md` endres i samme PR som det de forklarer.
