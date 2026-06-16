from datetime import datetime
from pathlib import Path
from typing import Dict

from config.settings import settings
from utils.logger import get_logger

logger = get_logger("file_manager")


class FileManager:
    """Менеджер файлов проекта"""

    def __init__(self, project_name: str):
        self.project_name = self._sanitize_name(project_name)
        self.project_dir = settings.output_dir / f"{self.project_name}_{datetime.now().strftime('%Y%m%d_%H%M%S')}"
        self._create_structure()

    def _sanitize_name(self, name: str) -> str:
        """Очистка имени от недопустимых символов"""
        import re
        return re.sub(r'[^\w\-_]', '_', name)[:50]

    def _create_structure(self) -> None:
        """Создать структуру папок"""
        dirs = [
            self.project_dir,
            self.project_dir / "backend",
            self.project_dir / "frontend",
            self.project_dir / "docs",
            self.project_dir / "tests",
        ]
        for d in dirs:
            d.mkdir(parents=True, exist_ok=True)
        logger.info(f"Создана структура проекта: {self.project_dir}")

    def save_file(self, filename: str, content: str, subdir: str = "") -> Path:
        """Сохранить файл"""
        if subdir:
            file_path = self.project_dir / subdir / filename
        else:
            file_path = self.project_dir / filename

        file_path.parent.mkdir(parents=True, exist_ok=True)
        file_path.write_text(content, encoding="utf-8")
        logger.info(f"Сохранён файл: {file_path}")
        return file_path

    def save_code_blocks(self, code_blocks: Dict[str, str], subdir: str = "") -> None:
        """Сохранить несколько файлов кода"""
        for filename, code in code_blocks.items():
            self.save_file(filename, code, subdir)

    def save_documentation(self, doc_name: str, content: str) -> Path:
        """Сохранить документацию"""
        return self.save_file(f"{doc_name}.md", content, "docs")

    def get_project_path(self) -> Path:
        """Получить путь к проекту"""
        return self.project_dir