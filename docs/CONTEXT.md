# Ordliste — Always Awake LBS

Ordene repoet bruker, med betydningen de har her. Står et ord ikke her, har det sin vanlige betydning.

## Frontier LBS

- **Frontier LBS** — lokal gjennomgang av én fiktiv driftsovertakelse med fire av teamets ni roller. Lokale regler illustrerer hvert rollevalg uten å starte en modell.
- **Prosjekt** — ett lokalt arbeidsområde med egne saker, utkast, minne og logger. `--project` velger det aktive prosjektet. Standard er `frontier-lbs`. Se [0020](decisions/0020-prosjekter-og-kildeversjoner.md).
- **Fortsett siste prosjekt** — åpner saken med siste bekreftede arbeid i det aktive prosjektet når den kan identifiseres entydig og fortsettes. Åpning gir ingen lås. Se [0017](decisions/0017-fortsett-siste-prosjekt.md).
- **Fordel oppdrag** — planlegging ut fra valgte temaer. Feltet `ruting` i rollefilen kobler en oppgave til en registrert prosedyre. Planen oppretter ingen sak. Se [0021](decisions/0021-fordel-oppdrag.md).
- **Kildeversjon** — SHA-256-avtrykk av kildeteksten for steget. Et **utgått steg** er en tidligere plan eller kontroll som gjelder et eldre systemkart. Den står fortsatt i historikken.
- **Bekreftet arbeid** — et lagret steg, en ferdigmelding eller en eskalering til Rune. Å lese, kopiere eller frigi en sak flytter ikke tidspunktet for arbeidet.
- **Indeks for gjenopptakelse** — lokalt SQLite-oppslag for å rangere sakene etter bekreftet arbeid. Et **indekstreff** betyr at kjøreren kunne bruke en rad ved rangering. Kjøreren kontrollerer alltid valgt sak mot saksfilen. Se [0018](decisions/0018-indeks-for-gjenopptakelse.md).
- **Fortsett med …** — ber om siste bekreftede sak i valgt prosjekt. «Frontier» betyr `frontier-lbs`. Et annet navn må være prosjektets ID. Forespørselen bytter aldri prosjekt. Se [0022](decisions/0022-fortsett-med-prosjekt.md).
- **Lesedokument** — ett JSON-svar til Chief of Staff om en valgt sak. `explicit` betyr at operatøren oppga ID-en. `last` betyr at Frontier bekreftet siste sak. Svaret gir ingen skrivetilgang. Se [0019](decisions/0019-gjenoppta-med-lite-minne.md).
- **Systemkart** — systemene i oppdraget med kilder til eierskap og avhengigheter. En **kildekonflikt** betyr at to kilder oppgir ulike eiere, som for X. Et **tomt eierfelt** betyr at kilden ikke oppgir noen eier, som for Y i S1.
- **Eieravklaring** — et nytt steg med en godkjent kilde. A1 bekrefter Iben for Y. Den opprinnelige systemlisten og tidligere steg beholdes. En plan fra før avklaringen må erstattes og kontrolleres på nytt.
- **Selektivt minne** — saken bevarer historikken. Neste steg bruker bare det aktuelle utvalget. IT Operations sammenholder M1 og S1, mens Systems Engineer bruker M2 og referansen til gjeldende kart. Leseren kan inspisere flere kilder enn steget bruker.
- **Revisjon** — et fingeravtrykk av saken og grunnlaget som ble vist. Ved en endring kan en eldre visning ikke lenger brukes til å overta eller frigi saken.

## Team og roller

