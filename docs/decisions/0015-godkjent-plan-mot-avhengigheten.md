# 0015 · Godkjent plan holdes mot avhengigheten i kildene før ferdig sak

## Dato

16.12.2026. Avgjør det åpne spørsmålet i [0014](0014-godkjent-plan-og-qa-grunnlag.md). Resten av 0014 står.

## Valg

- **Kontroll før ferdig sak, i arbeidsflyten.** Etter en gyldig bestått dom holder `evals/generalprove.py` den godkjente planen (`approved_plan`) mot avhengigheten oppdragets kilder gir (`source_dependencies`), før `cases.complete`. `plan_findings` gir begrunnelsen. Kontrollen ligger ikke i `scripts/cases.py`, fordi saksmodulen ikke kjenner planens innhold eller kildene.
- **Avhengigheten kommer fra kildene.** Kjøreren leser bare oppdragets kildefiler i `examples/` og bare formen «A trenger B», som betyr B før A. A og B må være systemer i oppdraget. Fasiten og `forventet_slutt` leses aldri, og ingen systemnavn står i kjøreren.
- **Gyldig plan.** Planen må finnes, ha entydig rekkefølge, dekke akkurat systemene i avhengighetene, hvert én gang, og sette hver forutsetning før systemet som trenger den.
- **Ugyldig plan går til Rune.** Mangler planen eller rekkefølgen, har den et ukjent, manglende eller ekstra system, eller bryter den avhengigheten, går saken til Rune med `E_PLAN_UGYLDIG`, fra planens steg, og med begrunnelsen i `begrunnelse`. Saken blir ikke ferdig, får ikke utkast og registreres ikke i gjentakelse. Øktslutt frigir låsen. Visningen viser eskaleringen med begrunnelse.
- **Ukjent går også til Rune.** Gir kildene ingen avhengighet, kan planen ikke kontrolleres, og saken går til Rune.
- **Historikken står, og ingen reserve.** QA-dommen og alle planene blir i saken. En eldre plan brukes aldri, heller ikke når den er riktig. G.3 er fortsatt den uavhengige kontrollen mot fasiten og blir rød ved avvik.
- **`cases.escalate` tar en begrunnelse.** Valgfritt felt, lagret i saken. Loggen får bare koden. Ingen annen endring i saksmodulen.

## Alternativer

- **Kontroll i `cases.complete`:** avvist av Agent Manager. Saksmodulen er generisk og kjenner ikke kilder eller planinnhold.
- **Bruke fasitens testrekkefølge:** avvist. Fasiten er vurdererens og skal aldri styre saken eller lekke svaret.
- **Ferdig sak med tom rekkefølge og rød G.3 (0014):** avvist. Rune fikk et ferdig utkast og saken ble registrert som gjentakelse fra en plan som ikke holdt.
- **Falle tilbake til en eldre godkjent eller riktig plan:** avvist, som i 0014.

## Begrunnelse

Specen krever at Systems Engineer lager en testplan for avhengigheten X før Y med M2 som kilde, og at Chief of Staff viser Rune testrekkefølgen. En ferdig sak og et utkast fra en plan som bryter kilden, gir Rune et feil svar som ser godkjent ut. Det Rune ser som ferdig, må holde mot kilden.

## Konsekvens

- En plan som bryter avhengigheten eller er ufullstendig, gir status «til_rune», ingen `ferdig`, ingen utkast og ingen gjentakelse. G.8 og G.3 blir røde i generalprøven.
- Visningen har feltet `eskaleringer` med kode, steg og begrunnelse.
- `sops/kontroll.md` har nytt punkt 7, og SOP-hashen i arbeidsmåtesporet følger. Rollefilene og registeret er uendret.
- Ingen ekte agentprøve er kjørt etter endringen. Historiske resultater i `evals/results/` er ikke endret.

## Kilde

Spec 0073 v0.2, «Generalprøve med fasit» steg 3 og 4, og «Mandater og stoppunkter» for Systems Engineer og Quality Assurance. Agent Manager 16.12.2026, i oppdraget til IRIS Engineer: «Ja, ved QA-bestått med ufullstendig eller selvmotsigende påkrevd plan må saken til Rune, aldri ferdig, aldri ferdig utkast eller registrering i gjentakelse.» Agent Manager reproduserte godkjent plan r2 med None og med Y før X; begge ga ferdig sak og gjentakelse selv om G.3 feilet. Prøvene står i `evals/checks/test_godkjent_plan.py`, klassen `GodkjentPlanMotAvhengigheten`.
