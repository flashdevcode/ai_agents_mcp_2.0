import sys
import os
import threading
import time
import json
import tempfile
from pathlib import Path

# Fix Windows encoding BEFORE any imports
if os.name == "nt":
    sys.path.insert(0, str(Path(__file__).parent.parent))
    from utils.fix_encoding import fix_encoding
    fix_encoding()

ROOT_DIR = Path(__file__).parent.parent
sys.path.insert(0, str(ROOT_DIR))

import streamlit as st

from orchestrator.orchestrator import Orchestrator
from ui.styles import CUSTOM_CSS
from ui.components import (
    render_agent_card,
    render_task_card,
    render_execution_log,
    render_progress_bar,
    render_chat_message,
)

_BG_RESULT_FILE = Path(tempfile.gettempdir()) / "ai_agents_bg_result.json"


def init_session_state():
    if "orchestrator" not in st.session_state:
        st.session_state.orchestrator = Orchestrator()
    if "messages" not in st.session_state:
        st.session_state.messages = []
    if "current_project" not in st.session_state:
        st.session_state.current_project = None
    if "is_running" not in st.session_state:
        st.session_state.is_running = False
    if "progress_log" not in st.session_state:
        st.session_state.progress_log = []
    if "project_error" not in st.session_state:
        st.session_state.project_error = None
    if "project_path" not in st.session_state:
        st.session_state.project_path = None
    if "project_result" not in st.session_state:
        st.session_state.project_result = None


def _on_project_event(event_type: str, data: dict):
    """Callback для обновления прогресса в реальном времени"""
    try:
        if "progress_log" not in st.session_state:
            return

        agent = data.get("agent", "System")
        role = data.get("agent_role", "")
        task_data = data.get("data", {})

        if isinstance(task_data, dict):
            task_title = task_data.get("title", "")
        else:
            task_title = str(task_data)[:80]

        icons = {
            "task_started": "▶",
            "task_completed": "✅",
            "task_failed": "❌",
            "tool_called": "🔧",
            "tool_result": "📥",
            "project_started": "🚀",
            "plan_created": "📋",
        }

        icon = icons.get(event_type, "•")

        entry = {
            "icon": icon,
            "event": event_type,
            "agent": agent,
            "role": role,
            "task": task_title,
            "time": time.strftime("%H:%M:%S"),
        }
        st.session_state.progress_log.append(entry)
    except Exception:
        pass


def _run_project_in_background(orchestrator: Orchestrator, user_request: str):
    """Запуск проекта в фоновом потоке"""
    try:
        orchestrator.add_event_callback(_on_project_event)
        project = orchestrator.execute_project(user_request)
        result = {
            "project_id": project.project_id,
            "progress": project.get_progress(),
            "tasks_count": len(project.tasks),
            "completed_count": len([t for t in project.tasks if t.status.value == "completed"]),
            "path": str(orchestrator.get_project_path()) if orchestrator.get_project_path() else None,
            "files": orchestrator.workspace.list_files() if orchestrator.workspace else [],
            "tasks": [
                {"title": t.title, "status": t.status.value, "assigned_to": t.assigned_to}
                for t in project.tasks
            ],
        }
        _BG_RESULT_FILE.write_text(json.dumps(result, ensure_ascii=False), encoding="utf-8")
    except Exception as e:
        error_result = {"error": str(e)}
        _BG_RESULT_FILE.write_text(json.dumps(error_result), encoding="utf-8")


def _check_bg_result():
    """Проверить результат фонового потока"""
    if _BG_RESULT_FILE.exists():
        try:
            data = json.loads(_BG_RESULT_FILE.read_text(encoding="utf-8"))
            _BG_RESULT_FILE.unlink(missing_ok=True)
            return data
        except Exception:
            return None
    return None


def _render_progress_sidebar():
    """Отрисовка лога прогресса в сайдбаре"""
    log = st.session_state.progress_log
    if not log:
        return

    st.subheader("Live Progress")

    container = st.container(height=400)
    with container:
        for entry in reversed(log[-30:]):
            agent = entry["agent"]
            icon = entry["icon"]
            task = entry["task"]
            ts = entry["time"]

            if task:
                st.caption(f"{ts} {icon} **{agent}**: {task[:50]}")
            else:
                st.caption(f"{ts} {icon} **{agent}**: {entry['event']}")


