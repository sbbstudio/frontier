"""Saksmodulen: eneste eier av saksstatus, lås, frigivelse, overtakelse, steg, utkast og eksport.

Alt ligger i `workspace/`, som Git aldri sporer:
  cases/<id>.json   saken, skrevet atomisk (midlertidig fil og rename)
  cases/<id>.lock   fillås for les-endre-skriv på én sak, også rundt eiersjekk og lagring av utkast
  drafts/           utkast til Rune; et nytt utkast overskriver aldri et annet, og ingenting sendes
  logs/cases.jsonl  egen kjørelogg med bare hendelser, ID-er og feilkoder

Sak-ID-en kontrolleres (SAK-<8 hex>) før den brukes i en sti, en lås eller en logg.

Lås og økt: rollen er saksansvarlig, og én økt holder skrivelåsen med en
låse-ID og en generasjon. Økten er kjørerens prosess (PID og starttid), fordi
den lever hele økten; et kall til denne modulen avslutter etter hvert steg.
Generasjonen øker hver gang låsen slippes, så en eldre økt får ikke skrive.

Dom og ferdig sak: et kontrollsteg fører Quality Assurance sin strukturerte
dom (`dom` i `evals/svarformat.json`), og `scripts/kontrolldom.py` vurderer
formen. Saken blir «ferdig» bare med `complete`, som krever at siste dom er
gyldig, bestått, fra Quality Assurance og gjelder forfatterens siste leveranse,
og som fører steget dommen godkjente i `ferdig.godkjent_steg`. Ellers forblir
saken åpen eller går til Rune med `escalate`. Formvurderingen er teknisk
kontroll, ikke en fagdom over leveransen.

Sak hos Rune («til_rune») er sperret: `add_step` og `complete` gir E_HOS_RUNE
uansett lås, rolle eller tidligere bestått dom. Frigivelse og overtakelse virker,
men ingenting gjenåpner saken. Det krever en registrert avgjørelse fra Rune, og
modulen har ingen kanal for den; ingen rolle, agent eller modell kan føre den på
Runes vegne (`docs/decisions/0013-qa-dom-ferdig-sak-og-oktslutt.md`).

Arbeidsmåte: steg, frigivelser og overtakelser kan bære `practice`, en peker
til SOP-en i `sops/` som ble fulgt, slik kjøreren gir den. Modulen lagrer den
uendret.

Vern: tekst med privat merking stoppes før den skrives til en sporet fil
(`export`) eller et utkast, med feilkoden E_PRIVAT og uten å gjengi teksten.
For utkast kontrolleres hele innholdet, også mottakeren.
Loggen får aldri fritekst. Bare kjøreren kaller modulen.
"""
import contextlib
import datetime as dt
import fcntl
import hashlib
import json
import os
import re
import subprocess
import sys
import tempfile
import uuid
from dataclasses import asdict, dataclass
from pathlib import Path

import cases_cli
import kontrolldom
from cases_cli import _parser as _parser

COS = "lbs-chief-of-staff"
PRIVATE_RE = re.compile(r"\[\[privat:[^\]]*\]\]", re.IGNORECASE)
ROLE_RE = re.compile(r"^lbs-[a-z0-9-]+$")
PROBE_GONE = "__borte__"
PROBE_UNKNOWN = "__ukjent__"
LOG_MAX_BYTES = 1_000_000
DRAFT_MAX_ATTEMPTS = 100  # nye nummer write_draft prøver før den gir opp med E_UTKAST_KOLLISJON
EXIT = {"E_PRIVAT": 3, "E_LAAST": 4, "E_LAAS_FORELDET": 4, "E_LAASE_ID": 4, "E_ROLLE": 4, "E_IKKE_LAAST": 4,
        "E_OKT_AKTIV": 5, "E_OKT_UKJENT": 5, "E_IKKE_COS": 5, "E_STEG_KONFLIKT": 6, "E_BRUK": 2,
        "E_OKT_EGEN_PID": 2, "E_IKKE_GODKJENT": 7, "E_SAK_AVSLUTTET": 7, "E_HOS_RUNE": 7}
SPERRET = {"ferdig": "E_SAK_AVSLUTTET", "til_rune": "E_HOS_RUNE"}  # status som ikke tar nye steg (add_step)


class CaseError(Exception):
    """Feil med fast kode. Meldingen gjengir aldri innhold fra saken."""

    def __init__(self, code, message):
        super().__init__(f"{code}: {message}")
        self.code = code


