"""
Orchestrator — управляет агентами и пайплайном выполнения проекта.
Новая версия с поддержкой Workspace и tool_use.
"""

import time
from dataclasses import dataclass, field
from enum import Enum
from pathlib import Path
from typing import Dict, List, Optional, Callable

from agents import (
    BaseAgent,
    ProjectManagerAgent,
    CreativeAgent,
    AnalystAgent,
    ArchitectAgent,
    BackendAgent,
    FrontendAgent,
    TesterAgent,
)
from config.agents_config import AgentRole
from core.task import Task, Project, TaskStatus
from workspace.workspace import Workspace
from workspace.context import AgentContext
from workspace.tools import AgentTools
from workspace.executor import CodeExecutor
from utils.docker_builder import DockerBuilder
from utils.local_server import local_server, ServerInfo
from utils.logger import get_logger


class OrchestratorState(Enum):
    IDLE = "idle"
    PLANNING = "planning"
    EXECUTING = "executing"
    BUILDING = "building"
    COMPLETED = "completed"
    FAILED = "failed"


@dataclass
class ExecutionLog:
    entries: List[Dict] = field(default_factory=list)

    def add(self, agent: str, action: str, details: str) -> None:
        from datetime import datetime
        self.entries.append({
            "timestamp": datetime.now().isoformat(),
            "agent": agent,
            "action": action,
            "details": details,
        })


