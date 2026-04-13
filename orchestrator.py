"""
Orchestrator — receives a task string from the Runner, wires it into the
Agent Loop, and returns the final result.
"""

from __future__ import annotations

from agent_loop import run_agent


def run(task: str) -> str:
    """Orchestrate a single task through the agent loop.

    Parameters
    ----------
    task:
        The natural-language task to execute.

    Returns
    -------
    str
        The final text answer produced by the agent.
    """
    return run_agent(task)
