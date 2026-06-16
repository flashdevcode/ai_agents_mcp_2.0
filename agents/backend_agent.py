"""
BackendAgent — генерирует Python код и сохраняет в файлы через LLM.
"""

import re
from typing import Tuple, Dict, Any, Optional

from agents.base_agent import BaseAgent
from config.agents_config import AGENTS_CONFIGS, AgentRole
from core.task import Task
from workspace.workspace import Workspace
from workspace.context import AgentContext
from workspace.tools import AgentTools


class BackendAgent(BaseAgent):
    """Backend разработчик — пишет Python/FastAPI код через LLM."""

    def __init__(self):
        super().__init__(AGENTS_CONFIGS[AgentRole.BACKEND])

    def _process_task(self, task: Task) -> Tuple[str, Dict[str, Any]]:
        workspace: Workspace = task.artifacts.get("workspace")
        context: AgentContext = task.artifacts.get("context")
        tools: AgentTools = task.artifacts.get("tools")

        if not workspace or not context or not tools:
            return self._process_task_legacy(task)

        context_text = context.to_prompt(exclude=["backend_code"])

        prompt = f"""Write Python/FastAPI backend code for this project.

Context from previous agents:
{context_text}

Task: {task.title}
Description: {task.description}

Requirements:
- Use FastAPI with proper structure
- Include Pydantic models for data validation
- Create RESTful API endpoints matching the project requirements
- Include error handling and CORS middleware
- Write clean, working code — no placeholders

For each file, output in this exact format:
### File: backend/filename.py
```python
# complete working code
```

Create these files as needed:
- backend/main.py (FastAPI app with CORS, routes)
- backend/models.py (Pydantic models)
- backend/routes.py (API endpoints)

Use write_file tool to save each file."""

        response = self.think_with_tools(
            prompt=prompt,
            tools=tools.get_tools_for_llm(),
            tool_executor=tools.execute_tool,
            max_iterations=15,
        )

        files_created = []
        for file_name, code in self._extract_code_blocks(response).items():
            workspace.write_file(f"backend/{file_name}", code)
            files_created.append(f"backend/{file_name}")

        if not files_created:
            code = self._extract_code_from_response(response)
            if code:
                workspace.write_file("backend/main.py", code)
                files_created.append("backend/main.py")

        backend_files = workspace.list_files(dir_filter="backend")
        if backend_files:
            code_parts = []
            for f in backend_files:
                code_parts.append(f"--- {f} ---\n{workspace.read_file(f)}")
            context.backend_code = "\n\n".join(code_parts)
            context.add_history(self.name, "write_backend", f"Created {len(backend_files)} files")

        return response, {
            "files_created": backend_files,
            "backend_code": context.backend_code,
        }

    def _extract_code_blocks(self, response: str) -> Dict[str, str]:
        """Извлечь файлы из ответа LLM."""
        files = {}
        pattern = r"###\s*(?:File|Файл):\s*([^\n]+\.(?:py|yaml|yml|json|txt|toml))\s*\n```(?:python)?\s*(.*?)```"
        matches = re.findall(pattern, response, re.DOTALL | re.IGNORECASE)
        for filepath, code in matches:
            filename = filepath.strip().split("/")[-1]
            files[filename] = code.strip()
        return files

    def _extract_code_from_response(self, response: str) -> Optional[str]:
        """Извлечь Python код из ответа если нет блоков с именами файлов."""
        match = re.search(r'```python\s*(.*?)```', response, re.DOTALL)
        if match:
            return match.group(1).strip()
        return None

    def _process_task_legacy(self, task: Task) -> Tuple[str, Dict[str, Any]]:
        product_context = ""
        if hasattr(task, "context") and task.context:
            product_context = f"CONTEXT: {task.context}\n\n"

        task_prompt_template = self.config.task_prompt or ""
        prompt = task_prompt_template.format(
            context=product_context,
            title=task.title,
            description=task.description,
        )

        response = self.think(prompt)
        return response, {"type": "backend_code", "raw_response": response}
