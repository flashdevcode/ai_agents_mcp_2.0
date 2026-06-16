import sys
import os

# Fix Windows encoding BEFORE any imports
if os.name == "nt":
    from utils.fix_encoding import fix_encoding
    fix_encoding()

import argparse
from pathlib import Path

sys.path.insert(0, str(Path(__file__).parent))

from utils.logger import get_logger

logger = get_logger("main")


def run_mcp():
    from mcp_server.server import run
    logger.info("Starting MCP server...")
    run()


def run_ui():
    import subprocess
    logger.info("Launching Streamlit UI...")
    subprocess.run([
        sys.executable, "-m", "streamlit", "run",
        "ui/app.py",
        "--server.port", "8501",
        "--theme.base", "light",
    ])


def run_cli():
    from orchestrator.orchestrator import Orchestrator

    orchestrator = Orchestrator()

    print("\n[AI] AI Agents Team - CLI mode")
    print("=" * 50)
    print("Enter project description (or 'exit' to quit):\n")

    while True:
        try:
            user_input = input("\n> You: ").strip()

            if user_input.lower() in ["exit", "quit"]:
                print("\nGoodbye!")
                break

            if not user_input:
                continue

            print("\n[*] Team is working on the project...\n")

            project = orchestrator.execute_project(user_input)

            print(f"\n[OK] Project done! Progress: {project.get_progress():.1f}%")
            completed_count = len([t for t in project.tasks if t.status.value == "completed"])
            print(f"    Tasks completed: {completed_count}/{len(project.tasks)}")

            if orchestrator.workspace:
                files = orchestrator.workspace.list_files()
                if files:
                    print(f"\n[Files] Created {len(files)} files:")
                    for f in files:
                        print(f"  - {f}")

                print(f"\n[Path] {orchestrator.get_project_path()}")

            print("\n[Tasks] Results:")
            for task in project.tasks:
                print(f"\n--- {task.title} ({task.status.value}) ---")
                if task.result:
                    text = task.result[:300] + "..." if len(task.result) > 300 else task.result
                    print(text)

        except KeyboardInterrupt:
            print("\n\nInterrupted by user")
            break
        except Exception as e:
            print(f"\n[ERROR] {e}")
            logger.exception("CLI error")


def main():
    parser = argparse.ArgumentParser(
        description="AI Agents Team - AI agents for creating web applications"
    )
    parser.add_argument(
        "--mode",
        choices=["ui", "cli", "mcp"],
        default="ui",
        help="Launch mode: ui (web interface), cli (command line), or mcp (MCP server)",
    )
    args = parser.parse_args()

    logger.info(f"Starting in mode: {args.mode}")

    if args.mode == "ui":
        run_ui()
    elif args.mode == "mcp":
        run_mcp()
    else:
        run_cli()


if __name__ == "__main__":
    main()
