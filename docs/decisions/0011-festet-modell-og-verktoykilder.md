# 0011 · Festet modell og innsats, bekreftet modell fra to kilder, og Codex stoppet før modellkontakt

## Dato

16.12.2026. Utfyller [0010](0010-ekte-kjorevei-med-abonnement.md) og erstatter tre punkter der: «Modell» (nå også innsats og to kilder for bekreftelse), «Codex» (øktfila fører `additional_tools`, og den ekte veien stopper nå før `codex exec`) og oversettelsen av testrekkefølgen under «Konsekvens». Punktet «Intervjumodus for Codex-oppstartene» er erstattet av [0012](0012-codex-innganger-med-simulerte-svar.md): Codex vises med simulerte svar, ekte Codex-oppstarter utsettes, og modusen er fjernet fra koden.

## Valg

- **Festet modell og innsats.** `evals/kjoreplan.json` fester `claude-opus-5-5` med innsats `medium` for Claude Code og `gpt-6.3-astra` med innsats `medium` for Codex. Claude Code får `--model` og `--effort`, Codex `-m` og `-c model_reasoning_effort="medium"`. Ingen `--fallback-model`. Et alias («opus», «default» og lignende) eller en ID med tillegg som `[1m]` stopper i `[plan]`. Hver ekte post fører betingelsene: forespurt modell, innsats, flaggene, «alias: nei» og «reservevalg: nei».
- **Forespurt og bekreftet modell skilles.** `modell_forespurt` er det kjøreren ba om. `modell_id` er en ID bare når tjenesten bekreftet den, ellers «ikke bekreftet». KPI-en avviser en kjøring der bekreftet modell ikke er den forespurte.
- **Bekreftelse i Claude Code.** I hver runde etter `/context`, både rolleinngangen og oppdraget, må hvert svar ha `message.model` nøyaktig lik den festede, og hvert `result.modelUsage` må ha den festede som eneste nøkkel. `<synthetic>`, en manglende eller annen modell, eller en hjelpemodell i `modelUsage` er modellavvik. Mangler kilden, er modellen ikke målt. Begge stopper før fagdata, og etter fagdata blir posten ikke bestått og ubekreftet. `/context` skal ikke ha `modelUsage`.
- **Codex, verktøy før oppstart.** Før `codex exec` startes, kjører `isolasjon.codex_tools_before_start` `codex debug prompt-input` med samme profil, valg, festede modell og `$lbs-ROLLE`. Verktøy i `tools` eller `additional_tools` stopper. Null verktøy godtas bare når klientprofilen for versjonen sier at fravær kan bevises før oppstart. For 0.178.0 kan det ikke, så den ekte Codex-veien stopper alltid før modellkontakt og før fagdata. Ingen tråd startes.
- **Begge verktøykilder.** Vakten og kontrollen av Codex' øktfil leser både forespørselens `tools` og innspill av typen `additional_tools`. Øktfila fører `additional_tools`, men ikke `tools`; det siste er derfor «ikke målt» på den ekte veien.
- **Codex i KPI-en.** KPI-en teller bare Claude-poster. En kjøring med én post fra en annen klient avvises.
- **Intervjumodus for Codex-oppstartene.** Erstattet av [0012](0012-codex-innganger-med-simulerte-svar.md) og fjernet fra koden. Teksten under beskriver modusen slik den var, som historikk. `run.py innganger --klient codex --ekte --intervju` er en eksplisitt avgrenset modus for de ni Codex-oppstartene til intervjuet. Der kan riktig eksplisitt skill, rolle og versjon telle som bestått med merknaden «effektiv modell ikke målt». Den krever dokumentert fravær av kjørbare verktøy (klientprofilen sier at fravær kan bevises før oppstart, og målingen viser null) og ingen fagdata. Verktøy, ukjent verktøytilgang, omruting, modellavvik, manglende skill eller feil rolle og versjon, og enhver annen isolasjonsfeil stopper. Forespurt modell føres for seg, og postene merkes `intervjumodus`. De teller aldri i KPI-en. Modusen avvises for Claude, for svarstubveien, for oppdrag med fagdata og i `agenter`, `teamprove` og `generalprove`. De 36 Claude-fagprøvene krever fortsatt bekreftet modell, og modusen gjelder ikke full leveranse. Med Codex 0.178.0 og `gpt-6.3-astra` kan fravær ikke bevises, så oppstartene stopper fortsatt før modellkontakt.
- **Testrekkefølge i generalprøven.** Rekkefølgen kommer bare fra eksplisitte relasjoner: «A før B» og «B etter A» gir A først. Rekkefølgen systemene nevnes i, teller ikke. Ingen relasjon, motstrid eller en relasjon som ikke ordner alle nevnte systemer, gir ingen rekkefølge, og G.3 blir rød.

