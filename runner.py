"""
Runner — CLI entry point for the Claude Agent Lab.

Usage examples
--------------
    python runner.py run "What is 42 * 7?"
    python runner.py run "Count the words in: The quick brown fox jumps"
    python runner.py run "Reverse the text: Hello World"
    python runner.py list-tools
"""

from __future__ import annotations

import traceback
from pathlib import Path

import typer
from dotenv import load_dotenv
from rich.console import Console
from rich.panel import Panel
from rich.table import Table

import orchestrator
from tool_registry import TOOLS

# Load .env file if present (ANTHROPIC_API_KEY, etc.)
load_dotenv(dotenv_path=Path(__file__).parent / ".env", override=False)

app = typer.Typer(
    name="littleagent",
    help="Claude Agent Lab — run tasks through an AI agent backed by Claude.",
    add_completion=False,
)
console = Console()


@app.command()
def run(
    task: str = typer.Argument(..., help="The task to execute, e.g. 'What is 2+2?'"),
) -> None:
    """Run a task through the orchestrator → agent loop → Claude API."""
    try:
        result = orchestrator.run(task)
        console.print(
            Panel(result, title="[bold green]Final Answer[/bold green]", expand=False)
        )
    except EnvironmentError as exc:
        console.print(f"[bold red]Configuration error:[/bold red] {exc}")
        raise typer.Exit(code=1)
    except Exception as exc:
        console.print(f"[bold red]Unexpected error:[/bold red] {exc}")
        console.print("[dim]Full traceback:[/dim]")
        console.print(traceback.format_exc())
        console.print(
            "[yellow]Tip:[/yellow] Check your network connection and ensure the "
            "Anthropic API is reachable. Verify your API key is valid."
        )
        raise typer.Exit(code=1)


@app.command("list-tools")
def list_tools() -> None:
    """List all tools registered in the Tool Registry."""
    table = Table(title="Registered Tools", show_lines=True)
    table.add_column("Name", style="cyan", no_wrap=True)
    table.add_column("Description", style="white")
    table.add_column("Required Inputs", style="yellow")

    for tool in TOOLS:
        required = ", ".join(tool["input_schema"].get("required", []))
        table.add_row(tool["name"], tool["description"], required)

    console.print(table)


if __name__ == "__main__":
    app()