def main():
    st.set_page_config(
        page_title="AI Agents Team",
        page_icon="🤖",
        layout="wide",
        initial_sidebar_state="expanded",
    )

    st.markdown(CUSTOM_CSS, unsafe_allow_html=True)
    init_session_state()
    orchestrator = st.session_state.orchestrator

    st.markdown('<h1 class="main-header">🤖 AI Agents Team</h1>', unsafe_allow_html=True)
    st.markdown('<p class="subtitle">AI-powered team for creating web applications</p>', unsafe_allow_html=True)

    with st.sidebar:
        st.header("Team")
        agents_status = orchestrator.get_all_agents_status()
        for agent_status in agents_status:
            render_agent_card(agent_status)

        st.markdown("---")

        if orchestrator.is_server_running():
            st.success("🟢 Server running")
            st.code(orchestrator.get_server_url())
            if st.button("⏹ Stop server", use_container_width=True):
                orchestrator.stop_preview_server()
                st.rerun()

        st.markdown("---")

        if st.button("🔄 Reset all", use_container_width=True):
            orchestrator.reset()
            st.session_state.messages = []
            st.session_state.current_project = None
            st.session_state.project_result = None
            st.session_state.progress_log = []
            st.session_state.is_running = False
            if _BG_RESULT_FILE.exists():
                _BG_RESULT_FILE.unlink(missing_ok=True)
            st.rerun()

        if st.session_state.progress_log:
            st.markdown("---")
            _render_progress_sidebar()

    col1, col2 = st.columns([2, 1])

    with col1:
        st.header("💬 Chat")

        for msg in st.session_state.messages:
            render_chat_message(msg, is_user=msg.get("is_user", False))

        if st.session_state.is_running:
            result = _check_bg_result()
            if result:
                if "error" in result:
                    st.session_state.project_error = result["error"]
                else:
                    st.session_state.project_result = result
                    st.session_state.project_path = result.get("path")
                st.session_state.is_running = False
                st.rerun()
            else:
                st.info("⏳ Team is working... Watch progress in the sidebar →")
                time.sleep(1)
                st.rerun()

        user_input = st.chat_input("Describe the project you want to create...")

        if user_input:
            st.session_state.messages.append({"content": user_input, "is_user": True})
            st.chat_message("user").write(user_input)

            st.session_state.is_running = True
            st.session_state.progress_log = []
            st.session_state.project_error = None

            _on_project_event("project_started", {"agent": "Orchestrator", "agent_role": "", "data": {"title": user_input}})

            thread = threading.Thread(
                target=_run_project_in_background,
                args=(orchestrator, user_input),
                daemon=True,
            )
            thread.start()

            st.rerun()

        if not st.session_state.is_running and st.session_state.project_error:
            error_msg = f"❌ Error: {st.session_state.project_error}"
            st.error(error_msg)
            st.session_state.messages.append({"content": error_msg, "is_user": False})
            st.session_state.project_error = None
            st.rerun()

        if (not st.session_state.is_running
            and st.session_state.project_result
            and (not st.session_state.messages or not st.session_state.messages[-1].get("is_user", False))):
            result = st.session_state.project_result
            files = result.get("files", [])
            files_list = "\n".join(f"  - {f}" for f in files[:10]) if files else "  No files created"
            response = (
                f"✅ **Project completed!**\n\n"
                f"Progress: {result.get('progress', 0):.1f}%\n\n"
                f"Tasks completed: {result.get('completed_count', 0)}/{result.get('tasks_count', 0)}\n\n"
                f"**Created files:**\n{files_list}\n\n"
                f"Path: `{result.get('path', 'N/A')}`\n\n"
                f'Click "🚀 Launch site" to open in browser!'
            )
            st.session_state.messages.append({"content": response, "is_user": False})
            st.chat_message("assistant").write(response)
            st.rerun()

    with col2:
        st.header("📊 Project Status")

        if st.session_state.project_result:
            result = st.session_state.project_result
            render_progress_bar(result.get("progress", 0))

            st.markdown("---")
            st.subheader("⚡ Actions")

            c1, c2 = st.columns(2)

            with c1:
                if not orchestrator.is_server_running():
                    if st.button("🚀 Launch site", use_container_width=True, type="primary"):
                        server_info = orchestrator.start_preview_server(open_browser=True)
                        if server_info:
                            st.success("Opened in browser!")
                            st.rerun()
                        else:
                            st.error("Server start failed")
                else:
                    if st.button("🔄 Refresh", use_container_width=True):
                        import webbrowser
                        webbrowser.open(orchestrator.get_server_url())

            with c2:
                project_path = result.get("path")
                if project_path:
                    if st.button("📁 Open folder", use_container_width=True):
                        import subprocess
                        import platform
                        if platform.system() == "Windows":
                            subprocess.run(["explorer", str(project_path)])
                        elif platform.system() == "Darwin":
                            subprocess.run(["open", str(project_path)])
                        else:
                            subprocess.run(["xdg-open", str(project_path)])

            if result.get("path"):
                st.markdown("---")
                st.caption("Project path:")
                st.code(result["path"], language=None)

            st.markdown("---")
            st.subheader("📝 Tasks")
            for task in result.get("tasks", []):
                render_task_card({
                    "title": task.get("title", ""),
                    "description": "",
                    "assigned_to": task.get("assigned_to", ""),
                    "status": task.get("status", ""),
                    "result": None,
                })
        else:
            st.info("Start a project by describing it in the chat")

        st.markdown("---")
        log_entries = orchestrator.get_execution_log()
        if log_entries:
            render_execution_log(log_entries)

    if st.session_state.project_result:
        st.markdown("---")
        st.header("📁 Project Files")

        result = st.session_state.project_result
        project_path = result.get("path")

        if project_path:
            path = Path(project_path)
            if path.exists():
                files = result.get("files", [])
                if files:
                    for file_path in files:
                        full_path = path / file_path
                        if full_path.exists():
                            with st.expander(file_path):
                                try:
                                    content = full_path.read_text(encoding="utf-8")
                                    ext = full_path.suffix.lower()
                                    lang_map = {
                                        ".html": "html",
                                        ".css": "css",
                                        ".js": "javascript",
                                        ".py": "python",
                                        ".json": "json",
                                    }
                                    lang = lang_map.get(ext, "text")
                                    st.code(content, language=lang)
                                except Exception as e:
                                    st.error(f"Read error: {e}")
                else:
                    st.info("No files created yet")
            else:
                st.info("Project directory not found")


if __name__ == "__main__":
    main()
