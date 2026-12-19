# 0005 · Gjentakelse med to lukkede lister

## Dato

16.12.2026.

## Valg

`agents/_shared/jobbtyper.txt` og `agents/_shared/metoder.txt` er lukkede lister. `scripts/repetition.py` registrerer fullført oppgave ved øktslutt i `workspace/memory/`, teller unike oppgave-ID-er per eksakt par og lager én kandidat per par ved andre forekomst.

## Alternativer

- Fritekst for jobbtype og metode: avvist, ulike ord for samme ting gir ingen treff.
- Ferdigbygde spesialskills: avvist av spec-en.

## Begrunnelse

Eksakt like par og unike oppgave-ID-er gjør at én, to og gjenopptatt andre oppgave gir null, én og fortsatt én kandidat.

## Konsekvens

Innholdet i listene er et forslag fra Engineer og må godkjennes av Agent Manager. En ny verdi krever endring i lista.

## Kilde

Spec 0073 «Always Awake LBS · v0.2 · godkjent intervjuomfang», godkjent av Rune 16.12.2026, med Design Review GO fra IRIS Principal Engineer: «K5» og «K5» under godkjent omfang.
