"""
AgentLoop — the core "Think → Decide → Execute → Feedback" cycle.

Architecture overview (isomorphic to a production tool-calling agent):

  ┌─────────────────────────────────────────────────────────┐
  │                       AgentLoop                         │
  │                                                         │
  │  user task                                              │
  │      │                                                  │
  │      ▼                                                  │
  │  ┌───────────────────────────────────────────────────┐  │
  │  │ 1. THINK   – Claude reasons inside <thought>      │  │
  │  │ 2. DECIDE  – Claude emits <action> JSON           │  │
  │  │ 3. EXECUTE – tools.execute_tool() runs the action │  │
  │  │ 4. FEEDBACK– observation injected as <observation>│  │
  │  └───────────────────────────────────────────────────┘  │
  │      │                                                  │
  │      └─── loop until <final_answer> or max_turns ───►  │
  └─────────────────────────────────────────────────────────┘

In a real agent, step 3 calls external APIs.  Here it calls lightweight
Python functions that return simulated data, so the entire loop runs
offline.  Everything else – the message history, the parsing, the
turn-by-turn conversation – is identical to production usage.
"""

from __future__ import annotations

import json
import re
from dataclasses import dataclass, field
from typing import Optional

import anthropic

from .prompts import SYSTEM_PROMPT
from .tools import execute_tool


# ── data classes ──────────────────────────────────────────────────────────────

@dataclass
class AgentStep:
    """Represents one completed turn in the agent loop."""
    turn: int
    thought: str
    action: Optional[dict]       # None when this is the final-answer turn
    observation: Optional[str]   # None when this is the final-answer turn
    final_answer: Optional[str]  # Non-None only on the last turn


@dataclass
class AgentResult:
    """Full result returned after the loop terminates."""
    task: str
    steps: list[AgentStep] = field(default_factory=list)
    answer: str = ""
    stopped_reason: str = ""     # "final_answer" | "max_turns" | "parse_error"


# ── helpers ───────────────────────────────────────────────────────────────────

_TAG = re.compile(r"<(\w+)>(.*?)</\1>", re.DOTALL)


def _extract_tag(text: str, tag: str) -> Optional[str]:
    """Return the (stripped) content of the first occurrence of <tag>…</tag>."""
    for m in _TAG.finditer(text):
        if m.group(1) == tag:
            return m.group(2).strip()
    return None


def _parse_action(text: str) -> Optional[dict]:
    """Parse the JSON inside <action>…</action>, return None on failure."""
    raw = _extract_tag(text, "action")
    if raw is None:
        return None
    try:
        return json.loads(raw)
    except json.JSONDecodeError:
        return None


def _format_observation(observation: str) -> str:
    return f"<observation>\n{observation}\n</observation>"


# ── main agent class ──────────────────────────────────────────────────────────

class AgentLoop:
    """
    Drives the Think → Decide → Execute → Feedback cycle.

    Parameters
    ----------
    model       : Anthropic model ID (default: claude-haiku-4-5 for speed/cost).
    max_turns   : Hard limit on the number of tool-use turns before stopping.
    verbose     : Print each step to stdout while running.
    """

    def __init__(
        self,
        model: str = "claude-haiku-4-5",
        max_turns: int = 10,
        verbose: bool = True,
    ) -> None:
        self.model = model
        self.max_turns = max_turns
        self.verbose = verbose
        self._client = anthropic.Anthropic()

    # ── public API ────────────────────────────────────────────────────────────

    def run(self, task: str) -> AgentResult:
        """
        Run the agent on *task* and return an AgentResult containing every
        step and the final answer.
        """
        result = AgentResult(task=task)
        messages: list[dict] = [{"role": "user", "content": task}]

        self._print_header(task)

        for turn in range(1, self.max_turns + 1):
            # ── 1 & 2: THINK + DECIDE ────────────────────────────────────────
            raw = self._call_claude(messages)
            thought = _extract_tag(raw, "thought") or ""
            action_dict = _parse_action(raw)
            final_answer = _extract_tag(raw, "final_answer")

            # ── terminal state: final answer ─────────────────────────────────
            if final_answer is not None:
                step = AgentStep(
                    turn=turn,
                    thought=thought,
                    action=None,
                    observation=None,
                    final_answer=final_answer,
                )
                result.steps.append(step)
                result.answer = final_answer
                result.stopped_reason = "final_answer"
                self._print_step(step)
                break

            # ── malformed output ─────────────────────────────────────────────
            if action_dict is None:
                result.stopped_reason = "parse_error"
                self._log("⚠  Could not parse <action> from model output.")
                self._log(f"Raw output:\n{raw}")
                break

            tool_name = action_dict.get("tool", "")
            params = action_dict.get("params", {})

            # ── 3: EXECUTE ───────────────────────────────────────────────────
            observation = execute_tool(tool_name, params)

            step = AgentStep(
                turn=turn,
                thought=thought,
                action=action_dict,
                observation=observation,
                final_answer=None,
            )
            result.steps.append(step)
            self._print_step(step)

            # ── 4: FEEDBACK ──────────────────────────────────────────────────
            # Append the model's full turn + the observation so the next turn
            # has the complete history.
            messages.append({"role": "assistant", "content": raw})
            messages.append({
                "role": "user",
                "content": _format_observation(observation),
            })

        else:
            result.stopped_reason = "max_turns"
            self._log(f"⚠  Reached max_turns ({self.max_turns}) without a final answer.")

        self._print_footer(result)
        return result

    # ── private helpers ───────────────────────────────────────────────────────

    def _call_claude(self, messages: list[dict]) -> str:
        response = self._client.messages.create(
            model=self.model,
            max_tokens=1024,
            system=SYSTEM_PROMPT,
            messages=messages,
        )
        return response.content[0].text

    def _log(self, msg: str) -> None:
        if self.verbose:
            print(msg)

    def _print_header(self, task: str) -> None:
        self._log("\n" + "═" * 60)
        self._log(f"  TASK: {task}")
        self._log("═" * 60)

    def _print_step(self, step: AgentStep) -> None:
        if not self.verbose:
            return
        self._log(f"\n── Turn {step.turn} ──────────────────────────────────────")
        if step.thought:
            self._log(f"[THINK]\n{step.thought}")
        if step.action:
            self._log(f"\n[DECIDE]\n{json.dumps(step.action, indent=2, ensure_ascii=False)}")
        if step.observation:
            self._log(f"\n[EXECUTE → FEEDBACK]\n{step.observation}")
        if step.final_answer:
            self._log(f"\n[FINAL ANSWER]\n{step.final_answer}")

    def _print_footer(self, result: AgentResult) -> None:
        self._log("\n" + "═" * 60)
        self._log(f"  Stopped: {result.stopped_reason}  |  Turns used: {len(result.steps)}")
        self._log("═" * 60 + "\n")
