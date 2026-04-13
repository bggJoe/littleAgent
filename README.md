# littleAgent-

A minimal Claude-powered agent lab that runs entirely inside GitHub Codespaces.

## Architecture

```
┌─────────────────────────────────────────────┐
│              GitHub Codespaces              │
│                                             │
│  ┌──────────┐    ┌──────────┐    ┌───────┐  │
│  │  Runner  │───▶│Orchestr- │───▶│ Agent │  │
│  │  (CLI)   │    │  ator    │    │ Loop  │  │
│  └──────────┘    └──────────┘    └───────┘  │
│                        │                    │
│              ┌─────────┴──────────┐         │
│              │   Tool Registry    │         │
│              │ (text-simulated)   │         │
│              └────────────────────┘         │
└─────────────────────────────────────────────┘
                        │
                   Anthropic API
                  (Claude Sonnet 4)
```

| File | Role |
|------|------|
| `runner.py` | CLI entry-point (Typer) |
| `orchestrator.py` | Wires task → agent loop |
| `agent_loop.py` | Iterative Claude ↔ tools loop |
| `tool_registry.py` | Text-simulated tool definitions & handlers |

## Getting Started

### 1 — Open in Codespaces

Click **Code → Codespaces → Create codespace on main**.  
The dev container automatically installs all Python dependencies.

### 2 — Set your Anthropic API key

```bash
cp .env.example .env
# Edit .env and replace "your_api_key_here" with your real key
```

### 3 — Run a task

```bash
# Ask Claude a maths question
python runner.py run "What is 1234 * 5678?"

# Text manipulation
python runner.py run "Reverse the text: Hello World"

# Multi-step reasoning
python runner.py run "Count the words in 'The quick brown fox', then tell me if the count is even or odd."

# List available tools
python runner.py list-tools
```

## Available Tools

| Tool | Description |
|------|-------------|
| `calculator` | Evaluate math expressions |
| `word_count` | Count words in text |
| `char_count` | Count characters in text |
| `reverse_text` | Reverse a string |
| `to_uppercase` | Convert text to upper-case |
| `to_lowercase` | Convert text to lower-case |
| `text_search` | Find a substring in text |
| `replace_text` | Replace substrings |

## Requirements

- Python 3.12+
- `anthropic`, `rich`, `typer`, `python-dotenv`
- An [Anthropic API key](https://console.anthropic.com/)
