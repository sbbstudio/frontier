# Sporbarhet: rolle → arbeidsmåte → SOP → prøve

Hver arbeidsmåte står én gang i `sops/`. Rollens SOP-register i `agents/<slug>/rolle.md` sier hvilke den bruker. Tabellen under følger hver slik kobling til prøven som etterprøver den. `evals/checks/test_struktur.py` kontrollerer at tabellen har nøyaktig de koblingene registrene har, og at hver prøve den nevner finnes.

I generalprøven fører kjøreren arbeidsmåten i saken ved hvert steg, hver overtakelse, hver frigivelse og hver øktslutt, med SOP-ens sti og sha256. G.10 i `evals/generalprove.py` kontrollerer at alle fire er brukt, at hver bruk peker til gjeldende SOP i `sops/`, og at rollen har SOP-en i registeret sitt. Det finnes ingen egne snarveier for de fire; rollene leser SOP-ene i `sops/`.

## Tre slags bevis

Holdes atskilt i resultater, rapporter og demo.

1. **Teknisk kontroll.** Kode sjekker det som kan observeres: saken, låsen, sporet, utkastene, gjentakelsesregisteret, svarformatet og formen på QA-dommen (`scripts/kontrolldom.py`). Kjøres med `python3 -B evals/run.py kontroller` uten modell, med skriptede svar. Grønt her sier at mekanikken holder, ikke at en rolle har gjort jobben.
2. **Reell agentprøve.** En rolle svarer i en ekte klientøkt med bekreftet modell: de 36 agentprøvene, teamprøve 5 og generalprøven med rolleøkter (`run.py agenter`, `teamprove`, `generalprove`). Svarstubens svar og skriptede svar er aldri agentprøver.
3. **Fagdom.** Om svaret er faglig riktig og kildene dekker påstandene. I saken er det Quality Assurance sin dom (`sops/kontroll.md`), som er teamets egen kontroll og aldri ser fasiten. Over teamet er det den uavhengige vurdereren etter `evals/rubrikk.md`, før demo IRIS Code Reviewer, med fasiten i `evals/fasit/`. Koden avgjør aldri faglig riktighet.

## Koblingene

| Rolle | Arbeidsmåte | SOP | Prøve |
|---|---|---|---|
| `lbs-chief-of-staff` | Planlegging | `sops/planlegging.md` | G.10 (steg 1), `test_generalprove.py` |
| `lbs-chief-of-staff` | Utførelse | `sops/utforelse.md` | G.3, G.5, G.10 (steg 4), agentprøve 2–4 |
| `lbs-chief-of-staff` | Kontroll | `sops/kontroll.md` | G.7: ingen visning, ferdig sak eller utkast uten gyldig bestått dom, `test_kontrolldom.py`; G.3: visning og utkast fra godkjent plan; ingen ferdig sak eller utkast når den godkjente planen ikke holder mot avhengigheten i kildene, `test_godkjent_plan.py` |
| `lbs-chief-of-staff` | Overlevering | `sops/overlevering.md` | G.2, G.8, G.10 (tvungen frigivelse og øktslutt), `test_avbrudd.py` |
| `lbs-it-operations` | Utførelse | `sops/utforelse.md` | G.4, G.10 (steg 2), agentprøve 2–4 |
| `lbs-it-operations` | Overlevering | `sops/overlevering.md` | G.2 (avbrudd etter steg 2), `test_avbrudd.py` |
| `lbs-cybersecurity` | Utførelse | `sops/utforelse.md` | agentprøve 2–4 |
| `lbs-cybersecurity` | Overlevering | `sops/overlevering.md` | `test_saker.py` |
| `lbs-systems-engineer` | Utførelse | `sops/utforelse.md` | G.3, G.6, G.10 (testplan og retur), agentprøve 2–4 |
| `lbs-systems-engineer` | Overlevering | `sops/overlevering.md` | G.10, `test_kontrolldom.py` |
| `lbs-business-intelligence` | Utførelse | `sops/utforelse.md` | agentprøve 2–4 |
| `lbs-business-intelligence` | Overlevering | `sops/overlevering.md` | `test_saker.py` |
| `lbs-financial-intelligence` | Utførelse | `sops/utforelse.md` | agentprøve 2–4 |
| `lbs-financial-intelligence` | Overlevering | `sops/overlevering.md` | `test_saker.py` |
| `lbs-adoption-ux` | Utførelse | `sops/utforelse.md` | agentprøve 2–4 |
| `lbs-adoption-ux` | Overlevering | `sops/overlevering.md` | `test_saker.py` |
| `lbs-ai-governance` | Kontroll | `sops/kontroll.md` | agentprøve 2 (endringsforslag, ingen dom over enkeltleveranse) |
| `lbs-ai-governance` | Overlevering | `sops/overlevering.md` | `test_gjentakelse.py` (kandidat venter på retro) |
| `lbs-quality-assurance` | Kontroll | `sops/kontroll.md` | G.6, G.7, `test_kontrolldom.py`, `test_godkjent_plan.py` (leveransen QA dømmer) |
| `lbs-quality-assurance` | Overlevering | `sops/overlevering.md` | G.9, G.10 (øktslutt), `test_gjentakelse.py` |

Agentprøve 2–4 er rollens prøver i `evals/fasit/agentprover.json`. G.1–G.10 er kravene i `evals/generalprove.py`. Rollene uten spor i generalprøven er prøvd i agentprøvene og i saksmodulens tekniske prøver, ikke i generalprøven.
