"""
Workspace — изолированная файловая среда для проекта.
Агенты создают, читают и модифицируют файлы через Workspace.
"""

import os
import shutil
import tempfile
from pathlib import Path
from typing import Dict, List, Optional

from utils.logger import get_logger

_PROJECT_ROOT = Path(__file__).parent.parent
_DEFAULT_OUTPUT_DIR = _PROJECT_ROOT / "output"


class Workspace:
    """Рабочая среда проекта с файловой системой и контекстом."""

    def __init__(self, project_name: str, base_dir: Optional[Path] = None):
        self.logger = get_logger("workspace")
        self.project_name = project_name
        self.base_dir = base_dir or _DEFAULT_OUTPUT_DIR
        self.base_dir.mkdir(parents=True, exist_ok=True)
        self.project_dir = self.base_dir / self._sanitize(project_name)
        self.project_dir.mkdir(parents=True, exist_ok=True)

        self.context_dir = self.project_dir / ".context"
        self.frontend_dir = self.project_dir / "frontend"
        self.backend_dir = self.project_dir / "backend"
        self.tests_dir = self.project_dir / "tests"
        self.output_dir = self.project_dir / "output"

        for d in [self.context_dir, self.frontend_dir, self.backend_dir, self.tests_dir, self.output_dir]:
            d.mkdir(parents=True, exist_ok=True)

        self.logger.info(f"Workspace created: {self.project_dir}")

    @staticmethod
    def _sanitize(name: str) -> str:
        clean = "".join(c if c.isalnum() or c in "-_" else "_" for c in name)[:50]
        return clean or "project"

    def write_file(self, path: str, content: str) -> str:
        """Записать файл в workspace."""
        file_path = self.project_dir / path
        file_path.parent.mkdir(parents=True, exist_ok=True)
        file_path.write_text(content, encoding="utf-8")
        self.logger.info(f"Written: {path} ({len(content)} chars)")
        return f"OK: {path} written"

    def read_file(self, path: str) -> str:
        """Прочитать файл из workspace."""
        file_path = self.project_dir / path
        if not file_path.exists():
            return f"ERROR: File not found: {path}"
        content = file_path.read_text(encoding="utf-8")
        self.logger.info(f"Read: {path} ({len(content)} chars)")
        return content

    def delete_file(self, path: str) -> str:
        """Удалить файл из workspace."""
        file_path = self.project_dir / path
        if not file_path.exists():
            return f"ERROR: File not found: {path}"
        file_path.unlink()
        self.logger.info(f"Deleted: {path}")
        return f"OK: {path} deleted"

    def list_files(self, pattern: str = "**/*", dir_filter: Optional[str] = None) -> List[str]:
        """Список файлов в workspace."""
        search_dir = self.project_dir
        if dir_filter:
            search_dir = self.project_dir / dir_filter

        files = []
        for f in sorted(search_dir.glob(pattern)):
            if f.is_file():
                rel = f.relative_to(self.project_dir)
                files.append(str(rel))
        return files

    def exists(self, path: str) -> bool:
        """Проверить существование файла."""
        return (self.project_dir / path).exists()

    def save_context(self, agent_name: str, content: str) -> str:
        """Сохранить контекст от агента."""
        file_path = self.context_dir / f"{agent_name}.md"
        file_path.write_text(content, encoding="utf-8")
        self.logger.info(f"Context saved: {agent_name}")
        return f"OK: context for {agent_name} saved"

    def get_context(self, agent_name: str) -> Optional[str]:
        """Получить контекст от агента."""
        file_path = self.context_dir / f"{agent_name}.md"
        if file_path.exists():
            return file_path.read_text(encoding="utf-8")
        return None

    def get_all_context(self) -> Dict[str, str]:
        """Получить весь контекст от всех агентов."""
        context = {}
        for f in sorted(self.context_dir.glob("*.md")):
            agent_name = f.stem
            context[agent_name] = f.read_text(encoding="utf-8")
        return context

    def get_project_path(self) -> Path:
        """Получить путь к проекту."""
        return self.project_dir

    def cleanup(self):
        """Удалить workspace."""
        if self.project_dir.exists():
            shutil.rmtree(self.project_dir, ignore_errors=True)
            self.logger.info(f"Workspace cleaned: {self.project_dir}")

    def __repr__(self) -> str:
        return f"Workspace(project={self.project_name}, path={self.project_dir})"
