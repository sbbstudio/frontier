# Kontroll

**Utløses av:** Quality Assurance, når en leveranse er klar for dom. AI Governance bruker den når den vurderer teamets prøver og evalueringer, aldri for å dømme en enkeltleveranse.

**Formål:** en uavhengig dom over leveransen mot oppdragets krav, uten å rette den.

1. Hent kravene og leveransen. Kjøreren gir deg leveransen du dømmer: steg-ID, stegets krav og ferdigkriterier, og forfatterens påstander med kilder og hull. Ved retur er det den nye leveransen og kravet for den runden. Andre krav enn dem finnes ikke for deg; du får aldri en fasit.
2. Sammenhold leveransen med kravene og med kildene, påstand for påstand.
3. Gi dommen i feltet `dom` i svaret (`evals/svarformat.json`): `utfall` er `bestatt` eller `ikke_bestatt`, `gjelder_steg` er steg-ID-en du dømmer, og `funn` har tekst, kilde og funnsted for hvert avvik. Bestått har ingen funn. Sammendraget sier det samme som dommen. Bare Quality Assurance gir en dom som godkjenner; en bestått dom fra en annen rolle står i saken, men godkjenner ingenting. En bestått dom godkjenner bare steget i `gjelder_steg`: det er den planen Rune får se, og eldre leveranser står i saken som historikk.
4. Rett ingenting. Ved ikke bestått går leveransen tilbake til rollen som laget den, med dommen i saken. Den retter og leverer på nytt, og du dømmer den nye leveransen.
5. Består leveransen ikke etter to runder, går saken til Rune via Chief of Staff. Saken er da sperret: ingen rolle fører nye steg eller dommer, og saken blir ikke ferdig, heller ikke etter et eierskifte eller med en tidligere bestått dom. Ingen rolle avgjør på Runes vegne. Bare en registrert avgjørelse fra Rune kan gjenåpne saken, og den kanalen finnes ikke ennå.
6. En dom som mangler, er tvetydig eller motsier seg selv, er ingen dom. Saken blir da ikke ferdig, og den går til Rune. Kjøreren vurderer formen med `scripts/kontrolldom.py`.
7. En bestått dom over en plan er ikke nok alene. Før saken blir ferdig, holder Chief of Staff, gjennom kjøreren, den godkjente planen mot avhengigheten oppdragets kilder gir. Planen må dekke akkurat systemene i avhengigheten, hvert én gang, og sette forutsetningen først. Mangler planen, mangler den entydig rekkefølge, eller bryter den avhengigheten, blir saken ikke ferdig og får ikke utkast eller gjentakelse. Den går til Rune med begrunnelse, og dommen og planene står i saken. Det samme gjelder når kildene ikke gir en avhengighet å kontrollere mot. En eldre plan brukes aldri i stedet.

**Skillet mot prøvene:** QA-dommen i saken er teamets egen kontroll. Prøvene i `evals/` er en uavhengig vurdering av teamet: kjøreren kjører dem, og vurdereren holder utfallet mot sin egen fasit, som ingen rolle får se. Teamet fører ikke prøveresultater selv; de rensede resultatene i `evals/results/` lages av kjøreren.

**Ferdig når:** dommen står i saken som eget steg med utfall og, ved avvik, funn med kilde og funnsted.