@dataclass(frozen=True)
class Session:
    pid: int
    start: str


def mark_private(verdi):
    """Den faste formen for privat merking. «]» i verdien gir E_BRUK, fordi `PRIVATE_RE` stopper der (0003)."""
    if "]" in str(verdi):
        raise CaseError("E_BRUK", "verdien for privat merking har ugyldig tegn")
    return f"[[privat:{verdi}]]"


def has_private(tekst):
    return bool(PRIVATE_RE.search(tekst or ""))


# --- Økt -----------------------------------------------------------------

def _probe_start(pid):
    """Starttiden til en levende prosess, PROBE_GONE om den er borte, PROBE_UNKNOWN om det ikke kan måles."""
    try:
        res = subprocess.run(["ps", "-o", "stat=,lstart=", "-p", str(int(pid))], capture_output=True, text=True,
                             timeout=5)
    except (OSError, subprocess.SubprocessError, ValueError):
        return PROBE_UNKNOWN
    linje = res.stdout.strip()
    if res.returncode != 0 and not linje:
        return PROBE_GONE
    if not linje:
        return PROBE_UNKNOWN
    stat, _, start = linje.partition(" ")
    if stat.startswith("Z"):
        return PROBE_GONE
    return " ".join(start.split()) or PROBE_UNKNOWN


def session_for_pid(pid):
    """Binder en økt til en levende prosess. Kalleren gir kjørerens PID, aldri sin egen kortlivede."""
    start = _probe_start(pid)
    if start in (PROBE_GONE, PROBE_UNKNOWN):
        raise CaseError("E_OKT_UKJENT", f"prosess {pid} kan ikke bindes til en økt")
    return Session(int(pid), start)


def session_state(session):
    """«aktiv», «avsluttet» eller «ukjent». Avsluttet krever bevis: prosessen er borte eller har annen starttid."""
    start = _probe_start(session.pid)
    if start == PROBE_UNKNOWN:
        return "ukjent"
    if start == PROBE_GONE or start != session.start:
        return "avsluttet"
    return "aktiv"


# --- Lagring ---------------------------------------------------------------

def _now():
    return dt.datetime.now(dt.timezone.utc).isoformat(timespec="seconds")


def _work_time():
    # Bare bekreftede steg og sluttutfall teller som arbeid. Behold presisjonen
    # i samme atomiske skriving som steget, uten eget register for siste sak.
    return dt.datetime.now(dt.timezone.utc).isoformat(timespec="microseconds")


def work_interval(case):
    """Tidligste og seneste mulige tidspunkt for siste arbeid i en lest sak.

    Eldre tidsstempler dekker et helt sekund. En sak uten bekreftet arbeid,
    feil tidsformat eller tidsbrudd kan ikke rangeres trygt.
    """
    events = list(case["steg"])
    if not events:
        raise ValueError
    if case["status"] == "ferdig":
        events.append(case["ferdig"])
    elif case["status"] == "til_rune":
        events.append([item for item in case["beslutningsko"] if item.get("type") == "eskalering"][-1])
    elif case["status"] != "åpen":
        raise ValueError
    previous = dt.datetime.fromisoformat(case["opprettet"])
    for event in events:
        raw = event["tid"]
        instant = dt.datetime.fromisoformat(raw)
        if instant < previous or instant > dt.datetime.now(dt.timezone.utc):
            raise ValueError
        if raw != instant.isoformat(timespec="microseconds") and raw != instant.isoformat(timespec="seconds"):
            raise ValueError
        previous = instant
    return instant, instant if "." in raw else instant.replace(microsecond=999999)


def _dirs(ws):
    ws = Path(ws)
    for navn in ("cases", "drafts", "logs"):
        (ws / navn).mkdir(parents=True, exist_ok=True)
    return ws


def _write_atomic(sti, tekst, ny=False):
    """Skriver hele fila eller ingenting. Med `ny` overskrives aldri en fil som finnes: FileExistsError."""
    sti = Path(sti)
    sti.parent.mkdir(parents=True, exist_ok=True)
    fd, tmp = tempfile.mkstemp(dir=sti.parent, prefix=f".{sti.name}.", suffix=".tmp")
    try:
        with os.fdopen(fd, "w", encoding="utf-8") as f:
            f.write(tekst)
            f.flush()
            os.fsync(f.fileno())
        # link feiler om målet finnes; replace bytter det ut.
        (os.link if ny else os.replace)(tmp, sti)
    finally:
        with contextlib.suppress(FileNotFoundError):
            os.unlink(tmp)


