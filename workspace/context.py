"""
AgentContext — управление контекстом, передаваемым между агентами.
Хранит видение, требования, архитектуру и дизайн.
"""

from dataclasses import dataclass, field
from typing import Dict, List, Optional

from utils.logger import get_logger


@dataclass
class AgentContext:
    """Контекст проекта, накапливаемый по мере прохождения пайплайна."""

    vision: str = ""
    requirements: str = ""
    architecture: str = ""
    design: str = ""
    frontend_code: str = ""
    backend_code: str = ""
    test_results: str = ""
    errors: List[str] = field(default_factory=list)
    history: List[Dict[str, str]] = field(default_factory=list)

    def add_history(self, agent: str, action: str, result: str):
        """Добавить запись в историю действий."""
        self.history.append({
            "agent": agent,
            "action": action,
            "result": result[:500],
        })

    def to_prompt(self, exclude: Optional[List[str]] = None) -> str:
        """Сформировать промпт из контекста для передачи агенту."""
        exclude = exclude or []
        parts = []

        if self.vision and "vision" not in exclude:
            parts.append(f"## Видение продукта\n{self.vision}")
        if self.requirements and "requirements" not in exclude:
            parts.append(f"## Требования\n{self.requirements}")
        if self.architecture and "architecture" not in exclude:
            parts.append(f"## Архитектура\n{self.architecture}")
        if self.design and "design" not in exclude:
            parts.append(f"## Дизайн-концепция\n{self.design}")
        if self.frontend_code and "frontend_code" not in exclude:
            parts.append(f"## Фронтенд код\n```\n{self.frontend_code[:2000]}\n```")
        if self.backend_code and "backend_code" not in exclude:
            parts.append(f"## Бэкенд код\n```\n{self.backend_code[:2000]}\n```")
        if self.test_results and "test_results" not in exclude:
            parts.append(f"## Результаты тестов\n{self.test_results}")
        if self.errors and "errors" not in exclude:
            parts.append(f"## Ошибки для исправления\n" + "\n".join(f"- {e}" for e in self.errors))

        if self.history:
            recent = self.history[-5:]
            history_text = "\n".join(f"- {h['agent']}: {h['action']}" for h in recent)
            parts.append(f"## Последние действия\n{history_text}")

        return "\n\n".join(parts) if parts else "Контекст пока пуст."

    def to_dict(self) -> Dict[str, str]:
        """Сериализация контекста."""
        return {
            "vision": self.vision,
            "requirements": self.requirements,
            "architecture": self.architecture,
            "design": self.design,
            "frontend_code": self.frontend_code,
            "backend_code": self.backend_code,
            "test_results": self.test_results,
            "errors": self.errors,
        }

    @classmethod
    def from_dict(cls, data: Dict) -> "AgentContext":
        """Десериализация контекста."""
        return cls(
            vision=data.get("vision", ""),
            requirements=data.get("requirements", ""),
            architecture=data.get("architecture", ""),
            design=data.get("design", ""),
            frontend_code=data.get("frontend_code", ""),
            backend_code=data.get("backend_code", ""),
            test_results=data.get("test_results", ""),
            errors=data.get("errors", []),
        )
