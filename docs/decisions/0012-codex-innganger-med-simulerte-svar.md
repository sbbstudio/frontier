# 0012 · Codex-inngangene vises med simulerte svar til intervjuet

## Dato

16.12.2026. Erstatter punktet «Intervjumodus for Codex-oppstartene» i [0011](0011-festet-modell-og-verktoykilder.md), og modusen er fjernet fra koden. Resten av 0011 står.

## Valg

- **Codex til intervjuet er simulert.** For K2 og K6 til intervjuet kaller `python3 -B evals/run.py innganger --klient codex` alle ni Codex-inngangene eksplisitt med `$lbs-ROLLE` i ren profil, mot den lokale vakten og svarstuben i `evals/vakt.py`. Vakten kontrollerer at skill-rammen har rollens slug og `LBS-ROLLE: <slug> <versjon>` med versjonen fra registeret, og kontrollen før fagdata gjelder som før. Ingen fagdata, ingen innlogging og ingen modellkontakt.
- **Merket «Simulerte svar».** Hver fremvisning av disse oppstartene, i demoen, i en rapport eller ved siden av resultatet, merkes «Simulerte svar». `run.py innganger` uten `--ekte` skriver selv merket og «ingen modellkontakt» i terminalen, først og i oppsummeringslinjen. Postene fører `modell: ingen modell kalt (lokal svarstub)` og ingen `kjorevei`; ekte poster fører `kjorevei: ekte`. Slik holdes simulerte og ekte resultater atskilt.
- **Ekte Codex-oppstarter utsettes.** De utsettes til etter intervjuet og forblir sperret til fravær av kjørbare verktøy er dokumentert. `isolasjon.codex_tools_before_start` stopper dem fortsatt før `codex exec`, slik 0011 beskriver.
- **`--intervju` er fjernet.** Flagget og unntaket i kontrollen som gjorde «effektiv modell ikke målt» til en merknad, er tatt bort fra kjøreren, klientøktene og kontrollen i økta. Kjøreren avviser flagget i argumenttolkningen, før preflight og før noen klient startes. En ekte Codex-oppstart stopper på ubekreftet modell som alle andre ekte poster. Lagrede poster merket `intervjumodus` blir stående som historikk, og KPI-en avviser dem fortsatt.
- **Ingen simulering i KPI-en.** De 36 ekte Claude-prøvene, teamprøven og generalprøven står fast. Hver av dem krever bekreftet modell. Svarstubens svar og Codex-poster teller aldri i `agentprover_bestatt`.

## Alternativer

- **Ekte Codex med `gpt-6.3-astra` via `--intervju`:** avvist. Design Review R4 målte at modellen får `functions.exec`, `functions.wait` og `functions.send_message_to_user_async`. Det siste er et kjørbart sendekall, og ingen støttet innstilling fjerner alle tre.
- **Annen Codex-modell (`gpt-5.5`):** ikke valgt. Den har `apply_patch` i `tools` og er ikke målt mot null verktøy.
- **Egen modellkatalog eller proxy som fjerner verktøy:** avvist i R4. Det er ikke et støttet oppsett.

## Begrunnelse

Specen krever at alle Codex-inngangene starter riktig rolle, og forbyr kjørbare modellhandlinger. Svarstubveien viser det første uten å bryte det andre. Merkingen hindrer at en simulert oppstart blir lest som et modellsvar.

## Konsekvens

- Demoen viser Codex bare med svarstubveien og merket «Simulerte svar». README beskriver demoforløpet.
- `run.py` viser merket «Simulerte svar» og har ikke lenger `--intervju`. Vakten, kontrollen før fagdata og alle ordinære stopp er uendret. Ingen sikkerhetskontroll er svekket, og ingen ny infrastruktur er bygget.
- Resultatet av `innganger --klient codex` lagres i `evals/results/` som før. Det er ikke en agentprøve og teller ikke i KPI-en.
- Ekte Codex trenger ny måling av verktøyflaten ved ny Codex-versjon, ny katalog eller et nytt modellvalg fra Rune.

## Kilde

Spec 0073, Design Review R4 fra IRIS Principal Engineer 16.12.2026 (STOP, alternativ A), og `SPEC_OWNER_OVERRIDE` fra Agent Manager 16.12.2026: «R4 alternativ A». Rune 16.12.2026, ordrett: «Ja, vis Codex med simulerte svar og utsett ekte oppstarter». Agent Manager som spec-eier 16.12.2026, i oppdraget til IRIS Engineer: fjern `--intervju` og unntaket i kode og CLI, avvis det tidligere flagget før klientstart, behold historikk, KPI-avvisningen og de ordinære kontrollene, og vis «Simulerte svar» direkte i CLI. Prøvene står i `evals/checks/test_isolasjon.py`, `evals/checks/test_ekte_kjorevei.py` (`CodexOppstartUtenUnntak`) og `evals/checks/test_kjorer.py` (`SimulerteSvar`). Kjøringen står i `evals/results/`.
