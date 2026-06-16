"""
ArchitectAgent — проектирует архитектуру и сохраняет в контекст.
"""

from typing import Tuple, Dict, Any, Optional

from agents.base_agent import BaseAgent
from config.agents_config import AGENTS_CONFIGS, AgentRole
from core.task import Task
from workspace.workspace import Workspace
from workspace.context import AgentContext
from workspace.tools import AgentTools


class ArchitectAgent(BaseAgent):
    """Архитектор — проектирует систему."""

    def __init__(self):
        super().__init__(AGENTS_CONFIGS[AgentRole.ARCHITECT])

    def _process_task(self, task: Task) -> Tuple[str, Dict[str, Any]]:
        workspace: Workspace = task.artifacts.get("workspace")
        context: AgentContext = task.artifacts.get("context")
        tools: AgentTools = task.artifacts.get("tools")

        if not workspace or not context or not tools:
            return self._process_task_legacy(task)

        task_prompt_template = self.config.task_prompt or ""
        context_text = context.to_prompt()
        prompt = task_prompt_template.format(
            context=context_text,
            title=task.title,
            description=task.description,
        )

        result = self.think_with_tools(
            prompt=prompt,
            tools=tools.get_tools_for_llm(),
            tool_executor=tools.execute_tool,
            context="Design architecture and save to context using save_context tool.",
            max_iterations=10,
        )

        return result, {"architecture": result}

    def _process_task_legacy(self, task: Task) -> Tuple[str, Dict[str, Any]]:
        product_context = ""
        if hasattr(task, 'context') and task.context:
            product_context = f"КОНТЕКСТ: {task.context}\n\n"

        task_prompt_template = self.config.task_prompt or ""
        prompt = task_prompt_template.format(
            context=product_context,
            title=task.title,
            description=task.description,
        )

        response = self.think(prompt)
        return response, {"type": "architecture", "raw_architecture": response}
