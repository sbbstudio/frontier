# 0013 · QA-dom før ferdig sak, øktslutt med gjentakelse og spor av arbeidsmåtene

## Dato

16.12.2026. Utfyller [0002](0002-sak-laas-og-okt.md) og [0005](0005-gjentakelse.md); begge står. Utvidet samme dag i R2 på PR #2 med at bare Quality Assurance godkjenner, og at en sak hos Rune er sperret.

## Valg

- **Eksplisitt, strukturert QA-dom.** Quality Assurance gir dommen i feltet `dom` i `evals/svarformat.json`: utfall, steget som dømmes og funn med tekst, kilde og funnsted. `scripts/kontrolldom.py` er eneste eier av hvordan dommen leses. En dom som mangler, har ukjent utfall, gjelder et annet steg, har funn uten kilde eller funnsted, eller motsier seg selv (bestått med funn, eller sammendrag og utfall som sier det motsatte), er ugyldig. Bare formen vurderes i kode.
- **Ferdig sak bare etter gyldig bestått dom.** `cases.complete` setter saken «ferdig» bare når siste dom er gyldig og bestått, gjelder forfatterens siste leveranse og er gitt av Quality Assurance (`lbs-quality-assurance`), aldri av forfatteren, og ingen plansteg gjenstår. En bestått dom fra en annen rolle står i saken, men godkjenner ingenting; `kontrolldom.latest` og `approved_step` håndhever det. En ferdig sak tar ikke imot nye steg. I generalprøven lages utkastet til Rune bare etter `complete`.
- **Retur og eskalering etter `sops/kontroll.md`.** Ikke bestått går tilbake til forfatteren med dommen i saken. Etter to runder uten bestått, eller ved ugyldig dom, løfter Chief of Staff saken til Rune med `cases.escalate` (status «til_rune», eskalering i beslutningskøen). Saken blir ikke ferdig, og det lages ikke noe utkast.
- **En sak hos Rune er sperret.** Med status «til_rune» avviser `cases.add_step` og `cases.complete` saken med `E_HOS_RUNE`, uansett lås og rolle, også etter frigivelse og overtakelse og selv om en bestått dom finnes fra før. Frigivelse og overtakelse virker som før, så økten kan slutte, og eskaleringen står i beslutningskøen. Ingenting setter saken tilbake til «åpen». Gjenåpning krever en registrert avgjørelse fra Rune, og repoet har i dag ingen kanal for å føre den. Ingen rolle, agent eller modell kan føre en avgjørelse på Runes vegne eller oppheve sperren. En slik kanal bygges bare med eget mandat og egen beslutning.
- **Ingen fasit til rollene.** Rollene ser oppdraget, kildefilene og planens tekst og ferdigkriterier. `forventet_slutt` i `evals/fasit/generalprove.json` er den uavhengige vurdererens. `sops/kontroll.md` peker ikke lenger til `evals/fasit/`, og metoden `kontroll-mot-fasit` heter nå `kontroll-mot-krav`.
- **Øktslutt frigir og registrerer.** Hver økt i generalprøven slutter med egen frigivelse. Er saken ferdig, registreres den med sak-ID, jobbtype, metode og agent i gjentakelsesregisteret (`repetition.record`) i det private `workspace/memory/`. Sak-ID-en er stabil for samme oppdragsnøkkel, så omstart av samme oppgave teller én gang. En åpen sak, eller en sak hos Rune, registreres ikke. Jobbtype og metode settes ved planleggingen og kontrolleres mot de lukkede listene før saken opprettes. `run.py generalprove` gir hver kjøring egen oppdragsnøkkel og registrerer i `workspace/`.
- **Spor av arbeidsmåtene.** Kjøreren fører arbeidsmåten med SOP-sti og sha256 i hvert steg, hver overtakelse, frigivelse og øktslutt. Steget peker rollen til SOP-en i `sops/`. Ingen nye snarveier eller kopier av SOP-ene.
- **Uavhengig kontroll utvidet.** `generalprove.check` har G.7 (gyldig bestått dom over siste testplan), G.8 (ferdig sak, ingen lås), G.9 (øktslutt registrerte saken én gang) og G.10 (alle fire arbeidsmåter, gjeldende SOP, rolle med SOP-en i registeret). `docs/sporbarhet.md` knytter rolle, arbeidsmåte, SOP og prøve og skiller teknisk kontroll, reell agentprøve og fagdom.

