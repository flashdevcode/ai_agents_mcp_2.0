"""
Pre-built HTML templates for site generation.
Uses Jinja2 for template rendering.
"""

from dataclasses import dataclass, field
from pathlib import Path
from typing import List

from jinja2 import Environment, FileSystemLoader


@dataclass
class SiteContent:
    title: str = "My Website"
    description: str = "Welcome to our website"
    primary_color: str = "#6366f1"
    secondary_color: str = "#8b5cf6"
    template_type: str = "landing"
    hero_heading: str = ""
    hero_subheading: str = ""
    features: List[dict] = field(default_factory=list)
    about_text: str = ""
    contact_title: str = "Get in Touch"
    extra_sections: str = ""


_TEMPLATE_DIR = Path(__file__).parent / "templates_html"
_env = Environment(
    loader=FileSystemLoader(str(_TEMPLATE_DIR)),
    autoescape=False,
)
_env.globals["range"] = range


def render_landing(content: SiteContent) -> str:
    template = _env.get_template("landing.html")
    return _render(template, content)


def render_portfolio(content: SiteContent) -> str:
    template = _env.get_template("portfolio.html")
    return _render(template, content)


def render_business(content: SiteContent) -> str:
    template = _env.get_template("business.html")
    return _render(template, content)


def _render(template, content: SiteContent) -> str:
    testimonials = [
        {"text": "Amazing product! It completely transformed our workflow.", "name": "Sarah Chen", "role": "CTO, TechCorp"},
        {"text": "Best investment we made this year. Highly recommended.", "name": "Mike Johnson", "role": "Founder, StartupXYZ"},
        {"text": "The support team is incredible. They helped us every step of the way.", "name": "Emma Wilson", "role": "PM, DesignCo"},
    ]
    return template.render(
        title=content.title,
        primary_color=content.primary_color,
        secondary_color=content.secondary_color,
        hero_heading=content.hero_heading or content.title,
        hero_subheading=content.hero_subheading or content.description,
        about_text=content.about_text or "We are a passionate team dedicated to building exceptional products that make a difference.",
        features=content.features[:6],
        testimonials=testimonials,
    )


TEMPLATES = {"landing": render_landing, "portfolio": render_portfolio, "business": render_business}


def render_site(content: SiteContent) -> str:
    renderer = TEMPLATES.get(content.template_type, render_landing)
    return renderer(content)
