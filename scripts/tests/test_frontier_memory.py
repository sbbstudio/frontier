"""Funksjonskontroller for Frontier i en egen midlertidig prosjektmappe per prøve."""
import io
import json
import shutil
import subprocess
import sys
import tempfile
import threading
import unittest
from http.client import HTTPConnection
from http.server import ThreadingHTTPServer
from pathlib import Path
from unittest.mock import patch

ROOT = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(ROOT / "scripts"))
import cases  # noqa: E402
import frontier_projects  # noqa: E402
import frontier_resume  # noqa: E402
import frontier_sources  # noqa: E402
from frontier import Handler  # noqa: E402
from frontier_flow import Frontier  # noqa: E402


class FrontierMemory(unittest.TestCase):
    def setUp(self):
        scratch = tempfile.TemporaryDirectory()
        self.addCleanup(scratch.cleanup)
        self.root = Path(scratch.name).resolve()
        self.workspace = self.root / "workspace" / "frontier"
        override = patch.object(frontier_projects, "BASE", self.workspace)
        override.start()
        self.addCleanup(override.stop)

    def step(self, action="start", view=None, project="alpha"):
        before = view or {}
        return Frontier(project).action(action, before.get("id"), before.get("revision"))["current"]

    def test_project_boundaries(self):
        view = self.step()
        self.assertFalse(Frontier("beta").state()["recent"])
        self.assertIsNone(Frontier().state()["resume"]["id"])
        with self.assertRaises(cases.CaseError):
            Frontier("beta").state(view["id"])
        self.assertFalse((self.workspace / "projects/beta").exists())
        original = self.workspace / "projects/alpha" / "cases" / (view["id"] + ".json")
        other = self.workspace / "projects/beta/cases"
        other.mkdir(parents=True)
        shutil.copy(original, other)
        with self.assertRaises(cases.CaseError):
            self.step("map", view, "beta")

    def test_slug_and_symlink(self):
        for slug in ("", ".", "..", "x/y", "A", "-a", "a--b", "x" * 41):
            with self.subTest(slug=slug), self.assertRaises(cases.CaseError):
                Frontier(slug)
        self.step()
        projects = self.workspace / "projects"
        (projects / "beta").symlink_to(projects / "alpha", target_is_directory=True)
        with self.assertRaises(cases.CaseError):
            Frontier("beta")

    def test_legacy_default_without_routing_metadata(self):
        read = frontier_sources.read

        def before_routes(path):
            text = read(path)
            return "".join(line for line in text.splitlines(True) if not line.startswith("ruting: "))

        with patch.object(frontier_sources, "read", before_routes):
            view = self.step(project="frontier-lbs")
        file = self.workspace / "cases" / (view["id"] + ".json")
        case = json.loads(file.read_text())
        del case["klassifisering"]["prosjekt"], case["klassifisering"]["kildeversjoner"]
        file.write_text(json.dumps(case))
        unchanged = self.snapshot()
        current = Frontier().state(view["id"])["current"]
        self.assertFalse(current["blocked"])
        self.assertEqual(current["steps"][0]["sourceVersions"], view["steps"][0]["sourceVersions"])
        self.assertEqual(self.snapshot(), unchanged)
        self.step("map", current, "frontier-lbs")

    def test_changed_source_keeps_historical_versions(self):
        view = self.step()
        read = frontier_sources.read

        def changed(path):
            return read(path) + ("!" if str(path).startswith("examples/M2-") else "")

        with patch.object(frontier_sources, "read", changed):
            current = Frontier("alpha").state(view["id"])["current"]
            self.assertTrue(current["blocked"])
            self.assertFalse(current["actions"])
            self.assertEqual(current["steps"], view["steps"])
            with self.assertRaises(cases.CaseError):
                self.step("map", view)

    def test_http_project_origin_and_routes(self):
        with ThreadingHTTPServer(("127.0.0.1", 0), Handler) as server:
            server.project = "alpha"
            thread = threading.Thread(target=server.serve_forever, daemon=True)
            thread.start()
            try:
                self.check_requests(server.server_port)
            finally:
                server.shutdown()
                thread.join(timeout=3)

    def check_requests(self, port):
        def request(path, data=None, origin=None):
            http = HTTPConnection("127.0.0.1", port, timeout=5)
            try:
                headers = {"X-Frontier": "1", "Content-Type": "application/json"}
                if origin:
                    headers["Origin"] = origin
                http.request("POST" if data else "GET", path, json.dumps(data) if data else None, headers)
                response = http.getresponse()
                return response.status, json.loads(response.read())
            finally:
                http.close()

        self.assertEqual(request("/api/state")[1]["project"], "alpha")
        self.assertEqual(len(request("/api/routes?topics=cost,tender")[1]["steps"]), 4)
        self.assertEqual(request("/api/routes?topics=" + "x" * 25)[0], 400)
        self.assertEqual(request("/api/state?project=beta")[0], 400)
        start = {"action": "start", "project": "alpha", "id": None, "revision": None}
        origin = f"http://127.0.0.1:{port}"
        self.assertEqual(request("/api/action", start)[0], 403)
        self.assertEqual(request("/api/action", {**start, "project": "beta"}, origin)[0], 409)
        self.assertFalse(self.workspace.exists())
        endpoint = "/api/resume?request="
        status, empty = request(endpoint + "Continue+last+project")
        self.assertEqual((status, set(empty)), (200, {"project", "reason"}))
        self.assertFalse(self.workspace.exists())
        status, state = request("/api/action", start, origin)
        self.assertEqual(status, 200)
        before = self.snapshot()
        view = state["current"]
        expected = {"project": "alpha", "id": view["id"], "revision": view["revision"]}
        self.assertEqual(request(endpoint + "Fortsett+med+alpha"), (200, expected))
        for query in ("", "?request=", "?request=Fortsett+med+Frontier", "?request=Fortsett+med+beta",
                      "?request=Fortsett+der+vi+slapp&project=alpha", "?request=Fortsett+der+vi+slapp&request=",
                      "?request=Continue+last+project+and+start", "?request=" + "x" * 513):
            status, body = request("/api/resume" + query)
            self.assertEqual((status, set(body)), (400, {"project", "reason"}))
            self.assertEqual(body["project"], "alpha")
        self.assertEqual(self.snapshot(), before)

    def copy_app(self):
        for folder in ("agents", ".agents", ".claude", "scripts", "examples", "sops"):
            shutil.copytree(ROOT / folder, self.root / folder)
        shutil.copy(ROOT / "AGENTS.md", self.root)

    def test_resume_request(self):
        default = self.step(project="frontier-lbs")
        alpha = self.step()
        frontier = self.step(project="frontier")
        self.copy_app()
        before = self.snapshot()

        def cli(*args, code=0):
            run = subprocess.run([sys.executable, "-B", "scripts/frontier_resume.py", *args],
                                 cwd=self.root, capture_output=True, timeout=15)
            self.assertEqual(run.returncode, code, run.stderr)
            return json.loads(run.stdout)

        self.assertEqual(cli("--request", "Fortsett med Frontier")["id"], default["id"])
        self.assertEqual(cli("--request", "  fortsett med Frontier.  ")["id"], default["id"])
        other = ("--project", "frontier", "--request")
        self.assertEqual(cli(*other, "fortsett med frontier.")["id"], frontier["id"])
        self.assertNotIn("id", cli(*other, "Fortsett med Frontier", code=1))
        self.assertNotIn("id", cli("--request", "fortsett med frontier.", code=1))
        project = ("--project", "alpha")
        original = cli(*project)
        phrases = ("Fortsett med alpha", "Fortsett der vi slapp", "Fortsett siste prosjekt", "Continue last project")
        for phrase in phrases:
            self.assertEqual(cli(*project, "--request", phrase), original)
        for args in ([""], ["fortsett med alpha.."], ["Fortsett med alpha\n"], ["\rFortsett med alpha"],
                     ["Fortsett med beta"], ["Fortsett med alpha og start"],
                     ["Fortsett der vi slapp", alpha["id"]], ["Fortsett med alpha", "--request", "Fortsett med alpha"]):
            stop = cli(*project, "--request", *args, code=1)
            self.assertEqual(set(stop), {"project", "reason", "version", "access", "notice"})
        self.assertEqual(cli(*project, alpha["id"])["selection"], "explicit")
        self.assertEqual(self.snapshot(), before)

    def test_resume_changed_during_read(self):
        for change in ("ny", "lik-tid", "revisjon"):
            with self.subTest(change=change):
                self.check_changed_selection(change)

    def check_changed_selection(self, project):
        # Sett inn en samtidig endring etter første ferdige dokument, uten venting eller trådkappløp.
        original = frontier_resume._handoff
        view = self.step(project=project)
        changed = False

        def handoff(*args):
            nonlocal changed
            result = original(*args)
            if not changed:
                changed = True
                if project == "revisjon":
                    self.step("map", view, project)
                elif project == "lik-tid":
                    now = cases._now()
                    with (patch.object(cases, "_now", return_value=now),
                          patch.object(cases, "_work_time", return_value=now)):
                        self.step(project=project)
                        self.step(project=project)
                else:
                    self.step(project=project)
            return result

        output = io.StringIO()
        with patch.object(frontier_resume, "_handoff", handoff), patch("sys.stdout", output):
            code = frontier_resume.main(["--project", project, "--request", "Fortsett der vi slapp"])
        self.assertTrue(changed)
        self.assertEqual(code, 1)
        self.assertEqual(set(json.loads(output.getvalue())), {"project", "reason", "version", "access", "notice"})
        choice = Frontier(project).state()["resume"]["id"]
        if project == "lik-tid":
            self.assertIsNone(choice)
        elif project == "ny":
            self.assertNotEqual(choice, view["id"])
        else:
            self.assertEqual(choice, view["id"])

    def test_cold_resume_is_read_only(self):
        view = self.step("map", self.step())
        self.copy_app()
        command = [sys.executable, "-B", "scripts/frontier_resume.py", "--project"]
        before = self.snapshot()
        for slug, code in (("alpha", 0), ("beta", 1)):
            result = subprocess.run([*command, slug], cwd=self.root, capture_output=True, timeout=15)
            self.assertEqual(result.returncode, code, result.stderr)
            data = json.loads(result.stdout)
            self.assertEqual(data["project"], slug)
            if slug == "alpha":
                self.assertEqual(data["revision"], view["revision"])
                self.assertEqual(data["last"]["id"], "map")
            else:
                self.assertNotIn("id", data)
        self.assertEqual(self.snapshot(), before)

    def snapshot(self):
        return {p: p.stat().st_mtime_ns for p in self.workspace.rglob("*")}

    def test_index_and_direct_fallback(self):
        first = self.step()
        latest = self.step()
        project = Frontier("alpha")
        (project.ws / "cases" / (first["id"] + ".json")).touch()
        state = project.state()
        self.assertEqual(state["lookup"], {"indexed": 1, "read": 1})
        self.assertEqual(state["resume"]["id"], latest["id"])
        index = project.index.path
        index.write_bytes(b"skadet")
        self.assertEqual(project.state()["lookup"]["read"], 2)
        self.assertEqual(index.read_bytes(), b"skadet")
        index.unlink()
        self.assertEqual(project.state()["resume"]["id"], latest["id"])
        self.assertFalse(index.exists())
        self.step("map", latest)
        self.assertEqual(Frontier("alpha").state()["lookup"]["indexed"], 2)

    def test_stale_tab(self):
        first = self.step()
        current = self.step("map", first)
        with self.assertRaises(cases.CaseError):
            self.step("map", first)
        self.assertEqual(Frontier("alpha").state(first["id"])["current"]["revision"], current["revision"])

    def test_extra_instruction_in_plan_invalidates_approval(self):
        for after_qa in (False, True):
            with self.subTest(after_qa=after_qa):
                view = self.step("plan", self.step("map", self.step()))
                if after_qa:
                    view = self.step("qa", view)
                    self.assertEqual(view["order"], ["X", "Y"])
                project = Frontier("alpha")
                file = project.ws / "cases" / (view["id"] + ".json")
                case = json.loads(file.read_text())
                plan = next(step for step in case["steg"] if step["id"] == "plan")
                plan["leveranse"]["instruks"] = "Test Y først"
                file.write_text(json.dumps(case))
                current = project.state(view["id"])["current"]
                self.assertFalse(current["order"])
                if after_qa:
                    self.assertEqual(current["actions"][0]["label"], "Løft til Rune")
                    self.assertIsNone(self.step("draft", current)["draft"])
                    self.assertEqual(json.loads(file.read_text())["status"], "til_rune")
                else:
                    reviewed = self.step("qa", current)
                    self.assertEqual(reviewed["actions"][0]["id"], "plan")

    def test_new_source_requires_new_qa(self):
        self.step()  # Eldre åpen sak må aldri bli reserve etter ferdig utkast.
        old = self.step("qa", self.step("plan", self.step("map", self.step())))
        self.assertEqual(old["order"], ["X", "Y"])
        updated = self.step("clarify", old)
        self.assertFalse(updated["order"])
        self.assertEqual([d["resolved"] for d in updated["decisions"]], [False, True])
        self.assertEqual(updated["steps"][-2]["supersededBy"], "clarify")
        self.assertIn("M2", updated["steps"][-1]["changeReason"])
        self.assertEqual(len(updated["steps"][-1]["sourceVersions"]["A1"]), 64)
        plan = self.step("plan", updated)
        with self.assertRaises(cases.CaseError):
            self.step("draft", plan)
        done = self.step("draft", self.step("qa", plan))
        self.assertIn("Iben", done["draft"])
        self.assertIsNone(Frontier("alpha").state()["resume"]["id"])


if __name__ == "__main__":
    unittest.main()
