# AI Agents Team

AI-powered team for creating web applications. Multiple AI agents collaborate to plan, design, code, and test projects.

## Quick Start

```bash
# Install dependencies
pip install -r requirements.txt

# Set up GigaChat API key
cp .env.example .env
# Edit .env and add your GIGACHAT_CREDENTIALS

# Run UI mode
python main.py --mode ui

# Run CLI mode
python main.py --mode cli

# Run MCP server (for Claude Desktop)
python main.py --mode mcp
```

## Architecture

```
┌─────────────────────────────────────────────────────────┐
│                      Orchestrator                        │
│  Manages the pipeline: PM → Analyst → Architect → ...   │
└─────────────────────────────────────────────────────────┘
                           │
┌──────────┬──────────┬──────────┬──────────┬──────────┐
│    PM    │ Analyst  │ Architect│ Backend  │ Frontend │
│ Plans    │ Require- │ Design   │ Python   │ HTML/CSS │
│ project  │ ments    │ arch     │ code     │ /JS code │
└──────────┴──────────┴──────────┴──────────┴──────────┘
                           │
                    ┌──────┴──────┐
                    │  Workspace  │
                    │ File system │
                    │ + context   │
                    └─────────────┘
```

### Agents

| Agent | Role | Description |
|-------|------|-------------|
| PM Vitaly | Project Manager | Plans tasks, creates product vision |
| Analyst Dmitry | Analyst | Analyzes requirements, writes user stories |
| Architect Sergey | Architect | Designs system architecture |
| Creative Alexander | Creative | Creates design concepts |
| Backend Alexey | Backend | Writes Python/FastAPI code |
| Frontend Igor | Frontend | Writes HTML/CSS/JS code |
| Tester Victor | QA | Tests code, finds bugs |

### How It Works

1. User describes a project
2. PM creates a plan and saves vision to context
3. Analyst analyzes requirements → saves to context
4. Architect designs system → saves to context
5. Creative creates design concept → saves to context
6. Backend writes code files using `write_file` tool
7. Frontend writes code files using `write_file` tool
8. Tester verifies code using `read_file`, `execute_python`, `run_tests`

Each agent sees the context from previous agents and writes real files to the workspace.

### Workspace Structure

```
workspace/
├── .context/          # Agent context (vision, requirements, etc.)
│   ├── project_manager.md
│   ├── analyst.md
│   ├── architect.md
│   └── creative.md
├── frontend/          # Frontend code
├── backend/           # Backend code
├── tests/             # Test files
└── output/            # Built output
```

## Tools

Agents have access to 8 tools:

| Tool | Description |
|------|-------------|
| `write_file` | Write content to a file |
| `read_file` | Read file content |
| `list_files` | List files in workspace |
| `execute_python` | Run Python code in sandbox |
| `run_tests` | Run pytest tests |
| `get_context` | Get context from previous agents |
| `save_context` | Save output to context |
| `check_syntax` | Check Python syntax |

## MCP Server

The project exposes tools via Model Context Protocol for use with Claude Desktop or other MCP clients.

### Claude Desktop Config

```json
{
  "mcpServers": {
    "ai-agents": {
      "command": "python",
      "args": ["path/to/main.py", "--mode", "mcp"]
    }
  }
}
```

### MCP Tools

| Tool | Description |
|------|-------------|
| `create_project` | Create a project from description |
| `get_project_status` | Get project progress |
| `list_agents` | List agent statuses |
| `execute_single_task` | Run a single agent task |
| `list_workspace_files` | List project files |
| `read_workspace_file` | Read a project file |
| `get_execution_log` | Get agent action log |

## Configuration

### Agent Prompts

Edit `config/agents_prompts.yaml` to customize agent behavior:

```yaml
backend:
  name: "Backend Developer Alexey"
  system_prompt: |
    You are a Senior Backend developer...
  task_prompt: |
    Write Python/FastAPI backend code...
```

### Settings

Environment variables in `.env`:

```
GIGACHAT_CREDENTIALS=your_api_key
GIGACHAT_SCOPE=GIGACHAT_API_PERS
LOG_LEVEL=INFO
```

## Project Structure

```
ai_agents_mcp/
├── agents/           # AI agent implementations
├── config/           # Configuration (YAML prompts, settings)
├── core/             # Core models (Task, Message, LLM client)
├── mcp_server/       # MCP server implementation
├── orchestrator/     # Pipeline orchestration
├── ui/               # Streamlit web interface
├── utils/            # Utilities (logging, templates, validators)
├── workspace/        # Workspace, context, tools, executor
├── main.py           # Entry point
└── requirements.txt  # Dependencies
```

## Development

```bash
# Install dev dependencies
pip install -r requirements.txt pytest

# Run tests
pytest tests/

# Run specific test
pytest tests/test_validators.py -v
```

## License

MIT
