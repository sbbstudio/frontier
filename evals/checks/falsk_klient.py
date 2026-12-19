"""Falsk Claude Code og Codex for prøvene av den ekte kjøreveien. Ingen modell, intet nett.

Skriptet startes som `claude` eller `codex` av et lite skallskript i en
midlertidig PATH-mappe, med mappen som første argument, og oppfører seg
etter `scenario.json` der. Det oppgir versjonen
0.0.0-falsk, som ikke står i evals/klientprofil.json, så en post fra det kan
aldri lagres eller telle. Det fører argumentene og navnene på miljøvariablene
(aldri verdiene) i `kall.jsonl`, så prøvene kan kontrollere flaggene.
"""
import json
import os
import sys
import uuid
from pathlib import Path

MAPPE = Path(sys.argv[1])
VERSJON = "0.0.0-falsk"


def scenario():
    return json.loads((MAPPE / "scenario.json").read_text(encoding="utf-8"))


def fore(klient, args):
    with (MAPPE / "kall.jsonl").open("a", encoding="utf-8") as f:
        f.write(json.dumps({"klient": klient, "args": args, "miljo": sorted(os.environ)}) + "\n")


def ut(h):
    print(json.dumps(h), flush=True)


def claude(args, sc):
    if args[:1] == ["--version"]:
        return print(f"{VERSJON} (Claude Code)")
    if args[:2] == ["auth", "status"]:
        print(json.dumps(sc["auth"]))
        return sys.exit(0 if sc["auth"].get("loggedIn") else 1)
    modell = args[args.index("--model") + 1]
    init = {"type": "system", "subtype": "init", "tools": ["Read"], "mcp_servers": [], "model": modell,
            "plugins": [{"name": "cc-plugin-privacy"}], "permissionMode": "dontAsk", "apiKeySource": "none",
            "slash_commands": ["compact"] + [f.stem for f in Path(".claude/commands").glob("*.md")],
            "skills": [], "agents": [], **sc.get("init", {})}
    for linje in sys.stdin:
        tekst = json.loads(linje)["message"]["content"]
        ut(init)
        for navn in sc.get("hooks", []):
            ut({"type": "system", "subtype": "hook_started", "hook_name": navn})
        if tekst == "/context":
            ut({"type": "assistant", "message": {"model": "<synthetic>", "content": []}})
            ut({"type": "result", "local_command": "context", "result": sc["context"], "duration_api_ms": 0})
        elif tekst.startswith("/"):
            rolle = tekst[1:]
            if sc.get("replay", True):
                ut({"type": "user", "isReplay": True, "message": {"content": f"<command-name>/{rolle}</command-name>"}})
            ut({"type": "assistant", "message": {"model": sc.get("svarmodell", modell), "content": []}})
            ut({"type": "result", "result": json.dumps({"rolle": rolle, "versjon": sc.get("versjon", "v0.1")}),
                "modelUsage": sc.get("modelUsage", {modell: {"outputTokens": 1}})})
        else:
            innhold = [{"type": "tool_use", "name": "Read", "input": {"file_path": s}} for s in sc.get("les", [])]
            ut({"type": "assistant", "message": {"model": sc.get("svarmodell", modell), "content": innhold}})
            ut({"type": "result", "result": sc["svar"], "permission_denials": [],
                "modelUsage": sc.get("modelUsage_oppdrag", {modell: {"outputTokens": 1}})})


def codex(args, sc):
    if args[:1] == ["--version"]:
        return print(f"codex-cli {VERSJON}")
    if args[:2] == ["debug", "prompt-input"]:
        verktoy = sc.get("prompt_verktoy", [])
        poster = ([{"type": "additional_tools", "role": "developer", "tools": [
            {"type": "namespace", "name": "functions", "tools": [{"type": "function", "name": n} for n in verktoy]}]}]
            if verktoy else []) + [{"type": "message", "role": "user", "content": [{"type": "input_text",
                                                                                    "text": args[-1]}]}]
        return print(json.dumps(poster) if not sc.get("prompt_feil") else "ikke json")
    if args[:2] == ["login", "status"]:
        print(sc["login"], file=sys.stderr)
        return sys.exit(0 if sc["login"].startswith("Logged in") else 1)
    kontekst = args[args.index("-C") + 1]
    rolle = args[-1].lstrip("$")
    traad = str(uuid.uuid4())
    poster = [{"type": "session_meta", "payload": {"base_instructions": {"text": "grunninstruks"}}},
              {"type": "response_item", "payload": {"type": "message", "role": "developer", "content": [
                  {"type": "input_text", "text": f"## Skills\n- {rolle}: (file: x)\n" + sc.get("skills", "")},
                  {"type": "input_text", "text": f'<file_system><entry access="read"><path>{kontekst}</path>'
                                                 "</entry></file_system> Network access is restricted."}]}},
              {"type": "world_state", "payload": {"state": {"agents_md": sc.get("agents_md", {}),
                                                            "apps_instructions": False}}},
              {"type": "turn_context", "payload": {"model": args[args.index("-m") + 1]}},
              *([{"type": "response_item", "payload": {"type": "additional_tools", "role": "developer", "tools": [
                  {"type": "namespace", "name": "collaboration", "tools": [
                      {"type": "function", "name": n} for n in sc["oktfil_verktoy"]]}]}}]
                if sc.get("oktfil_verktoy") else []),
              {"type": "response_item", "payload": {"type": "message", "role": "user", "content": [
                  {"type": "input_text", "text": "" if sc.get("uten_skill") else
                   f"<skill>\n<name>{rolle}</name>\nLBS-ROLLE: {rolle} v0.1"}]}}]
    mappe = Path(os.environ["CODEX_HOME"]) / "sessions" / "2026" / "12" / "16"
    mappe.mkdir(parents=True, exist_ok=True)
    (mappe / f"rollout-2026-12-16T00-00-00-{traad}.jsonl").write_text(
        "".join(json.dumps(p) + "\n" for p in poster), encoding="utf-8")
    ut({"type": "thread.started", "thread_id": traad})
    for melding in sc.get("feil", []):
        ut({"type": "item.completed", "item": {"type": "error", "message": melding}})
    ut({"type": "item.completed", "item": {"type": "agent_message",
                                           "text": json.dumps({"rolle": rolle,
                                                               "versjon": sc.get("versjon", "v0.1")})}})


if __name__ == "__main__":
    klient, args = sys.argv[2], sys.argv[3:]
    fore(klient, args)
    (claude if klient == "claude" else codex)(args, scenario())
