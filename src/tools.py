"""
Virtual tool registry.

Every tool is a plain Python function that returns a simulated result.
In a production agent these would be real API calls; here they return
canned / computed data so the demo works without external services.

The agent loop (agent.py) passes the parsed action from Claude's output
to `execute_tool`, which dispatches to the right function and returns
an observation string.
"""

import ast
import math
import operator
import re
from typing import Union


# ── safe math evaluator (no eval / exec) ─────────────────────────────────────

_SAFE_OPS = {
    ast.Add:  operator.add,
    ast.Sub:  operator.sub,
    ast.Mult: operator.mul,
    ast.Div:  operator.truediv,
    ast.Pow:  operator.pow,
    ast.Mod:  operator.mod,
    ast.FloorDiv: operator.floordiv,
    ast.USub: operator.neg,
    ast.UAdd: operator.pos,
}

_SAFE_FUNCS = {
    name: getattr(math, name)
    for name in dir(math)
    if not name.startswith("_")
}
_SAFE_FUNCS.update({"abs": abs, "round": round})

_MAX_EXPR_LEN = 200  # guard against absurdly large inputs


def _eval_node(node: ast.AST) -> Union[int, float]:
    """Recursively evaluate a safe arithmetic AST node."""
    if isinstance(node, ast.Expression):
        return _eval_node(node.body)
    if isinstance(node, ast.Constant):
        if isinstance(node.value, (int, float)):
            return node.value
        raise ValueError(f"Unsupported constant type: {type(node.value)}")
    if isinstance(node, ast.BinOp):
        op_fn = _SAFE_OPS.get(type(node.op))
        if op_fn is None:
            raise ValueError(f"Unsupported operator: {node.op}")
        return op_fn(_eval_node(node.left), _eval_node(node.right))
    if isinstance(node, ast.UnaryOp):
        op_fn = _SAFE_OPS.get(type(node.op))
        if op_fn is None:
            raise ValueError(f"Unsupported unary operator: {node.op}")
        return op_fn(_eval_node(node.operand))
    if isinstance(node, ast.Call):
        if not isinstance(node.func, ast.Name):
            raise ValueError("Only simple function calls are allowed.")
        fn = _SAFE_FUNCS.get(node.func.id)
        if fn is None:
            raise ValueError(f"Unknown function: {node.func.id}")
        args = [_eval_node(a) for a in node.args]
        return fn(*args)
    if isinstance(node, ast.Name):
        val = _SAFE_FUNCS.get(node.id)
        if val is not None and isinstance(val, (int, float)):
            return val
        # math constants (e.g. math.pi, math.e) are floats
        const = getattr(math, node.id, None)
        if isinstance(const, (int, float)):
            return const
        raise ValueError(f"Unknown name: {node.id}")
    raise ValueError(f"Unsupported AST node: {type(node)}")


def _safe_eval(expression: str) -> Union[int, float]:
    if len(expression) > _MAX_EXPR_LEN:
        raise ValueError(f"Expression too long (max {_MAX_EXPR_LEN} characters).")
    tree = ast.parse(expression, mode="eval")
    return _eval_node(tree)


# ── individual tool implementations ──────────────────────────────────────────

def search_web(query: str) -> str:
    """Simulate a web search."""
    db = {
        "python": (
            "Python is a high-level, interpreted programming language known for "
            "its clear syntax and readability.  It was created by Guido van Rossum "
            "and first released in 1991.  Python supports multiple programming "
            "paradigms and has a large standard library."
        ),
        "taiwan": (
            "Taiwan (officially the Republic of China) is an island in East Asia. "
            "Its capital is Taipei.  The population is ~23 million.  Taiwan is a "
            "leading producer of semiconductors."
        ),
        "agent": (
            "An AI agent is a system that perceives its environment, reasons about "
            "goals, selects actions, executes them, and learns from feedback.  "
            "Common architectures include ReAct, Plan-and-Execute, and AutoGPT."
        ),
        "claude": (
            "Claude is an AI assistant made by Anthropic.  It is designed to be "
            "helpful, harmless, and honest.  Claude supports long context windows "
            "and structured tool-use workflows."
        ),
    }
    query_lower = query.lower()
    for keyword, snippet in db.items():
        if keyword in query_lower:
            return f"Search results for '{query}':\n• {snippet}"
    return (
        f"Search results for '{query}':\n"
        "• No highly relevant articles found. "
        "Try a more specific query."
    )


def calculator(expression: str) -> str:
    """Evaluate a safe arithmetic expression using an AST-based evaluator."""
    try:
        result = _safe_eval(expression.strip())
        return f"Result of `{expression}` = {result}"
    except Exception as exc:
        return f"Error evaluating `{expression}`: {exc}"


def get_weather(city: str) -> str:
    """Return simulated weather data for a city."""
    forecasts = {
        "taipei":   "Partly cloudy, 28 °C, humidity 75 %, light breeze.",
        "tokyo":    "Sunny, 22 °C, humidity 55 %, calm winds.",
        "london":   "Overcast with light rain, 14 °C, humidity 85 %, moderate west wind.",
        "new_york": "Clear sky, 18 °C, humidity 60 %, gentle south wind.",
        "newyork":  "Clear sky, 18 °C, humidity 60 %, gentle south wind.",
        "sydney":   "Warm and sunny, 25 °C, humidity 50 %, light north wind.",
    }
    # Normalise: lower-case and collapse all whitespace/hyphens to underscores.
    key = re.sub(r"[\s\-]+", "_", city.strip().lower())
    weather = forecasts.get(key, f"Partly cloudy, 20 °C, humidity 65 % (estimated for {city}).")
    return f"Weather in {city}: {weather}"


def read_file(filename: str) -> str:
    """Simulate reading a file."""
    virtual_fs = {
        "notes.txt":   "Meeting at 3 pm. Discuss Q3 roadmap and agent demo.",
        "data.csv":    "name,score\nAlice,92\nBob,85\nCarol,78",
        "config.json": '{"model": "claude-opus-4-5", "max_turns": 10, "temperature": 0.7}',
    }
    content = virtual_fs.get(filename.strip())
    if content:
        return f"Contents of '{filename}':\n{content}"
    return f"File '{filename}' not found in the virtual filesystem."


def save_note(key: str, content: str) -> str:
    """Simulate saving a note (in-memory only)."""
    # In a real agent this would persist to a database.
    return f"Note saved under key '{key}': \"{content}\""


# ── dispatcher ────────────────────────────────────────────────────────────────

TOOLS = {
    "search_web":  lambda p: search_web(p.get("query", "")),
    "calculator":  lambda p: calculator(p.get("expression", "")),
    "get_weather": lambda p: get_weather(p.get("city", "")),
    "read_file":   lambda p: read_file(p.get("filename", "")),
    "save_note":   lambda p: save_note(p.get("key", ""), p.get("content", "")),
}


def execute_tool(tool_name: str, params: dict) -> str:
    """
    Dispatch a parsed action to the appropriate tool function and return
    the observation string that will be fed back to the agent.
    """
    handler = TOOLS.get(tool_name)
    if handler is None:
        return f"Unknown tool '{tool_name}'. Available tools: {', '.join(TOOLS)}."
    try:
        return handler(params)
    except Exception as exc:
        return f"Tool '{tool_name}' raised an error: {exc}"
