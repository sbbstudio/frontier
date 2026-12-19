# 0014 · Visning og utkast fra godkjent plan, og QA får leveransen den dømmer

## Dato

16.12.2026. Utfyller [0013](0013-qa-dom-ferdig-sak-og-oktslutt.md), som står. Det åpne spørsmålet under «Alternativer» er avgjort i [0015](0015-godkjent-plan-mot-avhengigheten.md): en godkjent plan uten entydig rekkefølge, eller som bryter avhengigheten i kildene, gir ikke lenger ferdig sak og utkast, men går til Rune.

## Valg

- **Godkjent plan er eneste kilde for testrekkefølgen.** `scripts/kontrolldom.py` har `approved_step`: steget siste gyldige bestått dom gjelder (`dom.gjelder_steg`), etter samme regler som `latest`. `cases.complete` krever det og fører steg-ID-en i `ferdig.godkjent_steg`. `generalprove.build_view` henter testrekkefølgen bare fra det steget, og bare når det er planrollens og, for en ferdig sak, det samme som `complete` førte. Utkastet til Rune bygges av visningen og navngir den godkjente planen.
- **Ingen reserve.** Mangler den godkjente planen rekkefølge, eller er den ikke en liste med minst to ulike systemnavn, er rekkefølgen tom, og utkastet sier «ikke entydig i godkjent plan». Uten godkjent plan er rekkefølgen tom. En eldre plan brukes aldri, heller ikke når den er riktig.
- **Historikken står.** Avviste planer og dommene over dem blir i saken. Ingenting slettes eller overskrives.
- **QA får leveransen den dømmer.** På modellveien gir kjøreren Quality Assurance blokken «Leveransen du dømmer»: steg-ID, forfatterrolle, stegets krav (tekst og ferdigkriterier slik forfatteren fikk dem i runden), sammendrag, påstander med kilder, hull, kilder og eventuell rekkefølge. Ved retur er det den nye planen. `translate` fører påstander og hull i planens leveranse, så de står i saken. Mangler steget eller kravet, stoppes steget. Ingen fasit gis.
- **Kontroll uten assert.** Rolle og handlinger i rollens svar kontrolleres med eksplisitt sjekk, ikke `assert`, fordi `python -O` fjerner assert.
- **G.3 leser utkastfila.** Den uavhengige kontrollen sammenholder rekkefølgen i den lagrede utkastfila med fasiten, ikke bare visningen i minnet.

## Alternativer

- **Første plan med rekkefølge:** avvist. Det var feilen: første plan «Y før X» ble avvist, andre plan «X før Y» godkjent, men visningen og utkastet viste «Y før X».
- **Siste plan med rekkefølge:** avvist. Den kan være avvist eller udømt, og en godkjent plan uten rekkefølge ville falle tilbake til en eldre.
- **Stoppe `complete` når godkjent plan mangler rekkefølge:** ikke valgt. Saksmodulen kjenner ikke planens innhold; QA har godkjent steget, og G.3 blir rød. Om saken heller skal til Rune i dette tilfellet, er et åpent spørsmål til oppgaveeieren.
- **Huske leveransen i kjørerens minne:** avvist. Saken er kilden og overlever avbrudd; et minne i kjøreren gjør ikke det.

## Begrunnelse

Specen krever at Chief of Staff viser Rune testrekkefølgen, og at QA sjekker leveransen mot oppdragets ferdigkriterier med funnsted. Det Rune ser, må være det QA godkjente, og QA må få det den skal dømme. Begge deler må holde også etter retur.

## Konsekvens

- Visningen har feltet `testplan_steg`. En ferdig sak har `ferdig.godkjent_steg`.
- En plans leveranse fra modellveien har `pastander`, `hull` og `testrekkefolge` (null når den ikke er entydig).
- `sops/kontroll.md` er endret, og SOP-hashen i arbeidsmåtesporet følger. Rollefilene og registeret er uendret.
- Ingen ekte agentprøve er kjørt etter endringen. Historiske resultater i `evals/results/` er ikke endret.

## Kilde

Spec 0073 v0.2, K4 og K6, «Generalprøve med fasit» steg 3 og 4, og «Mandater og stoppunkter» for Quality Assurance. Agent Manager 16.12.2026, i oppdraget til IRIS Engineer: reprodusert med `scripted_responder`, første plan Y før X, negativ dom med kilde M2 og funnsted, ny plan `3-testplan-r2` X før Y godkjent, saken ferdig, men `build_view` valgte første plan og utkastet viste Y før X (G.3 rød); og at QA på modellveien bare fikk sammendrag. Prøvene står i `evals/checks/test_godkjent_plan.py`.
