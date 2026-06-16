"""
Тесты для модуля валидации JSON
"""
import pytest

from core.validators import (
    JsonValidator,
    TaskSchema,
    ProjectPlanSchema,
    CodeBlockSchema,
    TaskPriority
)


class TestTaskSchema:
    """Тесты валидации задач"""
    
    def test_valid_task(self):
        """Валидная задача"""
        task = TaskSchema(
            title="Разработать API",
            description="Создать REST API для управления пользователями с методами CRUD",
            assigned_to="backend",
            priority=TaskPriority.HIGH,
            dependencies=[]
        )
        assert task.title == "Разработать API"
        assert task.assigned_to == "backend"
        assert task.priority == TaskPriority.HIGH
    
    def test_invalid_role(self):
        """Невалидная роль"""
        with pytest.raises(ValueError):
            TaskSchema(
                title="Задача",
                description="Описание задачи достаточно длинное",
                assigned_to="invalid_role"
            )
    
    def test_short_description(self):
        """Слишком короткое описание"""
        with pytest.raises(ValueError):
            TaskSchema(
                title="Задача",
                description="Коротко",
                assigned_to="backend"
            )
    
    def test_empty_title(self):
        """Пустой заголовок"""
        with pytest.raises(ValueError):
            TaskSchema(
                title="",
                description="Описание задачи достаточно длинное",
                assigned_to="backend"
            )


class TestJsonValidator:
    """Тесты валидатора JSON"""
    
    def test_extract_json_from_code_block(self):
        """Извлечение JSON из ```json блока"""
        text = '''
        Вот план проекта:
        ```json
        {
            "title": "Задача",
            "description": "Описание задачи для тестирования валидации",
            "assigned_to": "backend"
        }
        ```
        Конец ответа.
        '''
        json_str = JsonValidator.extract_json_from_text(text)
        assert json_str is not None
        assert '"title": "Задача"' in json_str
    
    def test_extract_json_plain(self):
        """Извлечение JSON без markdown"""
        text = '''
        {
            "title": "Задача",
            "description": "Описание задачи для тестирования валидации",
            "assigned_to": "frontend"
        }
        '''
        json_str = JsonValidator.extract_json_from_text(text)
        assert json_str is not None
    
    def test_validate_valid_task_json(self):
        """Валидация корректного JSON задачи"""
        json_str = '''
        {
            "title": "Разработать фронтенд",
            "description": "Создать пользовательский интерфейс на React",
            "assigned_to": "frontend",
            "priority": "high",
            "dependencies": []
        }
        '''
        result = JsonValidator.validate_task_json(json_str)
        assert result.is_valid
        assert result.data is not None
        assert result.data["title"] == "Разработать фронтенд"
    
    def test_validate_invalid_json(self):
        """Валидация некорректного JSON"""
        json_str = '{"title": "Задача", invalid}'
        result = JsonValidator.validate_task_json(json_str)
        assert not result.is_valid
        assert len(result.errors) > 0
    
    def test_validate_task_with_invalid_role(self):
        """Валидация задачи с невалидной ролью"""
        json_str = '''
        {
            "title": "Задача",
            "description": "Описание задачи для тестирования валидации роли",
            "assigned_to": "completely_unknown_role"
        }
        '''
        result = JsonValidator.validate_task_json(json_str)
        # Валидатор ищет подстроки, поэтому "super_backend_dev" будет принят как "backend"
        # Для полностью неизвестной роли должен быть error
        assert not result.is_valid
        assert len(result.errors) > 0
    
    def test_safe_parse_with_extraction(self):
        """Безопасный парсинг с извлечением из текста"""
        text = '''
        Конечно! Вот план:
        ```json
        {
            "project_name": "Тестовый проект",
            "description": "Описание проекта",
            "tasks": [
                {
                    "title": "Первая задача",
                    "description": "Описание первой задачи для валидации",
                    "assigned_to": "analyst"
                }
            ]
        }
        ```
        Надеюсь это поможет!
        '''
        result = JsonValidator.safe_parse_json(text, ProjectPlanSchema)
        assert result.is_valid
        assert result.data is not None
        assert result.data["project_name"] == "Тестовый проект"


class TestProjectPlanSchema:
    """Тесты схемы плана проекта"""
    
    def test_valid_plan(self):
        """Валидный план проекта"""
        plan = ProjectPlanSchema(
            project_name="Веб-сайт",
            description="Создание корпоративного веб-сайта",
            tasks=[
                {
                    "title": "Анализ требований",
                    "description": "Собрать и проанализировать требования заказчика",
                    "assigned_to": "analyst"
                },
                {
                    "title": "Разработка дизайна",
                    "description": "Создать дизайн-макеты всех страниц сайта",
                    "assigned_to": "creative",
                    "dependencies": ["task_1"]
                }
            ]
        )
        assert len(plan.tasks) == 2
        assert plan.project_name == "Веб-сайт"


class TestCodeBlockSchema:
    """Тесты схемы блока кода"""
    
    def test_valid_code_block(self):
        """Валидный блок кода"""
        block = CodeBlockSchema(
            filename="app.py",
            language="python",
            content="def main():\n    print('Hello')",
            description="Основной файл приложения"
        )
        assert block.filename == "app.py"
        assert block.language == "python"
    
    def test_dangerous_filename(self):
        """Опасное имя файла"""
        with pytest.raises(ValueError):
            CodeBlockSchema(
                filename="../etc/passwd",
                language="text",
                content="content"
            )
    
    def test_path_in_filename(self):
        """Путь в имени файла"""
        with pytest.raises(ValueError):
            CodeBlockSchema(
                filename="/etc/passwd",
                language="text",
                content="content"
            )


if __name__ == "__main__":
    pytest.main([__file__, "-v"])