class Orchestrator:
    """Оркестратор с поддержкой Workspace и pipeline агентов."""

    ROLE_MAP = {
        "creative": AgentRole.CREATIVE,
        "креатив": AgentRole.CREATIVE,
        "дизайн": AgentRole.CREATIVE,
        "дизайнер": AgentRole.CREATIVE,
        "analyst": AgentRole.ANALYST,
        "аналитик": AgentRole.ANALYST,
        "анализ": AgentRole.ANALYST,
        "architect": AgentRole.ARCHITECT,
        "архитектор": AgentRole.ARCHITECT,
        "архитектура": AgentRole.ARCHITECT,
        "backend": AgentRole.BACKEND,
        "бэкенд": AgentRole.BACKEND,
        "бекенд": AgentRole.BACKEND,
        "back": AgentRole.BACKEND,
        "frontend": AgentRole.FRONTEND,
        "фронтенд": AgentRole.FRONTEND,
        "front": AgentRole.FRONTEND,
        "tester": AgentRole.TESTER,
        "тестировщик": AgentRole.TESTER,
        "qa": AgentRole.TESTER,
        "тест": AgentRole.TESTER,
        "project_manager": AgentRole.PROJECT_MANAGER,
        "pm": AgentRole.PROJECT_MANAGER,
        "менеджер": AgentRole.PROJECT_MANAGER,
    }

    def __init__(self):
        self.logger = get_logger("orchestrator")
        self.state = OrchestratorState.IDLE
        self.execution_log = ExecutionLog()
        self.current_project: Optional[Project] = None
        self.project_path: Optional[Path] = None

        self.workspace: Optional[Workspace] = None
        self.context: Optional[AgentContext] = None
        self.tools: Optional[AgentTools] = None
        self.executor: Optional[CodeExecutor] = None

        self.agents: Dict[AgentRole, BaseAgent] = {
            AgentRole.PROJECT_MANAGER: ProjectManagerAgent(),
            AgentRole.CREATIVE: CreativeAgent(),
            AgentRole.ANALYST: AnalystAgent(),
            AgentRole.ARCHITECT: ArchitectAgent(),
            AgentRole.BACKEND: BackendAgent(),
            AgentRole.FRONTEND: FrontendAgent(),
            AgentRole.TESTER: TesterAgent(),
        }

        self._event_callbacks: List[Callable] = []

        for agent in self.agents.values():
            agent.add_observer(self._on_agent_event)

    def add_event_callback(self, callback: Callable) -> None:
        self._event_callbacks.append(callback)

    def _emit_event(self, event_type: str, data: Dict) -> None:
        for callback in self._event_callbacks:
            try:
                callback(event_type, data)
            except Exception as e:
                self.logger.error(f"Event callback error: {e}")

    def _on_agent_event(self, agent: BaseAgent, event: str, data) -> None:
        self.execution_log.add(
            agent=agent.name,
            action=event,
            details=str(data.title if hasattr(data, "title") else data),
        )
        self._emit_event(event, {
            "agent": agent.name,
            "agent_role": agent.role.value,
            "data": data.to_dict() if hasattr(data, "to_dict") else str(data),
        })

    def get_all_agents_status(self) -> List[Dict]:
        return [agent.get_status() for agent in self.agents.values()]

    def execute_project(self, user_request: str) -> Project:
        """Выполнить проект через pipeline агентов с Workspace."""
        self.logger.info(f"Starting project: {user_request[:80]}")
        self.state = OrchestratorState.PLANNING
        self._emit_event("project_started", {"request": user_request})

        self.workspace = Workspace(user_request)
        self.context = AgentContext()
        self.executor = CodeExecutor(timeout=30)
        self.tools = AgentTools(self.workspace, self.context, self.executor)

        self.current_project = Project(name=user_request[:50], description=user_request)
        self.project_path = self.workspace.get_project_path()

        pipeline = [
            (AgentRole.PROJECT_MANAGER, "Спланируй проект"),
            (AgentRole.ANALYST, "Проанализируй требования"),
            (AgentRole.ARCHITECT, "Спроектируй архитектуру"),
            (AgentRole.CREATIVE, "Создай дизайн-концепцию"),
            (AgentRole.BACKEND, "Реализуй бэкенд"),
            (AgentRole.FRONTEND, "Реализуй фронтенд"),
            (AgentRole.TESTER, "Протестируй код"),
        ]

        for role, task_name in pipeline:
            agent = self.agents[role]
            self.logger.info(f"Pipeline step: {agent.name} - {task_name}")

            task = Task(
                title=task_name,
                description=user_request,
                assigned_to=agent.name,
                artifacts={
                    "workspace": self.workspace,
                    "context": self.context,
                    "tools": self.tools,
                },
            )
            self.current_project.add_task(task)

            try:
                result_task = agent.execute_task(task)

                if result_task.status == TaskStatus.COMPLETED:
                    self.logger.info(f"{agent.name} completed successfully")
                else:
                    self.logger.warning(f"{agent.name} failed: {result_task.result}")

                    if task.can_retry():
                        self.logger.info(f"Retrying {agent.name} (attempt {task.retry_count + 1}/{task.max_retries})")
                        task.retry()
                        result_task = agent.execute_task(task)
                        if result_task.status == TaskStatus.COMPLETED:
                            self.logger.info(f"{agent.name} retry succeeded")
                        else:
                            self.logger.error(f"{agent.name} retry also failed")

            except Exception as e:
                self.logger.error(f"Pipeline error at {agent.name}: {e}")
                task.fail(str(e))

                if task.can_retry():
                    self.logger.info(f"Retrying {agent.name} after exception (attempt {task.retry_count + 1}/{task.max_retries})")
                    task.retry()
                    try:
                        result_task = agent.execute_task(task)
                        if result_task.status == TaskStatus.COMPLETED:
                            self.logger.info(f"{agent.name} retry succeeded")
                    except Exception as retry_e:
                        self.logger.error(f"{agent.name} retry also failed: {retry_e}")

            self.current_project.save_state()

        self.logger.info("Pipeline completed, emitting project_completed event")
        self.state = OrchestratorState.COMPLETED

        self._copy_frontend_to_root()

        self._emit_event("project_completed", {
            "project_id": self.current_project.project_id,
            "progress": self.current_project.get_progress(),
            "project_path": str(self.project_path),
        })

        return self.current_project

    def _copy_frontend_to_root(self):
        """Копировать index.html из frontend/ в корень для сервера"""
        if not self.workspace:
            return

        frontend_index = self.workspace.project_dir / "frontend" / "index.html"
        root_index = self.workspace.project_dir / "index.html"

        if frontend_index.exists() and not root_index.exists():
            import shutil
            shutil.copy2(frontend_index, root_index)
            self.logger.info(f"Copied {frontend_index} to {root_index}")

    def get_agent(self, role: AgentRole) -> BaseAgent:
        return self.agents[role]

    def get_agent_by_name(self, name: str) -> Optional[BaseAgent]:
        role = self._parse_role(name)
        if role:
            return self.agents.get(role)
        return self.agents.get(AgentRole.BACKEND)

    def execute_single_task(self, role: AgentRole, description: str) -> Task:
        agent = self.get_agent(role)
        task = Task(
            title=f"Task for {agent.name}",
            description=description,
            assigned_to=agent.name,
        )
        if self.workspace and self.context and self.tools:
            task.artifacts = {
                "workspace": self.workspace,
                "context": self.context,
                "tools": self.tools,
            }
        return agent.execute_task(task)

    def start_preview_server(self, open_browser: bool = True) -> Optional[ServerInfo]:
        if not self.project_path or not self.project_path.exists():
            self.logger.error("No built project for preview")
            return None

        try:
            server_info = local_server.start(
                directory=self.project_path,
                port=8080,
                open_browser=open_browser,
            )
            self.execution_log.add(
                agent="System",
                action="server_started",
                details=f"Server started: {server_info.url}",
            )
            return server_info
        except Exception as e:
            self.logger.error(f"Server start error: {e}")
            return None

    def stop_preview_server(self) -> None:
        local_server.stop()

    def is_server_running(self) -> bool:
        return local_server.is_running()

    def get_server_url(self) -> Optional[str]:
        return local_server.get_url()

    def get_project_path(self) -> Optional[Path]:
        return self.project_path

    def get_execution_log(self) -> List[Dict]:
        return self.execution_log.entries

    def reset(self) -> None:
        if self.is_server_running():
            self.stop_preview_server()

        self.state = OrchestratorState.IDLE
        self.execution_log = ExecutionLog()
        self.current_project = None
        self.project_path = None
        self.workspace = None
        self.context = None
        self.tools = None
        self.executor = None

        for agent in self.agents.values():
            agent.conversation.clear()
