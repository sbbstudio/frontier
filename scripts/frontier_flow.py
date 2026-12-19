"""Fører ett uttrykkelig valgt steg i overtakelsen. Bare cases endrer saken, låsen og utkastet.

De lokale reglene illustrerer rollenes arbeid. En visning leser bare. Ved en handling
bindes fanens revisjon til hele saken og kildegrunnlaget inne i sakens fillås.
"""
import json
import os
import uuid
from dataclasses import dataclass

import cases
import frontier_sources as sources
import kontrolldom
import repetition
from frontier_index import UNREADABLE, CaseIndex, case_status
from frontier_projects import DEFAULT, workspace
from frontier_sources import ROOT, fingerprint, practice, require

TITLE = "Hvilke systemer overtar jeg, og hva må jeg avklare først?"
COS, QA = cases.COS, kontrolldom.QA
IT, ENGINEER = "lbs-it-operations", "lbs-systems-engineer"
JOB = {"jobbtype": "systemkartlegging", "metode": "kildesammenstilling"}
STALE = "Saken eller grunnlaget har endret seg. Åpne saken på nytt."
BASE = ("M1", "S1", "M2")
INPUT_NAMES = {"previous": "Forrige eieravklaring for Y", "replan": "Om ny plan kreves",
               "map_id": "Kart-ID", "plan": "Siste plan (ID og leveranse)"}


@dataclass(frozen=True)
class Assignment:
    role: str
    sop: str
    label: str
    reason: str
    references: tuple = ()


ACTIONS = {
    "start": Assignment(COS, "planlegging", "Fordel oppdraget",
                        "Hver del av oppdraget må få en ansvarlig rolle og et ferdigkriterium.", BASE),
    "map": Assignment(IT, "utforelse", "Kartlegg systemene",
                      "Sammenhold eierne i referatet og systemlisten. Vis både motstrid og tomme felt.", ("M1", "S1")),
    "clarify": Assignment(IT, "utforelse", "Avklar Y med A1",
                          "Fyll bare hullet som den nye kilden dekker. Behold opprinnelig kart.", ("S1", "A1")),
    "plan": Assignment(ENGINEER, "utforelse", "Lag testplan",
                       "Sett forutsetningen først. Ta med begge systemene én gang og angi stoppvilkår.", ("M2",)),
    "qa": Assignment(QA, "kontroll", "Kontroller planen",
                     "Sammenhold siste plan med avhengigheten og stoppvilkåret. Gi en egen dom.", ("M2",)),
    "draft": Assignment(COS, "kontroll", "Lag utkast til Rune",
                        "Kontroller QA-dommen og rekkefølgen mot kildene. Vis hva Rune må avklare.", BASE),
    "release": Assignment(COS, "overlevering", "Frigi lås",
                          "Frigivelse krever at økten er avsluttet. Åpne saken igjen hvis en annen økt arbeider."),
}
PLAN = [{"id": key, "rolle": step.role, "arbeidsmate": step.sop, "tekst": step.label, "ferdigkriterier": step.reason}
        for key, step in ACTIONS.items() if key in ("start", "map", "plan", "qa")]


def _action(step):
    return step["id"].split("-")[0]


def _choices(history):
    """Et nytt kart avløser alt etter forrige kart, også en eventuell bestått dom."""
    if not history:
        return ["start"]
    last = _action(history[-1])
    if last == "start":
        return ["map"]
    if last == "plan":
        primary = "qa"
    elif last == "qa":
        rounds = 0
        for step in reversed(history):
            if _action(step) == "clarify":
                break
            rounds += _action(step) == "qa"
        primary = "plan" if history[-1]["dom"]["vurdering"] == "ikke_bestatt" and rounds < 2 else "draft"
    else:
        primary = "plan"
    return [primary] if any(_action(s) == "clarify" for s in history) else [primary, "clarify"]


def _references(action, history):
    ids = list(ACTIONS[action].references)
    if action == "draft" and any(_action(s) == "clarify" for s in history):
        ids.append("A1")
    return ids


def _step_id(action, history):
    count = sum(_action(s) == action for s in history)
    return f"{action}-{count + 1}" if count else action


def _decisions(history):
    # Siste opplysning per system gjelder. Tidligere svar blir liggende på sine egne steg.
    by_system = {}
    for step in history:
        for item in step["beslutninger"]:
            by_system[item["system"]] = item
    return list(by_system.values())


def _stop_condition(order):
    return f"Stopp før {order[1]} hvis {order[0]} ikke er klart."


