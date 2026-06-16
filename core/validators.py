"""
Модели для валидации данных с помощью Pydantic
"""
import json
import re
from typing import List, Optional, Dict, Any

from pydantic import BaseModel, Field, field_validator, ConfigDict

from core.task import TaskPriority, TaskStatus


class TaskSchema(BaseModel):
    """Схема задачи для валидации JSON от LLM"""
    model_config = ConfigDict(
        json_schema_extra={
            "example": {
                "title": "Разработать API",
                "description": "Создать REST API для управления пользователями",
                "assigned_to": "backend",
                "priority": "high",
                "dependencies": []
            }
        }
    )
    
    title: str = Field(..., min_length=1, max_length=200, description="Заголовок задачи")
    description: str = Field(..., min_length=10, max_length=2000, description="Описание задачи")
    assigned_to: str = Field(..., description="Роль исполнителя")
    priority: TaskPriority = Field(default=TaskPriority.MEDIUM, description="Приоритет")
    dependencies: List[str] = Field(default_factory=list, description="ID зависимых задач")
    
    @field_validator('title')
    @classmethod
    def validate_title(cls, v):
        if not v.strip():
            raise ValueError("Заголовок не может быть пустым")
        return v.strip()
    
    @field_validator('description')
    @classmethod
    def validate_description(cls, v):
        if len(v.strip()) < 10:
            raise ValueError("Описание должно содержать минимум 10 символов")
        return v.strip()
    
    @field_validator('assigned_to')
    @classmethod
    def validate_assigned_to(cls, v):
        valid_roles = ['creative', 'analyst', 'architect', 'backend', 'frontend', 'tester', 'project_manager']
        v_lower = v.lower().strip()
        if not any(role in v_lower for role in valid_roles):
            raise ValueError(f"Невалидная роль: {v}. Допустимы: {', '.join(valid_roles)}")
        return v_lower


class ProjectPlanSchema(BaseModel):
    """Схема плана проекта для валидации"""
    model_config = ConfigDict(
        json_schema_extra={
            "example": {
                "project_name": "Веб-сайт компании",
                "description": "Создание корпоративного сайта",
                "tasks": [
                    {
                        "title": "Анализ требований",
                        "description": "Собрать и проанализировать требования заказчика",
                        "assigned_to": "analyst",
                        "priority": "high",
                        "dependencies": []
                    }
                ]
            }
        }
    )
    
    project_name: str = Field(..., min_length=1, max_length=100)
    description: str = Field(..., min_length=10, max_length=1000)
    tasks: List[TaskSchema] = Field(..., min_length=1, max_length=50)


class CodeBlockSchema(BaseModel):
    """Схема блока кода для валидации"""
    model_config = ConfigDict(
        json_schema_extra={
            "example": {
                "filename": "main.py",
                "language": "python",
                "content": "print('Hello, World!')",
                "description": "Основной файл приложения"
            }
        }
    )
    
    filename: str = Field(..., pattern=r'^[\w\-\.]+$', description="Имя файла")
    language: str = Field(..., description="Язык программирования")
    content: str = Field(..., min_length=1, description="Содержимое файла")
    description: Optional[str] = Field(None, max_length=500)
    
    @field_validator('filename')
    @classmethod
    def validate_filename(cls, v):
        if not v.strip():
            raise ValueError("Имя файла не может быть пустым")
        # Проверка на опасные символы
        dangerous_chars = ['/', '\\', '..', '~', '$', '`']
        if any(char in v for char in dangerous_chars):
            raise ValueError("Имя файла содержит недопустимые символы")
        return v.strip()


class AgentResponseSchema(BaseModel):
    """Схема ответа агента для валидации"""
    model_config = ConfigDict(
        json_schema_extra={
            "example": {
                "success": True,
                "result": "Задача выполнена успешно",
                "artifacts": {"files_created": 5},
                "error": None,
                "metadata": {"duration": 10.5}
            }
        }
    )
    
    success: bool = Field(..., description="Успешность выполнения")
    result: str = Field(..., description="Результат работы")
    artifacts: Dict[str, Any] = Field(default_factory=dict, description="Артефакты")
    error: Optional[str] = Field(None, description="Ошибка если есть")
    metadata: Dict[str, Any] = Field(default_factory=dict, description="Метаданные")


class ValidationResult(BaseModel):
    """Результат валидации"""
    is_valid: bool
    errors: List[str] = Field(default_factory=list)
    warnings: List[str] = Field(default_factory=list)
    data: Optional[Dict[str, Any]] = None
    
    def add_error(self, error: str):
        self.errors.append(error)
        self.is_valid = False
    
    def add_warning(self, warning: str):
        self.warnings.append(warning)


class JsonValidator:
    """Валидатор JSON ответов от LLM"""
    
    @staticmethod
    def validate_task_json(json_str: str) -> ValidationResult:
        """Валидировать JSON задачи"""
        result = ValidationResult(is_valid=True)
        
        try:
            data = json.loads(json_str)
            task = TaskSchema(**data)
            result.data = task.model_dump()
            return result
        except json.JSONDecodeError as e:
            result.add_error(f"Некорректный JSON: {str(e)}")
            return result
        except Exception as e:
            result.add_error(f"Ошибка валидации: {str(e)}")
            return result
    
    @staticmethod
    def validate_project_plan_json(json_str: str) -> ValidationResult:
        """Валидировать JSON плана проекта"""
        result = ValidationResult(is_valid=True)
        
        try:
            data = json.loads(json_str)
            
            if isinstance(data, list):
                data = {"project_name": "Проект", "description": "", "tasks": data}
            
            plan = ProjectPlanSchema(**data)
            result.data = plan.model_dump()
            return result
        except json.JSONDecodeError as e:
            result.add_error(f"Некорректный JSON: {str(e)}")
            return result
        except Exception as e:
            result.add_error(f"Ошибка валидации: {str(e)}")
            return result
    
    @staticmethod
    def extract_json_from_text(text: str) -> Optional[str]:
        """Извлечь JSON из текста ответа LLM"""
        json_pattern = r'```(?:json)?\s*(\{.*?\})\s*```'
        match = re.search(json_pattern, text, re.DOTALL)
        if match:
            return match.group(1)
        
        brace_pattern = r'\{[^{}]*(?:\{[^{}]*\}[^{}]*)*\}'
        match = re.search(brace_pattern, text, re.DOTALL)
        if match:
            return match.group(0)
        
        return None
    
    @staticmethod
    def safe_parse_json(text: str, schema_class=None) -> ValidationResult:
        """Безопасный парсинг JSON с извлечением из текста"""
        result = ValidationResult(is_valid=True)
        
        json_str = JsonValidator.extract_json_from_text(text)
        
        if not json_str:
            json_str = text
        
        try:
            data = json.loads(json_str)
            
            if schema_class:
                validated = schema_class(**data)
                result.data = validated.model_dump()
            else:
                result.data = data
            
            return result
        except Exception as e:
            result.add_error(f"Ошибка парсинга JSON: {str(e)}")
            return result
