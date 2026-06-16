import json
import uuid
from dataclasses import dataclass, field
from datetime import datetime
from enum import Enum
from pathlib import Path
from typing import Optional, List, Dict, Any

from config.settings import settings


class TaskStatus(Enum):
    """Статусы задачи"""
    PENDING = "pending"
    IN_PROGRESS = "in_progress"
    COMPLETED = "completed"
    FAILED = "failed"
    BLOCKED = "blocked"


class TaskPriority(str, Enum):
    """Приоритеты задачи"""
    LOW = "low"
    MEDIUM = "medium"
    HIGH = "high"
    CRITICAL = "critical"

    @classmethod
    def from_int(cls, value: int) -> "TaskPriority":
        """Конвертация из числового значения (обратная совместимость)"""
        mapping = {1: cls.LOW, 2: cls.MEDIUM, 3: cls.HIGH, 4: cls.CRITICAL}
        return mapping.get(value, cls.MEDIUM)


@dataclass
class Task:
    """Модель задачи"""
    title: str
    description: str
    assigned_to: str
    priority: TaskPriority = TaskPriority.MEDIUM
    status: TaskStatus = TaskStatus.PENDING
    dependencies: List[str] = field(default_factory=list)
    result: Optional[str] = None
    artifacts: Dict[str, Any] = field(default_factory=dict)
    task_id: str = field(default_factory=lambda: str(uuid.uuid4()))
    created_at: datetime = field(default_factory=datetime.now)
    completed_at: Optional[datetime] = None
    retry_count: int = 0
    max_retries: int = 2
    context: Optional[str] = None

    def start(self) -> None:
        """Начать выполнение"""
        self.status = TaskStatus.IN_PROGRESS

    def complete(self, result: str, artifacts: Dict = None) -> None:
        """Завершить задачу"""
        self.status = TaskStatus.COMPLETED
        self.result = result
        self.completed_at = datetime.now()
        if artifacts:
            self.artifacts.update(artifacts)

    def fail(self, error: str) -> None:
        """Отметить как неудачную"""
        self.status = TaskStatus.FAILED
        self.result = f"Ошибка: {error}"

    def can_retry(self) -> bool:
        """Проверить возможность повторной попытки"""
        return self.retry_count < self.max_retries

    def retry(self) -> None:
        """Повторить задачу"""
        if self.can_retry():
            self.retry_count += 1
            self.status = TaskStatus.PENDING
            self.result = None

    def to_dict(self) -> Dict:
        """Сериализация в dict"""
        return {
            "task_id": self.task_id,
            "title": self.title,
            "description": self.description,
            "assigned_to": self.assigned_to,
            "priority": self.priority.value,
            "status": self.status.value,
            "dependencies": self.dependencies,
            "result": self.result,
            "retry_count": self.retry_count,
            "created_at": self.created_at.isoformat(),
            "completed_at": self.completed_at.isoformat() if self.completed_at else None,
            "context": self.context
        }

    @classmethod
    def from_dict(cls, data: Dict) -> "Task":
        """Десериализация из dict"""
        raw_priority = data.get("priority", "medium")
        if isinstance(raw_priority, int):
            priority = TaskPriority.from_int(raw_priority)
        else:
            try:
                priority = TaskPriority(raw_priority)
            except ValueError:
                priority = TaskPriority.MEDIUM

        task = cls(
            title=data["title"],
            description=data["description"],
            assigned_to=data["assigned_to"],
            task_id=data.get("task_id", str(uuid.uuid4())),
            priority=priority,
            dependencies=data.get("dependencies", []),
            retry_count=data.get("retry_count", 0),
            max_retries=data.get("max_retries", 2),
            context=data.get("context")
        )
        if data.get("status"):
            task.status = TaskStatus(data["status"])
        if data.get("result"):
            task.result = data["result"]
        if data.get("created_at"):
            task.created_at = datetime.fromisoformat(data["created_at"])
        if data.get("completed_at"):
            task.completed_at = datetime.fromisoformat(data["completed_at"])
        return task


