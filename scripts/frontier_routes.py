"""Foreslår en fordeling fra rollefiler og fiktive kilder. Ingen sak, lås eller klient opprettes."""
import json
import re

import frontier_sources as sources
import registry
from cases import COS, CaseError
from frontier_sources import require
from kontrolldom import QA


def _hint(slug):
    """Les én JSON-linje fra rollefilens metadata. Mandatet og SOP-registeret gjelder fortsatt."""
    text = sources.read(f"agents/{slug}/rolle.md")
    header = text.split("\n---\n", 1)[0]
    line, = re.findall(r"^ruting: (.+)$", header, re.M)
    hint = json.loads(line)
    require(isinstance(hint["oppgave"], str) and 0 < len(hint["oppgave"]) <= 180)
    if slug not in (COS, QA):
        require(re.fullmatch("[a-z]{1,24}", hint["tema"]))
        require(isinstance(hint["valg"], str) and 0 < len(hint["valg"]) <= 60)
        refs = hint["kilder"]
        require(isinstance(refs, list) and 0 < len(refs) <= 12 and len(set(refs)) == len(refs))
        require(all(re.fullmatch("[A-Z][0-9]+", key) for key in refs))
    return hint


def _catalog():
    """Ingen gjetting ved manglende mandat eller flere eiere av samme tema."""
    rows = registry.load_register(sources.ROOT)
    required = {row.slug for row in rows}
    require({COS, QA} <= required and len(required) == len(rows) == 9)
    issues = []
    roles, _ = sources.team(required, issues)
    require(not issues)
    menu, assignments = {}, {}
    for slug, role in roles.items():
        hint = _hint(slug)
        practice = sources.practice(roles, slug, hint["sop"])
        if slug not in (COS, QA):
            topic = hint["tema"]
            # «unknown» er operatørens valg for avklaring hos Rune.
            require(topic != "unknown" and topic not in menu)
            menu[topic] = {"id": topic, "label": hint["valg"]}
        assignments[slug] = {"role": slug, "name": role["name"], "reason": role["mandate"],
                             "sop": practice["sop"], "label": hint["oppgave"],
                             "sources": hint.get("kilder", []), "topic": hint.get("tema")}
    return list(menu.values()), assignments


def _check_sources(refs):
    """Bare oppførte, lesbare eksempler. Returner aldri kildeteksten i planen."""
    catalog = sources.read("examples/README.md")
    invalid = []
    # Bruk samme avtrykkskontroll som saken for kilder den deler med planen.
    sources.examples(invalid)
    require(set(refs).isdisjoint(invalid))
    entries = re.findall(r"^\| ([A-Z][0-9]+) \| `([A-Z][0-9]+-[a-z0-9-]+\.md)` \|", catalog, re.M)
    for key in refs:
        filename, = [name for ref, name in entries if ref == key]
        require(filename.startswith(key + "-") and sources.read("examples/" + filename).startswith("# " + key + " "))


def _plan(assignments, topics):
    # Rekkefølgen følger registeret. Bare planlegging og sluttkontroll ser hele kildeutvalget.
    selected = [item for role, item in assignments.items() if role not in (COS, QA) and item["topic"] in topics]
    refs = list(dict.fromkeys(key for item in selected for key in item["sources"]))
    _check_sources(refs)
    steps = [{**assignments[COS], "sources": refs}, *selected, {**assignments[QA], "sources": refs}]
    return [{key: value for key, value in step.items() if key != "topic"} for step in steps]


def routes(topics):
    """Tom liste viser valgene. Hele forespørselen går til Rune ved tvil, uten å gjengi inndata."""
    result = {"topics": [], "steps": [], "reason": "", "decision": "Rune"}
    try:
        menu, assignments = _catalog()
        result["topics"] = menu
        options = {item["id"] for item in menu}
        if topics == []:
            result["reason"] = "Velg ett eller flere temaer."
        elif (not isinstance(topics, list) or len(topics) > len(options)
              or any(not isinstance(key, str) or key not in options for key in topics)
              or len(set(topics)) != len(topics)):
            result["reason"] = "Rune må avklare oppdraget. Hvilke temaer skal vi ta med?"
        else:
            result["steps"] = _plan(assignments, topics)
    except (CaseError, OSError, RuntimeError, TypeError, KeyError, IndexError, ValueError, AttributeError):
        result["reason"] = "Be Rune avklare mandat, arbeidsmåte eller manglende kilde før fordeling."
    return result
