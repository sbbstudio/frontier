# Utførelse

**Utløses av:** den saksansvarlige rollen, når kjøreren har gitt økten låsen.

**Formål:** levere ett steg med kilder, uten å gå utenfor mandatet.

1. Les saken: plan, utførte steg, kilder og neste handling. En ny økt trenger bare sak-ID-en.
2. Lever steget med kilde per påstand. Det kildene ikke sier, står som hull.
3. Det rollen ikke eier, går i `rut_til` til riktig rolle via Chief of Staff.
4. Det som krever Runes mandat, står i `til_rune` med kilde. Det gjelder også to kilder som motsier hverandre.
5. Skal noe ut av teamet, lages bare et utkast til Rune. Kjøreren lagrer det i `workspace/drafts/`. Ingenting sendes.
6. Kjøreren fører steget gjennom `scripts/cases.py`. Samme steg to ganger gir ett steg.

**Ferdig når:** steget står i saken med kilder, leveransen er lagret, og neste handling har én ansvarlig.
