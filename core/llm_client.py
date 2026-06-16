import re
import time
from functools import wraps
from typing import List, Optional, Generator

from gigachat import GigaChat
from gigachat.models import Chat, Messages, MessagesRole

from config.settings import settings
from utils.logger import get_logger

logger = get_logger(__name__)

# Box-drawing characters (U+2500-U+257F) crash Windows cp1251/cp866 consoles
_BOX_DRAWING_RE = re.compile(r'[\u2500-\u257f]')
_BOX_REPLACEMENTS = {
    '\u2500': '-', '\u2501': '=', '\u2502': '|', '\u2503': '|',
    '\u250c': '+', '\u2510': '+', '\u2514': '+', '\u2518': '+',
    '\u251c': '+', '\u2524': '+', '\u252c': '+', '\u2534': '+',
    '\u253c': '+',
}


def _sanitize_llm_output(text: str) -> str:
    """Replace box-drawing and other problematic Unicode chars with ASCII equivalents"""
    if not text:
        return text
    def _replace(m):
        ch = m.group(0)
        return _BOX_REPLACEMENTS.get(ch, '+')
    return _BOX_DRAWING_RE.sub(_replace, text)


class GigaChatError(Exception):
    """Ошибка GigaChat API"""
    pass


class RateLimitError(GigaChatError):
    """Превышен лимит запросов"""
    pass


def retry_on_failure(max_attempts: int = 3, delay: float = 1.0, backoff: float = 2.0):
    """Декоратор для повторных попыток при ошибках"""
    def decorator(func):
        @wraps(func)
        def wrapper(*args, **kwargs):
            current_delay = delay
            last_exception = None
            
            for attempt in range(max_attempts):
                try:
                    return func(*args, **kwargs)
                except RateLimitError as e:
                    last_exception = e
                    logger.warning(f"Rate limit exceeded, waiting {current_delay}s (attempt {attempt + 1}/{max_attempts})")
                    time.sleep(current_delay)
                    current_delay *= backoff
                except GigaChatError as e:
                    last_exception = e
                    if attempt == max_attempts - 1:
                        raise
                    logger.warning(f"GigaChat error: {e}, retrying in {current_delay}s (attempt {attempt + 1}/{max_attempts})")
                    time.sleep(current_delay)
                    current_delay *= backoff
                except Exception as e:
                    logger.error(f"Unexpected error: {e}")
                    raise
            
            raise last_exception
        return wrapper
    return decorator


