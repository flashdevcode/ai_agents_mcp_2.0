"""
ProjectManagerAgent — планирует проект и создаёт контекст для других агентов.
"""

from typing import Tuple, Dict, Any, List, Optional

from agents.base_agent import BaseAgent
from config.agents_config import AGENTS_CONFIGS, AgentRole
from core.task import Task, TaskPriority
from core.validators import JsonValidator, ProjectPlanSchema
from workspace.workspace import Workspace
from workspace.context import AgentContext
from workspace.tools import AgentTools


class ProjectManagerAgent(BaseAgent):
    """Агент Project Manager — планирует проект и создаёт видение."""

    def __init__(self):
        super().__init__(AGENTS_CONFIGS[AgentRole.PROJECT_MANAGER])

    def _process_task(self, task: Task) -> Tuple[str, Dict[str, Any]]:
        """Планирование проекта с созданием контекста."""
        workspace: Workspace = task.artifacts.get("workspace")
        context: AgentContext = task.artifacts.get("context")
        tools: AgentTools = task.artifacts.get("tools")

        if not workspace or not context or not tools:
            return self._process_task_legacy(task)

        task_prompt_template = self.config.task_prompt or ""
        prompt = task_prompt_template.format(request=task.description)

        workspace_context = f"Project will be created in: {workspace.project_dir}"
        context_section = context.to_prompt(exclude=["vision"])

        result = self.think_with_tools(
            prompt=prompt,
            tools=tools.get_tools_for_llm(),
            tool_executor=tools.execute_tool,
            context=f"{workspace_context}\n\n{context_section}",
            max_iterations=10,
        )

        validation = JsonValidator.safe_parse_json(result, ProjectPlanSchema)
        if not validation.is_valid:
            self.logger.warning(f"PM response validation failed: {validation.errors}")
        elif validation.data:
            self.logger.info(f"PM plan validated: {len(validation.data.get('tasks', []))} tasks")

        self._save_vision_to_context(context, result)

        return result, {
            "vision": result,
            "workspace_path": str(workspace.project_dir),
        }

    def _process_task_legacy(self, task: Task) -> Tuple[str, Dict[str, Any]]:
        """Legacy режим без Workspace."""
        task_prompt_template = self.config.task_prompt or ""
        prompt = task_prompt_template.format(request=task.description)
        result = self.think(prompt)
        return result, {"vision": result}

    def _save_vision_to_context(self, context: AgentContext, vision: str):
        """Сохранить видение в контекст."""
        context.vision = vision
        context.add_history(self.name, "create_vision", vision[:200])

    def create_project_plan(
        self,
        user_request: str,
        workspace: Optional[Workspace] = None,
        context: Optional[AgentContext] = None,
        tools: Optional[AgentTools] = None,
    ) -> Tuple[str, List[Task], Dict[str, Any]]:
        """Создать план проекта из запроса пользователя."""

        artifacts = {}
        if workspace:
            artifacts["workspace"] = workspace
        if context:
            artifacts["context"] = context
        if tools:
            artifacts["tools"] = tools

        task = Task(
            title="Планирование проекта",
            description=user_request,
            assigned_to=self.name,
            priority=TaskPriority.CRITICAL,
            artifacts=artifacts,
        )

        result_task = self.execute_task(task)

        return result_task.result, [], result_task.artifacts
