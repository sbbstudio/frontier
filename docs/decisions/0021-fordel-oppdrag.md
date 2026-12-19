# 0021 · Fordel oppdrag

## Dato

17.12.2026

## Valg

**Fordel oppdrag** på `/#fordel` viser hvordan Chief of Staff kan fordele ett eller flere temaer. Du får et forslag med begrunnelse, kilde-ID-er og prosedyrer. Valgene oppretter ingen sak, starter ingen klient og tar ingen lås. Bare [driftsovertakelsen](0016-frontier-lbs.md) kan gjennomføres fra start til utkast i Frontier.

**Teamet** på `/#team` viser rollegrensene. [Codex-inngangen](../../.agents/skills/lbs-business-intelligence/SKILL.md) og [Claude Code-inngangen](../../.claude/commands/lbs-business-intelligence.md) for Business Intelligence peker til [samme mandat](../../agents/lbs-business-intelligence/rolle.md) og [prosedyre for utførelse](../../sops/utforelse.md). Teamvisningen lar leseren følge dette uten å starte noen av klientene.

## Fra tema til ansvar

[Fordelingen](../../scripts/frontier_routes.py) leser de ni rollene i [registeret](../../AGENTS.md#register). Feltet `ruting` i hver rollefil beskriver oppgave og prosedyre. For de sju fagrollene inneholder det også tema, navn på valget og kilde-ID-er. Prosedyren må stå i rollens SOP-register. Kildene må kunne leses fra [eksempeloversikten](../../examples/README.md).

`GET /api/routes` viser temaene. Ved `GET /api/routes?topics=cost,tender` foreslår kjøreren følgende fordeling i registerrekkefølge.

| Rolle | Oppgave | Grunnlag |
|---|---|---|
| Chief of Staff | Fordele arbeidet | B1 og F1 |
| Business Intelligence | Finne anbudsfrist og mangler | B1 |
| Financial Intelligence | Beregne kostnad og vise forutsetninger | F1 |
| Quality Assurance | Kontrollere det samlede arbeidet | B1 og F1 |

Rune tar beslutningen. Ved ukjent tema, uklart mandat eller manglende kilde stopper hele fordelingen for avklaring. API-et returnerer kilde-ID-er og SOP-stier. Visningen kan åpne de registrerte prosedyrene.

## Alternativer og begrunnelse

Fri tekst ville krevd tolkning av brukerens hensikt. En egen liste i nettleseren kunne kommet ut av takt med mandatene. Faste temaer i rollefilene gir et synlig grunnlag for hvem som velges.

## Konsekvens

Nye temaer krever en entydig eier og godkjente referanser. Endret fordeling alene skal ikke sperre tidligere driftssaker. Den særskilte linjen for `ruting` holdes derfor utenfor avtrykket av mandatet i den eksisterende saksflyten.

[Lokale kontroller](../../scripts/tests/test_frontier_routes.py) dekker enkeltvalg, flere temaer, uklare oppdrag, manglende kilder og samsvar med registrerte roller. De beskriver regelstyrt planlegging. Modellatferd må vurderes separat.

## Kilde

Rune 17.12.2026, spec 0077 «Fra nytt oppdrag til gjenopptakelse i eget prosjekt», krav 1–2 og 4–5. Se også [0020](0020-prosjekter-og-kildeversjoner.md).
