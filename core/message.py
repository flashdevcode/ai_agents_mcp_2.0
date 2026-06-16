import uuid
from dataclasses import dataclass, field
from datetime import datetime
from enum import Enum
from typing import Optional, Dict, Any


class MessageType(Enum):
    """Типы сообщений"""
    USER = "user"
    AGENT = "agent"
    SYSTEM = "system"
    TASK = "task"
    RESULT = "result"


@dataclass
class Message:
    """Модель сообщения"""
    content: str
    message_type: MessageType
    sender: str
    receiver: Optional[str] = None
    metadata: Dict[str, Any] = field(default_factory=dict)
    message_id: str = field(default_factory=lambda: str(uuid.uuid4()))
    timestamp: datetime = field(default_factory=datetime.now)

    def to_dict(self) -> Dict[str, Any]:
        """Преобразование в словарь"""
        return {
            "message_id": self.message_id,
            "content": self.content,
            "message_type": self.message_type.value,
            "sender": self.sender,
            "receiver": self.receiver,
            "metadata": self.metadata,
            "timestamp": self.timestamp.isoformat()
        }


@dataclass
class Conversation:
    """Хранение истории диалога с ограничением размера"""
    messages: list = field(default_factory=list)
    max_messages: int = 100

    def add_message(self, message: Message) -> None:
        """Добавить сообщение с автоочисткой при переполнении"""
        self.messages.append(message)
        if len(self.messages) > self.max_messages:
            self.messages = self.messages[-self.max_messages:]

    def get_history(self, limit: int = 10) -> list:
        """Получить последние сообщения"""
        return self.messages[-limit:]

    def clear(self) -> None:
        """Очистить историю"""
        self.messages.clear()