## Alternativer

- **Lese «bestått» fra sammendraget:** avvist. Det var feilen: «Ikke bestått. Testplan steg 1 mangler stoppvilkår.» ga alle G.1–G.6 grønne og et utkast.
- **Ny runde hos QA ved ugyldig dom:** ikke valgt. En dom som ikke kan leses, er ikke en avvisning med funn forfatteren kan rette. Den går rett til Rune, som specen sier ved manglende grunnlag.
- **Registrere hvert steg i gjentakelsesregisteret:** ikke valgt. Da gir to like generalprøver flere kandidater, én per stegpar. Én fullført sak er én oppgave.
- **Godkjenning fra enhver rolle som ikke er forfatteren:** avvist i R2. IT Operations kunne gi bestått dom over Systems Engineers plan og få saken ferdig, mens spec 0073 legger kvalitetsdommen hos Quality Assurance.
- **La ny lås, ny plan eller ny bestått dom gjenåpne en sak hos Rune:** avvist i R2. Det var feilen: etter to ikke beståtte runder og eskalering ga ny plan, ny bestått dom og `complete` status «ferdig», mens eskaleringen sto ubehandlet.
- **Bygge en kanal for Runes avgjørelse nå:** ikke valgt. Ingen har mandat til å bygge den i denne PR-en, og en kanal en rolle kan skrive til, lar rollen gi seg ut for Rune.
- **Egne snarveier for de fire arbeidsmåtene:** utsatt etter specen («Egne snarveier for de fire kan vente»).

## Begrunnelse

Specen krever at QA leverer bestått eller ikke bestått med funnsted, at rettingen går tilbake til forfatteren, at Rune får saken etter to runder, og at gjentakelse telles ved øktslutt uten dobbeltelling. Når dommen er strukturert og formen kontrolleres i én modul, kan verken en negativ, en manglende eller en motstridende dom gi grønt.

## Konsekvens

- Svarformatet har det valgfrie feltet `dom`. `evals/agentsvar.py` godtar det. De 36 agentprøvene er uendret.
- Saken har statusene «åpen», «ferdig» og «til_rune», og feltet `klassifisering`. `cases.py` har `complete` og `escalate`, og feilkodene `E_IKKE_GODKJENT`, `E_SAK_AVSLUTTET` og `E_HOS_RUNE` (avslutningskode 7). En sak hos Rune blir liggende sperret til en kanal for Runes avgjørelse er bygget med eget mandat.
- `sops/kontroll.md`, `sops/overlevering.md` og `sops/planlegging.md` er endret. Rollefilene og registeret er uendret. Ingen ekte agentprøve er kjørt etter endringen; QA-rollens dom i feltet `dom` må prøves i en ekte generalprøve før demoklar status.
- Historiske resultater i `evals/results/` er ikke endret.

## Kilde

Spec 0073 v0.2, K4 og K5, og «Mandater og stoppunkter» for Quality Assurance. Notion-raden «AA LBS: bygg show ponyen etter spec», Work Done og Next Steps 16.12.2026: syntetisk QA-avslag i generalprøven ga alle seks sjekkene grønne og et lagret utkast, og låsen ble stående og gjentakelse manglet både ved godkjenning og avslag. Agent Manager 16.12.2026, i oppdraget til IRIS Engineer: krev eksplisitt strukturert QA-dom fra uavhengig rolle med kilde og funnsted, gi ikke agenter fasit, la de fire arbeidsmåtene utløses og etterprøves med én kilde i `sops/`, frigi avsluttede økter og koble `repetition.record` til fullførte oppgaver ved øktslutt. IRIS Code Reviewer R1 NEEDS_REVIEW på ffe630dc50da8a1ee564ba94de6dd789bd927b3b, 16.12.2026, funn B1 og B2. Prøvene står i `evals/checks/test_kontrolldom.py` (blant dem `DomensForm`, `FerdigKreverBestattDom` og `SakHosRune`), `evals/checks/test_gjentakelse.py` (`GjentakelseIForlopet`), `evals/checks/test_ekte_kjorevei.py` og `evals/checks/test_struktur.py` (`Sporbarhet`).
