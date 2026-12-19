# 0001 · Ni roller med faste slugger og to innganger

## Dato

16.12.2026.

## Valg

Teamet har ni roller i mandatorden med slugger `lbs-<rolle>`. Registeret i `AGENTS.md` er eneste kilde for navn, slug og versjon. Hver rolle har `agents/<slug>/rolle.md` og README, en Claude Code-kommando og en Codex-skill i repoet. Begge innganger bærer linjen `LBS-ROLLE: <slug> <versjon>` og peker på samme `rolle.md`. `scripts/registry.py` krever samsvar begge veier.

## Alternativer

- Én inngang per rolle: avvist, spec-en krever både Claude Code og Codex.
- Innganger installert i hjemmekatalogen: avvist, spec-en forbyr det.
- Rolleinnholdet kopiert inn i hver inngang: avvist, to kopier av samme mandat blir uenige.

## Begrunnelse

Én kilde for navn og versjon gjør at prøve 1 og prøve 9 kan sjekke det samme. Inngangene er tynne pekere, så mandatet står ett sted.

## Konsekvens

En ny rolle krever rad i registeret, rollemappe og begge innganger i samme endring, ellers feiler registervakten.

## Kilde

Spec 0073 «Always Awake LBS · v0.2 · godkjent intervjuomfang», godkjent av Rune 16.12.2026, med Design Review GO fra IRIS Principal Engineer: «K2» og «Kontroll av avbrudd og isolasjon · 16.12», punkt K2.
