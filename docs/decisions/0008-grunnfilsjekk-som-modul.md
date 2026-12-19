# 0008 · Grunnfilsjekken er en modul i scripts/ med prøver

Erstatter [0007](0007-grunnfilsjekk.md) i sin helhet. 0007 står som historikk.

## Dato

16.12.2026.

## Valg

Grunnfilsjekken er `scripts/grunnfiler.py`. Workflowen `.github/workflows/grunnfiler.yml` har ett steg som bare kaller modulen: `python3 -B scripts/grunnfiler.py`. Prøvene står i `evals/checks/test_grunnfiler.py` og kjøres i samme testkjøring som de andre kontrollene, både lokalt (`python3 -B evals/run.py kontroller`) og i CI (beslutning [0009](0009-kodekrav-i-ci.md)).

Sjekkene og utdata er de samme som i 0007. Modulen leser filer under roten, spør git om ignorering med tidsgrense på 30 sekunder per kall, og skriver ingenting. Fem sjekker, én linje hver:

1. `grunnfiler` — `README.md`, `AGENTS.md`, `CLAUDE.md`, `.gitignore`, `LICENSE` og `docs/CONTEXT.md` finnes som filer.
2. `readme-overskrifter` — alle fire overskriftene fra det norske eller det engelske settet, uten blanding.
3. `claude-peker-pa-agents` — `CLAUDE.md` er nøyaktig `@AGENTS.md`, bortsett fra mellomrom foran og bak.
4. `workspace-ignorert` — `workspace/` og en fil i den er ignorert, og ingen fil under `workspace/` er sporet.
5. `register-slugs-unike` — kolonnen `Slug` under `## Register` i `AGENTS.md` har minst én slug, ingen tomme og ingen like. Antallet roller er fritt.

Til slutt `RESULT: PASS` med exit 0 eller `RESULT: FAIL (<n> av 5)` med exit 1. Jobben kjører på `pull_request`, med bare lesetilgang, uten hemmeligheter, med tidsgrense på 5 minutter og `actions/checkout` pinnet som før. Den er fortsatt ikke en påkrevd statussjekk: `main` er ikke beskyttet.

## Alternativer

- Beholde sjekken inne i workflowen (0007): avvist. Med saksmodulen i `scripts/` er repoet et kode-repo, og logikk i YAML kan verken testes i samme kjøring eller måles av grunnkravene, som teller kode etter filendelse.
- Legge sjekken i `.github/scripts/`: avvist. `AGENTS.md` sier at kode bor i `scripts/`, og prøvene laster moduler derfra.
- Slå grunnfilsjekken sammen med registervakten `scripts/registry.py`: avvist. Grunnfilsjekken krever ingenting fra K2–K6 og ikke et fast antall roller; registervakten krever samsvar begge veier med rollefilene. De to svarer på ulike spørsmål.
- Gjøre jobben påkrevd på `main`: ikke en del av K3. Krever beskyttelse av `main`, som Rune ikke har bestilt.

## Begrunnelse

IRIS CTO satte i K1-vurderingen som krav for K3 at grunnfilsjekken flyttes til `scripts/` med prøver i samme testkjøring, at workflow-steget bare kaller modulen (Byggestandardens Del 2 regel 7, tynne inngangspunkt), at de negative kontrollene beholdes, og at 0007 erstattes av en ny beslutning. De ti negative kontrollene og grensetilfellene a–j fra PR #1 er nå prøver som kjører på hver endring i stedet for én gang for hånd.

## Konsekvens

- Endres en grunnfil, en README-overskrift eller registerets `Slug`-kolonne, endres `scripts/grunnfiler.py` og prøvene i samme PR.
- `test_workflow_kaller_bare_modulen` feiler hvis sjekklogikk legges tilbake i YAML.
- En rød jobb stopper formell review. GitHub hindrer fortsatt ikke merge; at jobben er grønn før merge, avhenger av review og av den som merger. Blir `main` beskyttet, føres det i en ny beslutning.

## Kilde

- IRIS CTO, K1-vurderingen 16.12.2026 på `3d9c8d8ad74830c113fc6bdd65df4316010928bd`, «Gatekriterium K3». Oppgaveraden er lenket i commit-meldingen.
- PR #1 i dette repoet: de negative kontrollene a–j under «Verifikasjon».
- Byggestandardens Del 2 regel 7 i always-agents på `3b5d9dbe9ef497cb4c298c275d0c07f3c428a20d`.
