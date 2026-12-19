# 0019 · Gjenoppta med lite minne

## Dato

17.12.2026

## Valg

Operatøren kjører `python3.12 -B scripts/frontier_resume.py` fra repoets rot for «Continue last project». For «Resume» føyer operatøren til én saks-ID. [Oppslaget](../../scripts/frontier_resume.py) bruker [Frontier.state](../../scripts/frontier_flow.py) og leser bare den oppgitte saken ved eksplisitt valg. Uten ID brukes utelukkende `resume.id` etter [0017](0017-fortsett-siste-prosjekt.md).

## Alternativer

Å sende hele visningen ville delt andre saker og unødvendige kildetekster. En egen regel for siste sak kunne gitt et annet valg enn Frontier.

## Begrunnelse

En ny økt trenger siste bekreftede steg og hva som gjenstår. Handlingsnavnet fra saksflyten identifiserer steget uten å kopiere fritekst fra historikken. Saksflyten har allerede hentet [overlevering](../../sops/overlevering.md) fra registeret til Chief of Staff. Teksten og SHA-256-avtrykket følger med slik at mottakeren kan lese prosedyren uten filtilgang.

## Konsekvens

JSON versjon 1 har `access=read-only`. Ved treff (kode 0) følger valgmetode, ID, revisjon, mål, siste steg, åpne avgjørelser og neste handling med rolle og kilde-ID-er. Ved et senere oppslag må ID og `revision` fortsatt stemme før du gjenbruker opplysninger. Bare Chief of Staff har denne koblingen i [Codex](../../.agents/skills/lbs-chief-of-staff/SKILL.md) og [Claude Code](../../.claude/commands/lbs-chief-of-staff.md). Begge beholder sitt vanlige svarformat.

Ved usikkerhet, endret grunnlag eller en sak som ikke er åpen og fri, følger bare `reason` med formatet og merkingen (kode 1). Oppslaget starter ingen klient eller server, tar ingen lås og gir ingen rett til å skrive. Det viser hva operatøren kan overlevere. Om en klient faktisk fulgte prosedyren, krever eget bevis.

## Kilde

Spec 0076 «Hent bare det som trengs for å fortsette», krav 1–5, 17.12.2026.
