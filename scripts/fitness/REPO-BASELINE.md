---
title: REPO-BASELINE.md
version: v1.4
type: System Template
component: Always Awake Fleet (Cross-Agent)
owner: CEO
status: active
source: repo-native
repo-path: agents/_global/REPO-BASELINE.md
last-updated: 2026-11-11
---

# Grunnkrav for repoer

Historikken ligger i `agents/_global/REPO-BASELINE-CHANGELOG.md` og lastes ikke ved boot.

Felles sjekkliste for alle aktive repoer, jf. byggestandardens regel 5 (`agents/_global/BUILD-STANDARD.md`). Fila lastes ikke per økt. Kravene står i én maskinlesbar blokk nederst, og `scripts/score-repo-baseline.py` leser dem derfra; måleren har ingen egen liste. Et krav endres her, i blokken, via PR.

## Slik leses blokken

Hvert krav har `id`, `område`, `nivå`, `krav`, `hvorfor`, `måles_slik` (det eksakte predikatet) og `ikke_relevant` (når kravet er `na`). Noen krav har `parametre`, som måleren også leser herfra.

- **Nivå.** `Påkrevd` må holde i hvert aktivt repo. `Anbefalt` er målet, men stopper ingenting. `Venter på CEO` måles og vises, men telles ikke før CEO har bestemt at kravet gjelder.
- **Status per krav:** `pass`, `fail`, `na` (ikke relevant, etter kravets egen `ikke_relevant`) eller `unmeasured`. Et krav som ikke kan måles, er `unmeasured`, aldri `pass`.
- **Poengsum per repo:** `Påkrevd x/y` og `Anbefalt x/y`, der `x` er antall `pass` og `y` er antall krav på nivået som ikke er `na`. `unmeasured` teller i `y`, ikke i `x`.

## Felles definisjoner

Definisjonene under gjelder alle krav, og står i blokken under `definisjoner`.

- **Sporet fil:** en sti i `git ls-files` i utsjekken som måles, unntatt undermoduler (modus `160000`). Innholdet og størrelsen leses fra arbeidstreet. Mangler en sporet fil i arbeidstreet, blir et krav som trenger innholdet eller størrelsen `unmeasured`, aldri `pass`.
- **Rotfil:** en sporet fil uten `/` i stien.
- **Tomt repo:** ingen commit. Da er hvert krav `unmeasured`, med detaljen «tomt repo».
- **Aktivt repo:** pushet de siste `aktiv_dager` dagene før målingen (GitHubs `pushed_at`). Uten nett brukes datoen på siste commit, og raden sier hvilken kilde som ble brukt. Grensen er den samme som i nullpunktet 26.09.
- **Område `Design`:** RB-19 til RB-24 måler byggestandardens Del 2. Sjekkene står i `scripts/repo-baseline-design.py`, og RB-19 og RB-20 bruker de samme predikatene som `scripts/fitness-check.py`, så måleren og fitness-sjekken teller det samme.
- **Kodefil og hovedspråk:** en sporet fil med en filendelse fra `språk`, utenom `unntatte_kataloger` og filer med `.min.` i navnet. Hovedspråket er språket med flest byte i slike filer. Repoet er uten kode når det ikke har én kodefil.

## Kravene

