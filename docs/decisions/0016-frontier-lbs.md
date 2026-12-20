# 0016 · Frontier LBS følger én lokal sak fra kilder til utkast

## Dato

17.12.2026

## Valg

Frontier er en lokal, regelstyrt gjennomgang i samme repo som Always Awake LBS. Oppdraget er «Hvilke systemer overtar jeg, og hva må jeg avklare først?» [Systemkartet](../systemkart.svg) viser utfallet når brukeren har tatt inn avklaringen A1. I [visningen](../../scripts/frontier/index.html) begynner saken uten den avklaringen.

### Fra handling til sak

1. [Serveren](../../scripts/frontier.py) lytter på `127.0.0.1:8765`. Den leverer tre faste filer for [siden](../../scripts/frontier/index.html), [stilen](../../scripts/frontier/frontier.css) og [handlingene](../../scripts/frontier/frontier.js). `GET /api/state` leser tilstand, eventuelt for en saks-ID. Bare `POST /api/action` kan endre saken. Serveren kontrollerer lokal opprinnelse og krever `X-Frontier: 1`. Ingen rute tar imot en filsti.
2. [Kildevalget](../../scripts/frontier_sources.py) bruker [registeret](../../AGENTS.md#register), [registervakten](../../scripts/registry.py), rollefilene og deres SOP-pekere. Alle ni mandatene kan leses. [Saksflyten](../../scripts/frontier_flow.py) velger neste rolle, relevant arbeidsmåte og nødvendige kilder. Steget viser tilbake til prosedyren med sti og kontrollsum. Leseren kan åpne teksten separat.
3. [Saksmodulen](../../scripts/cases.py) eier tilstand, lås, frigivelse, overtakelse og utkast. Bare den valgte handlingen gir grunnlag for å overta. Sjekken av vist revisjon ved overtakelse og tvungen frigivelse skjer under saksmodulens fillås. En gammel fane må hente saken på nytt. Etter brått avbrudd krever frigivelse Chief of Staff, riktig låse-ID og påvist avsluttet økt. En aktiv eller ukjent økt beholder låsen.
4. Frontier lagrer saker og utkast under `workspace/frontier/`, utenfor Git. Sakens ID knytter nye økter til tidligere steg. Hver [overlevering](../../sops/overlevering.md) viser hva som gjenstår, hvem som følger opp og hvilke kilder som trengs.

### Hva en ny kilde endrer

[Eksempelfilene](../../examples/README.md) har faste navn og kontrollsummer. IT Operations bevarer motstriden mellom [M1](../../examples/M1-motereferat.md) og [S1](../../examples/S1-systemliste.md) om X. Eierfeltet for Y i S1 er tomt. Etter kartleggingen kan brukeren legge til [A1](../../examples/A1-eieravklaring.md) som bekrefter Iben. Det nye steget forklarer hvorfor bare spørsmålet om Y lukkes. Alle eldre steg og kilder blir stående.

Systems Engineer henter avhengigheten «Y trenger X» fra [M2](../../examples/M2-motereferat.md). Kommer A1 etter planen, kreves en ny plan med ny kontroll. [QA-dommen](../../scripts/kontrolldom.py) gjelder ett konkret steg. Chief of Staff holder den godkjente planen mot M2 før ferdig sak, som i [kontroll punkt 7](../../sops/kontroll.md). En godkjent plan med Y før X går til Rune med begrunnelse, uten utkast. En eldre plan kan aldri erstatte den siste.

## Alternativer

- En egen nettside med kopierte mandat og prosedyrer kunne vist andre regler enn teamet bruker.
- En avspilling av generalprøven ville bundet gjennomgangen til prøveoppsett og fasit.
- Automatisk overtakelse ved åpning ville gitt en leser mulighet til å avbryte en annen økt.

## Begrunnelse

Ved overtakelse trenger Rune å se hvor et svar kommer fra og hvem som kan avgjøre det. En ny kilde kan fylle et hull uten å avgjøre en uenighet. En lokal gjennomgang lar leseren følge den forskjellen helt frem til utkastet, uten modell, abonnement eller tilgang til eksterne systemer.

## Konsekvens

«Fiktive data · lokal gjennomgang uten modell» gjelder hele visningen. Rollevalg og QA illustreres med lokale regler. Gjennomgangen sender ingenting, starter ingen klienter og gir ingen fagdom eller uttelling i KPI-en.

[Prøvekravene](../provekrav.md) er bevart. Da beslutningen ble tatt, var tester og evalueringer utsatt. Se [0023](0023-offentlig-kopi.md) for kontrollene i den offentlige kopien. Ved senere kontroll er de viktigste tilfellene en gammel fane etter overtakelse, en fremmed lås med ukjent eierstatus, A1 etter QA og en godkjent plan i strid med M2. Uavhengig review og teknisk godkjenning gjenstår før merge.

## Kilde

Rune 17.12.2026, spec 0073 «Frontier LBS · én sak gjennom agentteamet», krav 1–6 og designgjennomgangen samme dag. Bygger videre på [0002](0002-sak-laas-og-okt.md), [0014](0014-godkjent-plan-og-qa-grunnlag.md) og [0015](0015-godkjent-plan-mot-avhengigheten.md).
