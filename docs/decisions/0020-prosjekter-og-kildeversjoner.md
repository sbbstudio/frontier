# 0020 · Prosjekter og kildeversjoner

## Dato

17.12.2026

## Valg

[Serveren](../../scripts/frontier.py) og [overleveringen til Chief of Staff](../../scripts/frontier_resume.py) bruker ett prosjekt om gangen. Velg samme ID med `--project` i begge kommandoene. Navnet har 1–40 tegn med små bokstaver a–z, tall og enkel bindestrek mellom deler.

| Valg | Lokalt arbeidsområde |
|---|---|
| Standard eller `--project frontier-lbs` | `workspace/frontier/` |
| `--project drift-nord` | `workspace/frontier/projects/drift-nord/` |

[Prosjektvalget](../../scripts/frontier_projects.py) avgrenser saker, låser, utkast, logger og minne. Et nytt gyldig prosjektnavn gir et tomt arbeidsområde. Å lese oppretter ingen filer. Søk etter siste sak og oppslag med ID skjer bare i valgt prosjekt. Feil ID eller uklart grunnlag gir ingen reservesak.

Prosjektnavnet står i visningen. Nettleseren sender det ved handling, og serveren avviser et annet navn. Eldre klienter som mangler feltet, kan bare brukes mot standardprosjektet. Saksrevisjonen omfatter også prosjektet. [Saksmodulen](../../scripts/cases.py) kontrollerer revisjonen under lås før overtakelse eller tvungen frigivelse.

## Hvilken opplysning endret svaret?

[Kildevalget](../../scripts/frontier_sources.py) knytter en godkjent SHA-256-verdi til hver av de fire eksempelfilene. Nye saker lagrer avtrykkene sammen med prosjektet. **Utførte steg → Kildeversjoner** viser bare kildene for det enkelte steget. Eldre saker uten prosjekt hører til standardprosjektet. For saker uten egne kildeversjoner kan avtrykkene utledes når det samlede grunnlaget fortsatt stemmer. Tidligere data flyttes eller omskrives ikke.

[A1](../../examples/A1-eieravklaring.md) er en valgfri, godkjent kilde. Når den bekrefter Iben som eier av Y, gjelder tidligere plan og kontroll et eldre kart. [Saksflyten](../../scripts/frontier_flow.py) markerer disse stegene som utgått i visningen og krever ny plan og kontroll. M2 krever fortsatt X før Y. Uenigheten om X står åpen. En endring direkte i en kildefil må vurderes før saken kan fortsette.

## Alternativer og begrunnelse

Et felles oppslag på tvers av mapper kan velge feil sak etter en pause. Det ville også være lett å forveksle en gammel QA-dom med godkjenning av et nytt kart hvis historikken bare viste siste svar. Eksplisitt prosjektvalg og kildeversjoner bevarer sammenhengen med arbeidet som faktisk ble gjort.

## Konsekvens

Du må velge prosjekt ved oppstart. Mappene skiller lokale data. De gir ingen tilgangskontroll mellom brukere av samme maskin. [SQLite-indeksen](0018-indeks-for-gjenopptakelse.md) kan fortsatt bygges på nytt fra saksfilene.

[De lokale kontrollene](../../scripts/tests/test_frontier_memory.py) dekker blant annet prosjektgrenser, omstart, skadet indeks, gammel revisjon og ny kontroll etter A1. Lokal funksjonskontroll med fiktive data i isolerte mapper er tillatt. Modellprøver og evalueringer venter til en egen privat kjøring.

## Kilde

Rune 17.12.2026, spec 0077 «Fra nytt oppdrag til gjenopptakelse i eget prosjekt», krav 3–5. Bygger på [0017](0017-fortsett-siste-prosjekt.md) og [0019](0019-gjenoppta-med-lite-minne.md).