```json repo-baseline
{
  "versjon": "v1.3",
  "nivåer": ["Påkrevd", "Anbefalt", "Venter på CEO"],
  "statuser": ["pass", "fail", "na", "unmeasured"],
  "definisjoner": {
    "aktiv_dager": 60,
    "stor_fil_byte": 1000000,
    "unntatte_kataloger": ["node_modules", "vendor", "dist", "build", ".next"],
    "språk": {
      "Python": [".py"],
      "TypeScript": [".ts", ".tsx", ".mts", ".cts"],
      "JavaScript": [".js", ".jsx", ".mjs", ".cjs"],
      "HTML": [".html", ".htm"],
      "CSS": [".css", ".scss", ".sass", ".less"],
      "Shell": [".sh", ".bash", ".zsh"],
      "Swift": [".swift"],
      "Go": [".go"],
      "Rust": [".rs"],
      "Ruby": [".rb"],
      "Java": [".java"],
      "Kotlin": [".kt", ".kts"],
      "PHP": [".php"],
      "C#": [".cs"]
    }
  },
  "krav": [
    {
      "id": "RB-01",
      "område": "Forstå",
      "nivå": "Påkrevd",
      "krav": "`README.md` i roten med de fire overskriftene fra `agents/_global/templates/README-TEMPLATE.md`.",
      "hvorfor": "README er det første et menneske åpner. Faste overskrifter gjør at du vet hvor svaret står i hvert repo.",
      "måles_slik": "Rotfila `README.md` (nøyaktig navn) finnes, og linjene som er nøyaktig `## <overskrift>` (etterfølgende mellomrom tillatt) inneholder alle fire fra `norsk` eller alle fire fra `engelsk`, og ingen fra det andre settet. Ellers `fail`, med de manglende overskriftene i detaljen.",
      "ikke_relevant": "aldri",
      "parametre": {
        "norsk": ["Hva dette er", "Slik kjører du det", "Mappene", "Regler og beslutninger"],
        "engelsk": ["What this is", "How to run it", "Folders", "Rules and decisions"]
      }
    },
    {
      "id": "RB-02",
      "område": "Forstå",
      "nivå": "Påkrevd",
      "krav": "`AGENTS.md` i roten med en mappeseksjon.",
      "hvorfor": "Byggestandardens regel 2 viser til mappene repoets `AGENTS.md` lister. Uten lista har regelen ingenting å peke på.",
      "måles_slik": "Rotfila `AGENTS.md` finnes og har minst én overskriftslinje på nivå 2 eller 3 (`## ` eller `### `) der teksten inneholder et av ordene i `ord`, uten hensyn til store og små bokstaver.",
      "ikke_relevant": "aldri",
      "parametre": {
        "ord": ["mapper", "mappene", "folders"]
      }
    },
    {
      "id": "RB-03",
      "område": "Forstå",
      "nivå": "Påkrevd",
      "krav": "`CLAUDE.md` er nøyaktig `@AGENTS.md`.",
      "hvorfor": "Et import laster `AGENTS.md` i hver Claude-økt. En prosapeker avhenger av at modellen velger å følge den.",
      "måles_slik": "Rotfila `CLAUDE.md` finnes, og innholdet uten mellomrom og linjeskift foran og bak er nøyaktig `@AGENTS.md`.",
      "ikke_relevant": "aldri"
    },
    {
      "id": "RB-04a",
      "område": "Forstå",
      "nivå": "Påkrevd",
      "krav": "Hver sporet rotfil er navngitt i `AGENTS.md`.",
      "hvorfor": "En rotfil ingen har navngitt, er en løs fil etter regel 2, og ingen vet om den skal stå der.",
      "måles_slik": "Rotfila `AGENTS.md` finnes, og hver rotfil står i den som et kodeuttrykk med nøyaktig filnavnet, `` `navn` ``. Mangler `AGENTS.md`, er kravet `fail`.",
      "ikke_relevant": "aldri"
    },
    {
      "id": "RB-04b",
      "område": "Forstå",
      "nivå": "Påkrevd",
      "krav": "Høyst 15 rotfiler.",
      "hvorfor": "Roten er det første alle ser. Mange løse filer der skjuler strukturen. Roten skal kunne leses som en innholdsfortegnelse.",
      "måles_slik": "Antall rotfiler er høyst `maks`.",
      "ikke_relevant": "aldri",
      "parametre": {
        "maks": 15
      }
    },
    {
      "id": "RB-04c",
      "område": "Forstå",
      "nivå": "Påkrevd",
      "krav": "Ingen filer med kodeendelse i roten.",
      "hvorfor": "Kildekode i roten skjuler hvor appen begynner. En mappe sier hva koden gjelder (byggestandardens regel 1), og roten blir en innholdsfortegnelse.",
      "måles_slik": "Ingen rotfil har en filendelse fra `språk` under `definisjoner`, uten hensyn til store og små bokstaver. Unntatt er `.html` og `.htm`, som er inngangssider og offentlige URL-er på statiske verter, og rotfiler der filnavnet matcher et glob i `unntak` (oppsettfiler og genererte filer som verktøyet krever i roten). `fail` lister filene.",
      "ikke_relevant": "Repoet er uten kode.",
      "parametre": {
        "unntak": ["*.config.js", "*.config.mjs", "*.config.cjs", "*.config.ts", "*.config.mts", "*.config.cts", "next-env.d.ts", ".*rc.js", ".*rc.cjs", ".*rc.mjs"]
      }
    },
    {
      "id": "RB-05",
      "område": "Forstå",
      "nivå": "Anbefalt",
      "krav": "Ingen generiske navn i sporede stier ned til dybde 2.",
      "hvorfor": "Byggestandardens regel 1: navnet sier hva koden gjelder. `helpers2.py` og `ny_final` sier det ikke. Heuristikk: lista kan ta feil begge veier.",
      "måles_slik": "For hver sporet sti tas første og andre stiledd. Et ledd som ikke starter med `.` og har et punktum, får siste filendelse fjernet, og leddet trimmes. Det er generisk når `mønster` matcher, uten hensyn til store og små bokstaver. `pass` når ingen ledd er generiske.",
      "ikke_relevant": "aldri",
      "parametre": {
        "mønster": "^(helpers?|utils?|misc(ellaneous)?|temp|tmp|new|old|final|copy|backup|bak|draft|wip|stuff|junk|scratch|sandbox)\\d*$|^(test|v)\\d+$|(^.+[_\\-\\s](old|new|final|copy|backup|bak|v\\d+|\\(\\d+\\)|copy\\d*)$)"
      }
    },
    {
      "id": "RB-06",
      "område": "Forstå",
      "nivå": "Anbefalt",
      "krav": "`docs/decisions/` finnes.",
      "hvorfor": "Beslutninger som bare står i Notion, er borte for den som bare har repoet.",
      "måles_slik": "Minst én sporet fil har en sti som starter med `docs/decisions/`. Git sporer ikke tomme mapper.",
      "ikke_relevant": "aldri"
    },
    {
      "id": "RB-07",
      "område": "Forstå",
      "nivå": "Anbefalt",
      "krav": "`CHANGELOG.md` eller GitHub-releases.",
      "hvorfor": "Du skal kunne se hva som er endret uten å lese hele git-loggen.",
      "måles_slik": "Rotfila `CHANGELOG.md` (nøyaktig navn) finnes, eller repoet har minst én release på GitHub (`gh api repos/<eier>/<repo>/releases?per_page=1`). Uten `CHANGELOG.md` og uten nett, når kallet feiler, eller når svaret ikke er en liste av objekter, er kravet `unmeasured`.",
      "ikke_relevant": "aldri"
    },
    {
      "id": "RB-08",
      "område": "Endre trygt",
      "nivå": "Påkrevd",
      "krav": "Tester finnes.",
      "hvorfor": "Uten tester vet ingen om en endring brakk noe.",
      "måles_slik": "Minst én sporet sti har et katalogledd i `kataloger`, eller et filnavn som matcher et av `filmønstre` (glob, med store og små bokstaver).",
      "ikke_relevant": "Repoet er uten kode.",
      "parametre": {
        "kataloger": ["tests", "test", "__tests__", "spec"],
        "filmønstre": ["test_*.py", "*_test.py", "*.test.*", "*.spec.*", "*_test.go", "*Tests.swift"]
      }
    },
    {
      "id": "RB-09",
      "område": "Endre trygt",
      "nivå": "Påkrevd",
      "krav": "En workflow kjører tester på `pull_request`.",
      "hvorfor": "Tester som bare kjører når noen husker det, fanger ikke feilen før merge.",
      "måles_slik": "Minst én sporet fil `.github/workflows/*.yml` eller `*.yaml` inneholder ordet `pull_request` eller `pull_request_target` og minst én av `testkommandoer` som delstreng.",
      "ikke_relevant": "Repoet er uten kode.",
      "parametre": {
        "testkommandoer": ["pytest", "unittest", "npm test", "npm run test", "pnpm test", "pnpm run test", "yarn test", "bun test", "vitest", "jest", "node --test", "go test", "cargo test", "swift test", "xcodebuild test", "playwright test"]
      }
    },
    {
      "id": "RB-10",
      "område": "Endre trygt",
      "nivå": "Påkrevd",
      "krav": "Siste CI på main er `success`.",
      "hvorfor": "En rød main stopper alle som bygger videre på den.",
      "måles_slik": "Den nyeste fullførte kjøringen på standardgrenen (`gh run list -R <eier>/<repo> --branch <gren> --status completed -L 1`) har `conclusion` = `success`. Ingen kjøring gir `fail`. Uten nett, uten GitHub-origin, når kallet feiler, eller når svaret ikke er en liste av objekter med `conclusion` som ikke-tom tekst: `unmeasured`.",
      "ikke_relevant": "Repoet er uten kode."
    },
    {
      "id": "RB-11",
      "område": "Endre trygt",
      "nivå": "Venter på CEO",
      "krav": "main er beskyttet med påkrevd sjekk.",
      "hvorfor": "Uten påkrevd sjekk kan en rød endring merges til main.",
      "måles_slik": "Standardgrenen har minst én påkrevd statussjekk, enten i klassisk grenbeskyttelse (`gh api repos/<eier>/<repo>/branches/<gren>/protection`: `required_status_checks` med minst én `contexts` eller `checks`) eller i et regelsett (`gh api repos/<eier>/<repo>/rules/branches/<gren>`: en regel av typen `required_status_checks`). Svarer grenbeskyttelsen «Branch not protected» (HTTP 404) og regelsettet har ingen slik regel, er kravet `fail`. Uten nett, uten GitHub-origin eller ved andre feil: `unmeasured`.",
      "ikke_relevant": "aldri"
    },
    {
      "id": "RB-12",
      "område": "Samme form",
      "nivå": "Påkrevd",
      "krav": "Lint- eller formatoppsett for repoets hovedspråk.",
      "hvorfor": "Samme form i hele repoet gjør en diff lett å lese, og formen blir ikke en diskusjon i hver PR.",
      "måles_slik": "For hovedspråket finnes minst én sporet fil utenom `unntatte_kataloger` der filnavnet matcher et av `filer` (glob), eller et filnavn i `innhold` som inneholder en av delstrengene som står der. Har hovedspråket ingen oppføring i `per_språk`, er kravet `unmeasured`.",
      "ikke_relevant": "Repoet er uten kode.",
      "parametre": {
        "per_språk": {
          "Python": {
            "filer": ["ruff.toml", ".ruff.toml", ".flake8", ".pylintrc", "pylintrc"],
            "innhold": {"pyproject.toml": ["[tool.ruff", "[tool.black", "[tool.pylint", "[tool.flake8"], "setup.cfg": ["[flake8"], "tox.ini": ["[flake8"]}
          },
          "TypeScript": {
            "filer": [".eslintrc", ".eslintrc.*", "eslint.config.*", "biome.json", "biome.jsonc", ".prettierrc", ".prettierrc.*", "prettier.config.*"],
            "innhold": {"package.json": ["\"eslintConfig\"", "\"prettier\":"]}
          },
          "JavaScript": {
            "filer": [".eslintrc", ".eslintrc.*", "eslint.config.*", "biome.json", "biome.jsonc", ".prettierrc", ".prettierrc.*", "prettier.config.*"],
            "innhold": {"package.json": ["\"eslintConfig\"", "\"prettier\":"]}
          },
          "HTML": {
            "filer": [".prettierrc", ".prettierrc.*", "prettier.config.*", "biome.json", "biome.jsonc", ".htmlhintrc", ".stylelintrc", ".stylelintrc.*", "stylelint.config.*"],
            "innhold": {"package.json": ["\"prettier\":"]}
          },
          "CSS": {
            "filer": [".prettierrc", ".prettierrc.*", "prettier.config.*", "biome.json", "biome.jsonc", ".stylelintrc", ".stylelintrc.*", "stylelint.config.*"],
            "innhold": {"package.json": ["\"prettier\":", "\"stylelint\":"]}
          },
          "Shell": {"filer": [".shellcheckrc"], "innhold": {}},
          "Swift": {"filer": [".swiftlint.yml", ".swiftlint.yaml", ".swift-format"], "innhold": {}},
          "Go": {"filer": [".golangci.yml", ".golangci.yaml", ".golangci.toml"], "innhold": {}},
          "Rust": {"filer": ["rustfmt.toml", ".rustfmt.toml", "clippy.toml"], "innhold": {}}
        }
      }
    },
    {
      "id": "RB-13",
      "område": "Samme form",
      "nivå": "Påkrevd",
      "krav": "Låsefil for hver pakkebehandler som brukes.",
      "hvorfor": "Uten låsefil installerer to maskiner ulike versjoner av det samme, og feilen finnes bare på den ene.",
      "måles_slik": "Hver sporet manifestfil i `pakkebehandlere` (utenom `unntatte_kataloger`; med `krever_innhold` bare når fila matcher det regulære uttrykket) krever en sporet låsefil fra `låsefiler` i samme katalog eller en katalog over. For `pip` er `requirements*.txt` selv låsefila: hver kravlinje, utenom tomme linjer, kommentarer og linjer som starter med `-`, må være pinnet med `==` eller `===`. Bare kravet før `;` vurderes, ikke miljømarkøren etter: `requests>=2.0; python_version == \"3.9\"` er upinnet. En manifestfil som trengs, men ikke kan leses fra arbeidstreet, gir `unmeasured`. `fail` lister manifestene som mangler lås.",
      "ikke_relevant": "Ingen manifestfil fra `pakkebehandlere` er sporet.",
      "parametre": {
        "pakkebehandlere": [
          {"navn": "npm/pnpm/yarn/bun", "manifest": "package.json", "låsefiler": ["package-lock.json", "npm-shrinkwrap.json", "pnpm-lock.yaml", "yarn.lock", "bun.lockb", "bun.lock"]},
          {"navn": "python-prosjekt", "manifest": "pyproject.toml", "krever_innhold": "(?m)^\\s*(dependencies\\s*=|\\[tool\\.poetry\\.dependencies\\])", "låsefiler": ["uv.lock", "poetry.lock", "pdm.lock"]},
          {"navn": "pipenv", "manifest": "Pipfile", "låsefiler": ["Pipfile.lock"]},
          {"navn": "pip", "manifest": "requirements*.txt", "låsefiler": []},
          {"navn": "cargo", "manifest": "Cargo.toml", "låsefiler": ["Cargo.lock"]},
          {"navn": "go", "manifest": "go.mod", "låsefiler": ["go.sum"]},
          {"navn": "bundler", "manifest": "Gemfile", "låsefiler": ["Gemfile.lock"]},
          {"navn": "composer", "manifest": "composer.json", "låsefiler": ["composer.lock"]},
          {"navn": "swiftpm", "manifest": "Package.swift", "låsefiler": ["Package.resolved"]}
        ]
      }
    },
    {
      "id": "RB-14",
      "område": "Samme form",
      "nivå": "Anbefalt",
      "krav": "PR-mal.",
      "hvorfor": "En fast PR-form gjør at reviewer finner scope, endring og verifikasjon på samme sted hver gang.",
      "måles_slik": "En sporet fil har en sti (uten hensyn til store og små bokstaver) i `stier`, eller ligger under `.github/pull_request_template/`.",
      "ikke_relevant": "aldri",
      "parametre": {
        "stier": [".github/pull_request_template.md", "pull_request_template.md", "docs/pull_request_template.md"]
      }
    },
    {
      "id": "RB-15",
      "område": "Samme form",
      "nivå": "Anbefalt",
      "krav": "CODEOWNERS.",
      "hvorfor": "Den som eier en mappe, skal bli bedt om review når den endres.",
      "måles_slik": "En sporet fil har stien `CODEOWNERS`, `.github/CODEOWNERS` eller `docs/CODEOWNERS`.",
      "ikke_relevant": "aldri"
    },
    {
      "id": "RB-16",
      "område": "Sikkerhet",
      "nivå": "Påkrevd",
      "krav": "`.gitignore`.",
      "hvorfor": "Uten `.gitignore` havner byggfiler, lokale miljøfiler og hemmeligheter lett i git.",
      "måles_slik": "Rotfila `.gitignore` finnes.",
      "ikke_relevant": "aldri"
    },
    {
      "id": "RB-17",
      "område": "Sikkerhet",
      "nivå": "Påkrevd",
      "krav": "Ingen sporede `.env*` (unntatt `.env.example`), `*.pem` eller `*.key`.",
      "hvorfor": "En hemmelighet som er committet, må regnes som lekket, også etter at den er slettet.",
      "måles_slik": "Ingen sporet fil har et filnavn som starter med `.env` og ikke er nøyaktig `.env.example`, eller som slutter på `.pem` eller `.key`. Bare navnene leses, aldri innholdet.",
      "ikke_relevant": "aldri"
    },
    {
      "id": "RB-18",
      "område": "Sikkerhet",
      "nivå": "Anbefalt",
      "krav": "Filer over 1 MB er listet i `AGENTS.md` eller ligger i LFS.",
      "hvorfor": "Store filer gjør hver klone treg, og en stor fil ingen har forklart, er ofte en feil.",
      "måles_slik": "Hver sporet vanlig fil (ikke symlenke) over `stor_fil_byte` byte i arbeidstreet står i `AGENTS.md` som kodeuttrykk med hele stien, `` `sti` ``, eller har `filter: lfs` etter `git check-attr filter`. Mangler en sporet fil i arbeidstreet og ingen stor fil er uforklart, er kravet `unmeasured`. En LFS-fil er en liten peker i git og blir derfor sjelden målt som stor.",
      "ikke_relevant": "aldri"
    },
    {
      "id": "RB-19",
      "område": "Design",
      "nivå": "Påkrevd",
      "krav": "Ingen kodefil over taket på linjer, og ingen funksjon over taket på setninger.",
      "hvorfor": "Byggestandardens Del 2 regel 6: en fil over taket må leses i sin helhet før den kan endres trygt, og en funksjon over taket gjør for mye til å testes som én ting. Takene er en proxy for dybde, ikke dybde. De starter på 800 linjer og 50 setninger og skal ned mot 500 og 30.",
      "måles_slik": "For hver kodefil (se `definisjoner`: utenom `unntatte_kataloger`, og symlenker telles ikke) telles linjene som antall linjeskift, pluss én når siste linje mangler linjeskift. For hver Python-kodefil telles setningene i hver funksjon og metode med AST: hver `ast.stmt` i kroppen, også inne i `if`/`for`/`while`/`try`/`with`/`match`, mens en nestet `def` eller `class` teller som én og måles som egen funksjon. `fail` når en fil har flere enn `fil_linjer_tak` linjer eller en funksjon flere enn `funksjon_setninger_tak` setninger, og lister begge med flest først. Funksjoner i andre språk måles ikke ennå. Mangler en kodefil i arbeidstreet, eller kan en Python-fil ikke parses, og ingenting er over et tak, er kravet `unmeasured`. Predikatene eies av `scripts/fitness-check.py` (`over_cap`, `functions_over`).",
      "ikke_relevant": "Repoet er uten kode.",
      "parametre": {
        "fil_linjer_tak": 800,
        "funksjon_setninger_tak": 50
      }
    },
    {
      "id": "RB-20",
      "område": "Design",
      "nivå": "Påkrevd",
      "krav": "Ingen kall ut av prosessen uten timeout.",
      "hvorfor": "Byggestandardens Del 2 regel 1 (Nygard): integrasjonspunktene er det som oftest tar ned et system, og ett kall som henger stopper alt som deler prosessen.",
      "måles_slik": "Python-kodefiler leses med AST. Et kall er utgående når navnet, løst gjennom filens egne importer og alias, står i tabellen `CALLS` i `scripts/fitness-check.py`: HTTP (`requests.<metode>`, `httpx.<metode>`, `httpx.Client`/`AsyncClient`, `urllib.request.urlopen`), subprocess (`subprocess.run`/`call`/`check_call`/`check_output`/`Popen`, `os.system`, `os.popen`), LLM-klient (`anthropic.Anthropic` og variantene, `openai.OpenAI` og variantene) og annet (`socket.create_connection`, `smtplib`, `http.client`, `ftplib`). Kallet har timeout når det har `timeout=` med en annen verdi enn `None`, timeouten som posisjonsargument der API-et tar det (`urlopen` 3., `socket.create_connection` 2., `smtplib.SMTP` 4., `http.client.HTTPConnection` 3., `ftplib.FTP` 5.), eller `**kwargs`. `Popen` har ingen timeout-parameter og regnes som timet når funksjonen den står i kaller `communicate` (timeout som 2. argument eller `timeout=`) eller `wait` med timeout på navnet `Popen` er bundet til (`p = Popen(...)`, `self.p = Popen(...)`, `with Popen(...) as p`); en `Popen` som ikke er bundet til et navn, er uten timeout; `os.system` og `os.popen` kan ikke times. TypeScript- og JavaScript-kodefiler leses med en grep-heuristikk: et `fetch(`-kall uten `signal` i argumentlista. `fail` gir antallet per kategori HTTP / subprocess / LLM-klient / annet. Uten Python-, TypeScript- eller JavaScript-kodefiler er kravet `unmeasured` (ingen regel for språket); kan en fil ikke leses eller parses og ingen kall er funnet, er kravet `unmeasured`. Grenser: et kall gjennom et objekt (`session.get(...)`) kan ikke løses uten typer og telles ikke. Kjente falske positive: `httpx` og LLM-klientene har en standard-timeout i SDK-en, men telles uten eksplisitt `timeout=`, fordi standarden kan endres uten at koden gjør det. Kjent falsk positiv (A10): en kjedet `Popen(...).communicate(timeout=...)` er ikke bundet til et navn og telles som uten timeout.",
      "ikke_relevant": "Repoet er uten kode."
    },
    {
      "id": "RB-21",
      "område": "Design",
      "nivå": "Anbefalt",
      "krav": "En import-kontrakt finnes.",
      "hvorfor": "Byggestandardens Del 2 regel 2 (Martin): avhengighetsretningen holder bare når en maskin sjekker den. Kravet blir Påkrevd i et repo når import-kontrakten finnes der (CEO G12 2026-10-29); nivåfeltet står på Anbefalt fordi måleren har ett nivå per krav.",
      "måles_slik": "For Python: en sporet fil med filnavn i `python_filer`, eller en sporet fil med filnavn i `python_innhold` som inneholder en av delstrengene der. For TypeScript og JavaScript: en sporet fil der filnavnet matcher et glob i `ts_filer`. Kravet måles for hovedspråket; har hovedspråket ingen oppføring her, er kravet `unmeasured`. Kjent begrensning (A8): språkene med import-kontrakt står i `CONTRACT_LANGUAGES` i `scripts/repo-baseline-design.py` (l.26), ikke i denne blokken, og hovedspråket velges av `_main_language` i `scripts/score-repo-baseline.py` (l.230) med egen filtrering.",
      "ikke_relevant": "Repoet er uten kode.",
      "parametre": {
        "python_filer": [".importlinter"],
        "python_innhold": {"pyproject.toml": ["[tool.importlinter"], "setup.cfg": ["[importlinter"]},
        "ts_filer": [".dependency-cruiser.js", ".dependency-cruiser.cjs", ".dependency-cruiser.mjs", ".dependency-cruiser.json", ".dependency-cruiser.ts"]
      }
    },
    {
      "id": "RB-22",
      "område": "Design",
      "nivå": "Anbefalt",
      "krav": "Ingen pakkesyklus, sjekket i CI.",
      "hvorfor": "Byggestandardens Del 2 regel 2 (Martin, ADP): en syklus gjør to pakker til én, og ingen av dem kan endres alene. Kravet blir Påkrevd i et repo når import-kontrakten finnes der (CEO G12 2026-10-29); nivåfeltet står på Anbefalt fordi måleren har ett nivå per krav.",
      "måles_slik": "Import-kontrakten fra RB-21 inneholder en syklusregel (`syklusregel` for verktøyet), og minst én sporet `.github/workflows/*.yml` eller `*.yaml` med `pull_request` kjører verktøyet (en av `ci_kommandoer`). Om kjøringen er grønn, måles av RB-10 på standardgrenen. Uten import-kontrakt er kravet `unmeasured`. Kjent begrensning (A8): samme språkliste og hovedspråkvalg som RB-21.",
      "ikke_relevant": "Repoet er uten kode.",
      "parametre": {
        "syklusregel": {"importlinter": "acyclic_siblings", "dependency-cruiser": "no-circular"},
        "ci_kommandoer": {"importlinter": ["lint-imports"], "dependency-cruiser": ["depcruise", "dependency-cruiser"]}
      }
    },
    {
      "id": "RB-23",
      "område": "Design",
      "nivå": "Anbefalt",
      "krav": "Ingen sporede loggfiler eller datadumper i roten.",
      "hvorfor": "Byggestandardens Del 2 regel 3 (Nygard, steady state): en logg i git vokser uten rydding, og data i roten blandes med koden.",
      "måles_slik": "Ingen rotfil har et filnavn som matcher et glob i `mønstre`, eller et glob i `store_mønstre` og er over `stor_fil_byte` byte. Unntatt er rotfiler som står i rot-`AGENTS.md` som kodeuttrykk med nøyaktig filnavnet. `fail` lister filene.",
      "ikke_relevant": "aldri",
      "parametre": {
        "mønstre": ["*.log", "audit_log_*.json"],
        "store_mønstre": ["*.csv"]
      }
    },
    {
      "id": "RB-24",
      "område": "Design",
      "nivå": "Påkrevd",
      "krav": "Sperre-grunnlinje med fitness-sjekk i CI og minst én output-KPI.",
      "hvorfor": "Byggestandardens Del 2 regel 9 (Ford m.fl.): en regel uten maskinsjekk eller navngitt review-punkt er en wikiside. Grunnlinjen gjør at et repo bare kan bli friskere, og output-KPI-en viser at det fortsatt leverer. Repoets CTO strammer grunnlinjen med begrunnelse i PR-en og varsler CEO; slakking krever CEO-sitat med dato (CEO G1 2026-10-29: «Enig her. Ja enig med CTO strammer fritt.»).",
      "måles_slik": "Den sporede fila `fitness/baseline.json` finnes, kan leses som JSON og har `output_kpi` som et objekt med minst én oppføring; og minst én sporet `.github/workflows/*.yml` eller `*.yaml` med `pull_request` inneholder både `fitness-check.py` og `--enforce`. `fail` sier hva som mangler. Kan fila ikke leses fra arbeidstreet, er kravet `unmeasured`. KPI-navnet per repo leses fra repoets `fitness/kpi.json`; kravet sier bare formatet: et JSON-objekt der hver nøkkel er et KPI-navn og verdien er et tall eller et objekt med tallet i `verdi` (`read_kpi` i `scripts/fitness-check.py`).",
      "ikke_relevant": "Repoet er uten kode."
    }
  ]
}
```
