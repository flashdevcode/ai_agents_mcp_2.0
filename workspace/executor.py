"""
CodeExecutor — выполнение и проверка кода в песочнице.
Поддерживает Python, проверку синтаксиса и тесты.
"""

import ast
import subprocess
import sys
import tempfile
import textwrap
from pathlib import Path
from typing import Optional

from utils.logger import get_logger


class CodeExecutor:
    """Песочница для выполнения кода."""

    def __init__(self, timeout: int = 30):
        self.timeout = timeout
        self.logger = get_logger("executor")

    def execute(self, code: str, cwd: Optional[Path] = None) -> str:
        """Выполнить Python код и вернуть вывод."""
        with tempfile.NamedTemporaryFile(
            mode="w", suffix=".py", delete=False, encoding="utf-8"
        ) as f:
            f.write(code)
            temp_path = f.name

        try:
            result = subprocess.run(
                [sys.executable, temp_path],
                capture_output=True,
                text=True,
                timeout=self.timeout,
                cwd=str(cwd) if cwd else None,
            )

            output = ""
            if result.stdout:
                output += result.stdout
            if result.stderr:
                output += "\nSTDERR:\n" + result.stderr if output else result.stderr

            if result.returncode == 0:
                return f"OK (exit 0):\n{output}" if output else "OK (exit 0, no output)"
            else:
                return f"ERROR (exit {result.returncode}):\n{output}"

        except subprocess.TimeoutExpired:
            return f"ERROR: Execution timed out after {self.timeout}s"
        except Exception as e:
            return f"ERROR: {str(e)}"
        finally:
            Path(temp_path).unlink(missing_ok=True)

    def execute_with_workspace(self, code: str, project_dir: Path) -> str:
        """Выполнить код с доступом к файлам проекта."""
        wrapper = textwrap.dedent(f"""\
            import sys
            sys.path.insert(0, r"{project_dir}")
            {code}
        """)
        return self.execute(wrapper, cwd=project_dir)

    def check_syntax(self, code: str) -> str:
        """Проверить синтаксис Python без выполнения."""
        try:
            ast.parse(code)
            return "OK: Syntax valid"
        except SyntaxError as e:
            line = e.lineno or 0
            return f"ERROR: Syntax error at line {line}: {e.msg}"

    def run_tests(self, project_dir: Path, pattern: str = "tests/test_*.py") -> str:
        """Запустить pytest тесты."""
        test_dir = project_dir / "tests"
        if not test_dir.exists():
            return "ERROR: tests/ directory not found"

        test_files = list(test_dir.glob(pattern))
        if not test_files:
            return f"ERROR: No test files matching {pattern}"

        try:
            result = subprocess.run(
                [sys.executable, "-m", "pytest", str(test_dir), "-v", "--tb=short"],
                capture_output=True,
                text=True,
                timeout=self.timeout * 2,
                cwd=str(project_dir),
            )

            output = ""
            if result.stdout:
                output += result.stdout
            if result.stderr:
                output += "\nSTDERR:\n" + result.stderr

            if result.returncode == 0:
                return f"OK: All tests passed\n{output}"
            else:
                return f"FAILED (exit {result.returncode}):\n{output}"

        except subprocess.TimeoutExpired:
            return f"ERROR: Tests timed out after {self.timeout * 2}s"
        except FileNotFoundError:
            return "ERROR: pytest not installed. Run: pip install pytest"
        except Exception as e:
            return f"ERROR: {str(e)}"

    def validate_html(self, html: str) -> str:
        """Базовая валидация HTML."""
        issues = []

        if "<!DOCTYPE html>" not in html:
            issues.append("Missing DOCTYPE")
        if "<html" not in html:
            issues.append("Missing <html> tag")
        if "<head>" not in html.lower():
            issues.append("Missing <head> section")
        if "<title>" not in html.lower():
            issues.append("Missing <title>")
        if "<body" not in html.lower():
            issues.append("Missing <body> tag")

        if not issues:
            return "OK: HTML structure valid"
        return "WARNINGS: " + "; ".join(issues)
