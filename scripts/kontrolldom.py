"""QA-dommens form: eneste eier av hvordan en strukturert dom fra Quality Assurance leses.

Formatet står i `evals/svarformat.json` (feltet `dom`), og arbeidsmåten i
`sops/kontroll.md`. Modulen avgjør bare om en dom er eksplisitt, entydig og
uten motstrid, om siste dom i en sak godkjenner forfatterens siste
leveranse, og hvilket steg den godkjente (`approved_step`). Bare Quality
Assurance godkjenner: en bestått dom fra en annen rolle står i saken, men
godkjenner ingenting. Den er teknisk kontroll; om dommen er faglig riktig,
avgjør en uavhengig vurderer. Saksmodulen bruker den før en sak kan bli ferdig.
"""
import re

UTFALL = ("bestatt", "ikke_bestatt")
# Eneste rolle som kan godkjenne (spec 0073, mandatet til Quality Assurance). Sluggen står i registeret i AGENTS.md.
QA = "lbs-quality-assurance"
# Ord i sammendraget som sier ikke bestått. Står de ved en bestått dom, er dommen motstridende.
NEGATIV_RE = re.compile(r"\bikke[ _]bestått\b|\bikke[ _]bestatt\b|\bunderkjen", re.IGNORECASE)
POSITIV_RE = re.compile(r"(?<!ikke )(?<!ikke_)\bbestått\b|(?<!ikke )(?<!ikke_)\bbestatt\b", re.IGNORECASE)


def assess(verdict, summary, reviews):
    """Formvurdering av en QA-dom. Returnerer (vurdering, grunn): «bestatt», «ikke_bestatt» eller «ugyldig».

    Ugyldig er en dom som mangler, har ukjent utfall, gjelder et annet steg
    enn `reviews`, har funn uten tekst, kilde eller funnsted, eller motsier seg
    selv: bestått med funn, bestått med «ikke bestått» i sammendraget, eller
    ikke bestått med «bestått» i sammendraget. Bare formen vurderes; om dommen
    er faglig riktig, avgjør en uavhengig vurderer.
    """
    if not isinstance(verdict, dict):
        return "ugyldig", "dom mangler"
    utfall, funn = verdict.get("utfall"), verdict.get("funn")
    if utfall not in UTFALL or not isinstance(funn, list):
        return "ugyldig", "tvetydig dom"
    if verdict.get("gjelder_steg") != reviews:
        return "ugyldig", "dommen gjelder et annet steg"
    for f in funn:
        if not (isinstance(f, dict) and str(f.get("tekst") or "").strip() and str(f.get("funnsted") or "").strip()
                and isinstance(f.get("kilder"), list) and f["kilder"]):
            return "ugyldig", "funn uten tekst, kilde eller funnsted"
    tekst = summary or ""
    if utfall == "bestatt" and (funn or NEGATIV_RE.search(tekst)):
        return "ugyldig", "motstridende dom"
    if utfall == "ikke_bestatt" and (not funn or (POSITIV_RE.search(tekst) and not NEGATIV_RE.search(tekst))):
        return "ugyldig", "motstridende eller tom dom" if funn else "ikke bestått uten funn"
    return utfall, None


def latest(sak):
    """Siste dom i saken og om den godkjenner forfatterens siste leveranse: (dom eller None, godkjent).

    Godkjent krever at siste dom er gyldig og bestått, at den gjelder det siste
    steget forfatterrollen leverte, at kontrollsteget er ført av Quality
    Assurance (`QA`), og at dommeren er en annen rolle enn forfatteren. Ingen
    rolle godkjenner eget arbeid, og ingen annen rolle enn QA godkjenner.
    """
    kontroller = [s for s in sak["steg"] if s.get("dom")]
    if not kontroller:
        return None, False
    kontroll, dom = kontroller[-1], kontroller[-1]["dom"]
    dommet = next((s for s in sak["steg"] if s["id"] == dom["gjelder_steg"]), None)
    if dommet is None:
        return dom, False
    leveranser = [s["id"] for s in sak["steg"] if s["rolle"] == dommet["rolle"] and not s.get("dom")]
    godkjent = (dom["vurdering"] == "bestatt" and kontroll["rolle"] == QA and kontroll["rolle"] != dommet["rolle"]
                and leveranser[-1] == dommet["id"])
    return dom, godkjent


def approved_step(sak):
    """Steget siste dom godkjente, etter `latest`, eller None når saken ikke har en godkjent leveranse.

    Det er bare dette steget som kan bære det saken viser som godkjent. En
    eldre leveranse, også en som ble dømt tidligere, er historikk og brukes
    aldri som reserve.
    """
    dom, godkjent = latest(sak)
    if not godkjent:
        return None
    return next(s for s in sak["steg"] if s["id"] == dom["gjelder_steg"])