@dataclass
class Project:
    """Модель проекта"""
    name: str
    description: str = ""
    tasks: List[Task] = field(default_factory=list)
    project_id: str = field(default_factory=lambda: str(uuid.uuid4()))
    created_at: datetime = field(default_factory=datetime.now)
    state_file: Optional[Path] = None

    def add_task(self, task: Task) -> None:
        """Добавить задачу"""
        self.tasks.append(task)

    def get_pending_tasks(self) -> List[Task]:
        """Получить ожидающие задачи"""
        return [t for t in self.tasks if t.status == TaskStatus.PENDING]

    def get_in_progress_tasks(self) -> List[Task]:
        """Получить задачи в работе"""
        return [t for t in self.tasks if t.status == TaskStatus.IN_PROGRESS]

    def get_completed_tasks(self) -> List[Task]:
        """Получить завершенные задачи"""
        return [t for t in self.tasks if t.status == TaskStatus.COMPLETED]

    def get_failed_tasks(self) -> List[Task]:
        """Получить неудачные задачи"""
        return [t for t in self.tasks if t.status == TaskStatus.FAILED]

    def get_progress(self) -> float:
        """Получить прогресс проекта"""
        if not self.tasks:
            return 0.0
        completed = len([t for t in self.tasks if t.status == TaskStatus.COMPLETED])
        return completed / len(self.tasks) * 100

    def get_available_tasks(self) -> List[Task]:
        """Получить задачи готовые к выполнению (без заблокированных)"""
        available = []
        completed_ids = {t.task_id for t in self.get_completed_tasks()}
        
        for task in self.get_pending_tasks():
            # Проверяем что все зависимости выполнены
            if all(dep_id in completed_ids for dep_id in task.dependencies):
                available.append(task)
        
        return available

    def save_state(self) -> Path:
        """Сохранить состояние проекта"""
        if not self.state_file:
            state_dir = settings.output_dir / ".states"
            state_dir.mkdir(exist_ok=True)
            self.state_file = state_dir / f"{self.project_id}.json"
        
        data = {
            "project_id": self.project_id,
            "name": self.name,
            "description": self.description,
            "tasks": [t.to_dict() for t in self.tasks],
            "created_at": self.created_at.isoformat()
        }
        
        self.state_file.write_text(json.dumps(data, ensure_ascii=False, indent=2), encoding="utf-8")
        return self.state_file

    @classmethod
    def load_state(cls, project_id: str) -> Optional["Project"]:
        """Загрузить состояние проекта"""
        state_file = settings.output_dir / ".states" / f"{project_id}.json"
        
        if not state_file.exists():
            return None
        
        try:
            data = json.loads(state_file.read_text())
            project = cls(
                name=data["name"],
                description=data["description"],
                project_id=data["project_id"],
                state_file=state_file
            )
            
            if data.get("created_at"):
                project.created_at = datetime.fromisoformat(data["created_at"])
            
            for task_data in data.get("tasks", []):
                project.tasks.append(Task.from_dict(task_data))
            
            return project
        except Exception as e:
            from utils.logger import get_logger
            logger = get_logger(__name__)
            logger.error(f"Error loading project state: {e}")
            return None

    def has_blocked_tasks(self) -> bool:
        """Проверить есть ли заблокированные задачи"""
        return any(t.status == TaskStatus.BLOCKED for t in self.tasks)

    def unblock_dependent_tasks(self, completed_task_id: str) -> List[Task]:
        """Разблокировать задачи зависящие от завершенной"""
        unblocked = []
        for task in self.tasks:
            if task.status == TaskStatus.BLOCKED and completed_task_id in task.dependencies:
                # Проверяем все ли зависимости теперь выполнены
                completed_ids = {t.task_id for t in self.get_completed_tasks()}
                if all(dep_id in completed_ids for dep_id in task.dependencies):
                    task.status = TaskStatus.PENDING
                    unblocked.append(task)
        return unblocked