"""
BaseAgent — базовый класс для агентов с поддержкой tool_use.
Агенты используют инструменты для работы с файлами и выполнения кода.
"""

import json
from abc import ABC, abstractmethod
from dataclasses import dataclass
from typing import Optional, List, Dict, Any, Callable

from config.agents_config import AgentConfig, AgentRole
from core.llm_client import gigachat_client
from core.message import Message, MessageType, Conversation
from core.task import Task
from utils.logger import get_logger


@dataclass
class AgentState:
    is_busy: bool = False
    current_task: Optional[Task] = None
    tasks_completed: int = 0
    last_error: Optional[str] = None


class BaseAgent(ABC):
    def __init__(self, config: AgentConfig):
        self.config = config
        self.state = AgentState()
        self.conversation = Conversation()
        self.logger = get_logger(f"agent.{config.role.value}")
        self._observers: List[Callable] = []

    @property
    def name(self) -> str:
        return self.config.name

    @property
    def role(self) -> AgentRole:
        return self.config.role

    @property
    def is_busy(self) -> bool:
        return self.state.is_busy

    def add_observer(self, callback: Callable) -> None:
        self._observers.append(callback)

    def _notify_observers(self, event: str, data: Any) -> None:
        for callback in self._observers:
            try:
                callback(self, event, data)
            except Exception as e:
                self.logger.error(f"Observer error: {e}")

    def think(self, prompt: str, context: Optional[str] = None, expect_json: bool = False) -> str:
        """Обычный запрос к LLM без инструментов."""
        full_prompt = prompt
        if context:
            full_prompt = f"Context:\n{context}\n\nTask:\n{prompt}"

        if expect_json:
            full_prompt += "\n\nImportant: Response must be in JSON format. Use ```json ... ``` wrapping."

        history = [
            {"role": "user" if m.message_type == MessageType.USER else "assistant",
             "content": m.content}
            for m in self.conversation.get_history(5)
        ]

        response = gigachat_client.generate(
            prompt=full_prompt,
            system_prompt=self.config.system_prompt,
            history=history,
        )

        self.conversation.add_message(
            Message(content=prompt, message_type=MessageType.USER, sender="system")
        )
        self.conversation.add_message(
            Message(content=response, message_type=MessageType.AGENT, sender=self.name)
        )

        return response

    def think_with_tools(
        self,
        prompt: str,
        tools: List[Dict[str, Any]],
        tool_executor: Callable[[str, Dict[str, Any]], str],
        context: Optional[str] = None,
        max_iterations: int = 15,
    ) -> str:
        """
        Цикл agent: LLM вызывает инструменты, пока не завершит задачу.
        
        Args:
            prompt: Начальный промпт для LLM
            tools: Список инструментов для LLM
            tool_executor: Функция вызова инструмента (name, args) -> result
            context: Дополнительный контекст
            max_iterations: Максимальное количество итераций
        
        Returns:
            Финальный ответ LLM
        """
        full_prompt = prompt
        if context:
            full_prompt = f"{context}\n\n{prompt}"

        history = [
            {"role": "user" if m.message_type == MessageType.USER else "assistant",
             "content": m.content}
            for m in self.conversation.get_history(3)
        ]

        messages = []
        if self.config.system_prompt:
            messages.append({"role": "system", "content": self.config.system_prompt})
        messages.extend(history)
        messages.append({"role": "user", "content": full_prompt})

        for iteration in range(max_iterations):
            self.logger.info(f"Agent {self.name} - iteration {iteration + 1}/{max_iterations}")

            response = gigachat_client.generate_with_functions(
                messages=messages,
                functions=tools,
            )

            self.logger.info(f"Agent {self.name} - response keys: {list(response.keys())}, finish_reason: {response.get('finish_reason')}")

            if response.get("finish_reason") == "function_call":
                func_name = response["function_call"]["name"]
                func_args_raw = response["function_call"].get("arguments", "{}")

                if isinstance(func_args_raw, dict):
                    func_args = func_args_raw
                else:
                    try:
                        func_args = json.loads(func_args_raw)
                    except (json.JSONDecodeError, TypeError):
                        func_args = {}

                self.logger.info(f"Calling tool: {func_name}({list(func_args.keys())})")
                self._notify_observers("tool_called", {"tool": func_name, "args": func_args})

                tool_result = tool_executor(func_name, func_args)

                messages.append({
                    "role": "assistant",
                    "content": None,
                    "function_call": {
                        "name": func_name,
                        "arguments": json.dumps(func_args) if isinstance(func_args, dict) else func_args_raw,
                    },
                })
                messages.append({
                    "role": "function",
                    "name": func_name,
                    "content": str(tool_result)[:4000],
                })

                self._notify_observers("tool_result", {"tool": func_name, "result": str(tool_result)[:200]})
            else:
                final_response = response.get("content") or ""
                self.conversation.add_message(
                    Message(content=prompt, message_type=MessageType.USER, sender="system")
                )
                self.conversation.add_message(
                    Message(content=final_response, message_type=MessageType.AGENT, sender=self.name)
                )
                return final_response

        self.logger.warning(f"Agent {self.name} reached max iterations ({max_iterations})")
        return "Task completed (max iterations reached)"

    def execute_task(self, task: Task) -> Task:
        self.logger.info(f"{self.name} starting task: {task.title}")
        self.state.is_busy = True
        self.state.current_task = task
        task.start()

        self._notify_observers("task_started", task)

        try:
            result, artifacts = self._process_task(task)
            task.complete(result, artifacts)
            self.state.tasks_completed += 1
            self.logger.info(f"{self.name} completed task: {task.title}")
            self._notify_observers("task_completed", task)

        except Exception as e:
            error_msg = str(e)
            task.fail(error_msg)
            self.state.last_error = error_msg
            self.logger.error(f"{self.name} error: {error_msg}")
            self._notify_observers("task_failed", task)

        finally:
            self.state.is_busy = False
            self.state.current_task = None

        return task

    @abstractmethod
    def _process_task(self, task: Task) -> tuple:
        pass

    def get_status(self) -> Dict[str, Any]:
        return {
            "name": self.name,
            "role": self.role.value,
            "is_busy": self.is_busy,
            "current_task": self.state.current_task.title if self.state.current_task else None,
            "tasks_completed": self.state.tasks_completed,
            "color": self.config.color,
        }
