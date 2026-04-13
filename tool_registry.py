"""
Tool Registry — text-simulated tools available to the Agent.

Each tool is defined as an Anthropic-compatible tool schema plus a
Python handler function.  All tools operate purely on text / in-memory
data so no external services are required.
"""

from __future__ import annotations

import ast
import math
import re
from typing import Any


# ---------------------------------------------------------------------------
# Handler functions
# ---------------------------------------------------------------------------

_MAX_EXPONENT = 1_000  # guard against expressions like 9**9**9
_MAX_AST_DEPTH = 30   # guard against deeply nested expressions
_MAX_EXPR_LEN = 200   # guard against very long expressions


def _check_ast_safety(node: ast.AST, depth: int = 0) -> None:
    """Walk an AST and raise ValueError for any unsafe or overly expensive node.

    Rules:
    * The right-hand side of ``**`` must be a plain numeric constant.
    * That constant must not exceed ``_MAX_EXPONENT``.
    * The AST nesting depth must not exceed ``_MAX_AST_DEPTH``.
    """
    if depth > _MAX_AST_DEPTH:
        raise ValueError(
            f"Expression is too deeply nested (max depth {_MAX_AST_DEPTH})."
        )
    if isinstance(node, ast.BinOp) and isinstance(node.op, ast.Pow):
        right = node.right
        if not isinstance(right, ast.Constant):
            raise ValueError(
                "Exponentiation with a non-constant exponent is not allowed "
                "(e.g. '9**9**9' is forbidden)."
            )
        if isinstance(right.value, (int, float)) and right.value > _MAX_EXPONENT:
            raise ValueError(
                f"Exponent {right.value} exceeds the safety limit of {_MAX_EXPONENT}"
            )
    for child in ast.iter_child_nodes(node):
        _check_ast_safety(child, depth + 1)


def _calculator(expression: str) -> str:
    """Evaluate a safe mathematical expression and return the result."""
    if len(expression) > _MAX_EXPR_LEN:
        return f"Error: expression is too long (max {_MAX_EXPR_LEN} characters)"
    # Allow only numbers, operators, whitespace, dots and parentheses.
    allowed = re.compile(r"^[\d\s\+\-\*/\.\(\)\^%]+$")
    if not allowed.match(expression):
        return f"Error: unsafe expression '{expression}'"
    try:
        # Replace ^ with ** for exponentiation
        expr = expression.replace("^", "**")
        tree = ast.parse(expr, mode="eval")
        _check_ast_safety(tree)
        result = eval(compile(tree, "<expr>", "eval"), {"__builtins__": {}}, {})  # noqa: S307
        return str(result)
    except ValueError as exc:
        return f"Error: {exc}"
    except Exception as exc:
        return f"Error: {exc}"


def _word_count(text: str) -> str:
    """Count the number of words in *text*."""
    words = text.split()
    return str(len(words))


def _reverse_text(text: str) -> str:
    """Reverse the characters in *text*."""
    return text[::-1]


def _to_uppercase(text: str) -> str:
    """Convert *text* to upper-case."""
    return text.upper()


def _to_lowercase(text: str) -> str:
    """Convert *text* to lower-case."""
    return text.lower()


def _text_search(text: str, pattern: str) -> str:
    """Search *pattern* (case-insensitive substring) in *text*.

    Returns a summary of matches found.
    """
    matches = [m.start() for m in re.finditer(re.escape(pattern), text, re.IGNORECASE)]
    if not matches:
        return f"Pattern '{pattern}' not found in the text."
    positions = ", ".join(str(p) for p in matches)
    return f"Found {len(matches)} match(es) at position(s): {positions}"


def _char_count(text: str) -> str:
    """Return the number of characters (including spaces) in *text*."""
    return str(len(text))


def _replace_text(text: str, old: str, new: str) -> str:
    """Replace all occurrences of *old* with *new* in *text*."""
    return text.replace(old, new)


# ---------------------------------------------------------------------------
# Tool schemas (Anthropic tool format)
# ---------------------------------------------------------------------------

TOOLS: list[dict[str, Any]] = [
    {
        "name": "calculator",
        "description": (
            "Evaluate a mathematical expression and return the numeric result. "
            "Supports +, -, *, /, **, % operators and parentheses."
        ),
        "input_schema": {
            "type": "object",
            "properties": {
                "expression": {
                    "type": "string",
                    "description": "The mathematical expression to evaluate, e.g. '2 + 3 * 4'.",
                }
            },
            "required": ["expression"],
        },
    },
    {
        "name": "word_count",
        "description": "Count the number of words in the provided text.",
        "input_schema": {
            "type": "object",
            "properties": {
                "text": {"type": "string", "description": "The text to count words in."}
            },
            "required": ["text"],
        },
    },
    {
        "name": "reverse_text",
        "description": "Reverse all characters in the provided text.",
        "input_schema": {
            "type": "object",
            "properties": {
                "text": {"type": "string", "description": "The text to reverse."}
            },
            "required": ["text"],
        },
    },
    {
        "name": "to_uppercase",
        "description": "Convert all characters of the provided text to upper-case.",
        "input_schema": {
            "type": "object",
            "properties": {
                "text": {"type": "string", "description": "The text to convert."}
            },
            "required": ["text"],
        },
    },
    {
        "name": "to_lowercase",
        "description": "Convert all characters of the provided text to lower-case.",
        "input_schema": {
            "type": "object",
            "properties": {
                "text": {"type": "string", "description": "The text to convert."}
            },
            "required": ["text"],
        },
    },
    {
        "name": "text_search",
        "description": "Search for a substring pattern inside a block of text.",
        "input_schema": {
            "type": "object",
            "properties": {
                "text": {"type": "string", "description": "The text to search within."},
                "pattern": {"type": "string", "description": "The substring to search for."},
            },
            "required": ["text", "pattern"],
        },
    },
    {
        "name": "char_count",
        "description": "Count the total number of characters (including spaces) in the provided text.",
        "input_schema": {
            "type": "object",
            "properties": {
                "text": {"type": "string", "description": "The text to count characters in."}
            },
            "required": ["text"],
        },
    },
    {
        "name": "replace_text",
        "description": "Replace all occurrences of a substring with another string.",
        "input_schema": {
            "type": "object",
            "properties": {
                "text": {"type": "string", "description": "The original text."},
                "old": {"type": "string", "description": "The substring to replace."},
                "new": {"type": "string", "description": "The replacement string."},
            },
            "required": ["text", "old", "new"],
        },
    },
]


# ---------------------------------------------------------------------------
# Dispatch
# ---------------------------------------------------------------------------

_HANDLERS: dict[str, Any] = {
    "calculator": lambda inp: _calculator(inp["expression"]),
    "word_count": lambda inp: _word_count(inp["text"]),
    "reverse_text": lambda inp: _reverse_text(inp["text"]),
    "to_uppercase": lambda inp: _to_uppercase(inp["text"]),
    "to_lowercase": lambda inp: _to_lowercase(inp["text"]),
    "text_search": lambda inp: _text_search(inp["text"], inp["pattern"]),
    "char_count": lambda inp: _char_count(inp["text"]),
    "replace_text": lambda inp: _replace_text(inp["text"], inp["old"], inp["new"]),
}


def execute_tool(name: str, tool_input: dict[str, Any]) -> str:
    """Execute the named tool with *tool_input* and return its text result."""
    handler = _HANDLERS.get(name)
    if handler is None:
        return f"Error: unknown tool '{name}'"
    try:
        return handler(tool_input)
    except Exception as exc:
        return f"Error executing tool '{name}': {exc}"
