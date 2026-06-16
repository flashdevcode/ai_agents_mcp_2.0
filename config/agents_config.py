from dataclasses import dataclass
from enum import Enum
from pathlib import Path
from typing import List, Optional

import yaml


class AgentRole(Enum):
    PROJECT_MANAGER = "project_manager"
    CREATIVE = "creative"
    ANALYST = "analyst"
    ARCHITECT = "architect"
    BACKEND = "backend"
    FRONTEND = "frontend"
    TESTER = "tester"


@dataclass
class AgentConfig:
    role: AgentRole
    name: str
    description: str
    system_prompt: str
    skills: List[str]
    color: str
    task_prompt: Optional[str] = None


def _load_agents_from_yaml() -> dict:
    config_path = Path(__file__).parent / "agents_prompts.yaml"
    if not config_path.exists():
        raise FileNotFoundError(f"Agents config not found: {config_path}")

    with open(config_path, "r", encoding="utf-8") as f:
        data = yaml.safe_load(f)

    configs = {}
    for role_enum in AgentRole:
        role_key = role_enum.value
        if role_key not in data:
            raise ValueError(f"Missing config for role: {role_key}")

        agent_data = data[role_key]
        configs[role_enum] = AgentConfig(
            role=role_enum,
            name=agent_data["name"],
            description=agent_data["description"],
            system_prompt=agent_data["system_prompt"],
            skills=agent_data.get("skills", []),
            color=agent_data.get("color", "#999999"),
            task_prompt=agent_data.get("task_prompt"),
        )

    return configs


AGENTS_CONFIGS = _load_agents_from_yaml()
