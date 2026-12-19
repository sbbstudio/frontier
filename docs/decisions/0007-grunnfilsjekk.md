# 0007 — Grunnfilsjekken kjører på hver PR, men blokkerer ikke merge

Erstattet i sin helhet av [0008](0008-grunnfilsjekk-som-modul.md) 16.12.2026. Teksten under står uendret som historikk, med unntak av statuslinjen.

**Dato:** 2026-12-16

**Status:** Erstattet av 0008

## Beslutning

Repoet får én CI-jobb, `grunnfiler` i `.github/workflows/grunnfiler.yml`. Den kjører på hver PR og sjekker at grunnfilene fra K1 finnes og fortsatt bærer det andre leser fra dem. Sjekken står som et Python-steg inne i workflowen, ikke som egen kodefil. Jobben er ikke en påkrevd statussjekk på `main`: en rød jobb stopper formell review, men GitHub hindrer ikke merge.

## Hva jobben sjekker

Jobben kjører på `pull_request` med GitHubs standardtyper: når en PR åpnes, gjenåpnes eller får en ny commit. Den kjører ikke på push til `main`, og ikke når bare PR-teksten endres. Jobben har bare lesetilgang, tidsgrense på 5 minutter, ingen hemmeligheter og kaller ingen tjenester utenfor GitHub. En ny kjøring på samme PR avbryter den forrige. `actions/checkout` er pinnet til commit `3d3c42e5aac5ba805825da76410c181273ba90b1` (v7.0.1) og lagrer ikke tilgangsnøkkelen.

Steget kjører med `python3 -B`, bare standardbiblioteket, fra roten av utsjekken. Det skriver ingenting. Fem sjekker, én linje hver:

1. `grunnfiler` — `README.md`, `AGENTS.md`, `CLAUDE.md`, `.gitignore`, `LICENSE` og `docs/CONTEXT.md` finnes som filer.
2. `readme-overskrifter` — README har alle fire overskriftene `## Hva dette er`, `## Slik kjører du det`, `## Mappene` og `## Regler og beslutninger`, eller alle fire fra det engelske settet. Norske og engelske overskrifter blandes ikke.
3. `claude-peker-pa-agents` — `CLAUDE.md` er nøyaktig `@AGENTS.md`, bortsett fra mellomrom foran og bak.
4. `workspace-ignorert` — `git check-ignore --no-index` sier at både `workspace/` og en fil i den er ignorert, og `git ls-files workspace` er tom. Git-kallene har tidsgrense på 30 sekunder.
5. `register-slugs-unike` — tabellen under `## Register` i `AGENTS.md` har en kolonne `Slug` med minst én slug, ingen tomme og ingen like. Antallet roller er fritt.

Utdata er `OK` eller `FEIL` per sjekk og til slutt `RESULT: PASS` med exit 0 eller `RESULT: FAIL (<n> av 5)` med exit 1.

Jobben sjekker ikke innholdet i README utover overskriftene, at lenker virker, at registeret stemmer med rollefilene (det er registervakten i K2), eller noe fra K2–K6.

## Hvorfor

Formell review leser CI på PR-ens head. PR-standarden som IRIS-teamet følger (`agents/_global/sops/sop-pull-request-standard.md` v1.9 i always-agents, «Felles PR-løp») sier at forfatteren før formell review leser hver sjekk som gjelder kandidatens SHA, og at grønn betyr at alle de sjekkene er bestått. Uten en jobb hadde en PR her ingen sjekk å lese, og grunnfilene kunne bli borte eller endret uten at noe ble rødt.

Sjekken står inne i workflowen fordi repoet ennå ikke har kode. Med den samme sjekken som egen fil, `.github/scripts/grunnfiler.py`, ble repoet målt som et repo med kode: grunnkravsmålingen i always-agents ga da påkrevd 10/15 i stedet for 7/7, fordi tester, lint og fitness ble påkrevde (RB-08, RB-09, RB-12 og RB-24). De hører til K3, når `scripts/` kommer.

## Alternativ vurdert

- Sjekken som egen `.py`-fil: forkastet, fordi den gjør repoet til et kode-repo før K3 og utløser fire grunnkrav som ikke kan oppfylles ennå (målingen over).
- Ingen CI før K2 eller K3: forkastet, fordi review da ikke har noen jobb å lese på head, og K1-filene som K2–K6 bygger på, ikke er vernet av noe.
- Gjøre jobben til påkrevd statussjekk på `main`: ikke gjort i K1. Grunnkravet om beskyttet `main` med påkrevd sjekk (RB-11 i always-agents) har nivået «Venter på CEO», og beskyttelse av `main` var ikke med i K1-bestillingen.

## Kilde

- Workflowen selv: `.github/workflows/grunnfiler.yml`.
- PR #1 i dette repoet, med lokale kjøringer, negative kontroller og grunnkravsmålingen. Oppgaveraden er lenket under `## Rad` i PR-en.
- `agents/_global/sops/sop-pull-request-standard.md` v1.9 og `agents/_global/REPO-BASELINE.md` (RB-11) i always-agents på `3b5d9dbe9ef497cb4c298c275d0c07f3c428a20d`.
- Regelen i `AGENTS.md` om at hvert valg som styrer repoet, føres her i samme PR. Agent Manager, som eier oppgaven, avklarte 2026-12-16 at CI-valget skal føres her.

## Konsekvens

- Hver PR får jobben `grunnfiler`. Er den rød eller mangler den på head, går PR-en ikke til formell review.
- GitHub blokkerer ikke merge av en PR med rød jobb, og `main` får ingen egen kjøring. At jobben er grønn før merge, avhenger av review og av den som merger.
- Endres en grunnfil, en README-overskrift eller registerets `Slug`-kolonne, må sjekken endres i samme PR.
- Når K3 legger til `scripts/`, kan sjekken flyttes dit som kode med tester. Blir `main` beskyttet med påkrevd sjekk, føres det i en ny beslutning som erstatter denne.
