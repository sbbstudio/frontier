# Fitness-kontroll

Denne mappa eier repoets pinnede kopi av fitness-sjekken fra always-agents, ikke LBS-logikk. `fitness-check.py` leser regelkilden `REPO-BASELINE.md` som gis med `--rules`, måler sporede filer fra git-indeksen og leser innholdet fra arbeidstreet. Den kjører ikke koden den undersøker. Valget står i [`docs/decisions/0009-kodekrav-i-ci.md`](../../docs/decisions/0009-kodekrav-i-ci.md).

## Opphav

Begge kopiene er byteidentiske med `sbbstudio/always-agents` på `3b5d9dbe9ef497cb4c298c275d0c07f3c428a20d`:

| Kopi | Original sti | SHA-256 | Git-blob |
| --- | --- | --- | --- |
| `fitness-check.py` | `scripts/fitness-check.py` | `08c3b9f03f4d65eb52ecc1a2dbc5563a92f44d991e9202c45c85023d8c345265` | `e1a2b18c5a5415f943dc6fca89114ef662fa190f` |
| `REPO-BASELINE.md` | `agents/_global/REPO-BASELINE.md` | `8388261639f69a692d5e26d72c15d16168f0f2fab588a9d3e6ddf4257fcaaef8` | `ba5a17b973f9db64b181b2ff20d490cb3c660e8e` |

`evals/checks/test_fitness.py` feiler hvis en kopi ikke lenger har hashen i tabellen. En ny kopi krever ny pin, ny hash i tabellen og review i samme PR. Kopien redigeres aldri her; endringer gjøres i always-agents. Ruff-unntaket for `fitness-check.py` i `ruff.toml` gjelder bare den stien og bevarer bytene. Scriptets hjelpetekst og standardsti peker til always-agents; bruk derfor alltid `--rules`.

## Kjøring

Fra roten av repoet:

```bash
python3 -I -B scripts/fitness/fitness-check.py . --rules scripts/fitness/REPO-BASELINE.md --detaljer
python3 -I -B scripts/fitness/fitness-check.py . --rules scripts/fitness/REPO-BASELINE.md --enforce
```

Rapporten skriver JSON og gir exit 0. `--enforce` gir exit 1 når et tall er verre enn `fitness/baseline.json`, og exit 2 ved feil input eller regler. Git-kallene har tidsgrense på 120 sekunder.

## Grunnlinje og KPI

`fitness/baseline.json` skrives bare med `--write-baseline`, fra et committet tre, og committes alene. `commit` i fila peker på treet den ble målt fra. Grunnlinjen blir bare bedre: repoets CTO strammer den med begrunnelse i PR-en og varsler CEO; slakking krever CEO-sitat med dato (Byggestandardens Del 2 regel 9).

`fitness/kpi.json` har output-KPI-en `agentprover_bestatt`: antall av de 36 agentprøvene som besto i siste agentkjøring. IRIS Engineer oppdaterer den ved leveranse. KPI-endringer varsles av `--enforce`, men sperrer ikke.

## Hva kontrollen beviser

Filstørrelse, funksjonsstørrelse, kall ut av prosessen uten tidsgrense, rotfiler og testandel, slik regelkilden definerer dem. Den beviser ikke testkvalitet, arkitektur eller modellkvalitet. Et kall gjennom et objekt kan ikke løses uten typer og telles ikke.
