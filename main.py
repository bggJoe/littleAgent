"""
Demo entry point.

Run with:
    export ANTHROPIC_API_KEY=sk-...
    python main.py

Each example task exercises a different path through the agent loop,
demonstrating the full Think → Decide → Execute → Feedback cycle.
"""

from src.agent import AgentLoop


DEMO_TASKS = [
    # Single-tool task
    "What is the weather like in Taipei right now?",

    # Multi-step: search then calculate
    "Search for information about Python, then calculate 2 ** 10 + 42.",

    # File read + note save
    "Read the file 'config.json' and save its model value as a note with key 'active_model'.",

    # Pure reasoning (no tool needed)
    "What is 15 % of 240?  Use the calculator tool to be precise.",
]


def main() -> None:
    agent = AgentLoop(
        model="claude-haiku-4-5",   # fast & cheap; swap for claude-opus-4-5 for richer reasoning
        max_turns=8,
        verbose=True,
    )

    for task in DEMO_TASKS:
        result = agent.run(task)
        # result.steps contains the full structured history for downstream use
        _ = result


if __name__ == "__main__":
    main()