def _plan(order, map_id):
    """Hele leveransen må stemme. Et ekstra felt kan motsi rekkefølgen i M2."""
    require(order, "M2 gir ingen entydig avhengighet.")
    return {"testrekkefolge": order, "kart": map_id, "stopp": _stop_condition(order)}


def _qa(plan, minutes, map_id):
    """QA får siste leveranse og kilde. Et avvik returneres til forfatteren uten å rette planen."""
    findings = []
    delivery = plan["leveranse"] if isinstance(plan.get("leveranse"), dict) else {}
    order = sources.dependency(minutes)
    if not order or delivery.get("testrekkefolge") != order or delivery.get("kart") != map_id:
        findings.append({"tekst": "Planen dekker ikke gjeldende kart og avhengighet.",
                         "kilder": ["M2"], "funnsted": plan["id"]})
    if not order or delivery.get("stopp") != _stop_condition(order):
        findings.append({"tekst": "Stoppvilkåret følger ikke M2.", "kilder": ["M2"], "funnsted": plan["id"]})
    if not findings and delivery != _plan(order, map_id):
        findings.append({"tekst": "Planen har ekstra felt utenfor avtalt leveranse.",
                         "kilder": ["M2"], "funnsted": plan["id"]})
    return {"utfall": "ikke_bestatt" if findings else "bestatt", "gjelder_steg": plan["id"], "funn": findings}


def _approved_order(case, minutes):
    """Chief of Staff kontrollerer selv det godkjente steget mot M2 før visning og utkast."""
    step = kontrolldom.approved_step(case)
    if not step or step["rolle"] != ENGINEER or case["status"] == "til_rune":
        return []
    history = case["steg"]
    if _action(history[-1]) != "qa" or history[-2]["id"] != step["id"]:
        return []
    verdict = history[-1]["dom"]["innhold"]
    if kontrolldom.assess(verdict, history[-1]["sammendrag"], step["id"])[0] != "bestatt":
        return []
    if case["status"] == "ferdig" and case["ferdig"]["godkjent_steg"] != step["id"]:
        return []
    order = sources.dependency(minutes)
    return order if order and step.get("leveranse") == _plan(order, _map_id(history)) else []


def _map_id(history):
    return "clarify" if any(_action(s) == "clarify" for s in history) else "map"


def _inputs(action, history):
    """Rollen får bare feltene steget trenger. Historikken blir hos kjøreren."""
    if action == "clarify":
        return {"previous": _decisions(history)[1], "replan": any(_action(s) == "plan" for s in history)}
    if action == "plan":
        return {"map_id": _map_id(history)}
    if action == "qa":
        plan = {key: history[-1][key] for key in ("id", "leveranse")}
        return {"plan": plan, "map_id": _map_id(history)}
    return {}


def _input_fields(action, history):
    """Bare navn vises. Siste kontroll og frigivelse utføres direkte av kjøreren."""
    if action == "draft":
        return ["Siste plan og QA-dom", "Gjeldende systemkart", "Eieravklaringer"]
    if action == "release":
        return ["Låse-ID", "Øktens prosess og starttid"]
    return [INPUT_NAMES[key] for key in _inputs(action, history)]


def _result(action, inputs, evidence):
    if action == "start":
        return {"summary": "IT Operations kartlegger eierskap. Systems Engineer lager testplanen før QA vurderer den."}
    if action == "map":
        items = sources.ownership(evidence["M1"], evidence["S1"])
        return {"summary": "To kilder er uenige om X. Y mangler eier i systemlisten.",
                "decisions": items, "delivery": {"systemer": items}}
    if action == "clarify":
        item = sources.clarification(inputs["previous"], evidence["A1"])
        note = " Planen må lages på nytt." if inputs["replan"] else ""
        return {"summary": f'{item["reason"]} Konflikten om X står fortsatt åpen.{note}',
                "decisions": [item], "delivery": {"systemer": [item]}}
    if action == "plan":
        delivery = _plan(sources.dependency(evidence["M2"]), inputs["map_id"])
        return {"summary": f'Planen følger oppstartskravet i M2. {delivery["stopp"]}', "delivery": delivery}
    require(action == "qa")
    verdict = _qa(inputs["plan"], evidence["M2"], inputs["map_id"])
    summary = "Bestått. Planen følger M2 og har et stoppvilkår."
    if verdict["funn"]:
        summary = "Ikke bestått. " + verdict["funn"][0]["tekst"]
    return {"summary": summary, "verdict": verdict, "reviews": inputs["plan"]["id"]}


