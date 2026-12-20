# Frontier LBS

Frontier fordeler arbeid mellom ni agentroller. Hver rolle har et mandat og faste rutiner. Neste agent kan fortsette fra saken med kilder, beslutninger og åpne spørsmål.

[Agentarkitektur](docs/decisions/0016-frontier-lbs.md) · [Roller](AGENTS.md#register) · [SOP-er](sops/) · [Overlevering](docs/decisions/0019-gjenoppta-med-lite-minne.md)

Fiktive data · lokal gjennomgang uten modell &nbsp; / &nbsp; [Start lokalt](#slik-kjører-du-det) · [Ni roller](AGENTS.md#register) · [Arkitektur og valg](#regler-og-beslutninger)

![Systemkart. M1 og S1 oppgir ulike eiere for X. M2 gir X før Y. A1 fyller det tomme eierfeltet for Y. Fire roller følger saken frem til et utkast til Rune.](docs/systemkart.svg)

## Hva dette er

**Finn riktig rolle.** Start med [Chief of Staff](agents/lbs-chief-of-staff/rolle.md) hvis oppdraget berører flere fag. [Rolleregisteret](AGENTS.md#register) viser hvem som kan ta hver del. I hver rollefil står mandat, grenser og hvilke spørsmål du må avgjøre selv.

**Følg arbeidet.** Teamet deler fire rutiner for [planlegging](sops/planlegging.md), [utførelse](sops/utforelse.md), [kontroll](sops/kontroll.md) og [overlevering](sops/overlevering.md). [Prøvekravene](docs/provekrav.md) beskriver hva som må prøves separat med en modell.

I Frontier LBS kan du følge en driftsovertakelse fra motstridende kilder til et kontrollert utkast. Du velger hvert steg. Lokale regler illustrerer hvordan teamet arbeider. Ingenting sendes.

| Åpne | Hva du kan gjøre |
|---|---|
| [Oppdrag](http://127.0.0.1:8765/) | Start en sak, sammenlign [M1](examples/M1-motereferat.md) og [S1](examples/S1-systemliste.md) og se hva [A1](examples/A1-eieravklaring.md) endrer. Saken lagres lokalt. |
| [Fordel oppdrag](http://127.0.0.1:8765/#fordel) | Velg for eksempel **Anbud** og **Kostnader**. Se hvem som gjør hva, hvilke kilder de trenger og når Rune må avgjøre. Kun planlegging. |
| [Teamet](http://127.0.0.1:8765/#team) | Søk etter en rolle. Følg inngangen til mandatet, grensene og prosedyrene. |

## Slik kjører du det

Kjør fra roten av repoet med Python 3.12 på macOS eller Linux. Du trenger bare standardbiblioteket.

```bash
python3.12 -B scripts/frontier.py
```

Åpne [127.0.0.1:8765](http://127.0.0.1:8765/). Stopp med `Ctrl+C`.

**Første sak.** Velg **Start ny sak**. La IT Operations kartlegge systemene. Lag og kontroller planen før du velger **Avklar Y med A1**. Nå er Iben bekreftet eier av Y. Konflikten om X står åpen. [M2](examples/M2-motereferat.md) krever fortsatt X før Y, men kartet er endret. Lag en ny plan og få den kontrollert før du lager utkastet til Rune.

**Etter en pause.** Skriv «Fortsett med Frontier» på forsiden for standardprosjektet `frontier-lbs`. «Fortsett der vi slapp» og «Continue last project» gjelder [valgt prosjekt](docs/decisions/0022-fortsett-med-prosjekt.md). Du kan også velge **Fortsett siste prosjekt**. Ved tvil velger du selv under **Saker**. Åpning tar ingen lås. **Hva får rollen?** viser hvilke felt og kilder neste steg bruker.

**Eget prosjekt.** Legg til `--project drift-nord` ved oppstart. Bruk samme navn ved [overlevering uten server](docs/decisions/0019-gjenoppta-med-lite-minne.md). Kommandoen gir ett lesedokument eller en stoppgrunn. Navnet i «Fortsett med <prosjekt-id>» må stemme med valgt prosjekt. For «Resume SAK-ID» oppgir du saks-ID-en direkte i stedet for `--request`.

```bash
python3.12 -B scripts/frontier_resume.py --request 'Fortsett med Frontier'
python3.12 -B scripts/frontier_resume.py --project drift-nord --request 'Fortsett med drift-nord'
```

## Mappene

| Mappe | Innhold |
|---|---|
| [`scripts/`](scripts/) | [Server](scripts/frontier.py) · [visning](scripts/frontier/) · [saksflyt](scripts/frontier_flow.py) · [fordeling](scripts/frontier_routes.py) · [lokale tester](scripts/tests/) |
| [`agents/`](agents/) · [`sops/`](sops/) | Ni mandater, [felles regler](agents/_shared/regler.md) og fire arbeidsmåter |
| [`.agents/skills/`](.agents/skills/) · [`.claude/commands/`](.claude/commands/) | Codex og Claude Code bruker samme roller |
| [`examples/`](examples/README.md) · `workspace/` | Fiktive kilder i repoet og lokale saker, utkast og oppslagsindeks utenfor Git |
| [`docs/`](docs/) · [`evals/`](evals/) | [Ordliste](docs/CONTEXT.md), [beslutninger](docs/decisions/README.md) og [evalueringsverktøy](evals/) |
| [`fitness/`](fitness/) · [`.github/`](.github/workflows/) | Grunnlinje, resultatmål og kontroller |

## Regler og beslutninger

| Valg | Hvorfor og hva det koster |
|---|---|
| [Separate prosjekter](docs/decisions/0020-prosjekter-og-kildeversjoner.md) | Hvert prosjekt har egne saker og utkast. Du må velge prosjekt ved oppstart. |
| [SQLite for oppslag](docs/decisions/0018-indeks-for-gjenopptakelse.md) | Uendrede saker kan rangeres uten å tolke hele historikken. Filopplysninger og valgt sak må fortsatt kontrolleres. |
| [Fordeling etter mandat](docs/decisions/0021-fordel-oppdrag.md) | Du ser hvorfor teamet velger en rolle. Et ukjent tema krever avklaring. Bare driftsovertakelsen har en full saksflyt. |

**Lokal funksjonskontroll** bruker fiktive data og krever ingen agentklient.

```bash
python3.12 -B -m unittest discover -s scripts/tests -v
```

Den [offentlige kopien](docs/decisions/0023-offentlig-kopi.md) har egen historikk. Modellprøver inngår ikke i den lokale funksjonskontrollen. [AGENTS.md](AGENTS.md) beskriver roller og ansvar. [MIT-lisens](LICENSE).
