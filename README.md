# NightDesk - Agentic After-Hours Support Pipeline

> An autonomous, multi-agent AI system that resolves Tier-1 customer support tickets 24/7 using the Model Context Protocol (MCP).

![Python](https://img.shields.io/badge/Python-3.11-blue?logo=python&logoColor=white)
![Flask](https://img.shields.io/badge/Flask-3.x-black?logo=flask)
![MCP](https://img.shields.io/badge/MCP-FastMCP-green)
![Anthropic](https://img.shields.io/badge/LLM-Anthropic-blueviolet)
![License](https://img.shields.io/badge/license-MIT-brightgreen)

---

## What is NightDesk?

NightDesk eliminates the morning ticket backlog by autonomously triaging, analyzing, and drafting resolutions for incoming customer support tickets — all while your team sleeps.

It uses a **pipeline of 4 specialized AI agents**, each with a focused responsibility, connected securely to internal databases via the **Model Context Protocol (MCP)**.

---

## Architecture

```
Incoming Ticket
    |-> 1. Triage Agent      (LLM: classify urgency, priority score)
    |-> 2. Extraction Agent  (LLM: read attachments, logs and images)
    |-> 3. Retrieval Agent   (MCP Client: search KB + ticket history)
    |-> 4. Drafting Agent    (LLM: write final resolution + confidence score)
```

### Agent Pipeline

| Agent | Role | Output |
|---|---|---|
| Triage Agent | Classifies category, urgency and priority (1-100) | category, urgency, priority_score, reasoning |
| Extraction Agent | Parses text logs and image attachments via vision | extracted_text, key_entities |
| Retrieval Agent | Queries Knowledge Base and past tickets via MCP | relevant_articles, similar_tickets, ticket_history |
| Drafting Agent | Synthesizes context into a final resolution draft | draft_response, confidence_score, citations, needs_human_review |

### MCP Server Tools

The mcp_server.py exposes 3 tools via the NightDesk_KB_Server:

- search_knowledge_base(query) - searches internal KB articles
- get_similar_resolved_tickets(ticket_text) - finds past resolved tickets by keyword
- get_ticket_history(customer_id) - retrieves full customer ticket history

---

## Key Features

- Multi-agent pipeline - each agent has a single, focused responsibility
- MCP integration - agents communicate with backend data securely over stdio
- Multimodal extraction - handles both .txt log files and .png/.jpg screenshots
- ReAct loop - the Retrieval Agent intelligently decides which tools to call
- Human-in-the-loop flag - needs_human_review auto-flags complex tickets
- Glassmorphism UI - real-time pipeline visualization with syntax-highlighted JSON output

---

## Tech Stack

| Layer | Technology |
|---|---|
| Backend | Python 3.11, Flask |
| AI / LLM | Anthropic API |
| Agent Protocol | MCP (fastmcp, mcp) |
| Data Validation | Pydantic v2 |
| Frontend | HTML, Vanilla CSS, JavaScript |

---

## Setup

### 1. Clone the repository
```bash
git clone <repo-url>
cd great_agent_hackathon
```

### 2. Create a Python 3.11 virtual environment
```bash
py -3.11 -m venv venv
```

### 3. Install dependencies
```bash
venv\Scripts\pip install -r requirements.txt
```

### 4. Set your API key
Copy .env.example to .env and add your Anthropic API key:
```
ANTHROPIC_API_KEY=sk-ant-...
```

### 5. Run the app
```bash
venv\Scripts\python app.py
```

Open your browser to: http://127.0.0.1:5000

---

## Project Structure

```
app.py              # Flask orchestrator - routes and pipeline trigger
agents.py           # All 4 AI agents (Triage, Extraction, Retrieval, Drafting)
mcp_server.py       # MCP Server - Knowledge Base and Ticket search tools
models.py           # Pydantic data models for all agent I/O
data/
  sample_tickets.json     # Sample open and resolved tickets
  sample_kb.json          # Sample knowledge base articles
  attachments/            # Sample log files and images for extraction
templates/
  index.html              # Main UI template
static/
  style.css               # Glassmorphism dark UI styles
  script.js               # Pipeline orchestration and JSON highlighting
```

---

## Running Tests

```bash
venv\Scripts\python -m pytest tests.py -v
```

---

## License

MIT
