"""
Agent Loop — iteratively calls the Claude API, executes tools, and feeds
results back until Claude returns a final answer (stop_reason == "end_turn").
"""

from __future__ import annotations

import os
from typing import Any

import anthropic
from rich.console import Console
from rich.panel import Panel

from tool_registry import TOOLS, execute_tool

console = Console()

MODEL = "claude-sonnet-4-5"
MAX_TOKENS = 4096
MAX_ITERATIONS = 20  # safety limit to prevent infinite loops


def run_agent(task: str) -> str:
    """Run the agent loop for *task* and return the final text answer."""
    api_key = os.environ.get("ANTHROPIC_API_KEY")
    if not api_key:
        raise EnvironmentError(
            "ANTHROPIC_API_KEY is not set. "
            "Add it to your .env file or set it as an environment variable."
        )

    client = anthropic.Anthropic(api_key=api_key)
    messages: list[dict[str, Any]] = [{"role": "user", "content": task}]

    console.print(Panel(f"[bold cyan]Task:[/bold cyan] {task}", expand=False))

    for iteration in range(1, MAX_ITERATIONS + 1):
        console.print(f"\n[bold yellow]── Iteration {iteration} ──[/bold yellow]")

        response = client.messages.create(
            model=MODEL,
            max_tokens=MAX_TOKENS,
            tools=TOOLS,
            messages=messages,
        )

        console.print(
            f"[dim]stop_reason=[/dim][green]{response.stop_reason}[/green]  "
            f"[dim]content blocks=[/dim][green]{len(response.content)}[/green]"
        )

        # Collect assistant message (may contain text and/or tool_use blocks)
        assistant_content: list[dict[str, Any]] = []
        final_text = ""

        for block in response.content:
            if block.type == "text":
                final_text = block.text
                console.print(Panel(block.text, title="[bold]Assistant[/bold]", expand=False))
                assistant_content.append({"type": "text", "text": block.text})

            elif block.type == "tool_use":
                console.print(
                    f"[bold magenta]Tool call:[/bold magenta] "
                    f"[cyan]{block.name}[/cyan]  input={block.input}"
                )
                assistant_content.append(
                    {
                        "type": "tool_use",
                        "id": block.id,
                        "name": block.name,
                        "input": block.input,
                    }
                )

        # Add assistant turn to conversation
        messages.append({"role": "assistant", "content": assistant_content})

        # If Claude is done, return the final answer
        if response.stop_reason == "end_turn":
            console.print("\n[bold green]✓ Agent finished.[/bold green]")
            return final_text

        # Otherwise, execute all tool calls and feed results back
        if response.stop_reason == "tool_use":
            tool_results: list[dict[str, Any]] = []

            for block in response.content:
                if block.type != "tool_use":
                    continue

                result = execute_tool(block.name, block.input)
                console.print(
                    f"[bold magenta]Tool result ({block.name}):[/bold magenta] {result}"
                )
                tool_results.append(
                    {
                        "type": "tool_result",
                        "tool_use_id": block.id,
                        "content": result,
                    }
                )

            messages.append({"role": "user", "content": tool_results})

        else:
            # Unexpected stop reason — stop the loop
            console.print(
                f"[bold red]Unexpected stop_reason '{response.stop_reason}'. Stopping loop.[/bold red]"
            )
            break

    console.print("[bold red]Max iterations reached without a final answer.[/bold red]")
    return final_text