class GigaChatClient:
    """Клиент для работы с GigaChat API"""

    def __init__(self):
        self._client: Optional[GigaChat] = None
        self._request_count = 0
        self._last_request_time = 0
        self._rate_limit_delay = 1.0  # задержка между запросами в секундах

    def _check_rate_limit(self) -> None:
        """Проверка и соблюдение лимитов запросов"""
        current_time = time.time()
        time_since_last_request = current_time - self._last_request_time
        
        if time_since_last_request < self._rate_limit_delay:
            sleep_time = self._rate_limit_delay - time_since_last_request
            time.sleep(sleep_time)
        
        self._last_request_time = time.time()
        self._request_count += 1

    def _get_client(self) -> GigaChat:
        """Получить или создать клиент"""
        if self._client is None:
            self._client = GigaChat(
                credentials=settings.gigachat_credentials,
                scope=settings.gigachat_scope,
                model=settings.gigachat_model,
                verify_ssl_certs=False
            )
        return self._client

    @retry_on_failure(max_attempts=3, delay=2.0, backoff=2.0)
    def generate(
            self,
            prompt: str,
            system_prompt: Optional[str] = None,
            history: Optional[List[dict]] = None,
            temperature: float = None,
            max_tokens: int = None
    ) -> str:
        """Генерация ответа"""

        self._check_rate_limit()
        client = self._get_client()
        messages = []

        # Системный промпт
        if system_prompt:
            messages.append(
                Messages(role=MessagesRole.SYSTEM, content=system_prompt)
            )

        # История диалога
        if history:
            for msg in history:
                role = MessagesRole.USER if msg["role"] == "user" else MessagesRole.ASSISTANT
                messages.append(Messages(role=role, content=msg["content"]))

        # Текущий запрос
        messages.append(Messages(role=MessagesRole.USER, content=prompt))

        try:
            response = client.chat(
                Chat(
                    messages=messages,
                    temperature=temperature or settings.temperature,
                    max_tokens=max_tokens or settings.max_tokens
                )
            )

            result = response.choices[0].message.content
            result = _sanitize_llm_output(result)
            logger.info(f"GigaChat response received, length: {len(result)}")
            return result

        except Exception as e:
            error_msg = str(e)
            logger.error(f"GigaChat error: {error_msg}")
            
            # Проверяем на rate limit
            if "429" in error_msg or "rate limit" in error_msg.lower():
                raise RateLimitError(f"Rate limit exceeded: {error_msg}")
            
            raise GigaChatError(f"GigaChat API error: {error_msg}")

    @retry_on_failure(max_attempts=3, delay=2.0, backoff=2.0)
    def generate_with_functions(
            self,
            messages: List[dict],
            functions: List[dict],
            temperature: float = None,
            max_tokens: int = None
    ) -> dict:
        """Генерация ответа с поддержкой function calling (tools)."""

        self._check_rate_limit()
        client = self._get_client()

        from gigachat.models import Function

        chat_messages = []
        for msg in messages:
            role_str = msg.get("role", "user")
            if role_str == "system":
                role = MessagesRole.SYSTEM
            elif role_str == "assistant":
                role = MessagesRole.ASSISTANT
            elif role_str == "function":
                role = MessagesRole.ASSISTANT
            else:
                role = MessagesRole.USER

            content = msg.get("content")
            if role_str == "function":
                content = f"[Function result for {msg.get('name', 'unknown')}]: {content}"

            if content:
                chat_messages.append(Messages(role=role, content=content))

        giga_functions = []
        for func in functions:
            giga_functions.append(Function(
                name=func["name"],
                description=func.get("description", ""),
                parameters=func.get("inputSchema", {}),
            ))

        try:
            response = client.chat(
                Chat(
                    messages=chat_messages,
                    functions=giga_functions if giga_functions else None,
                    temperature=temperature or settings.temperature,
                    max_tokens=max_tokens or settings.max_tokens,
                )
            )

            choice = response.choices[0]
            message = choice.message

            result = {
                "content": _sanitize_llm_output(message.content) if message.content else None,
                "finish_reason": choice.finish_reason,
            }

            if hasattr(message, "function_call") and message.function_call:
                result["function_call"] = {
                    "name": message.function_call.name,
                    "arguments": message.function_call.arguments,
                }
                result["finish_reason"] = "function_call"
                logger.info(f"GigaChat function_call: {message.function_call.name}")
            else:
                logger.info(f"GigaChat text response, finish_reason={choice.finish_reason}, content_len={len(message.content) if message.content else 0}")

            return result

        except Exception as e:
            error_msg = str(e)
            logger.error(f"GigaChat error: {error_msg}")

            if "429" in error_msg or "rate limit" in error_msg.lower():
                raise RateLimitError(f"Rate limit exceeded: {error_msg}")

            raise GigaChatError(f"GigaChat API error: {error_msg}")

    @retry_on_failure(max_attempts=3, delay=2.0, backoff=2.0)
    def generate_stream(
            self,
            prompt: str,
            system_prompt: Optional[str] = None
    ) -> Generator[str, None, None]:
        """Потоковая генерация ответа"""

        self._check_rate_limit()
        client = self._get_client()
        messages = []

        if system_prompt:
            messages.append(
                Messages(role=MessagesRole.SYSTEM, content=system_prompt)
            )

        messages.append(Messages(role=MessagesRole.USER, content=prompt))

        try:
            for chunk in client.stream(Chat(messages=messages)):
                if chunk.choices[0].delta.content:
                    yield chunk.choices[0].delta.content
        except Exception as e:
            error_msg = str(e)
            logger.error(f"GigaChat stream error: {error_msg}")
            
            if "429" in error_msg or "rate limit" in error_msg.lower():
                raise RateLimitError(f"Rate limit exceeded: {error_msg}")
            
            raise GigaChatError(f"GigaChat stream error: {error_msg}")


# Синглтон клиента — создаётся лениво, при первом вызове _get_client()
gigachat_client = GigaChatClient()