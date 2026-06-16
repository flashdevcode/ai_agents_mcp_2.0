import os
from pathlib import Path

from dotenv import load_dotenv
from pydantic_settings import BaseSettings, SettingsConfigDict

load_dotenv()


class Settings(BaseSettings):
    """Настройки приложения"""

    # Конфигурация Pydantic - разрешаем дополнительные поля
    model_config = SettingsConfigDict(
        env_file=".env",
        env_file_encoding="utf-8",
        extra="ignore"  # Игнорируем лишние переменные из .env
    )

    # GigaChat
    gigachat_credentials: str = os.getenv("GIGACHAT_CREDENTIALS", "")
    gigachat_scope: str = os.getenv("GIGACHAT_SCOPE", "GIGACHAT_API_PERS")
    gigachat_model: str = "GigaChat"

    # Логирование
    log_level: str = os.getenv("LOG_LEVEL", "INFO")

    # Пути
    base_dir: Path = Path(__file__).parent.parent
    output_dir: Path = base_dir / "output"
    logs_dir: Path = base_dir / "logs"

    # Настройки агентов
    max_iterations: int = 10
    temperature: float = 0.7
    max_tokens: int = 2048


settings = Settings()

# Создаём директории если не существуют
settings.output_dir.mkdir(exist_ok=True)
settings.logs_dir.mkdir(exist_ok=True)