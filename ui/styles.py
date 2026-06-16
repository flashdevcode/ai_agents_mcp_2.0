CUSTOM_CSS = """
<style>
    @import url('https://fonts.googleapis.com/css2?family=Inter:wght@300;400;500;600;700&display=swap');

    .stApp {
        font-family: 'Inter', sans-serif;
    }

    .main-header {
        font-size: 2.2rem;
        font-weight: 700;
        background: linear-gradient(135deg, #667eea 0%, #764ba2 100%);
        -webkit-background-clip: text;
        -webkit-text-fill-color: transparent;
        text-align: center;
        margin-bottom: 0.5rem;
    }

    .subtitle {
        text-align: center;
        color: #64748b;
        font-size: 1rem;
        margin-bottom: 2rem;
    }

    .agent-badge {
        display: inline-flex;
        align-items: center;
        gap: 6px;
        padding: 4px 10px;
        border-radius: 9999px;
        font-size: 0.75rem;
        font-weight: 500;
    }

    .agent-badge-busy {
        background: #fef3c7;
        color: #d97706;
    }

    .agent-badge-idle {
        background: #ecfdf5;
        color: #059669;
    }

    .task-card {
        border: 1px solid #e2e8f0;
        border-radius: 12px;
        padding: 16px;
        margin: 8px 0;
        background: white;
        transition: box-shadow 0.2s;
    }

    .task-card:hover {
        box-shadow: 0 4px 12px rgba(0,0,0,0.08);
    }

    .progress-modern {
        background: #f1f5f9;
        border-radius: 9999px;
        height: 8px;
        overflow: hidden;
    }

    .progress-fill {
        height: 100%;
        border-radius: 9999px;
        background: linear-gradient(90deg, #667eea, #764ba2);
        transition: width 0.5s ease;
    }

    .result-section {
        border: 1px solid #e2e8f0;
        border-radius: 12px;
        overflow: hidden;
    }
</style>
"""


def get_agent_color(role: str) -> str:
    colors = {
        "project_manager": "#3498db",
        "creative": "#9b59b6",
        "analyst": "#2ecc71",
        "architect": "#e74c3c",
        "backend": "#f39c12",
        "frontend": "#1abc9c",
        "tester": "#95a5a6",
    }
    return colors.get(role, "#333333")
