"""
TesterAgent — тестирует код и находит ошибки.
"""

from typing import Tuple, Dict, Any, Optional

from agents.base_agent import BaseAgent
from config.agents_config import AGENTS_CONFIGS, AgentRole
from core.task import Task
from workspace.workspace import Workspace
from workspace.context import AgentContext
from workspace.tools import AgentTools


class TesterAgent(BaseAgent):
    """Тестировщик — проверяет код и находит ошибки."""

    def __init__(self):
        super().__init__(AGENTS_CONFIGS[AgentRole.TESTER])

    def _process_task(self, task: Task) -> Tuple[str, Dict[str, Any]]:
        workspace: Workspace = task.artifacts.get("workspace")
        context: AgentContext = task.artifacts.get("context")
        tools: AgentTools = task.artifacts.get("tools")

        if not workspace or not context or not tools:
            return self._process_task_legacy(task)

        task_prompt_template = self.config.task_prompt or ""
        context_text = context.to_prompt()
        prompt = task_prompt_template.format(
            title=task.title,
            description=task.description,
        )

        result = self.think_with_tools(
            prompt=prompt,
            tools=tools.get_tools_for_llm(),
            tool_executor=tools.execute_tool,
            context=f"Test the code in the project. Read files, run tests, check syntax.\n\n{context_text}",
            max_iterations=15,
        )

        self.logger.info(f"Tester finished, result length: {len(result) if result else 0}")

        errors = self._extract_errors(result)
        context.errors = errors
        context.test_results = result
        context.add_history(self.name, "test_code", f"Found {len(errors)} issues")

        return result, {
            "test_results": result,
            "errors": errors,
        }

    def _extract_errors(self, result: str) -> list:
        """Извлечь список ошибок из результатов тестирования."""
        errors = []
        lines = result.split("\n")
        for line in lines:
            line_lower = line.lower()
            if any(kw in line_lower for kw in ["error", "fail", "failed", "exception", "traceback"]):
                if line.strip() and len(line.strip()) > 5:
                    errors.append(line.strip()[:200])
        return errors[:10]

    def _process_task_legacy(self, task: Task) -> Tuple[str, Dict[str, Any]]:
        task_prompt_template = self.config.task_prompt or ""
        prompt = task_prompt_template.format(
            title=task.title,
            description=task.description,
        )

        response = self.think(prompt)
        return response, {"type": "test_cases", "raw_tests": response}