- **Rolle** — én av de ni agentene i registeret i `AGENTS.md`. En rolle har mandat, grenser og en fast leveranse.
- **Mandat** — hva en rolle tar, hva den ikke eier, hva den leverer og når den går til Rune.
- **Slug** — rollens faste navn: `lbs-` foran rollen, med små bokstaver og bindestrek, for eksempel `lbs-chief-of-staff`.
- **Register** — tabellen over de ni rollene i `AGENTS.md`, med slug, mappe og begge innganger.
- **Registervakt** — kontrollen som krever samsvar begge veier mellom registeret og filene.
- **Inngang** — måten en rolle startes på. Hver rolle har to: en Claude Code-kommando i `.claude/commands/` og en Codex-skill i `.agents/skills/`. Begge peker på samme rolle.
- **Fagagent** — en rolle som eier et fagområde. Alle rollene unntatt Chief of Staff.

## Sak og arbeid

- **Oppdrag** — det Rune ber teamet om. Alle oppdrag går inn via Chief of Staff.
- **Sak** — oppdraget slik teamet fører det. En sak har stabil ID, én ansvarlig rolle, status, kilder, utførte steg, overtakelser, leveranse og neste handling.
- **Saksansvarlig** — rollen som eier saken nå. Det er alltid én.
- **Steg** — én utført handling i en sak. Et steg som kjøres på nytt, gir ikke et nytt steg.
- **Leveranse** — resultatet en rolle lever i en sak, for eksempel en systemliste, en risikovurdering eller en testplan.
- **Kilde** — eksempelfilen en påstand bygger på. Hver påstand i en leveranse har en kilde, og et hull vises som hull.
- **Utkast** — lokal tekst til Rune i det valgte prosjektets `drafts/`. Ingenting sendes.
- **Beslutningskø** — listen over beslutninger som venter på Rune.
- **Eskalering** — når en rolle løfter noe til Rune fordi mandatet krever det.

## Økt, lås og overtakelse

- **Økt** — én kjøring av en rolle. En økt holder skrivelåsen for saken den jobber i, og identifiseres med kjørerens prosess: PID og starttid.
- **Lås** — skriveretten til én sak. Bare én økt holder den om gangen.
- **Låse-ID** — identiteten til låsen en bestemt økt holder.
- **Generasjon** — et tall som øker hver gang låsen går videre. En økt med eldre generasjon får ikke skrive.
- **Frigivelse** — når låsen slippes. Ved vanlig bytte frigir økten selv. Ved brått avbrudd kan Chief of Staff frigi via `scripts/cases.py` bare når det er påvist at økten er avsluttet.
- **Overtakelse** — når en ny rolle tar saken med ny lås.

## Personvern

- **Privat merking** — et fast format, `[[privat:…]]`, som merker tekst som privat. Merket tekst stoppes før lagring i sporede filer.
- **Privat markør** — en syntetisk verdi i privat merking, laget på nytt for hver kjøring. Prøvene søker etter verdien uten å skrive den noe sted.
- **Sporet fil** — en fil Git følger. `workspace/` er aldri sporet.

## Arbeidsmåter og gjentakelse

