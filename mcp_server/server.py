"""
MCP Server for AI Agents Team.
Exposes project management tools via Model Context Protocol.
"""

import asyncio
import json
from typing import Any, Dict, Optional

from mcp.server import Server
from mcp.server.stdio import stdio_server
from mcp import types

from orchestrator.orchestrator import Orchestrator
from config.agents_config import AgentRole


app = Server("ai-agents-team")
_orchestrator: Optional[Orchestrator] = None


def _get_orchestrator() -> Orchestrator:
    global _orchestrator
    if _orchestrator is None:
        _orchestrator = Orchestrator()
    return _orchestrator


@app.list_tools()
async def list_tools() -> list[types.Tool]:
    return [
        types.Tool(
            name="create_project",
            description="Create a new project from a description. Returns project ID and task list.",
            inputSchema={
                "type": "object",
                "properties": {
                    "description": {
                        "type": "string",
                        "description": "Project description in natural language",
                    }
                },
                "required": ["description"],
            },
        ),
        types.Tool(
            name="get_project_status",
            description="Get current project status including progress and task completion.",
            inputSchema={
                "type": "object",
                "properties": {},
            },
        ),
        types.Tool(
            name="list_agents",
            description="List all available AI agents and their current status.",
            inputSchema={
                "type": "object",
                "properties": {},
            },
        ),
        types.Tool(
            name="execute_single_task",
            description="Execute a single task with a specific agent role.",
            inputSchema={
                "type": "object",
                "properties": {
                    "role": {
                        "type": "string",
                        "description": "Agent role: project_manager, creative, analyst, architect, backend, frontend, tester",
                        "enum": ["project_manager", "creative", "analyst", "architect", "backend", "frontend", "tester"],
                    },
                    "description": {
                        "type": "string",
                        "description": "Task description for the agent",
                    }
                },
                "required": ["role", "description"],
            },
        ),
        types.Tool(
            name="list_workspace_files",
            description="List files in the current project workspace.",
            inputSchema={
                "type": "object",
                "properties": {
                    "dir_filter": {
                        "type": "string",
                        "description": "Filter by directory (backend, frontend, tests, .context)",
                    }
                },
            },
        ),
        types.Tool(
            name="read_workspace_file",
            description="Read a file from the project workspace.",
            inputSchema={
                "type": "object",
                "properties": {
                    "path": {
                        "type": "string",
                        "description": "File path relative to project root",
                    }
                },
                "required": ["path"],
            },
        ),
        types.Tool(
            name="get_execution_log",
            description="Get the execution log of all agent actions.",
            inputSchema={
                "type": "object",
                "properties": {},
            },
        ),
    ]


@app.call_tool()
async def call_tool(name: str, arguments: Dict[str, Any]) -> list[types.TextContent]:
    orchestrator = _get_orchestrator()

    if name == "create_project":
        description = arguments.get("description", "")
        project = orchestrator.execute_project(description)

        completed = len([t for t in project.tasks if t.status.value == "completed"])
        result = {
            "project_id": project.project_id,
            "progress": project.get_progress(),
            "total_tasks": len(project.tasks),
            "completed_tasks": completed,
            "tasks": [
                {
                    "title": t.title,
                    "assigned_to": t.assigned_to,
                    "status": t.status.value,
                }
                for t in project.tasks
            ],
            "project_path": str(orchestrator.get_project_path()) if orchestrator.get_project_path() else None,
        }
        return [types.TextContent(type="text", text=json.dumps(result, ensure_ascii=False, indent=2))]

    elif name == "get_project_status":
        project = orchestrator.current_project
        if not project:
            return [types.TextContent(type="text", text=json.dumps({"error": "No active project"}))]

        completed = len([t for t in project.tasks if t.status.value == "completed"])
        result = {
            "project_id": project.project_id,
            "name": project.name,
            "description": project.description,
            "progress": project.get_progress(),
            "total_tasks": len(project.tasks),
            "completed_tasks": completed,
            "failed_tasks": len(project.get_failed_tasks()),
            "tasks": [
                {
                    "title": t.title,
                    "assigned_to": t.assigned_to,
                    "status": t.status.value,
                }
                for t in project.tasks
            ],
        }
        return [types.TextContent(type="text", text=json.dumps(result, ensure_ascii=False, indent=2))]

    elif name == "list_agents":
        agents_status = orchestrator.get_all_agents_status()
        return [types.TextContent(type="text", text=json.dumps(agents_status, ensure_ascii=False, indent=2))]

    elif name == "execute_single_task":
        role_str = arguments.get("role", "backend")
        description = arguments.get("description", "")

        role_map = {
            "project_manager": AgentRole.PROJECT_MANAGER,
            "creative": AgentRole.CREATIVE,
            "analyst": AgentRole.ANALYST,
            "architect": AgentRole.ARCHITECT,
            "backend": AgentRole.BACKEND,
            "frontend": AgentRole.FRONTEND,
            "tester": AgentRole.TESTER,
        }

        role = role_map.get(role_str)
        if not role:
            return [types.TextContent(type="text", text=json.dumps({"error": f"Unknown role: {role_str}"}))]

        task = orchestrator.execute_single_task(role, description)
        result = {
            "task_id": task.task_id,
            "title": task.title,
            "status": task.status.value,
            "result": task.result[:500] if task.result else None,
        }
        return [types.TextContent(type="text", text=json.dumps(result, ensure_ascii=False, indent=2))]

    elif name == "list_workspace_files":
        workspace = orchestrator.workspace
        if not workspace:
            return [types.TextContent(type="text", text=json.dumps({"error": "No active workspace"}))]
        dir_filter = arguments.get("dir_filter")
        files = workspace.list_files(dir_filter=dir_filter)
        return [types.TextContent(type="text", text=json.dumps({"files": files, "count": len(files)}, ensure_ascii=False, indent=2))]

    elif name == "read_workspace_file":
        workspace = orchestrator.workspace
        if not workspace:
            return [types.TextContent(type="text", text=json.dumps({"error": "No active workspace"}))]
        path = arguments.get("path", "")
        content = workspace.read_file(path)
        return [types.TextContent(type="text", text=content)]

    elif name == "get_execution_log":
        log = orchestrator.get_execution_log()
        return [types.TextContent(type="text", text=json.dumps(log, ensure_ascii=False, indent=2))]

    return [types.TextContent(type="text", text=json.dumps({"error": f"Unknown tool: {name}"}))]


async def main():
    async with stdio_server() as (read_stream, write_stream):
        await app.run(read_stream, write_stream, app.create_initialization_options())


def run():
    asyncio.run(main())


if __name__ == "__main__":
    run()
