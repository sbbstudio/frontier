"""Gir operatøren ett lesbart JSON-dokument for Chief of Staff uten å starte en klient.

Frontier velger og kontrollerer saken. Oppslaget gir ingen rett til å utføre neste handling.
"""
import argparse
import json
import sys

from frontier_flow import ACTIONS, COS, Frontier, _action
from frontier_index import UNREADABLE
from frontier_projects import DEFAULT, project_id

HEADER = {"version": 1, "access": "read-only", "notice": "Fiktive data · lokal gjennomgang uten modell"}


def _stop(reason):
    return {**HEADER, "reason": reason}


def _handoff(frontier, view, selection):
    """Bruk bare bekreftede felt og teksten fra samme registeroppslag som ga SOP-avtrykket."""
    last = view["steps"][-1]
    upcoming = view["actions"][0]
    pointer = frontier.handoff
    procedure, = [item for item in frontier.roles[COS]["sops"] if item["path"] == pointer["sop"]]
    # Saksfilens fritekstsammendrag kan inneholde opplysninger mottakeren ikke trenger.
    return {
        **HEADER,
        "selection": selection,
        "id": view["id"],
        "revision": view["revision"],
        "goal": view["title"],
        "last": {"id": last["id"], "label": ACTIONS[_action(last)].label,
                 "role": last["role"], "sources": last["sources"]},
        "open": [item for item in view["decisions"] if not item["resolved"]],
        "next": {key: upcoming[key] for key in ("id", "label", "role", "sources")},
        "procedure": {"role": COS, "path": pointer["sop"], "sha256": pointer["sha256"], "text": procedure["text"]},
    }


def _selection(frontier, case_id):
    """Bare fravær av ID gir oppslag på siste sak. Et avvist valg får aldri en reservesak."""
    selection = "explicit" if case_id is not None else "last"
    if case_id is None:
        choice = frontier.state()["resume"]
        if not choice["id"]:
            return _stop(choice["reason"])
        case_id = choice["id"]
    view = frontier.state(case_id)["current"]
    if view["blocked"]:
        return _stop(view["blocked"])
    if view["status"] != "Åpen":
        return _stop(f'Saken har status «{view["status"]}». Velg sak selv.')
    if not view["steps"]:
        return _stop("Saken mangler første bekreftede steg. Velg sak selv.")
    if not view["actions"]:
        return _stop("Neste handling er uklar. Saken kan bare leses.")
    return _handoff(frontier, view, selection)


def resume(case_id=None, project=DEFAULT):
    result = _selection(Frontier(project), case_id)
    if case_id is None and "id" in result:
        # Nytt øyeblikksbilde fanger både endret rangering og endret grunnlag for samme sak.
        fresh = _selection(Frontier(project), None)
        if fresh.get("id") != result["id"] or fresh["revision"] != result["revision"]:
            result = _stop("Siste sak kan ikke lenger bekreftes. Velg sak selv.")
    return {**result, "project": project}


def resume_request(request, project):
    """Godta bare hele uttrykk. Teksten kan bekrefte valgt prosjekt, aldri bytte det."""
    # Bare ytre mellomrom, ett punktum og første bokstav. «frontier» er en egen prosjekt-ID.
    request = request.strip(" ").removesuffix(".")
    if request.startswith(("fortsett ", "continue ")):
        request = request[0].upper() + request[1:]
    named = f"Fortsett med {project}"
    if request not in ("Fortsett der vi slapp", "Fortsett siste prosjekt", "Continue last project", named):
        if project != DEFAULT or request != "Fortsett med Frontier":
            raise ValueError
    return resume(project=project)


class ResumeArguments(argparse.ArgumentParser):
    def error(self, message):
        raise ValueError


def main(args):
    """Stopp med kode 1 uten å skrive argumenter, interne stier eller feil fra saksfilen."""
    project = None
    parser = ResumeArguments(allow_abbrev=False)
    parser.add_argument("--project", action="append")
    parser.add_argument("--request", action="append")
    parser.add_argument("case_id", nargs="?")
    try:
        parsed = parser.parse_args(args)
        if parsed.project and len(parsed.project) != 1:
            raise ValueError
        project = project_id(parsed.project[0] if parsed.project else DEFAULT)
        if parsed.request is None:
            result = resume(parsed.case_id, project)
        else:
            if parsed.case_id is not None or len(parsed.request) != 1:
                raise ValueError
            result = resume_request(parsed.request[0], project)
    except (*UNREADABLE, OverflowError, RuntimeError):
        result = {**_stop("Kontroller prosjekt, saks-ID og grunnlag i Frontier."), "project": project}
    print(json.dumps(result, ensure_ascii=False))
    return int("reason" in result)


if __name__ == "__main__":
    raise SystemExit(main(sys.argv[1:]))
