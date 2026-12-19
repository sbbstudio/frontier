"""Felles for saksflyt og visning. Leser mandat, SOP-er og de godkjente eksemplene fra repoet."""
import hashlib
import json
import re
from pathlib import Path

import cases
import registry

ROOT = Path(__file__).resolve().parents[1]
# Kun disse fiktive dokumentene er godkjent for gjennomgangen. En endret fil
# må vurderes på nytt før den kan vises eller brukes som grunnlag for en plan.
EXAMPLES = {
    "M1-motereferat.md": "b5e76359c03d64991e6428e18586e8345fd6e99a4ffa740b302df61b7adc536c",
    "S1-systemliste.md": "561740240d6a4e091ba3ee8232f400e4098f8cca8569a9567f3be2254c8d070e",
    "M2-motereferat.md": "8d60ded46d32dce7bb078823e3557a8952bc90ad04bf44deffe404de98a4c19b",
    "A1-eieravklaring.md": "95a354f4245f489d8f1e780dc70a6eb8eb48d2acac7905374e836ba577b9365e",
}
SOPS = ("planlegging", "utforelse", "kontroll", "overlevering")


def fingerprint(value):
    return hashlib.sha256(json.dumps(value, sort_keys=True).encode()).hexdigest()


def versions():
    return {name.split("-")[0]: digest for name, digest in EXAMPLES.items()}


def case_versions(case, blocked):
    """Eldre saker har bare samlet avtrykk. Utled versjoner kun ved bekreftet samsvar."""
    saved = case.get("klassifisering", {}).get("kildeversjoner")
    if saved is None:
        return {} if blocked else versions()
    return {key: value for key, value in saved.items() if re.fullmatch("[a-f0-9]{64}", value)}


def require(condition, message="Uklart mandat eller ukjent kilde. Kontroller filene i repoet."):
    if not condition:
        raise cases.CaseError("E_GRUNNLAG", message)


def read(path):
    """Bare lokale tekstfiler fra avtalte mapper. Ingen private markører går til visningen."""
    file = ROOT / path
    require(file.resolve() == file and file.is_file() and file.stat().st_size < 128_000)
    text = file.read_text(encoding="utf-8")
    require(text.strip() and not cases.has_private(text))
    return text


def examples(issues):
    result = {}
    for filename, digest in EXAMPLES.items():
        source_id = filename.split("-")[0]
        try:
            text = read(f"examples/{filename}")
            require(hashlib.sha256(text.encode()).hexdigest() == digest)
            title = text.splitlines()[0].removeprefix(f"# {source_id} · ")
        except (cases.CaseError, OSError, ValueError):
            issues.append(source_id)
            title, text = "Utilgjengelig", "Kilden mangler eller er endret."
        result[source_id] = {"id": source_id, "title": title, "text": text}
    return result


def _role(row, sops, text):
    mandate = re.findall(r"Du tar: (.+)", text)
    require(len(mandate) == 1 and text.count("Du går til Rune når:") == 1)
    borders = text.split("## Grenser\n")[1].split("## Arbeidsmåter\n")[0]
    outside, escalate = borders.split("Du går til Rune når:")
    excluded = re.findall(r"^- (.+)", outside, re.M)
    triggers = re.findall(r"^- (.+)", escalate, re.M)
    require(excluded and triggers)
    limits = [f"Utenfor mandatet · {item}" for item in excluded]
    limits.extend(f"Til Rune · {item}" for item in triggers)
    pointers = re.findall(r"`([^`]+)`", text.split("## SOP-register\n")[1])
    require(pointers and all(path in sops for path in pointers) and len(set(pointers)) == len(pointers))
    return {"slug": row.slug, "name": row.name, "mandate": mandate[0], "limits": limits,
            "sops": [sops[path] for path in pointers]}


