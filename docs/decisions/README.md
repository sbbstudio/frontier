# Beslutninger

Én nummerert fil per valg som styrer repoet, nyeste nederst i nummerrekkefølgen. Hver fil har dato, alternativer, begrunnelse, konsekvens og kilde, og peker til kravet og prøven valget gjelder.

| Nr | Valg | Krav | Prøve |
|---|---|---|---|
| [0001](0001-ni-roller-og-innganger.md) | Ni roller med faste slugger og to innganger | K2 | Prøve 9, `test_register.py` |
| [0002](0002-sak-laas-og-okt.md) | Saksmodul med lås bundet til kjørerens prosess | K3 | Prøve 6, `test_saker.py`, `test_avbrudd.py` |
| [0003](0003-privat-merking-og-eksport.md) | Fast format for privat merking og eksportkontroll | K3 | Prøve 7, `test_personvern.py` |
| [0004](0004-prover-foer-agenter-og-isolasjon.md) | Prøver før agenter, og stopp av modellprøvene | K6 | `test_isolasjon.py`, `test_kjorer.py` |
| [0005](0005-gjentakelse.md) | Gjentakelse med to lukkede lister | K5 | `test_gjentakelse.py` |
| [0006](0006-maalt-isolasjon-og-ekte-innganger.md) | Målt isolasjon med lokal vakt og ekte rolleinnganger | K2, K6 | `test_isolasjon.py`, `run.py innganger` |
| [0007](0007-grunnfilsjekk.md) | Grunnfilsjekk inne i workflowen. Erstattet av 0008; står som historikk | K1 | Negative kontroller i PR #1 |
| [0008](0008-grunnfilsjekk-som-modul.md) | Grunnfilsjekken er `scripts/grunnfiler.py` med prøver; workflowen kaller bare modulen | K1, K3 | `test_grunnfiler.py` |
| [0009](0009-kodekrav-i-ci.md) | Prøver, lint og fitness i CI, med pinnet fitness-kopi og grunnlinje | K3 | `test_fitness.py`, `kontroller.yml` |
| [0010](0010-ekte-kjorevei-med-abonnement.md) | Ekte kjørevei med abonnement i egen innloggingsprofil, kontroll fra klientens egen utskrift, og KPI fra én versjonsfestet kjøring | K6 | `test_ekte_kjorevei.py`, `test_isolasjon.py`, `run.py agenter`, `run.py kpi` |
| [0011](0011-festet-modell-og-verktoykilder.md) | Festet modell og innsats, bekreftet modell fra `message.model` og `modelUsage`, begge verktøykilder, Codex stoppet før modellkontakt, avgrenset intervjumodus for Codex-oppstartene (fjernet av 0012), eksplisitt testrekkefølge | K6 | `test_ekte_kjorevei.py`, `test_isolasjon.py` |
| [0012](0012-codex-innganger-med-simulerte-svar.md) | Codex-inngangene vises til intervjuet mot svarstuben, merket «Simulerte svar» av kjøreren; intervjumodusen er fjernet; ekte Codex-oppstarter utsettes og forblir sperret | K2, K6 | `test_isolasjon.py`, `test_kjorer.py`, `test_ekte_kjorevei.py`, `run.py innganger --klient codex` |
| [0013](0013-qa-dom-ferdig-sak-og-oktslutt.md) | Strukturert QA-dom før ferdig sak, bare QA godkjenner, retur og Rune etter to runder, sak hos Rune sperret, ingen fasit til rollene, øktslutt som frigir og registrerer gjentakelse, og spor av arbeidsmåtene | K4, K5 | `test_kontrolldom.py`, `test_gjentakelse.py`, `test_struktur.py`, G.7–G.10 |
| [0014](0014-godkjent-plan-og-qa-grunnlag.md) | Visning, ferdig sak og utkast bindes til planen siste gyldige bestått dom godkjente, uten reserve fra eldre plan; QA får leveransen den dømmer med påstander, kilder og krav; rolle og handlinger kontrolleres uten assert | K4, K6 | `test_godkjent_plan.py`, G.3 |
| [0015](0015-godkjent-plan-mot-avhengigheten.md) | Før ferdig sak holder arbeidsflyten den godkjente planen mot avhengigheten i oppdragets kilder; ugyldig, ufullstendig eller manglende plan går til Rune med begrunnelse, uten ferdig sak, utkast eller gjentakelse | K4, K6 | `test_godkjent_plan.py`, G.3, G.8 |
| [0016](0016-frontier-lbs.md) | Frontier LBS viser én lokal sak med selektivt minne, eksplisitt overtakelse og valgfri eieravklaring før utkast til Rune | Frontier 1–6 | Utsatt til den private arbeidsklonen er på plass. Tilfellene står i 0016. |
| [0017](0017-fortsett-siste-prosjekt.md) | Fortsett siste prosjekt fra siste bekreftede arbeid i en lokal sak | Spec 0074, krav 1–5 | Utsatt til den private arbeidsklonen er på plass. Tilfellene står i 0017. |
| [0018](0018-indeks-for-gjenopptakelse.md) | Lokal SQLite-indeks for gjenopptakelse og innsyn i neste rolles grunnlag | Spec 0075, krav 1–5 | Utsatt. Ingen målinger ennå. Tilfellene står i 0018. |
| [0019](0019-gjenoppta-med-lite-minne.md) | Gjenoppta med én overlevering til Chief of Staff | Spec 0076, krav 1–5 | Utsatt. Oppslag alene dokumenterer ingen klientatferd. |
| [0020](0020-prosjekter-og-kildeversjoner.md) | Navngitte prosjekter, kildeversjoner og utgåtte kontroller | Spec 0077, krav 3–5 | [Lokalt minne](../../scripts/tests/test_frontier_memory.py) |
| [0021](0021-fordel-oppdrag.md) | Foreslå roller ut fra mandat uten å starte en sak | Spec 0077, krav 1–2 og 4–5 | [Fordeling](../../scripts/tests/test_frontier_routes.py) |
| [0022](0022-fortsett-med-prosjekt.md) | Gjenoppta med en kort setning i valgt prosjekt | Rune 17.12.2026 | [Prosjektvalg og API](../../scripts/tests/test_frontier_memory.py) |

Utsettelsene i 0016–0019 gjaldt ved de enkelte beslutningene. Fra 0020 og 0021 tillater Rune lokal funksjonskontroll med fiktive data. Modellprøver og evalueringer venter fortsatt.

[0023 · Offentlig kopi](0023-offentlig-kopi.md) beskriver utvalget og hvilke tester som kjøres.