- **Arbeidsmåte** — én av de fire felles prosedyrene i `sops/`: planlegging, utførelse, kontroll og overlevering.
- **Jobbtype og metode** — to lukkede lister i `agents/_shared/`. Paret beskriver hva som ble gjort og hvordan.
- **Kandidat** — et forslag om gjenbruk som opprettes ved andre fullførte sak med eksakt samme par av jobbtype og metode. AI Governance vurderer den, og Rune avgjør.
- **Retro** — gjennomgangen der AI Governance vurderer kandidater.
- **QA-dom** — Quality Assurance sin strukturerte dom i feltet `dom`: bestått eller ikke bestått, steget som dømmes, og funn med kilde og funnsted. En dom som mangler, er tvetydig eller motsier seg selv, er ugyldig. Bare en dom fra Quality Assurance kan godkjenne. Formen leses av `scripts/kontrolldom.py`.
- **Godkjent plan** — steget siste gyldige bestått QA-dom gjelder (`dom.gjelder_steg`), ført som `ferdig.godkjent_steg` når saken blir ferdig. Bare den gir testrekkefølgen i visningen og utkastet til Rune. Mangler den entydig rekkefølge, vises ingen; en eldre plan er historikk og brukes aldri som reserve.
- **Avhengighet i kildene** — «A trenger B» i en av oppdragets kildefiler: B må finnes før A. Generalprøven leser den med `generalprove.source_dependencies` og holder den godkjente planen mot den før ferdig sak. Frontier gjør den samme kontrollen med `frontier_sources.dependency` og `frontier_flow`. En plan som ikke dekker systemene entydig eller bryter avhengigheten, gir eskalering `E_PLAN_UGYLDIG` til Rune med begrunnelse.
- **Ferdig sak** — en sak med status «ferdig», satt av `cases.complete` etter gyldig bestått QA-dom over siste leveranse, og i generalprøven og Frontier først når den godkjente planen holder mot avhengigheten i kildene. En sak som går til Rune, har status «til_rune», er ikke ferdig og er sperret for nye steg og ferdig sak (`E_HOS_RUNE`) til Rune har avgjort.
- **Øktslutt** — når en økt frigir sin lås. Er saken da ferdig, registreres den i gjentakelsesregisteret.
- **Arbeidsmåtespor** — pekeren saken fører for hver handling: arbeidsmåten, SOP-stien i `sops/` og SOP-ens sha256.

## Prøver

- **Prøve** — en kontroll med fasit. Agentprøvene er nummerert 1 til 4 per rolle, og teamprøvene 5 til 9.
- **Fasit** — forventet resultat for en prøve. Bare den uavhengige vurdereren og kjørerens kontroll bruker den; ingen rolle får se den.
- **Ferdigkriterier** — det et steg skal oppfylle, slik planen i saken sier det. Quality Assurance dømmer mot dem.
- **Rubrikk** — kriteriene en leveranse vurderes etter.
- **Kjører** — programmet som bruker saksmodulen på vegne av rollene. I prøvene starter kjøreren i `evals/` rollen, gir den innholdet og tar imot et strukturert svar. Frontier bruker en egen lokal kjører i `scripts/frontier_flow.py` med faste regler.
- **Generalprøve** — det sammenhengende forløpet med oppdraget om systemene X og Y, fra første sak til visning for Rune.
- **Kontroll før fagdata** — målingen i samme klientøkt etter at rolleinngangen er kalt og før oppdraget gis: klientens oppstartsmelding, `/context`, hook-hendelsene og, på svarstubveien, vaktens måling av forespørselen. Den dekker verktøy, MCP, koblinger, plugins og hooks, instruksjonsfiler, skills, filtilgang og faktisk modell. En ukjent måling stopper prøven.
- **Vakt** — den lokale serveren i `evals/vakt.py` som klienten bruker som modelladresse. Den kontrollerer hver forespørsel, fører bare navn og fravær og sender ingenting videre.
- **Svarstub** — vaktens ferdigskrevne svar. Den kaller ingen modell, og svarene teller aldri som agentprøver.
- **Oppstart** — én start av en rolle i en klient med ekte rolleinngang, målt mot vakten. `evals/run.py innganger` kjører de ni.
- **Klientprofil** — `evals/klientprofil.json`, de dokumenterte innebygde delene og godkjente innloggingsmetoder per målt klientversjon.
- **Kjørevei** — hvordan en klientøkt når en modell. **Svarstubveien** går mot vakten og svarstuben uten modell og teller aldri. **Den ekte veien** bruker klientens eget abonnement i innloggingsprofilen og snakker direkte med tjenesten, uten avskjæring.
- **Innloggingsprofil** — én fast mappe utenfor repoet med egen HOME, CLAUDE_CONFIG_DIR og CODEX_HOME, der Rune selv har logget inn klientene med abonnement. Kjøreren leser aldri innloggingen.
- **Preflight** — det som må holde før en ekte klient startes: festet modell lik `--modell`, tidsgrense, godkjent autentisering, ren profil og målt abonnementsinnlogging.
- **Effektiv modell-ID** — modell-ID-en tjenesten selv oppgir. I Claude Code må hvert `message.model` og hver nøkkel i `result.modelUsage` være den festede.
- **Forespurt og bekreftet modell** — `modell_forespurt` er ID-en kjøreren ba om; `modell_id` er ID-en tjenesten bekreftet, ellers «ikke bekreftet». De føres alltid hver for seg.
- **Innsats** — nivået kjøreplanen fester per klient: `--effort` i Claude Code og `model_reasoning_effort` i Codex.
- **Intervjumodus** — fjernet. Var `run.py innganger --klient codex --ekte --intervju` i `docs/decisions/0011-festet-modell-og-verktoykilder.md`. Kjøreren avviser flagget før noen klient startes, og lagrede poster merket `intervjumodus` teller aldri i KPI-en (`docs/decisions/0012-codex-innganger-med-simulerte-svar.md`).
- **Simulerte svar** — merkingen på hver fremvisning av oppstarter mot svarstuben. `run.py innganger` uten `--ekte` skriver den selv i terminalen, med «ingen modellkontakt». Til intervjuet vises Codex-inngangene bare slik: alle ni kalles eksplisitt med `$lbs-ROLLE`, uten fagdata og uten modellkontakt. Teller aldri i KPI-en.
- **Verktøykilder** — Codex gir modellen verktøy i forespørselens felt `tools` og i innspill av typen `additional_tools`. Begge må være tomme.
- **Testrekkefølge** — rekkefølgen en plan eksplisitt oppgir med «A før B» eller «B etter A». Nevnt rekkefølge alene gir ingen.
- **KPI-en agentprover_bestatt** — unike beståtte av de 36 ekte Claude-prøvene fra én versjonsfestet kjøring. Svarstubens svar og Codex-poster teller ikke.
- **Kjøreplan** — `evals/kjoreplan.json`, med festet konkret modell-ID, innsats, autentisering og tidsgrense per klient.
- **Ren profil** — et kjøremiljø uten brukerens konfigurasjon, koblinger eller instruksjonsfiler, der bare prosjektets rolleinnganger finnes.
- **Demoversjon** — den versjonen av repoet som vises. Prøveresultater gjelder bare versjonen som faktisk ble prøvd.

