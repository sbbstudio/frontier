# 0003 · Fast format for privat merking og eksportkontroll

## Dato

16.12.2026.

## Valg

Privat tekst merkes `[[privat:…]]`. Bare formatet er fast. `cases.py` avviser merket tekst før eksport til sporede filer og før utkast, der hele utkastet med mottaker kontrolleres, med feilkoden E_PRIVAT og uten å gjengi teksten. Kjøreloggen får bare hendelser, ID-er og koder. Prøve 7 lager en ny tilfeldig verdi per kjøring i en privat kildefil utenfor repoet og teller treff i sporede filer, alle Git-objekter fra alle referanser, `evals/results/` og alle `logs/` under `workspace/`. Et positivt kontrollsett utenfor repoet viser at søket finner en lekkasje.

## Alternativer

- Fast markørverdi i testkoden: avvist, da kan prøve 7 aldri bli grønn. Design Review tilfelle 1.
- Søk med `git grep` på kommandolinjen: avvist, verdien ville stå i prosesslisten. Søket leser Git-objektene via stdin.

## Begrunnelse

Med fast format og ny verdi per kjøring kan søket lete etter selve verdien uten at verdien står noe sted i repoet.

## Konsekvens

Umerket privat tekst fanges ikke. Derfor brukes bare fiktive data. Formen er nøyaktig `[[privat:<verdi>]]`, uten mellomrom, og verdien har ingen «]», fordi søket leser verdien fram til første «]». `cases.mark_private` avviser en verdi med «]» med `E_BRUK` uten å gjengi den, og verdiene prøve 7 lager, er heksadesimale. Tekst som `[[ privat:x]]` er ikke formen og fanges ikke. Verktøyenes egne transkripter i HOME og den private kildefila er utenfor målingen.

## Kilde

Spec 0073 «Always Awake LBS · v0.2 · godkjent intervjuomfang», godkjent av Rune 16.12.2026, med Design Review GO fra IRIS Principal Engineer: «K3», «K3 og prøve 7» og Design Review tilfelle 1. Grensen for formen: IRIS Code Reviewer R1 på PR #2, 16.12.2026, råd A1, med prøven `PrivatMarkor` i `evals/checks/test_saker.py`.
