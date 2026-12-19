# 0018 · Indeks for gjenopptakelse

## Dato

17.12.2026

## Valg

Frontier bruker en lokal SQLite-indeks for å finne siste bekreftede arbeid i ett prosjekt. [Saksmodulen](../../scripts/cases.py) eier fortsatt saken, historikken og låsen. Reglene for å velge sak, håndtere eldre tidsstempler og stoppe ved tvil står i [0017](0017-fortsett-siste-prosjekt.md).

### Fra oppslag til bekreftet sak

1. På forsiden og i **Saker** leser [indeksmodulen](../../scripts/frontier_index.py) filopplysninger i `workspace/frontier/cases/`. Det lagrede tidspunktet for arbeidet avgjør rekkefølgen. Et fingeravtrykk av filens identitet, størrelse og endringstider brukes bare til å oppdage endringer.
2. For hver sak kan Frontier gjenbruke en rad i `workspace/frontier/memory/frontier.sqlite3`. Raden har saks-ID, filavtrykk, status, tidligste og seneste mulige tidspunkt for siste arbeid, avtrykk av saken og en kontrollsum knyttet til reglene og grunnlaget. Samtaler, historikktekst, kilder, SOP-tekst og hemmeligheter lagres ikke i databasen.
3. Ved manglende eller ugyldig rad leser Frontier saksfilen. Ved utilgjengelig indeks kan hele rangeringen bruke saksfilene. GET skriver ingenting. En kobling til en annen fil brukes aldri som indeks.
4. [Saksflyten](../../scripts/frontier_flow.py) leser den valgte saken på nytt. Den sammenholder avtrykk, status og tidsintervall og kontrollerer lås, grunnlag og neste handling før den tilbyr **Fortsett siste prosjekt**. Ved tvil velger du manuelt. Ingen indeksrad kan godkjenne et steg, gi skrivetilgang eller frigi en lås.

### Hva du kan se

**Slik fant vi saken** viser indekstreff og direkte filoppslag under rangeringen. Den separate kontrollen av valgt sak kommer i tillegg. Ved manuelt valg kan du se tellingene under **Slik søkte vi etter siste sak** når det finnes oppslag å vise.

**Hva får rollen?** viser den aktuelle handlingens SOP, kilder og navn på saksfeltene steget bruker. For eksempel bruker Quality Assurance siste plan, kartets ID og M2 ved kontrollen. [Visningen](../../scripts/frontier/frontier.js) lar deg åpne flere kilder. De øvrige sakene og resten av historikken holdes utenfor rollen. Gjennomgangen følger lokale regler uten å starte en modell.

### Gjenoppbygging

Når saksmodulen har lagret et steg eller sluttutfall, kan Frontier erstatte indeksfilen atomisk. Gyldige rader beholdes. Frontier forsøker å legge inn den aktuelle saken og opptil åtte andre manglende rader per handling. Bare saker med bekreftet arbeid og gyldig tidsintervall kan få en rad.

Mangler indeksen, bygger Frontier den dermed gradvis opp igjen ved vanlig arbeid. Gjenoppbyggingen endrer ingen saksfiler. Avbrutt eller samtidig oppdatering kan gi flere direkte oppslag neste gang. Du trenger ingen migrering eller egen tjeneste.

## Alternativer og begrunnelse

Å lese alle historikkene på nytt krever at hver prosess tolker alle sakene. Å flytte sakene til en database ville også flyttet ansvaret for lås og historikk. En avledet indeks lar prosessen gjenbruke opplysninger om uendrede filer og beholde én kilde for saksarbeidet.

## Konsekvens

Indeksen krever fortsatt en gjennomgang av filopplysninger. Grensen på 512 saker gjelder fortsatt. Tellingene beskriver ett oppslag. Vi har ingen målinger av tidsbruk, treffandel eller hvor ofte saksvalget blir riktig.

Prøver og evalueringer er utsatt til privat arbeidsklone. Relevante tilfeller er omstart med uendrede filer, endret eller kopiert sak, låst eller skadet indeks, avbrutt gjenoppbygging, like tider og endring av valgt sak etter rangering. Kontroller også at hver rolle får de oppgitte feltene.

## Kilde

Rune 17.12.2026, spec 0075 «Finn siste sak uten å lese hver historikk på nytt», krav 1–5. Bygger på [0016](0016-frontier-lbs.md) og [0017](0017-fortsett-siste-prosjekt.md).