## Bygg

- **K1 til K6** — de seks kontrollene repoet bygges i: repo, felles grunnlag, sak og vern, fire felles arbeidsmåter, gjentakelse, og prøver før agenter.
- **Grunnfilsjekk** — `scripts/grunnfiler.py`, som jobben i `.github/workflows/grunnfiler.yml` kaller på hver PR. Den sjekker at grunnfilene fra K1 finnes, at README har de fire overskriftene, at `CLAUDE.md` er `@AGENTS.md`, at `workspace/` er ignorert og at slugene i registeret er unike. Den krever ingenting fra K2–K6.
- **Kodekrav** — prøvene, lint og fitness som jobben i `.github/workflows/kontroller.yml` kjører på hver PR. Se `docs/decisions/0009-kodekrav-i-ci.md`.
- **Fitness** — målingen av filstørrelse, funksjonsstørrelse, kall uten tidsgrense, rotfiler og testandel med den pinnede kopien i `scripts/fitness/`.
- **Grunnlinje** — `fitness/baseline.json`. Fitness-tallene repoet ikke får bli verre enn. Den blir bare bedre.
- **Output-KPI** — tallet i `fitness/kpi.json` som viser at repoet leverer: `agentprover_bestatt`, antall av de 36 agentprøvene som besto i siste agentkjøring.
- **Eksempelfil** — en fiktiv kildefil i `examples/`, for eksempel et møtereferat eller en systemliste.

## Offentlig kopi

[Frontier](decisions/0023-offentlig-kopi.md) har egen historikk. Tidligere målinger i beslutningsdokumentene gjelder originalen.
