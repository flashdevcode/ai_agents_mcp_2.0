"""
FrontendAgent — генерирует HTML и сохраняет в файлы через LLM.
"""

import re
from typing import Tuple, Dict, Any, Optional

from agents.base_agent import BaseAgent
from config.agents_config import AGENTS_CONFIGS, AgentRole
from core.task import Task
from workspace.workspace import Workspace
from workspace.context import AgentContext
from workspace.tools import AgentTools


class FrontendAgent(BaseAgent):
    """Frontend разработчик — пишет HTML/CSS/JS код через LLM."""

    def __init__(self):
        super().__init__(AGENTS_CONFIGS[AgentRole.FRONTEND])

    def _process_task(self, task: Task) -> Tuple[str, Dict[str, Any]]:
        workspace: Workspace = task.artifacts.get("workspace")
        context: AgentContext = task.artifacts.get("context")
        tools: AgentTools = task.artifacts.get("tools")

        if not workspace or not context or not tools:
            return self._process_task_legacy(task)

        context_text = context.to_prompt(exclude=["frontend_code"])

        prompt = f"""Create a COMPLETELY WORKING single-page website as a single index.html file.

Context from previous agents:
{context_text}

Task: {task.title}
Description: {task.description}

Requirements:
- Use Tailwind CSS via CDN: <script src="https://cdn.tailwindcss.com"></script>
- Use Alpine.js via CDN: <script defer src="https://cdn.jsdelivr.net/npm/alpinejs@3.x.x/dist/cdn.min.js"></script>
- Modern, responsive, clean design
- Forms and buttons MUST WORK via Alpine.js
- Mobile-first responsive design
- NO Lorem Ipsum — write REAL content matching the project
- Match the language of the project description
- Include all HTML, CSS (via Tailwind classes), and JavaScript in a single file

Return the COMPLETE HTML code starting with <!DOCTYPE html> and ending with </html>.
Do NOT use markdown code blocks — output raw HTML only."""

        response = self.think(prompt)

        html_content = self._extract_html(response)

        if not html_content:
            html_content = response

        workspace.write_file("frontend/index.html", html_content)
        context.frontend_code = html_content
        context.add_history(self.name, "write_frontend", f"Created index.html ({len(html_content)} chars)")

        frontend_files = workspace.list_files(dir_filter="frontend")

        return html_content, {
            "files_created": frontend_files,
            "frontend_code": context.frontend_code,
        }

    def _extract_html(self, response: str) -> Optional[str]:
        """Извлечь HTML из ответа LLM."""
        if "<!DOCTYPE html>" in response or "<!doctype html>" in response.lower():
            start = response.lower().find("<!doctype html>")
            end = response.rfind("</html>")
            if end != -1:
                end += len("</html>")
            return response[start:end] if end > start else response[start:]

        match = re.search(r'```(?:html)?\s*(<!DOCTYPE.*?</html>)\s*```', response, re.DOTALL | re.IGNORECASE)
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
        return response, {"type": "frontend_code", "raw_response": response}
