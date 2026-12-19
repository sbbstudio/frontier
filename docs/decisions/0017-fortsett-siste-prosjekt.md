# 0017 · Fortsett siste prosjekt

## Dato

17.12.2026

## Valg

«Fortsett siste prosjekt» åpner saken med siste bekreftede arbeid i ett lokalt Frontier-prosjekt. Knappen viser hvilken saks-ID du åpner. Når det er uklart hvilken sak du bør fortsette, forklarer forsiden hvorfor og lar deg velge under **Saker**.

1. [Saksmodulen](../../scripts/cases.py) lagrer tidspunkt for steg, ferdigmelding og eskalering til Rune i samme skriving som selve arbeidet. Åpning, overtakelse og frigivelse teller ikke som nytt arbeid. Eldre tidsstempler med sekundpresisjon dekker hele sekundet. Nye registreres med mikrosekunder.
2. [Saksflyten](../../scripts/frontier_flow.py) sammenligner de lagrede tidspunktene før den ser på status. Én sak må være entydig sist, åpen, uten lås og ha gyldig grunnlag og en klar neste handling. Overlappende tider for siste arbeid, ufullstendig historikk eller mer enn 512 saker krever manuelt valg. En eldre åpen sak kan aldri ta plassen til en nyere avsluttet sak.
3. [Visningen](../../scripts/frontier/frontier.js) bruker bare `resume.id` fra `GET /api/state` til knappen. Uten ID vises `resume.reason`. **Saker** viser inntil tolv saker og lar deg skrive inn en ID selv. Begge veier bruker `GET /api/state?id=…`. «Her slapp du» viser siste steg og neste handling eller grunnen til at du må stoppe. Beslutningskø, rolle, SOP og kilder ligger i saken.
4. Lesing tar ingen lås. Før en handling i saken kan endre den, krever [saksmodulen](../../scripts/cases.py) et uttrykkelig valg og sjekker vist revisjon under fillåsen. Se [0016](0016-frontier-lbs.md).

## Alternativer

Nettleserens sist viste side kan være en sak du bare leste. En kopi kan endre filtid. Et eget register over siste sak ville krevd at to lagrede versjoner stemte etter et avbrudd.

## Begrunnelse

Etter en pause skal Rune kunne se hva teamet faktisk har gjort, hva som fortsatt er åpent og hva neste valg innebærer. Det krever at siste handling kan spores til saken selv.

## Konsekvens

Nye saker er bundet til planen, de fire rollene som deltar, prosedyrene deres og de fire godkjente eksempelfilene. Endringer i en ubrukt rolles mandat alene påvirker ikke disse sakene. Eldre saker beholder kontrollen mot alle ni roller. Ingen migrering eller ny godkjenning skjer ved lesing.

Endret grunnlag sperrer videre arbeid. Når historikken kan leses, viser saken tidligere steg og kilde-ID-er uten å koble dem til endrede tekster. Visningen skjuler da testrekkefølge og utkast. En database og videreføring mellom ulike prosjekter krever egne valg.

Prøver og evalueringer er utsatt til privat arbeidsklone. Aktuelle tilfeller er gjenopptakelse etter omstart, kopiert fil, tidslikhet, avsluttet eller låst siste sak, eldre sak, endret mandat i og utenfor oppdraget og en gammel fane etter overtakelse.

## Kilde

Rune 17.12.2026, spec 0074 «Fortsett siste prosjekt», krav 1–5. Bygger på [0002](0002-sak-laas-og-okt.md) og [0016](0016-frontier-lbs.md).