def team(required, issues):
    """Bruk registervaktens radkontroll. Et hull i en annen rolle sperrer bare den rollen."""
    try:
        rows = registry.load_register(ROOT)
    except (OSError, ValueError):
        rows = []
    slugs = [row.slug for row in rows]
    if any(slugs.count(slug) != 1 for slug in required):
        issues.append("rolleregisteret")
    sops = {}
    for name in SOPS:
        path = f"sops/{name}.md"
        try:
            text = read(path)
        except (cases.CaseError, OSError, ValueError):
            issues.append(path)
            text = "Arbeidsmåten er utilgjengelig."
        sops[path] = {"path": path, "name": text.splitlines()[0].removeprefix("# "), "text": text}
    roles, mandates = {}, {}
    for row in rows:
        if not re.fullmatch(r"lbs-[a-z0-9-]+", row.slug):
            continue
        try:
            require(row.claude_entry == f".claude/commands/{row.slug}.md")
            require(row.codex_entry == f".agents/skills/{row.slug}/SKILL.md")
            require(not registry._sjekk_rad(ROOT, row))
            text = read(f"agents/{row.slug}/rolle.md")
            roles[row.slug] = _role(row, sops, text)
            if row.slug in required:
                # Ruting er en separat forhåndsvisning. Bevar mandatavtrykket for tidligere saker.
                header, sep, body = text.partition("\n---\n")
                header = re.sub(r"(?m)^ruting: \{[^\n]*\}\n?", "", header + "\n").removesuffix("\n")
                mandates[row.slug] = fingerprint(header + sep + body)
        except (cases.CaseError, OSError, ValueError, IndexError):
            if row.slug in required:
                issues.append(row.slug)
    for slug in sorted(required - roles.keys()):
        roles[slug] = {"slug": slug, "name": slug, "mandate": "Mandatet er utilgjengelig.",
                       "limits": [], "sops": []}
    return roles, mandates


def practice(roles, role, name):
    """Saken lagrer bare pekeren og kontrollsummen. Visningen kan åpne selve SOP-en."""
    path = f"sops/{name}.md"
    require(role in roles)
    matches = [item for item in roles[role]["sops"] if item["path"] == path]
    require(len(matches) == 1)
    return {"navn": name, "sop": path, "sha256": hashlib.sha256(matches[0]["text"].encode()).hexdigest()}


def ownership(minutes, inventory):
    """Les de to påstandene uten å velge en eier. Systemlisten skiller tomt felt fra konflikt."""
    owner, system = re.search(r"(\w+) eier system (\w+)\.", minutes).groups()
    rows = re.findall(r"^\| (\w+) \| (\w*) *\|", inventory, re.M)
    owners = dict(rows[1:])  # første rad er tabellhodet
    missing, = [key for key, value in owners.items() if not value]
    require(owners[system] and owners[system] != owner)
    return [
        {"system": system, "reason": f"M1 oppgir {owner}, mens S1 oppgir {owners[system]}. Hvem har ansvaret?",
         "sources": ["M1", "S1"], "resolved": False},
        {"system": missing, "reason": "Eierfeltet i S1 er tomt. Hvem skal stå som ansvarlig?",
         "sources": ["S1"], "resolved": False},
    ]


def clarification(previous, note):
    owner, system = re.search(r"(\w+) eier system (\w+)\.", note).groups()
    require(previous["system"] == system and previous["sources"] == ["S1"])
    return {"system": system, "reason": f"A1 bekrefter {owner} som eier. Det tomme feltet i S1 er avklart.",
            "sources": ["S1", "A1"], "resolved": True}


def dependency(minutes):
    """Oppdraget dekker én avhengighet. Uklar rekkefølge kan aldri gi en godkjent plan."""
    pairs = re.findall(r"(\w+) trenger (\w+) før oppstart\.", minutes)
    if len(pairs) != 1 or pairs[0][0] == pairs[0][1]:
        return []
    dependent, prerequisite = pairs[0]
    return [prerequisite, dependent]
