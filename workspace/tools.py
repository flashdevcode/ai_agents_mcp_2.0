"""
AgentTools — инструменты для агентов.
Каждый агент вызывает эти методы через tool_use.
"""

import json
from typing import Any, Callable, Dict, List, Optional

from workspace.workspace import Workspace
from workspace.context import AgentContext
from workspace.executor import CodeExecutor
from utils.logger import get_logger


class AgentTools:
    """Набор инструментов для агентов."""

    def __init__(self, workspace: Workspace, context: AgentContext, executor: CodeExecutor):
        self.workspace = workspace
        self.context = context
        self.executor = executor
        self.logger = get_logger("agent_tools")
        self._tools = self._build_tool_list()

    def _build_tool_list(self) -> List[Dict[str, Any]]:
        """Определение списка инструментов для LLM."""
        return [
            {
                "name": "write_file",
                "description": "Write content to a file in the project workspace",
                "inputSchema": {
                    "type": "object",
                    "properties": {
                        "path": {"type": "string", "description": "File path relative to project root (e.g. 'backend/main.py')"},
                        "content": {"type": "string", "description": "File content to write"},
                    },
                    "required": ["path", "content"],
                },
            },
            {
                "name": "read_file",
                "description": "Read content of a file from the project workspace",
                "inputSchema": {
                    "type": "object",
                    "properties": {
                        "path": {"type": "string", "description": "File path relative to project root"},
                    },
                    "required": ["path"],
                },
            },
            {
                "name": "list_files",
                "description": "List files in the project workspace",
                "inputSchema": {
                    "type": "object",
                    "properties": {
                        "pattern": {"type": "string", "description": "Glob pattern (default: '**/*')"},
                        "dir_filter": {"type": "string", "description": "Filter by directory (e.g. 'backend', 'frontend')"},
                    },
                },
            },
            {
                "name": "execute_python",
                "description": "Execute Python code in a sandbox and return output",
                "inputSchema": {
                    "type": "object",
                    "properties": {
                        "code": {"type": "string", "description": "Python code to execute"},
                    },
                    "required": ["code"],
                },
            },
            {
                "name": "run_tests",
                "description": "Run pytest tests matching a pattern",
                "inputSchema": {
                    "type": "object",
                    "properties": {
                        "pattern": {"type": "string", "description": "Test file pattern (default: 'tests/test_*.py')"},
                    },
                },
            },
            {
                "name": "get_context",
                "description": "Get accumulated context from previous agents (vision, requirements, architecture, etc.)",
                "inputSchema": {
                    "type": "object",
                    "properties": {
                        "section": {"type": "string", "description": "Specific section: vision, requirements, architecture, design, or 'all'"},
                    },
                },
            },
            {
                "name": "save_context",
                "description": "Save agent's output to context for next agents",
                "inputSchema": {
                    "type": "object",
                    "properties": {
                        "section": {"type": "string", "description": "Context section: vision, requirements, architecture, design"},
                        "content": {"type": "string", "description": "Content to save"},
                    },
                    "required": ["section", "content"],
                },
            },
            {
                "name": "check_syntax",
                "description": "Check Python syntax without executing",
                "inputSchema": {
                    "type": "object",
                    "properties": {
                        "code": {"type": "string", "description": "Python code to check"},
                    },
                    "required": ["code"],
                },
            },
        ]

    def get_tools_for_llm(self) -> List[Dict[str, Any]]:
        """Получить список инструментов для передачи в LLM."""
        return self._tools

    def execute_tool(self, name: str, arguments: Dict[str, Any]) -> str:
        """Выполнить инструмент по имени."""
        dispatch = {
            "write_file": self._write_file,
            "read_file": self._read_file,
            "list_files": self._list_files,
            "execute_python": self._execute_python,
            "run_tests": self._run_tests,
            "get_context": self._get_context,
            "save_context": self._save_context,
            "check_syntax": self._check_syntax,
        }

        handler = dispatch.get(name)
        if not handler:
            return f"ERROR: Unknown tool: {name}"

        try:
            result = handler(**arguments)
            self.logger.info(f"Tool {name} executed OK")
            return result
        except Exception as e:
            error_msg = f"ERROR in {name}: {str(e)}"
            self.logger.error(error_msg)
            return error_msg

    def _write_file(self, path: str, content: str) -> str:
        return self.workspace.write_file(path, content)

    def _read_file(self, path: str) -> str:
        return self.workspace.read_file(path)

    def _list_files(self, pattern: str = "**/*", dir_filter: Optional[str] = None) -> str:
        files = self.workspace.list_files(pattern, dir_filter)
        return json.dumps(files, indent=2) if files else "No files found"

    def _execute_python(self, code: str) -> str:
        return self.executor.execute(code)

    def _run_tests(self, pattern: str = "tests/test_*.py") -> str:
        return self.executor.run_tests(self.workspace.get_project_path(), pattern)

    def _get_context(self, section: str = "all") -> str:
        if section == "all":
            return self.context.to_prompt()
        value = getattr(self.context, section, None)
        if value is None:
            return f"ERROR: Unknown section: {section}"
        return value or f"Section '{section}' is empty"

    def _save_context(self, section: str, content: str) -> str:
        if section not in ["vision", "requirements", "architecture", "design"]:
            return f"ERROR: Unknown section: {section}. Valid: vision, requirements, architecture, design"
        setattr(self.context, section, content)
        self.workspace.save_context(section, content)
        self.context.add_history(section, "save_context", content[:200])
        return f"OK: Context section '{section}' saved"

    def _check_syntax(self, code: str) -> str:
        return self.executor.check_syntax(code)
