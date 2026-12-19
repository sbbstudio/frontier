"""Lokal HTTP-inngang til ett uttrykkelig valgt prosjekt."""
import argparse
import json
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from pathlib import Path
from urllib.parse import parse_qs

import cases
import frontier_resume
import frontier_routes
import repetition
from frontier_flow import Frontier
from frontier_projects import DEFAULT, workspace
from frontier_sources import read

ASSETS = {"/": ("index.html", "text/html"), "/frontier.js": ("frontier.js", "text/javascript"),
          "/frontier.css": ("frontier.css", "text/css")}


class Handler(BaseHTTPRequestHandler):
    timeout = 8

    def log_message(self, *args):
        # Ikke kopier fritekst fra URL eller overskrifter til terminalen.
        pass

    def _send(self, code, value, mime="application/json"):
        if mime == "application/json":
            value = json.dumps(value, ensure_ascii=False)
        body = value.encode("utf-8")
        self.send_response(code)
        self.send_header("Content-Type", mime + "; charset=utf-8")
        self.send_header("Content-Length", str(len(body)))
        self.send_header("Cache-Control", "no-store")
        self.send_header("X-Content-Type-Options", "nosniff")
        self.send_header("Cross-Origin-Resource-Policy", "same-origin")
        self.send_header("Content-Security-Policy", "default-src 'self'; img-src 'self' data:; object-src 'none'; "
                         "frame-ancestors 'none'; base-uri 'none'; form-action 'none'")
        self.end_headers()
        self.wfile.write(body)

    def _post(self, host):
        """Samme opprinnelse, eksplisitt header og avgrenset JSON. Ingen felter blir filstier."""
        expected = f"http://{host}"
        if self.headers.get_all("Origin") != [expected] or self.headers.get_all("X-Frontier") != ["1"]:
            return self._send(403, {"error": "Åpne Frontier på den lokale adressen i terminalen."})
        if (self.headers.get_content_type() != "application/json" or "Transfer-Encoding" in self.headers
                or len(self.headers.get_all("Content-Length", [])) != 1):
            raise ValueError
        size = int(self.headers["Content-Length"])
        if not 0 < size <= 2048:
            raise ValueError
        body = json.loads(self.rfile.read(size).decode("utf-8"))
        if not isinstance(body, dict) or body.keys() - {"project"} != {"action", "id", "revision"}:
            raise ValueError
        if not isinstance(body["action"], str) or any(v is not None and not isinstance(v, str) for v in body.values()):
            raise ValueError
        if body.get("project", DEFAULT) != self.server.project:
            return self._send(409, {"error": "Prosjektet er endret. Last siden på nytt."})
        self._send(200, Frontier(self.server.project).action(body["action"], body["id"], body["revision"]))

    def _resume(self, query):
        """Visningen får bare en saksreferanse, aldri selve overleveringen."""
        project = self.server.project
        try:
            if len(query) > 512:
                raise ValueError
            fields = parse_qs(query, keep_blank_values=True, strict_parsing=True, max_num_fields=1)
            if fields.keys() != {"request"}:
                raise ValueError
            result = frontier_resume.resume_request(fields["request"][0], project)
        except ValueError:
            return self._send(400, {"project": project, "reason": "Bruk ett uttrykk for valgt prosjekt."})
        except (*frontier_resume.UNREADABLE, OverflowError, RuntimeError, repetition.RepetitionError):
            return self._send(409, {"project": project, "reason": "Kontroller saksgrunnlaget i Frontier."})
        keys = ("project", "reason") if "reason" in result else ("project", "id", "revision")
        return self._send(200, {key: result[key] for key in keys})

    def _get(self):
        if self.path in ASSETS:
            filename, mime = ASSETS[self.path]
            return self._send(200, read(Path("scripts/frontier") / filename), mime)
        path, _, query = self.path.partition("?")
        if path == "/api/resume":
            return self._resume(query)
        if path not in ("/api/state", "/api/routes"):
            return self._send(404, {"error": "Ukjent side."})
        if len(query) > 512:
            raise ValueError
        fields = parse_qs(query, keep_blank_values=True, strict_parsing=True, max_num_fields=1)
        if path == "/api/routes":
            if fields and fields.keys() != {"topics"}:
                raise ValueError
            topics = fields["topics"][0].split(",") if fields else []
            if len(topics) > 8 or any(not t.isascii() or not 1 <= len(t) <= 24 for t in topics):
                raise ValueError
            return self._send(200, frontier_routes.routes(topics))
        if fields and fields.keys() != {"id"}:
            raise ValueError
        self._send(200, Frontier(self.server.project).state(fields.get("id", [None])[0]))

    def _route(self):
        host = f"127.0.0.1:{self.server.server_port}"
        try:
            if self.headers.get_all("Host") != [host]:
                return self._send(403, {"error": "Ukjent lokal adresse."})
            if self.command == "GET":
                return self._get()
            if self.path == "/api/action":
                return self._post(host)
            self._send(404, {"error": "Ukjent handling."})
        except cases.CaseError as error:
            message = "Kan ikke åpne eller endre saken."
            if error.code == "E_GRUNNLAG":
                message = str(error).partition(": ")[2]
            self._send(409, {"error": f"{message} ({error.code})"})
        except (ValueError, RecursionError):
            self._send(400, {"error": "Ugyldig forespørsel eller grunnlag."})
        except (OSError, KeyError, TypeError, IndexError, AttributeError, RuntimeError, repetition.RepetitionError):
            self._send(500, {"error": "Kontroller saksgrunnlaget og filene i repoet."})

    do_GET = do_POST = _route


def main():
    parser = argparse.ArgumentParser(description="Frontier LBS · lokal gjennomgang", allow_abbrev=False)
    parser.add_argument("--port", type=int, default=8765)
    parser.add_argument("--project", action="append", help=f"Lokalt prosjekt (standard {DEFAULT})")
    args = parser.parse_args()
    if args.project and len(args.project) != 1:
        parser.error("Velg ett prosjekt.")
    project = args.project[0] if args.project else DEFAULT
    port = args.port
    if not 1 <= port <= 65535:
        parser.error("Velg en port mellom 1 og 65535.")
    try:
        workspace(project)
        with ThreadingHTTPServer(("127.0.0.1", port), Handler) as server:
            server.project = project
            print(f"Frontier LBS · {project} · http://127.0.0.1:{port}/ · Avslutt med Ctrl+C", flush=True)
            server.serve_forever()
    except KeyboardInterrupt:
        pass
    except (cases.CaseError, RuntimeError):
        parser.error("Ugyldig prosjektnavn eller arbeidsområde.")
    except OSError:
        parser.error("Kunne ikke starte lokalt. Velg en annen port med --port.")


if __name__ == "__main__":
    main()