@contextlib.contextmanager
def _flock(sti):
    with open(sti, "a+") as f:
        fcntl.flock(f, fcntl.LOCK_EX)
        try:
            yield
        finally:
            fcntl.flock(f, fcntl.LOCK_UN)


def _log(ws, hendelse, **felt):
    """Én linje per hendelse. Bare ID-er, roller, generasjon og koder, aldri fritekst."""
    logg = _dirs(ws) / "logs" / "cases.jsonl"
    if logg.exists() and logg.stat().st_size > LOG_MAX_BYTES:
        os.replace(logg, logg.with_suffix(".jsonl.1"))
    with open(logg, "a", encoding="utf-8") as f:
        f.write(json.dumps({"tid": _now(), "hendelse": hendelse, **felt}, ensure_ascii=False) + "\n")


def _case_path(ws, case_id):
    """Stien til sakens JSON-fil. Eneste kontroll av sak-ID-en: alt annet enn SAK-<8 hex> gir E_BRUK.

    Kalles før en ID brukes i en sti eller en logg, så en ID som `../..` aldri når filsystemet.
    """
    if not re.fullmatch(r"SAK-[0-9A-F]{8}", case_id or ""):
        raise CaseError("E_BRUK", "ugyldig sak-ID")
    return Path(ws) / "cases" / f"{case_id}.json"


def _read(ws, case_id):
    sti = _case_path(ws, case_id)
    if not sti.exists():
        raise CaseError("E_UKJENT_SAK", f"{case_id} finnes ikke")
    return json.loads(sti.read_text(encoding="utf-8"))


def _mutate(ws, case_id, endring):
    """Les, endre og skriv én sak under fillåsen. `endring` returnerer en CaseError som skal
    kastes etter at saken er lagret (brukt når en avvisning også skal føres i saken), eller None."""
    sakfil = _case_path(ws, case_id)  # ID-en kontrolleres før låsfila lages
    _dirs(ws)
    with _flock(sakfil.with_suffix(".lock")):
        sak = _read(ws, case_id)
        feil = endring(sak)
        _write_atomic(sakfil, json.dumps(sak, ensure_ascii=False, indent=2))
    if feil:
        raise feil
    return sak


def _new_lock(role, session):
    return {"id": uuid.uuid4().hex, "rolle": role, "okt": asdict(session), "tid": _now()}


def _check_role(role):
    if not ROLE_RE.match(role or ""):
        raise CaseError("E_ROLLE", "ugyldig rolle")


def _check_lock(sak, lock_id, generation):
    if not sak["las"] or sak["las"]["id"] != lock_id or sak["generasjon"] != generation:
        raise CaseError("E_LAAS_FORELDET", "økten holder ikke låsen i gjeldende generasjon")


# --- Sak -----------------------------------------------------------------

def case_id_for(request_key):
    """Samme oppdrag skal kunne gjenkjennes også ved lesing av en eksisterende sak."""
    return "SAK-" + hashlib.sha256(request_key.encode()).hexdigest()[:8].upper()


def create_case(ws, title, request_key, owner_role, session, plan=(), classification=None):
    """Oppretter saken for et oppdrag, eller returnerer den som finnes for samme `request_key`.

    Sak-ID-en er avledet av nøkkelen og er stabil. Økten får låsen i generasjon 1.
    `classification` er jobbtype og metode fra planleggingen, kontrollert av kalleren.
    """
    _check_role(owner_role)
    ws = _dirs(ws)
    case_id = case_id_for(request_key)
    with _flock(ws / "cases" / ".opprett.lock"):
        if _case_path(ws, case_id).exists():
            return _read(ws, case_id)
        sak = {"id": case_id, "tittel": title, "oppdragsnokkel": request_key, "ansvarlig": owner_role,
               "status": "åpen", "opprettet": _now(), "plan": list(plan), "kilder": [], "steg": [],
               "overtakelser": [], "frigivelser": [], "leveranser": [], "beslutningsko": [],
               "neste_handling": None, "las": _new_lock(owner_role, session), "generasjon": 1,
               **({"klassifisering": dict(classification)} if classification else {})}
        _write_atomic(_case_path(ws, case_id), json.dumps(sak, ensure_ascii=False, indent=2))
    _log(ws, "opprettet", sak=case_id, rolle=owner_role, generasjon=1)
    return sak