def _manual(reason):
    return {"id": None, "reason": reason}


def _timeline(history, versions):
    """Vis hvilke steg A1 avløser uten å redigere tidligere kart, planer eller dommer."""
    steps = []
    for step in history:
        item = {"id": step["id"], "role": step["rolle"], "summary": step["sammendrag"],
                "sources": step["kilder"], "supersededBy": None, "changeReason": None,
                "sourceVersions": {ref: versions[ref] for ref in step["kilder"] if ref in versions}}
        if _action(step) == "clarify":
            old = [s for s in steps if _action(s) in ("plan", "qa")]
            for earlier in old:
                earlier["supersededBy"] = step["id"]
            reasons = []
            if old:
                names = " og ".join(s["id"] for s in old)
                reasons.append(f"A1 endrer kartet for Y. Steg {names} bygger på det gamle kartet.")
            if any("M2" in s["sources"] for s in steps) and "M2" not in item["sources"]:
                reasons.append("Oppstartskravet i M2 er uendret.")
            if any(d["system"] == "X" and not d["resolved"] for d in _decisions(history)):
                reasons.append("Eieren av X må fortsatt avklares.")
            item["changeReason"] = " ".join(reasons)
        steps.append(item)
    return steps


class Frontier:
    """Ett øyeblikksbilde per forespørsel. Ingen serverøkt eller nettleserlagring trengs for å fortsette."""

    def __init__(self, project=DEFAULT):
        self.project = project
        self.ws = workspace(project)
        self.issues = []
        required = {task.role for task in ACTIONS.values()}
        self.roles, mandates = sources.team(required, self.issues)
        self.documents = sources.examples(self.issues)
        self.legacy = fingerprint([self.roles, self.documents, PLAN])
        self.basis = fingerprint([mandates, {k: self.roles[k] for k in required}, self.documents, PLAN])
        self.classification = {**JOB, "grunnlag": self.basis, "prosjekt": project,
                               "kildeversjoner": sources.versions()}
        try:
            self.handoff = practice(self.roles, COS, "overlevering")
            for task in ACTIONS.values():
                practice(self.roles, task.role, task.sop)
                practice(self.roles, task.role, "overlevering")
        except cases.CaseError:
            self.issues.append("SOP-register")
        self.index = CaseIndex(self.ws, [project, self.basis, self.legacy, self.issues], self._read)

    def _revision(self, case):
        return fingerprint([self.project, case, self.basis])

    def _blocked(self, case):
        """Eldre saker må fortsatt stemme med hele det opprinnelige grunnlaget."""
        if self.issues:
            return "Kan bare leses. Kontroller " + ", ".join(self.issues) + "."
        allowed = [self.classification]
        if self.project == DEFAULT:
            allowed.extend({**JOB, "grunnlag": key} for key in (self.basis, self.legacy))
        if case.get("plan") != PLAN or case.get("klassifisering") not in allowed:
            return "Kilder, mandat eller arbeidsmåte er endret. Saken kan bare leses."
        if case["status"] == "åpen" and case["steg"]:
            next_step = ACTIONS[_choices(case["steg"])[0]]
            expected = {"rolle": next_step.role, "tekst": next_step.label}
            if case.get("neste_handling") != expected or case["steg"][-1].get("neste") != expected:
                return "Neste handling er uklar. Saken kan bare leses."
        return ""

    def _check(self, case, case_id):
        require(case.get("klassifisering", {}).get("prosjekt", DEFAULT) == self.project,
                "Saken hører ikke til valgt prosjekt.")
        require(case["id"] == case_id == cases.case_id_for(case["oppdragsnokkel"]) and case["tittel"] == TITLE)
        blocked = self._blocked(case)
        require(case["ansvarlig"] in self.roles and not cases.has_private(json.dumps(case, ensure_ascii=False)))
        history = []
        used = set()
        for step in case["steg"]:
            action = _action(step)
            require(action in _choices(history) and action != "draft" and step["id"] == _step_id(action, history))
            task = ACTIONS[action]
            require(step["rolle"] == task.role and step["kilder"] == _references(action, history))
            if not blocked:
                require(step["arbeidsmate"] == practice(self.roles, task.role, task.sop))
            used.update(step["kilder"])
            history.append(step)
        require(set(case["kilder"]) == used)
        if not blocked:
            require(_decisions(history) == self._expected_decisions(history))

    def _expected_decisions(self, history):
        if len(history) < 2:
            return []
        items = sources.ownership(self.documents["M1"]["text"], self.documents["S1"]["text"])
        if _map_id(history) == "clarify":
            items[1] = sources.clarification(items[1], self.documents["A1"]["text"])
        return items

    def _read(self, case_id):
        workspace(self.project, case_id)
        case = cases.show(self.ws, case_id)
        self._check(case, case_id)
        return case

    def _order(self, case):
        return _approved_order(case, self.documents["M2"]["text"])

    def _draft_text(self, case):
        order = self._order(case)
        require(order and case["status"] == "ferdig")
        lines = ["Fiktive data · lokal gjennomgang uten modell", "", "Avklar først hvem som eier " + order[0] + "."]
        lines.extend(f'{d["system"]} · {d["reason"]}' for d in _decisions(case["steg"]))
        stop = kontrolldom.approved_step(case)["leveranse"]["stopp"]
        lines.extend(["", f"Test {order[0]} før {order[1]} (M2).", stop])
        return "\n".join(lines)

    def _draft(self, case):
        if case["status"] != "ferdig":
            return None
        path = self.ws / "drafts" / f'{case["id"]}-1.md'
        if not path.exists():
            return None
        text = sources.read(path)
        require(text == f"UTKAST til Rune · sendes ikke\n\n{self._draft_text(case)}\n")
        return text

    def _view(self, case):
        history = case["steg"]
        status = case_status(case)
        blocked = self._blocked(case)
        draft = None if blocked else self._draft(case)
        order = [] if blocked else self._order(case)
        choices = ["draft"] if case["status"] == "ferdig" else _choices(history)
        if case["status"] == "til_rune" or draft:
            choices = []
        if case["las"]:
            choices = ["release"] if cases.session_state(cases.Session(**case["las"]["okt"])) == "avsluttet" else []
        action = "release" if case["las"] else choices[0] if choices else "draft"
        task = ACTIONS[action]
        reason = task.reason
        if case["status"] == "til_rune":
            reason = " ".join(case["beslutningsko"][-1]["begrunnelse"])
        elif draft:
            status = "Utkast klart"
            reason = "Utkastet er lagret lokalt. Rune avgjør det som fortsatt er åpent."
        elif action == "draft" and not order:
            reason = "Siste plan mangler gyldig godkjenning eller bryter M2. Saken må løftes til Rune."
        elif case["status"] == "ferdig":
            status = "Utkast gjenstår"
        if blocked:
            choices, reason, status = [], blocked, "Kun lesing"
        actions = [{"id": "resume" if key == "start" else key, "label": ACTIONS[key].label,
                    "role": ACTIONS[key].role, "sop": f"sops/{ACTIONS[key].sop}.md",
                    "inputFields": _input_fields(key, history),
                    "sources": _references(key, history), "reason": ACTIONS[key].reason} for key in choices]
        if action == "draft" and choices and not order:
            actions = [{**actions[0], "label": "Løft til Rune", "reason": reason}]
        return {"id": case["id"], "title": TITLE, "status": status, "owner": case["ansvarlig"],
                "next": task.role if actions else None, "revision": self._revision(case), "blocked": blocked,
                "steps": _timeline(history, sources.case_versions(case, blocked)),
                "decisions": _decisions(history), "order": order, "draft": draft, "actions": actions,
                "context": {"role": task.role, "sop": f"sops/{task.sop}.md",
                            "sources": _references(action, history), "reason": reason}}

    def _resume(self, entry):
        case = self._read(entry.case_id)
        require(entry.snapshot == fingerprint(case) and entry.status == case_status(case))
        require(cases.work_interval(case) == (entry.start, entry.end))
        if case["status"] != "åpen" or case["las"]:
            return _manual(f"Siste sak har status «{entry.status}». Velg sak selv.")
        blocked = self._blocked(case)
        if blocked:
            return _manual(f"{blocked} Velg sak selv.")
        history = case["steg"]
        last = ACTIONS[_action(history[-1])]
        upcoming = self._view(case)["actions"][0]
        reason = f'Siste steg var «{last.label}». Neste steg er «{upcoming["label"]}».'
        return {"id": case["id"], "reason": reason}

    def state(self, case_id=None):
        # Kun forsiden og sakslisten trenger å lese de øvrige sakene.
        recent, resume = [], _manual("Du har allerede valgt en sak.")
        counts = None
        if case_id is None:
            counts = {"indexed": 0, "read": 0}
            try:
                recent, candidate, reason = self.index.lookup(TITLE, counts)
                resume = self._resume(candidate) if candidate else _manual(reason)
            except UNREADABLE:
                resume = _manual("Siste sak kan ikke bekreftes. Velg sak selv.")
        return {"project": self.project, "team": list(self.roles.values()), "sources": list(self.documents.values()),
                "current": self._view(self._read(case_id)) if case_id is not None else None,
                "recent": recent, "resume": resume, "lookup": counts}

    def action(self, action, case_id, revision):
        """Bare valgene som nettopp ble vist for denne revisjonen, kan ta over saken."""
        require(not self.issues)
        repetition.validate(ROOT, JOB["jobbtype"], JOB["metode"], COS)
        if action == "start":
            require(case_id is None and revision is None, STALE)
            key = uuid.uuid4().hex
            case = cases.create_case(self.ws, TITLE, key, COS, cases.session_for_pid(os.getpid()), plan=PLAN,
                                     classification=self.classification)
            # create_case kan ha funnet en eksisterende sak ved kollisjon i den korte ID-en.
            require(case["oppdragsnokkel"] == key, "Saksnummeret var opptatt. Prøv igjen.")
        else:
            case = self._read(case_id)
            view = self._view(case)
            require(revision == view["revision"], STALE)
            require(action in [item["id"] for item in view["actions"]], "Handlingen er ikke tilgjengelig nå.")

            def guard(stored):
                # Låsen ligger i cases. En annen prosess kan ha rukket et helt steg siden _read.
                fresh = Frontier(self.project)
                require(not fresh._blocked(stored) and fresh._revision(stored) == revision, STALE)

            if action == "release":
                cases.force_release(self.ws, case_id, case["las"]["id"], COS, "Forrige økt er avsluttet.",
                                    practice=self.handoff, precondition=guard)
                return self.state(case_id)
            if action == "resume":
                action = "start"
            task = ACTIONS[action]
            case = cases.take_over(self.ws, case_id, task.role, cases.session_for_pid(os.getpid()), task.label,
                                   practice=self.handoff, precondition=guard)
        self._perform(case, action)
        self.index.refresh(case["id"])
        return self.state(case["id"])

    def _perform(self, case, action):
        task = ACTIONS[action]
        lock = (self.ws, case["id"], case["las"]["id"], case["generasjon"])
        next_role = None
        try:
            trace = practice(self.roles, task.role, task.sop)
            if action == "draft":
                self._finish(case, lock, trace)
                return
            history = case["steg"]
            refs = _references(action, history)
            evidence = {ref: self.documents[ref]["text"] for ref in refs}
            result = _result(action, _inputs(action, history), evidence)
            step_id = _step_id(action, history)
            proposed = {"id": step_id}
            if "verdict" in result:
                assessment, _ = kontrolldom.assess(result["verdict"], result["summary"], result["reviews"])
                proposed["dom"] = {"vurdering": assessment}
            upcoming = ACTIONS[_choices([*history, proposed])[0]]
            next_role = upcoming.role
            cases.add_step(*lock, step_id, task.role, sources=refs, practice=trace,
                           next_action={"rolle": next_role, "tekst": upcoming.label}, **result)
        finally:
            cases.release(self.ws, case["id"], case["las"]["id"], "Øktslutt",
                          next_role=next_role, practice=self.handoff)

    def _finish(self, case, lock, trace):
        """Ingen reserveplan. Feil ved siste kontroll løftes til Rune uten utkast eller gjentakelse."""
        if not self._order(case):
            approved = kontrolldom.approved_step(case)
            reason = "Godkjent plan følger ikke M2 eller mangler gjeldende grunnlag." if approved else (
                "Siste plan har ingen gyldig, bestått QA-dom."
            )
            cases.escalate(*lock, "E_PLAN_UGYLDIG" if approved else "E_QA_IKKE_BESTATT",
                           approved["id"] if approved else case["steg"][-1]["id"], practice=trace, reason=[reason])
            return
        if case["status"] != "ferdig":
            case = cases.complete(*lock, practice=trace)
        # Ved avbrudd etter complete føres kun det som mangler. Registeret teller hver ID én gang.
        repetition.record(self.ws, ROOT, case["id"], JOB["jobbtype"], JOB["metode"], COS)
        if not self._draft(case):
            cases.write_draft(*lock, recipient="Rune", text=self._draft_text(case))
