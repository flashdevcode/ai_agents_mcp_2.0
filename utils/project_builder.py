import json
import re
from dataclasses import dataclass
from datetime import datetime
from pathlib import Path
from typing import Dict, List, Optional

from config.settings import settings
from utils.logger import get_logger
from utils.templates import SiteContent, render_site, TEMPLATES

logger = get_logger("project_builder")


class ProjectBuilder:
    def __init__(self, project_name: str):
        self.project_name = self._sanitize_name(project_name)
        timestamp = datetime.now().strftime("%Y%m%d_%H%M%S")
        self.project_dir = settings.output_dir / f"{self.project_name}_{timestamp}"
        self.logger = get_logger("project_builder")

    def _sanitize_name(self, name: str) -> str:
        clean = re.sub(r"[^\w\-]", "_", name)[:30]
        return clean if clean else "project"

    def create_structure(self) -> Path:
        self.project_dir.mkdir(parents=True, exist_ok=True)
        self.logger.info(f"Created project dir: {self.project_dir}")
        return self.project_dir

    def extract_and_save(self, agent_results: Dict[str, str], user_request: str = "") -> List[Path]:
        self.create_structure()
        saved_files = []

        # Try to extract template JSON from frontend agent
        frontend_result = agent_results.get("frontend", "")
        content = self._parse_template_json(frontend_result)

        if content:
            self.logger.info(f"Template: {content.template_type}, title: {content.title}")
            html = render_site(content)
        else:
            self.logger.warning("No valid template JSON found, generating from request")
            content = self._generate_from_request(user_request)
            html = render_site(content)

        # Validate and fix HTML
        html = self._validate_html(html)

        # Save index.html
        index_path = self.project_dir / "index.html"
        index_path.write_text(html, encoding="utf-8")
        saved_files.append(index_path)
        self.logger.info(f"Saved: {index_path} ({len(html)} bytes)")

        # Also save any backend code
        backend_result = agent_results.get("backend", "")
        if backend_result:
            backend_files = self._extract_backend_files(backend_result)
            for filename, code in backend_files.items():
                file_path = self.project_dir / "backend" / filename
                file_path.parent.mkdir(parents=True, exist_ok=True)
                file_path.write_text(code, encoding="utf-8")
                saved_files.append(file_path)
                self.logger.info(f"Saved backend: {file_path}")

        self.logger.info(f"Total files saved: {len(saved_files)}")
        return saved_files

    def _validate_html(self, html: str) -> str:
        """Validate and fix common HTML issues"""
        issues = []

        # Check required elements
        if "<!DOCTYPE html>" not in html:
            html = "<!DOCTYPE html>\n" + html
            issues.append("Added DOCTYPE")

        if "<html" not in html:
            html = "<html lang='en'>\n" + html
            issues.append("Added html tag")

        if "<head>" not in html.lower():
            html = html.replace("<body", "<head><meta charset='UTF-8'></head><body", 1)
            issues.append("Added head section")

        if "<title>" not in html.lower():
            html = html.replace("</head>", "<title>Site</title></head>", 1)
            issues.append("Added title")

        if "tailwindcss" not in html:
            html = html.replace("</head>",
                "<script src='https://cdn.tailwindcss.com'></script></head>", 1)
            issues.append("Added Tailwind CSS")

        if "alpinejs" not in html:
            html = html.replace("</body>",
                "<script defer src='https://cdn.jsdelivr.net/npm/alpinejs@3.x.x/dist/cdn.min.js'></script></body>", 1)
            issues.append("Added Alpine.js")

        if not html.strip().endswith("</html>"):
            html = html.rstrip() + "\n</html>"
            issues.append("Closed html tag")

        # Fix common broken tags
        html = html.replace("< br>", "<br>")
        html = html.replace("< br/>", "<br/>")

        if issues:
            self.logger.info(f"HTML fixes applied: {', '.join(issues)}")

        return html

    def _parse_template_json(self, text: str) -> Optional[SiteContent]:
        """Extract template JSON from agent response"""
        if not text:
            return None

        # Try to find JSON in ```json ... ``` blocks
        json_match = re.search(r"```json\s*(.*?)\s*```", text, re.DOTALL)
        if json_match:
            json_str = json_match.group(1)
        else:
            # Try to find raw JSON object
            json_match = re.search(r"\{[^{}]*(?:\{[^{}]*\}[^{}]*)*\}", text, re.DOTALL)
            if json_match:
                json_str = json_match.group(0)
            else:
                return None

        try:
            data = json.loads(json_str)
        except json.JSONDecodeError:
            self.logger.warning(f"Failed to parse JSON from agent response")
            return None

        # Validate and build SiteContent
        valid_templates = set(TEMPLATES.keys())
        template_type = data.get("template_type", "landing")
        if template_type not in valid_templates:
            template_type = "landing"

        features = []
        for f in data.get("features", []):
            if isinstance(f, dict) and "title" in f:
                features.append({
                    "icon": f.get("icon", "star"),
                    "title": f.get("title", ""),
                    "description": f.get("description", ""),
                })

        return SiteContent(
            title=data.get("title", "My Website"),
            description=data.get("description", "Welcome"),
            primary_color=data.get("primary_color", "#6366f1"),
            secondary_color=data.get("secondary_color", "#8b5cf6"),
            template_type=template_type,
            hero_heading=data.get("hero_heading", ""),
            hero_subheading=data.get("hero_subheading", ""),
            features=features,
            about_text=data.get("about_text", ""),
            contact_title=data.get("contact_title", "Get in Touch"),
        )

    def _extract_backend_files(self, text: str) -> Dict[str, str]:
        """Extract Python files from backend agent response"""
        files = {}
        pattern = r"###\s*(?:Файл|File):\s*([^\n]+\.py)\s*\n```python\s*(.*?)```"
        matches = re.findall(pattern, text, re.DOTALL | re.IGNORECASE)
        for filepath, code in matches:
            filename = filepath.strip().split("/")[-1]
            clean = code.strip()
            if clean:
                files[filename] = clean
        return files

    def _generate_from_request(self, request: str) -> SiteContent:
        """Generate content based on user's request"""
        request_lower = request.lower()

        # Detect theme and generate relevant content
        if any(w in request_lower for w in ["расписан", "schedule", "calendar", "клас", "class", "пары", "lecture"]):
            return SiteContent(
                title="РасписаниеПро",
                description="Удобное управление расписанием занятий",
                primary_color="#3b82f6",
                secondary_color="#06b6d4",
                template_type="landing",
                hero_heading="Все ваши пары в одном календаре",
                hero_subheading="Создавайте расписание, получайте напоминания, экспортируйте в Google Calendar",
                about_text="Мы giúp студентам и преподавателям организовать учебный процесс без стресса.",
                features=[
                    {"icon": "bolt", "title": "Календарь по группам", "description": "Просматривайте расписание своей группы с фильтрами по дням и неделям"},
                    {"icon": "shield", "title": "Напоминания", "description": "Получайте уведомления за 30 минут до начала пары"},
                    {"icon": "star", "title": "Экспорт", "description": "Синхронизируйте с Google Calendar и Apple Calendar"},
                    {"icon": "globe", "title": "Для всех групп", "description": "Более 50 групп ИТ-колледжа уже используют наш сервис"},
                    {"icon": "code", "title": "Простой интерфейс", "description": "Никакой регистрации — просто выберите группу и смотрите"},
                    {"icon": "heart", "title": "Бесплатно", "description": "Полностью бесплатно для студентов и преподавателей"},
                ],
            )

        elif any(w in request_lower for w in ["кофе", "coffee", "cafe", "кафе", "restaurant", "ресторан", "еда", "food"]):
            return SiteContent(
                title="Bean & Brew",
                description="Свежеобжаренный кофе с доставкой",
                primary_color="#92400e",
                secondary_color="#d97706",
                template_type="landing",
                hero_heading="Кофе, который стоит просыпаться",
                hero_subheading="Обжариваем зерна каждый понедельник. Доставляем свежими к вашей двери.",
                about_text="Мы — маленькая обжарка, которая верит, что каждый заслуживает отличного кофе без компромиссов.",
                features=[
                    {"icon": "bolt", "title": "Свежая обжарка", "description": "Кофе обжаривается каждую неделю и отправляется в тот же день"},
                    {"icon": "star", "title": "Индивидуальный помол", "description": "Выберите помол под ваш способ заваривания"},
                    {"icon": "heart", "title": "Подписка", "description": "Регулярная доставка вашей любимой смеси с скидкой 15%"},
                ],
            )

        elif any(w in request_lower for w in ["магазин", "shop", "store", "ecommerce", "купить", "buy", "товар"]):
            return SiteContent(
                title="Мой Магазин",
                description="Интернет-магазин с удобной навигацией",
                primary_color="#dc2626",
                secondary_color="#f97316",
                template_type="business",
                hero_heading="Находите лучшие товары",
                hero_subheading="Более 1000 товаров с быстрой доставкой по всей стране",
                about_text="Мы предлагаем широкий выбор качественных товаров по доступным ценам.",
                features=[
                    {"icon": "bolt", "title": "Быстрая доставка", "description": "Доставим ваш заказ за 1-3 дня в любой город"},
                    {"icon": "shield", "title": "Гарантия возврата", "description": "30 дней на возврат товара без вопросов"},
                    {"icon": "star", "title": "Лучшие цены", "description": "Прямые поставки от производителей — без наценок посредников"},
                ],
            )

        elif any(w in request_lower for w in ["портфолио", "portfolio", "резюме", "resume", "personal"]):
            return SiteContent(
                title="Моё Портфолио",
                description="Персональное портфолио разработчика",
                primary_color="#7c3aed",
                secondary_color="#a855f7",
                template_type="portfolio",
                hero_heading="Создаю цифровые продукты",
                hero_subheading="Full-stack разработчик с 5+ летним опытом",
                about_text="Специализируюсь на веб-приложениях и мобильных приложениях. Люблю чистый код и漂亮的 дизайн.",
                features=[
                    {"icon": "code", "title": "Веб-приложения", "description": "React, Vue, Node.js — от лендинга до SaaS-платформы"},
                    {"icon": "globe", "title": "Мобильная разработка", "description": "React Native и Flutter для iOS и Android"},
                    {"icon": "star", "title": "UI/UX Дизайн", "description": "Figma, прототипирование, пользовательские исследования"},
                ],
            )

        else:
            # Generic fallback — use first meaningful words from request as title
            words = request.split()[:4]
            title = " ".join(words) if words else "My Site"
            return SiteContent(
                title=title,
                description=request[:100] if len(request) > 10 else "Создано с помощью AI Agents Team",
                primary_color="#6366f1",
                secondary_color="#8b5cf6",
                template_type="landing",
                hero_heading=title,
                hero_subheading=request[:150] if len(request) > 10 else "Современный сайт, созданный AI-агентами",
                about_text=f"Этот сайт был создан автоматически по вашему запросу: {request[:200]}",
                features=[
                    {"icon": "star", "title": "Создано AI", "description": "Сайт сгенерирован и оформлен командой AI-агентов"},
                    {"icon": "bolt", "title": "Готово к запуску", "description": "Адаптивный дизайн, работает на всех устройствах"},
                    {"icon": "shield", "title": "Современные технологии", "description": "Tailwind CSS, Alpine.js, Responsive Design"},
                ],
            )

    def get_project_path(self) -> Path:
        return self.project_dir