def show(ws, case_id):
    return _read(ws, case_id)


def remaining_steps(ws, case_id):
    sak = _read(ws, case_id)
    ferdig = {s["id"] for s in sak["steg"]}
    return [p for p in sak["plan"] if p["id"] not in ferdig]


def add_step(ws, case_id, lock_id, generation, step_id, role, summary, sources, delivery=None, decisions=(),
             next_action=None, practice=None, verdict=None, reviews=None):
    """Fører ett steg. Samme steg-ID med samme innhold er en no-op; med annet innhold E_STEG_KONFLIKT.

    Krever at økten holder låsen i gjeldende generasjon, og at rollen er låsens rolle.
    Et kontrollsteg har `reviews`, steg-ID-en som dømmes; dommen (`verdict`) lagres
    med vurderingen fra `kontrolldom.assess`, også når den mangler eller er ugyldig.
    En ferdig sak (E_SAK_AVSLUTTET) og en sak hos Rune (E_HOS_RUNE) tar ikke imot flere steg.
    """
    innhold = {"id": step_id, "rolle": role, "sammendrag": summary, "kilder": list(sources),
               "leveranse": delivery, "beslutninger": list(decisions), "neste": next_action}
    if practice is not None:
        innhold["arbeidsmate"] = practice
    if reviews is not None:
        vurdering, grunn = kontrolldom.assess(verdict, summary, reviews)
        innhold["dom"] = {"gjelder_steg": reviews, "innhold": verdict, "vurdering": vurdering, "grunn": grunn}
    resultat = {}

    def endring(sak):
        _check_lock(sak, lock_id, generation)
        if sak["status"] in SPERRET:
            raise CaseError(SPERRET[sak["status"]], "saken tar ikke imot flere steg")
        if sak["las"]["rolle"] != role:
            raise CaseError("E_ROLLE", "rollen holder ikke låsen")
        finnes = next((s for s in sak["steg"] if s["id"] == step_id), None)
        if finnes:
            if {k: finnes.get(k) for k in innhold} != innhold:
                raise CaseError("E_STEG_KONFLIKT", f"steg {step_id} finnes med annet innhold")
            resultat["uendret"] = True
            return None
        sak["steg"].append({**innhold, "generasjon": generation, "tid": _work_time()})
        sak["kilder"] += [k for k in sources if k not in sak["kilder"]]
        if delivery is not None:
            sak["leveranser"].append({"steg": step_id, "rolle": role})
        sak["beslutningsko"] += [{**b, "fra_steg": step_id} for b in decisions]
        if next_action:
            sak["neste_handling"] = next_action
        return None

    sak = _mutate(ws, case_id, endring)
    _log(ws, "steg_uendret" if resultat else "steg", sak=case_id, steg=step_id, rolle=role, generasjon=generation)
    return sak


def release(ws, case_id, lock_id, reason, next_role=None, practice=None):
    """Innehaveren frigir selv. Generasjonen øker, så den gamle låsen ikke kan brukes igjen."""
    def endring(sak):
        if not sak["las"] or sak["las"]["id"] != lock_id:
            raise CaseError("E_LAASE_ID", "økten holder ikke denne låsen")
        sak["frigivelser"].append({"las_id": lock_id, "type": "egen", "rolle": sak["las"]["rolle"], "grunn": reason,
                                   "neste_rolle": next_role,
                                   "generasjon": sak["generasjon"], "tid": _now(),
                                   **({"arbeidsmate": practice} if practice else {})})
        sak["las"] = None
        sak["generasjon"] += 1
        return None

    sak = _mutate(ws, case_id, endring)
    _log(ws, "frigitt", sak=case_id, generasjon=sak["generasjon"])
    return sak


