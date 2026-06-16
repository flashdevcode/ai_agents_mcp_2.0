from typing import Dict, List

import streamlit as st


def render_agent_card(agent_status: Dict) -> None:
    name = agent_status["name"]
    role = agent_status["role"]
    is_busy = agent_status["is_busy"]
    current_task = agent_status.get("current_task", "")
    completed = agent_status["tasks_completed"]

    status_label = "Working" if is_busy else "Ready"
    badge_class = "agent-badge-busy" if is_busy else "agent-badge-idle"

    with st.container():
        c1, c2 = st.columns([3, 1])
        with c1:
            st.markdown(f"**{name}**")
            st.caption(f"{role}")
        with c2:
            st.markdown(
                f'<div style="text-align:right"><span class="agent-badge {badge_class}">'
                f'{status_label}</span></div>',
                unsafe_allow_html=True,
            )

        if current_task:
            st.caption(f"Task: {current_task}")
        st.caption(f"Completed: {completed}")
        st.markdown("---")


def render_task_card(task: Dict) -> None:
    status_icons = {
        "pending": "[ ]",
        "in_progress": "[~]",
        "completed": "[OK]",
        "failed": "[!!]",
        "blocked": "[X]",
    }

    status = task.get("status", "pending")
    icon = status_icons.get(status, "[?]")

    with st.expander(f"{icon} {task['title']}", expanded=status == "in_progress"):
        st.write(f"**Description:** {task.get('description', 'No description')}")
        st.write(f"**Assignee:** {task.get('assigned_to', 'Unassigned')}")
        st.write(f"**Status:** {status}")

        if task.get("result"):
            st.markdown("**Result:**")
            result_text = task["result"]
            try:
                st.markdown(result_text)
            except UnicodeEncodeError:
                safe_text = result_text.encode("ascii", errors="replace").decode("ascii")
                st.markdown(safe_text)


def render_execution_log(log_entries: List[Dict]) -> None:
    st.subheader("Execution Log")

    with st.container():
        for entry in reversed(log_entries[-20:]):
            timestamp = entry["timestamp"].split("T")[1].split(".")[0]
            agent = entry["agent"]
            action = entry["action"]
            details = entry["details"][:120]

            action_icons = {
                "task_started": "[>]",
                "task_completed": "[OK]",
                "task_failed": "[!!]",
            }
            icon = action_icons.get(action, "[*]")

            st.text(f"{timestamp} {icon} {agent}: {action} - {details}")


def render_progress_bar(progress: float) -> None:
    st.progress(progress / 100)
    st.caption(f"Progress: {progress:.1f}%")


def render_chat_message(message: Dict, is_user: bool = False) -> None:
    if is_user:
        st.chat_message("user").write(message["content"])
    else:
        try:
            st.chat_message("assistant").write(message["content"])
        except UnicodeEncodeError:
            safe_content = message["content"].encode("ascii", errors="replace").decode("ascii")
            st.chat_message("assistant").write(safe_content)
