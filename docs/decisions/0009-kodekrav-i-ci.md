# 0009 · Kodekravene i CI: prøver, lint og fitness

## Dato

16.12.2026.

## Valg

Med saksmodulen i `scripts/` er repoet et kode-repo, og grunnkravene RB-08, RB-09, RB-12 og RB-24 i always-agents er påkrevde. Workflowen `.github/workflows/kontroller.yml` kjører på hver PR og på push til `main`, med bare lesetilgang, uten hemmeligheter og med tidsgrense på 10 minutter. Den har ett verktøy per steg:

1. **Prøver** (RB-08, RB-09): `python3 -B -m unittest discover -s evals/checks -t evals/checks -v`. Samme prøver som `python3 -B evals/run.py kontroller`, uten å lagre resultater. Prøvene som trenger Claude Code eller Codex, hoppes over i CI fordi klientene ikke finnes der.
2. **Lint** (RB-12): Ruff 0.17.4 med `ruff.toml` i roten: reglene E, F, W, B og I, linjelengde 120. Samme versjon som nyme-2.0 bruker.
3. **Fitness** (RB-19, RB-20, RB-24): `python3 -I -B scripts/fitness/fitness-check.py . --rules scripts/fitness/REPO-BASELINE.md --enforce` mot `fitness/baseline.json`. Kopien er pinnet byteidentisk til always-agents `3b5d9dbe9ef497cb4c298c275d0c07f3c428a20d`, med hash i `scripts/fitness/README.md`. Output-KPI-en er `agentprover_bestatt` i `fitness/kpi.json`.

Fire prosesskall uten tidsgrense som fitness fant, er rettet i koden, ikke tatt inn i grunnlinjen.

Kjøringen på `main` gjør RB-10 (siste CI på `main` er `success`) målbar. Med bare `pull_request` har `main` ingen kjøring, og RB-10 blir `fail` når repoet har kode.

## Alternativer

- Hente `fitness-check.py` fra always-agents under CI-kjøringen: avvist. always-agents er privat, og det krever en hemmelighet i en jobb som i dag har ingen.
- Skrive en egen fitness-sjekk: avvist. Byggestandardens Del 2 regel 5 sier én eier per kunnskap; kopien er pinnet og byteidentisk, og en prøve feiler hvis den endres.
- Utsette fitness i CI med en egen fristbeslutning, som CTO åpnet for: ikke nødvendig, fordi fitness kjører i CI i K3.
- Kjøre `evals/run.py kontroller` i CI: avvist. Kjøreren lagrer resultater og avslutter med 1 når klientprøver hoppes over, så CI ville vært rød uten feil.
- Installere Ruff med `pip install --require-hashes`: ikke gjort. Versjonen er festet; hash-pinning per plattform er en mulig innstramming.

## Begrunnelse

IRIS CTO satte i K1-vurderingen at K3 ikke får CTO PASS før RB-08, RB-09, RB-12 og RB-24 er oppfylt på kodeversjonen. Prøvene finnes og kjører på hver PR, lint og fitness kjører med reelle verktøy, og hver kontroll har negative prøver: `test_grunnfiler.py` og `test_fitness.py`.

## Konsekvens

- Hver PR får jobbene `grunnfiler` og `kontroller`, og hver merge til `main` får `kontroller`. RB-10 kan først bestå etter første merge med denne workflowen. Rød jobb stopper formell review. `main` er ikke beskyttet, så GitHub hindrer ikke merge (målt 16.12.2026, se 0008).
- Grunnlinjen blir bare bedre. Repoets CTO strammer den med begrunnelse i PR-en og varsler CEO; slakking krever CEO-sitat med dato. Første grunnlinje er skrevet av Engineer fra `927ed679b49d1ecbe465278ea64e8a8529efee9c` og må godtas av CTO.
- `agentprover_bestatt` er 0, fordi modellprøvene er stoppet av kontrollen før fagdata (0004 og 0006). IRIS Engineer oppdaterer KPI-en ved leveranse.
- En grønn CI-jobb dekker ikke prøvene som trenger Claude Code eller Codex. De kjøres lokalt med `python3 -B evals/run.py kontroller`.
- Ny kopi av fitness-sjekken krever ny pin, ny hash og review i samme PR.

## Kilde

- IRIS CTO, K1-vurderingen 16.12.2026 på `3d9c8d8ad74830c113fc6bdd65df4316010928bd`, «Gatekriterium K3». Oppgaveraden er lenket i commit-meldingen.
- `agents/_global/REPO-BASELINE.md` (RB-08, RB-09, RB-12, RB-19, RB-20, RB-24) og `agents/_global/BUILD-STANDARD-DEL2.md` regel 1, 5, 7 og 9 i always-agents på `3b5d9dbe9ef497cb4c298c275d0c07f3c428a20d`.
- Mønsteret for pinnet kopi: `scripts/fitness/README.md` i nyme-2.0.