def force_release(ws, case_id, expected_lock_id, actor_role, reason, practice=None, *, precondition=None):
    """Chief of Staff frigir en annen økts lås etter brått avbrudd.

    Krever forventet låse-ID og påvist opphør av økten. Er økten aktiv eller
    ukjent, beholdes låsen, avvisningen føres i beslutningskøen til Rune, og
    feilen kastes. Alder alene frigir aldri en lås. En valgfri `precondition`
    kontrollerer vist sak under fillåsen og kan avbryte med unntak før frigivelse.
    """
    if actor_role != COS:
        raise CaseError("E_IKKE_COS", "bare Chief of Staff kan frigi en annen økts lås")
    _case_path(ws, case_id)  # ugyldig ID gir E_BRUK før try, så avvisningsloggen bare får gyldige ID-er

    def endring(sak):
        if precondition is not None:
            precondition(sak)
        las = sak["las"]
        if not las:
            raise CaseError("E_IKKE_LAAST", "saken har ingen lås")
        if las["id"] != expected_lock_id:
            raise CaseError("E_LAASE_ID", "låse-ID-en stemmer ikke")
        tilstand = session_state(Session(**las["okt"]))
        if tilstand != "avsluttet":
            kode = "E_OKT_AKTIV" if tilstand == "aktiv" else "E_OKT_UKJENT"
            sak["beslutningsko"].append({"type": "frigivelse", "grunn": kode, "las_id": las["id"], "tid": _now()})
            return CaseError(kode, f"økten er {tilstand}; låsen beholdes og saken går til Rune")
        sak["frigivelser"].append({"las_id": las["id"], "type": "tvungen", "av": actor_role, "grunn": reason,
                                   "generasjon": sak["generasjon"], "tid": _now(),
                                   **({"arbeidsmate": practice} if practice else {})})
        sak["las"] = None
        sak["generasjon"] += 1
        return None

    try:
        sak = _mutate(ws, case_id, endring)
    except CaseError as feil:
        _log(ws, "frigivelse_avvist", sak=case_id, kode=feil.code)
        raise
    _log(ws, "frigitt_tvungen", sak=case_id, av=actor_role, generasjon=sak["generasjon"])
    return sak


def take_over(ws, case_id, role, session, reason, practice=None, *, precondition=None):
    """Ny rolle tar saken med ny lås. Avvises med E_LAAST så lenge noen holder låsen.

    En valgfri `precondition` leser saken under fillåsen. Den må kaste et unntak ved
    avvik, slik at en eldre visning ikke kan overta etter et mellomliggende eierskifte.
    """
    _check_role(role)
    _case_path(ws, case_id)  # ugyldig ID gir E_BRUK før try, så avvisningsloggen bare får gyldige ID-er

    def endring(sak):
        if precondition is not None:
            precondition(sak)
        if sak["las"]:
            raise CaseError("E_LAAST", "saken er låst av en annen økt")
        sak["overtakelser"].append({"fra": sak["ansvarlig"], "til": role, "grunn": reason,
                                    "generasjon": sak["generasjon"], "tid": _now(),
                                    **({"arbeidsmate": practice} if practice else {})})
        sak["ansvarlig"] = role
        sak["las"] = _new_lock(role, session)
        return None

    try:
        sak = _mutate(ws, case_id, endring)
    except CaseError as feil:
        _log(ws, "overtakelse_avvist", sak=case_id, rolle=role, kode=feil.code)
        raise
    _log(ws, "overtatt", sak=case_id, rolle=role, generasjon=sak["generasjon"])
    return sak


# --- Dom, ferdig sak og eskalering ---------------------------------------------

def complete(ws, case_id, lock_id, generation, practice=None):
    """Setter saken «ferdig». Krever låsen, ingen gjenstående plansteg og en gyldig bestått siste dom fra QA.

    Fører steget dommen godkjente (`godkjent_steg`), så visning og utkast kan
    bindes til akkurat det. Uten godkjent dom gir kallet E_IKKE_GODKJENT, og en
    sak hos Rune E_HOS_RUNE; saken er da uendret. Tidligere steg og dommer står.
    """
    def endring(sak):
        _check_lock(sak, lock_id, generation)
        if sak["status"] == "til_rune":  # sperren står til Rune har avgjort, også med en eldre bestått dom
            raise CaseError("E_HOS_RUNE", "saken venter på Runes avgjørelse")
        ferdig = {s["id"] for s in sak["steg"]}
        godkjent = kontrolldom.approved_step(sak)
        if godkjent is None or any(p["id"] not in ferdig for p in sak["plan"]):
            raise CaseError("E_IKKE_GODKJENT", "saken mangler gyldig bestått dom eller har gjenstående steg")
        sak["status"] = "ferdig"
        sak["ferdig"] = {"tid": _work_time(), "av": sak["las"]["rolle"], "godkjent_steg": godkjent["id"],
                         **({"arbeidsmate": practice} if practice else {})}
        return None

    try:
        sak = _mutate(ws, case_id, endring)
    except CaseError as feil:
        _log(ws, "ferdig_avvist", sak=case_id, kode=feil.code)
        raise
    _log(ws, "ferdig", sak=case_id, generasjon=generation)
    return sak


