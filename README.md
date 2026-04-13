# littleAgent

A minimal, self-contained demo of a **Claude-powered reasoning agent** that
simulates the complete **Think → Decide → Execute → Feedback** cycle using
structured text output instead of a real tool-calling runtime.

The architecture is *fully isomorphic* to a production agent: the same
message history, the same parsing loop, the same turn-by-turn conversation —
only the "tool execution" step is replaced by lightweight Python functions
that return simulated data, so the whole demo runs without external services.

---

## Architecture

```
User task
   │
   ▼
┌──────────────────────────────────────────────────────────────┐
│                         AgentLoop                            │
│                                                              │
│  ┌──────────────────────────────────────────────────────┐   │
│  │ 1. THINK   – Claude reasons inside <thought>         │   │
│  │ 2. DECIDE  – Claude emits <action> JSON              │   │
│  │ 3. EXECUTE – tools.execute_tool() runs the action    │   │
│  │ 4. FEEDBACK– observation injected as <observation>   │   │
│  └──────────────────────────────────────────────────────┘   │
│       │                                                      │
│       └──── loop until <final_answer> or max_turns ──────►  │
└──────────────────────────────────────────────────────────────┘
```

### Message protocol

Claude outputs exclusively within these XML tags:

| Tag | Phase | Contents |
|---|---|---|
| `<thought>` | Think | Free-form reasoning |
| `<action>` | Decide | JSON `{"tool": "...", "params": {...}}` |
| `<observation>` | Feedback | Tool result injected by the runner |
| `<final_answer>` | Terminal | Complete answer to the user |

---

## Project layout

```
littleAgent-/
├── main.py            # Demo entry point (runs 4 example tasks)
├── requirements.txt
└── src/
    ├── agent.py       # AgentLoop class – the core loop
    ├── prompts.py     # System prompt with virtual tool definitions
    └── tools.py       # Virtual tool registry (search, calc, weather, …)
```

---

## Quick start

```bash
# 1. Install dependencies
pip install -r requirements.txt

# 2. Set your Anthropic API key
export ANTHROPIC_API_KEY=sk-ant-...

# 3. Run the demo
python main.py
```

### Example output (single task)

```
════════════════════════════════════════════════════════════
  TASK: What is the weather like in Taipei right now?
════════════════════════════════════════════════════════════

── Turn 1 ───────────────────────────────────────────────
[THINK]
The user wants to know the current weather in Taipei.
I should use the get_weather tool.

[DECIDE]
{
  "tool": "get_weather",
  "params": { "city": "Taipei" }
}

[EXECUTE → FEEDBACK]
Weather in Taipei: Partly cloudy, 28 °C, humidity 75 %, light breeze.

── Turn 2 ───────────────────────────────────────────────
[THINK]
I have the weather information. I can now give the final answer.

[FINAL ANSWER]
The current weather in Taipei is partly cloudy with a temperature
of 28 °C, humidity at 75 %, and a light breeze.

════════════════════════════════════════════════════════════
  Stopped: final_answer  |  Turns used: 2
════════════════════════════════════════════════════════════
```

---

## Virtual tools

| Tool | Description |
|---|---|
| `search_web` | Keyword-matched simulated search results |
| `calculator` | Real arithmetic via Python `eval` (math-safe) |
| `get_weather` | Canned weather data for major cities |
| `read_file` | Virtual in-memory filesystem |
| `save_note` | In-memory key-value note store |

To add a real tool, add a function to `src/tools.py` and register it in the
`TOOLS` dict.  No other changes needed.

---

## Using the agent programmatically

```python
from src.agent import AgentLoop

agent = AgentLoop(model="claude-haiku-4-5", max_turns=10, verbose=True)
result = agent.run("Search for information about Claude AI.")

print(result.answer)          # final answer string
for step in result.steps:     # structured history
    print(step.turn, step.thought, step.action, step.observation)
```