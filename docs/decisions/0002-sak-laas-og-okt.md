# 0002 · Saksmodul med lås bundet til kjørerens prosess

## Dato

16.12.2026.

## Valg

`scripts/cases.py` er eneste eier av saken. Hver sak er én JSON-fil i `workspace/cases/`, skrevet atomisk under en fillås. Rollen er saksansvarlig, og én økt holder låsen med låse-ID og generasjon. Økten er kjørerens prosess, identifisert med PID og starttid fra `ps`. Generasjonen øker ved hver frigivelse. Chief of Staff kan frigi en annen økts lås bare med forventet låse-ID og påvist opphør. Aktiv eller ukjent økt beholder låsen, og avvisningen føres i beslutningskøen til Rune. Et utkast lagres under samme fillås som eiersjekken, og et nytt utkast overskriver aldri et annet. Finner det ikke ledig nummer etter et fast antall forsøk, avvises det med E_UTKAST_KOLLISJON uten skriving. Sak-ID-en kontrolleres før den brukes i en sti, en lås eller en logg, så en ugyldig ID gir E_BRUK uten låsfil og uten loggføring.

## Alternativer

- Prosessen til selve `cases.py`-kallet som økt: avvist. Kallet avslutter etter hvert steg, så hver økt ville se avsluttet ut. Design Review tilfelle 3.
- Frigivelse etter alder: avvist av spec-en.
- Git-hook som vern: avvist av spec-en.
- Database eller tredjepartspakke: avvist, Python uten tredjepartspakker holder.

## Begrunnelse

Starttiden skiller en avsluttet prosess fra en ny prosess med samme PID. Generasjonen gjør at en avbrutt økt som våkner, ikke kan skrive over den nye eieren. Fillåsen gir én eier ved samtidige overtakelser.

## Konsekvens

Kjøreren må oppgi sin egen PID ved opprettelse og overtakelse. Kommandolinjen avviser sin egen PID. Kan `ps` ikke måle, blir økten ukjent og saken går til Rune.

## Kilde

Spec 0073 «Always Awake LBS · v0.2 · godkjent intervjuomfang», godkjent av Rune 16.12.2026, med Design Review GO fra IRIS Principal Engineer: «K3», «K3 og prøve 6» og Design Review tilfelle 2 og 3.