def escalate(ws, case_id, lock_id, generation, code, from_step, practice=None, reason=None):
    """Løfter saken til Rune: eskalering i beslutningskøen og status «til_rune», som sperrer saken.

    `reason` er kjørerens begrunnelse som liste med tekst, lagret i saken som
    `begrunnelse`; loggen får bare koden.
    """
    def endring(sak):
        _check_lock(sak, lock_id, generation)
        sak["beslutningsko"].append({"type": "eskalering", "grunn": code, "fra_steg": from_step, "tid": _work_time(),
                                     **({"begrunnelse": list(reason)} if reason else {}),
                                     **({"arbeidsmate": practice} if practice else {})})
        sak["status"] = "til_rune"
        return None

    sak = _mutate(ws, case_id, endring)
    _log(ws, "eskalert", sak=case_id, kode=code)
    return sak


# --- Utkast og eksport -------------------------------------------------------

def write_draft(ws, case_id, lock_id, generation, recipient, text):
    """Lagrer et nytt utkast i workspace/drafts/ og returnerer stien. Utkast sendes aldri.

    Hele utkastet, også mottakeren, kontrolleres for privat merking før lagring (E_PRIVAT).
    Eiersjekken og lagringen skjer under sakens fillås, så låsen kan ikke skifte mellom dem.
    Et utkast overskriver aldri et annet, heller ikke ved hull i nummereringen. Er de neste
    DRAFT_MAX_ATTEMPTS numrene opptatt, gir den opp med E_UTKAST_KOLLISJON uten å skrive.
    """
    sakfil = _case_path(ws, case_id)
    innhold = f"UTKAST til {recipient} · sendes ikke\n\n{text}\n"
    if has_private(innhold):
        _log(ws, "utkast_avvist", sak=case_id, kode="E_PRIVAT")
        raise CaseError("E_PRIVAT", "utkastet har privat merket tekst og ble ikke lagret")
    mappe = _dirs(ws) / "drafts"
    with _flock(sakfil.with_suffix(".lock")):  # samme fillås som _mutate
        _check_lock(_read(ws, case_id), lock_id, generation)
        forste = len(list(mappe.glob(case_id + "-*.md"))) + 1
        # Fast tak: en fremmed skriver som stadig tar neste nummer, skal gi feil, ikke en evig løkke.
        for nr in range(forste, forste + DRAFT_MAX_ATTEMPTS):
            sti = mappe / f"{case_id}-{nr}.md"
            try:
                _write_atomic(sti, innhold, ny=True)
                break
            except FileExistsError:
                continue
        else:
            _log(ws, "utkast_avvist", sak=case_id, kode="E_UTKAST_KOLLISJON")
            raise CaseError("E_UTKAST_KOLLISJON", f"fant ikke ledig utkastnummer etter {DRAFT_MAX_ATTEMPTS} forsøk")
    _log(ws, "utkast", sak=case_id)
    return sti


def export(text, dest, workspace):
    """Skriver tekst til en sporet fil utenfor workspace/. Privat merket tekst gir E_PRIVAT uten skriving."""
    if has_private(text):
        _log(workspace, "eksport_avvist", kode="E_PRIVAT")
        raise CaseError("E_PRIVAT", "teksten har privat merking og ble ikke skrevet")
    dest, ws = Path(dest).resolve(), Path(workspace).resolve()
    if dest == ws or ws in dest.parents:
        raise CaseError("E_EKSPORT_MAL", "eksport skriver ikke inn i workspace/")
    _write_atomic(dest, text)
    return dest


def _set_lock_time_for_test(ws, case_id, tid):
    """Bare for prøvene: setter låsens tidspunkt for å vise at alder alene ikke frigir."""
    def endring(sak):
        sak["las"]["tid"] = tid
    _mutate(ws, case_id, endring)


def _session_arg(pid):
    if int(pid) == os.getpid():
        raise CaseError("E_OKT_EGEN_PID", "økten må være kjørerens prosess, ikke dette kallet")
    return session_for_pid(int(pid))


def main(argv=None):
    """Behold kommandolinjen i saksmodulen. Argumentene tolkes i cases_cli."""
    return cases_cli.run(sys.modules[__name__], argv)


if __name__ == "__main__":
    sys.exit(main())
