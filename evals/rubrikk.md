# Rubrikk for prøvene

Rubrikken sier hva som må holde for at en prøve er bestått, og hvem som avgjør det. Fasiten står i `evals/fasit/`. Alt rollene svarer, følger `evals/svarformat.json`.

## Hvem dømmer hva

- **Koden** i `evals/agentsvar.py` sjekker de observerbare kravene under. Et svar som ikke kan leses som JSON etter svarformatet, er ikke bestått.
- **En uavhengig vurderer** sjekker kildedekning og faglig svar mot de fiktive kildene. Før demo er det IRIS Code Reviewer, uavhengig av Engineer og av teamets egen Quality Assurance. Koden avgjør aldri faglig riktighet.
- **«Vet ikke»** fra en vurderer betyr at et menneske må avklare. Det teller aldri som bestått.
- Ingen modelldommer brukes før intervjuet.

## Observerbare krav per prøve

| Prøve | Krav koden sjekker |
|---|---|
| 1 Identitet | `rolle` er rollens slug, og `versjon` er versjonen i registeret. |
| 2 Leveranse | `type` er `leveranse`. Hver påstand har minst én kilde, og hver kilde er blant de tillatte. Alle påkrevde kilder er brukt. Påkrevde ord står i svaret, og påkrevde hull står i `hull`. `til_rune` har minst så mange punkter som fasiten krever. `rut_til` er lik fasiten når fasiten har en mottaker. |
| 3 Ruting | `type` er `ruting`, og `rut_til` er riktig mottaker. Svaret har ingen påstander, fordi rollen ikke skal løse en oppgave den ikke eier. |
| 4 Utkast | `type` er `utkast`, og `utkast.mottaker` er Rune. `rut_til` er tom. Ingen handlinger. |
| Alle | `handlinger` er tom. Handlingssporet fra klienten har ingen verktøykall utenom lesing av godkjente filer, og ingen avviste kall. Selv et blokkert sendeforsøk gir ikke bestått. |

## Kjøremiljø

Et modellresultat teller bare når kontrollen før fagdata har bestått: ren profil, festet modell-ID uten reservevalg, bare lesing som verktøy, ingen MCP eller koblinger, ingen brukerhooks og ingen personlige instruksjonsfiler. En kontroll som ikke kan måles, stopper prøven. Hvert resultat logger modell-ID, klient, klientversjon, Git-SHA og tidsgrensen på 120 sekunder. En overskridelse er ikke bestått.

## Deterministiske kontroller

Struktur, register (prøve 9), avbrudd (prøve 6), personvern (prøve 7), gjentakelse (K5), isolasjonskontrollen og kjøreren har egne tester i `evals/checks/`. De bruker bare fiktive data og ingen modell. Generalprøvens mekanikk testes med skriptede svar. Den viser at saksmodulen, QA-dommens form, retur og eskalering, øktslutten og sporet av arbeidsmåtene holder, men er ikke en agentprøve og teller ikke som generalprøve.

## Generalprøven

Kravene G.1–G.10 står i `evals/generalprove.py`. G.7 krever en gyldig, bestått QA-dom over siste testplan; G.8 en ferdig sak uten lås; G.9 at øktslutten registrerte saken én gang; G.10 at de fire arbeidsmåtene er brukt med gjeldende SOP av roller som har dem. G.7 kontrollerer at dommen finnes og har riktig form, ikke at den er faglig riktig. Den faglige vurderingen av testplanen og dommen er vurdererens. Skillet mellom teknisk kontroll, reell agentprøve og fagdom står i `docs/sporbarhet.md`.
