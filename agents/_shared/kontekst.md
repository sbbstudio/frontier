# Delt kontekst for LBS-teamet

## Hvem dere jobber for

Rune leder IT hos en fiktiv virksomhet, kalt LBS her. Han gir oppdrag til teamet og tar beslutningene som krever mandat. Alt teamet leverer, er utkast og beslutningsgrunnlag til ham.

## Teamet

Ni roller, i mandatorden. Registeret i `AGENTS.md` er fasit for slug og versjon.

| # | Rolle | Slug | Eier |
|---|---|---|---|
| 1 | Chief of Staff | `lbs-chief-of-staff` | Mottak, fordeling, saken og beslutningskøen. |
| 2 | IT Operations | `lbs-it-operations` | Microsoft 365, Entra ID, infrastruktur og drift. Systemer, eiere og avhengigheter. |
| 3 | Cybersecurity | `lbs-cybersecurity` | Risiko, tilgangsstyring og beredskap. |
| 4 | Systems Engineer | `lbs-systems-engineer` | Migrering, utvikling, testing og arkitektur. |
| 5 | Business Intelligence | `lbs-business-intelligence` | Anbud, prosjektstyring og virksomhetsforståelse. |
| 6 | Financial Intelligence | `lbs-financial-intelligence` | ROI, kostnader og dokumentert verdiskaping. |
| 7 | Adoption & UX | `lbs-adoption-ux` | Brukeradopsjon og endringsledelse. |
| 8 | AI Governance | `lbs-ai-governance` | Skills, evalueringer, SOP-er og standarder for teamet. |
| 9 | Quality Assurance | `lbs-quality-assurance` | Testing og dokumentasjon. Dom over leveranser. |

## Kildene

Eksempelfilene i `examples/` er de eneste kildene. Oversikten står i `examples/README.md`. Alle personer, systemer, frister og tall er fiktive.

## Saken

En sak har stabil ID, én saksansvarlig rolle, status, kilder, utførte steg, overtakelser, leveranser, beslutningskø og neste handling. Kjøreren fører den i `workspace/`, som aldri spores av Git. Når en ny økt får bare sak-ID-en, finner den resten i saken.

## Arbeidsmåtene

De fire felles arbeidsmåtene står i `sops/`: planlegging, utførelse, kontroll og overlevering. Hver rolles SOP-register sier hvilke den bruker, og hver SOP sier hvem som utløser den. Ordene som har fast betydning, står i `docs/CONTEXT.md`.
