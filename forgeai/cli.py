"""Command line: forgeai doctor | build | chat | regress"""

from __future__ import annotations

import argparse
import json
import sys
from pathlib import Path

from forgeai.config import load_config


def _llm(args):
    from forgeai.llm import LLM

    overrides = {}
    if getattr(args, "budget_tokens", None):
        overrides.setdefault("budget", {})["max_total_tokens"] = args.budget_tokens
    if getattr(args, "budget_seconds", None):
        overrides.setdefault("budget", {})["max_seconds"] = args.budget_seconds
    if getattr(args, "no_cache", False):
        overrides["cache"] = False
    return LLM(load_config(getattr(args, "config", None), overrides))


def cmd_doctor(args) -> int:
    from forgeai.llm import LLMError, detect_backend

    name, why = detect_backend()
    print(f"backend: {name} - {why}")
    if name == "none":
        return 1
    try:
        llm = _llm(args)
        worker, judge = llm.model_for("worker")[0], llm.model_for("judge")[0]
        print(f"worker model: {worker}\njudge model:  {judge}")
        for role in ("worker", "judge"):
            out = llm.complete_json("Reply with JSON only.", 'Return {"ok": true}', schema={"type": "object", "required": ["ok"]}, stage="doctor", role=role, max_tokens=500)
            print(f"{role} round-trip: {'OK' if out.get('ok') else out}")
    except LLMError as e:
        print(f"FAILED: {e}")
        return 1
    return 0


def cmd_build(args) -> int:
    from forgeai.pipeline import build

    brief = Path(args.brief).read_text(encoding="utf-8") if Path(args.brief).is_file() else args.brief
    answers = json.loads(Path(args.answers).read_text(encoding="utf-8")) if args.answers else None

    def ask(question: str, default: str) -> str:
        print(f"\nQ: {question}\n   (Enter = default: {default})")
        return input("A: ")

    llm = _llm(args)
    build(brief, args.docs, args.out, llm, unattended=args.unattended, ask=ask, preset_answers=answers)
    return 0


def cmd_chat(args) -> int:
    from forgeai.runner import Agent, chat_loop

    llm = _llm(args)
    agent = Agent.load(args.run, llm)
    if args.question:
        res = agent.ask(args.question, stage="chat", enforce_budget=False)
        print(json.dumps({k: v for k, v in res.items() if k != "context"}, indent=2, ensure_ascii=False))
        return 0
    chat_loop(agent)
    return 0


def cmd_regress(args) -> int:
    from forgeai.pipeline import regress

    regress(args.old_run, args.docs, args.out, _llm(args))
    return 0


def main(argv: list[str] | None = None) -> int:
    if hasattr(sys.stdout, "reconfigure"):
        sys.stdout.reconfigure(encoding="utf-8", errors="replace")
    p = argparse.ArgumentParser(prog="forgeai", description="ForgeAI - the agent that builds agents")
    p.add_argument("--config", help="path to config.yaml")
    sub = p.add_subparsers(dest="cmd", required=True)

    d = sub.add_parser("doctor", help="check the LLM backend and models")
    d.set_defaults(fn=cmd_doctor)

    b = sub.add_parser("build", help="build, test and optimise an agent from a brief + document folder")
    b.add_argument("--brief", required=True, help="brief text or path to a .txt file")
    b.add_argument("--docs", required=True, help="document folder")
    b.add_argument("--out", required=True, help="run directory for all artifacts")
    b.add_argument("--unattended", action="store_true", help="no questions/checkpoint: use defaults and record them as assumptions")
    b.add_argument("--answers", help="JSON list of answers to the clarifying questions (non-interactive)")
    b.add_argument("--budget-tokens", type=int)
    b.add_argument("--budget-seconds", type=int)
    b.add_argument("--no-cache", action="store_true")
    b.set_defaults(fn=cmd_build)

    c = sub.add_parser("chat", help="chat with any produced agent (run dir or agent_definition.json)")
    c.add_argument("run")
    c.add_argument("-q", "--question", help="ask one question and print the full JSON response")
    c.set_defaults(fn=cmd_chat)

    r = sub.add_parser("regress", help="documents changed: rebuild and re-run the old eval set")
    r.add_argument("--old-run", required=True)
    r.add_argument("--docs", required=True)
    r.add_argument("--out", required=True)
    r.add_argument("--budget-tokens", type=int)
    r.set_defaults(fn=cmd_regress)

    args = p.parse_args(argv)
    return args.fn(args)


if __name__ == "__main__":
    raise SystemExit(main())