## Målt 16.12.2026

Uten innlogging, uten modell, i ren profil med nettet til et dødt proxy, Codex 0.178.0 og Claude Code 2.1.348:

- `codex debug prompt-input` med dagens valg og `gpt-6.3-astra`: ti verktøy i `additional_tools`: `functions.exec`, `functions.wait`, `functions.send_message_to_user_async`, `functions.list_agent_models`, `collaboration.followup_task`, `collaboration.interrupt_agent`, `collaboration.list_agents`, `collaboration.send_message`, `collaboration.spawn_agent`, `collaboration.wait_agent`. Med svarstubens modell: ingen. Det bekrefter CTOs måling med innlogget konto.
- Modellkatalogen i klienten (`codex debug models`) har for `gpt-6.3-astra` `tool_mode: code_mode_only` og `multi_agent_version: v2`. Standard innsats er `low`.
- Ingen støttet innstilling ga null verktøy i forespørselen. `tool_mode` og `node_repl_disabled` er ukjente `-c`-felt, `agents.max_threads=0` avvises, og `features.multi_agent_v2=false` endrer ingenting. `--disable incremental_tools` ga null i prompt-input, men forespørselen fra `codex exec` med samme valg, målt av vakten uten modell, hadde fortsatt alle ti. Med 16 ekstra `--disable` hadde den ni. Prompt-input viser altså tilstedeværelse, ikke fravær.
- Øktfila fra samme kjøring har innspillet `additional_tools` med de ti verktøyene (positiv kontroll) og ingen slikt innspill med svarstubens modell.
- Claude Code mot vakten med `--effort medium` startet alle prøvene i `test_isolasjon.py` og `test_ekte_kjorevei.py` uten funn, med `result.modelUsage` til stede og bare svarstubens modell som nøkkel.

Ikke målt: verdiene `message.model` og `modelUsage` med innlogget abonnement og `claude-opus-5-5`, og om tjenesten godtar `--effort medium` for den modellen. Ingen modell er kalt.

## Alternativer

- Godta null verktøy i prompt-input: avvist, målt falsk negativ.
- Slå av `incremental_tools`: avvist som løsning. Det skjuler verktøyene i prompt-input uten å fjerne dem fra forespørselen.
- Overstyre modellkatalogen eller velge en annen Codex-modell: ikke valgt. Modellen er festet av oppdragsgiver, og en egen katalog er ikke et støttet oppsett for denne kontoen.
- Godta `<synthetic>` utenfor `/context`: avvist. Det er ikke den festede ID-en.

## Begrunnelse

Specen krever festet modell uten reservevalg, kontroll av faktisk ID mot planen, ingen kjørbare modellhandlinger og stopp ved ukjent måling, før fagdata. CTOs second opinion 16.12 krever presis `message.model`, `modelUsage` med bare planlagt ID, kontroll av begge verktøykilder også i øktfila, måling med identisk profil før oppstart, og at Codex stopper før modellkontakt når null kjørbare verktøy ikke kan oppnås.

## Konsekvens

- `run.py agenter --klient codex` og `innganger --klient codex --ekte` stopper før `codex exec`. Codex-postene blir `stoppet` og telles aldri i KPI-en.
- Ekte Claude-poster har `modell_forespurt`, `modell_id`, `innsats` og `betingelser`.
- Ukjent effektiv modell rapporteres som «ikke bekreftet», med forespurt modell ved siden av. Unntaket for intervjumodusen over er fjernet av 0012.
- `fitness/baseline.json` er ikke endret. Prøvedekningen ble bedre, og fitness-prøven melder «BEDRE» til repoets CTO strammer grunnlinjen (0009).

## Kilde

Spec 0073, «K6 og prøve 4» og «Før fagdata gis til hver klient». Rune 16.12.2026, ordrett, om intervjumodus: «Ja, bare for Codex-oppstartene til intervjuet», videreformidlet av IRIS COO med vilkårene over. Oppdraget fra IRIS COO 16.12.2026 med CTOs second opinion: modellene `claude-opus-5-5` med `--effort medium` og `gpt-6.3-astra` med `model_reasoning_effort` `medium`, og feilen i generalprøven der «Y etter X» ga Y først. Målingene er gjort av IRIS Engineer 16.12.2026. Prøvene står i `evals/checks/test_ekte_kjorevei.py`; målingen med faktisk Codex (`LiveCodexVerktoy`) står i `evals/checks/test_isolasjon.py`.
