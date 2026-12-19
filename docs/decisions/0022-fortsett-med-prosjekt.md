# 0022 · Fortsett med valgt prosjekt

## Dato

17.12.2026

## Valg

Forsiden og [operatørens kommandolinje](../../scripts/frontier_resume.py) bruker samme prosjektvalg. «Fortsett med Frontier» gjelder `frontier-lbs`. «Fortsett med <prosjekt-id>» må stemme med valgt prosjekt (`--project`). «Fortsett der vi slapp» og «Continue last project» bruker prosjektet som allerede er valgt.

## Alternativer og begrunnelse

Automatisk prosjektbytte ved navnetreff kunne åpnet feil sak. Vi bruker [siste bekreftede arbeid](0017-fortsett-siste-prosjekt.md) innenfor [ett prosjekt](0020-prosjekter-og-kildeversjoner.md). Ved tvil stopper oppslaget. Operatøren kan fortsatt velge sak med «Resume SAK-ID».

## Konsekvens

`GET /api/resume?request=...` bekrefter bare prosjekt, saks-ID og revisjon eller melder stopp. Før visning kontrollerer forsiden alle tre mot fersk tilstand. Åpning tar ingen lås.

Chief of Staff får bare operatørens [lesedokument](0019-gjenoppta-med-lite-minne.md) i versjon 1 med `read-only`. Rollen følger punkt 2 i [overlevering](../../sops/overlevering.md) og kjører verken oppslag eller neste handling.

## Kilde

Runes bestilling om gjenopptakelse i Frontier LBS, 17.12.2026.
