# Overlevering

**Utløses av:** økten som holder låsen, ved eierskifte og øktslutt. Chief of Staff utløser den ved brått avbrudd og for retro.

**Formål:** at saken kan tas over av en ny økt med bare sak-ID-en, uten at noe gjøres to ganger.

1. **Eierskifte.** Før neste handling med ny ansvarlig rolle, og frigi låsen. Generasjonen øker, og den gamle økten får ikke skrive.
2. **Gjenopptakelse.** Ny økt får bare sak-ID-en. Les saken og fortsett med stegene som gjenstår. Utførte steg gjøres ikke på nytt.
3. **Brått avbrudd.** Chief of Staff bekrefter via `scripts/cases.py` at økten er avsluttet og at låse-ID-en stemmer, og frigir med årsak. Er økten aktiv eller ukjent, beholdes låsen og saken går til Rune. Alder alene frigir aldri en lås.
4. **Øktslutt.** Frigi egen lås. Er saken ferdig, registrerer kjøreren den med sak-ID, jobbtype, metode og agent i gjentakelsesregisteret med `scripts/repetition.py`, privat i `workspace/memory/`. Bare verdier fra de lukkede listene i `agents/_shared/` godtas. Samme sak teller én gang, også ved gjenopptakelse. En åpen sak, eller en sak hos Rune, registreres ikke.
5. **Retro.** AI Governance vurderer kandidatene fra gjentakelsesregisteret. Rune avgjør. Agent Manager koordinerer en godkjent endring utenfor LBS-teamet.

**Ferdig når:** saken har én ansvarlig og ingen lås fra en avsluttet økt, og øktslutten er registrert.
