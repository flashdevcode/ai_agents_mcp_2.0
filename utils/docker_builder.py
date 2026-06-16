"""
Docker build and deployment module
Automatically creates Dockerfile and docker-compose.yml, builds and runs the project
"""

import subprocess
from pathlib import Path
from typing import Optional, Tuple

from utils.logger import get_logger


class DockerBuilder:
    """Docker container builder for projects"""

    def __init__(self, project_path: Path):
        self.project_path = project_path
        self.logger = get_logger("docker_builder")
        self.container_name: Optional[str] = None
        self.is_running = False

    def detect_project_type(self) -> str:
        has_python = list(self.project_path.rglob("*.py"))
        has_js = list(self.project_path.rglob("*.js"))
        has_package_json = (self.project_path / "package.json").exists()
        has_requirements = (self.project_path / "requirements.txt").exists()
        has_fastapi = False

        if has_python:
            for py_file in has_python:
                try:
                    content = py_file.read_text(encoding="utf-8")
                    if "fastapi" in content.lower() or "flask" in content.lower():
                        has_fastapi = True
                        break
                except Exception:
                    pass

        if has_fastapi or (has_python and has_requirements):
            return "python_backend"
        elif has_package_json or (has_js and not has_python):
            return "nodejs"
        elif has_python and has_js:
            return "fullstack"
        else:
            return "static"

    def generate_dockerfile(self, project_type: str) -> str:
        if project_type == "python_backend":
            return """# Auto-generated Dockerfile
FROM python:3.11-slim

WORKDIR /app

COPY requirements.txt . 2>/dev/null || echo "No requirements.txt"

RUN pip install --no-cache-dir fastapi uvicorn pydantic httpx requests || true

COPY . .

EXPOSE 8000

CMD ["uvicorn", "main:app", "--host", "0.0.0.0", "--port", "8000"]
"""

        elif project_type == "nodejs":
            return """# Auto-generated Dockerfile
FROM node:18-alpine

WORKDIR /app

COPY package.json . 2>/dev/null || echo "No package.json"

RUN npm install 2>/dev/null || true

COPY . .

EXPOSE 3000

CMD ["npm", "start"]
"""

        elif project_type == "fullstack":
            return """# Auto-generated Dockerfile for Fullstack
FROM python:3.11-slim

WORKDIR /app

RUN apt-get update && apt-get install -y nodejs npm

COPY requirements.txt . 2>/dev/null || echo "No requirements.txt"
RUN pip install --no-cache-dir fastapi uvicorn pydantic httpx requests || true

COPY package.json . 2>/dev/null || echo "No package.json"
RUN npm install 2>/dev/null || true

COPY . .

EXPOSE 8000 3000

CMD ["uvicorn", "main:app", "--host", "0.0.0.0", "--port", "8000"]
"""

        else:
            return """# Auto-generated Dockerfile for Static Site
FROM nginx:alpine

COPY . /usr/share/nginx/html

EXPOSE 80
"""

    def generate_docker_compose(self, project_type: str) -> str:
        if project_type in ["python_backend", "fullstack"]:
            port = "8000"
        elif project_type == "nodejs":
            port = "3000"
        else:
            port = "80"

        return f"""version: '3.8'

services:
  app:
    build: .
    ports:
      - "{port}:{port}"
    volumes:
      - .:/app
    environment:
      - PYTHONUNBUFFERED=1
    restart: unless-stopped
"""

    def create_docker_files(self) -> Tuple[bool, str]:
        try:
            project_type = self.detect_project_type()
            self.logger.info(f"Project type: {project_type}")

            dockerfile_content = self.generate_dockerfile(project_type)
            compose_content = self.generate_docker_compose(project_type)

            dockerfile_path = self.project_path / "Dockerfile"
            with open(dockerfile_path, "w", encoding="utf-8") as f:
                f.write(dockerfile_content)

            compose_path = self.project_path / "docker-compose.yml"
            with open(compose_path, "w", encoding="utf-8") as f:
                f.write(compose_content)

            if project_type in ["python_backend", "fullstack"]:
                req_path = self.project_path / "requirements.txt"
                if not req_path.exists():
                    with open(req_path, "w", encoding="utf-8") as f:
                        f.write("fastapi\nuvicorn\npydantic\nhttpx\nrequests\n")

            if project_type in ["nodejs", "fullstack"]:
                pkg_path = self.project_path / "package.json"
                if not pkg_path.exists():
                    import json
                    with open(pkg_path, "w", encoding="utf-8") as f:
                        json.dump({
                            "name": "auto-generated-app",
                            "version": "1.0.0",
                            "scripts": {"start": "node main.js || node index.js || node server.js"},
                            "dependencies": {},
                        }, f, indent=2)

            self.logger.info(f"Docker files created in {self.project_path}")
            return True, f"Dockerfile and docker-compose.yml created (type: {project_type})"

        except Exception as e:
            self.logger.error(f"Docker files creation error: {e}")
            return False, str(e)

    def build_image(self, image_name: str = "ai-agent-app") -> Tuple[bool, str]:
        try:
            self.logger.info(f"Building image {image_name}...")

            result = subprocess.run(
                ["docker", "build", "-t", image_name, "."],
                cwd=self.project_path,
                capture_output=True,
                text=True,
                timeout=300,
            )

            if result.returncode == 0:
                self.logger.info(f"Image {image_name} built")
                return True, result.stdout
            else:
                self.logger.error(f"Build error: {result.stderr}")
                return False, result.stderr

        except subprocess.TimeoutExpired:
            self.logger.error("Build timeout")
            return False, "Build timeout"
        except FileNotFoundError:
            self.logger.error("Docker not found")
            return False, "Docker not installed"
        except Exception as e:
            self.logger.error(f"Error: {e}")
            return False, str(e)

    def start_container(self, container_name: str = "ai-agent-container") -> Tuple[bool, str, Optional[str]]:
        try:
            self.logger.info(f"Starting container {container_name}...")

            subprocess.run(["docker", "stop", container_name], capture_output=True, timeout=10)
            subprocess.run(["docker", "rm", container_name], capture_output=True, timeout=10)

            project_type = self.detect_project_type()
            if project_type in ["python_backend", "fullstack"]:
                port = "8000"
            elif project_type == "nodejs":
                port = "3000"
            else:
                port = "80"

            result = subprocess.run(
                [
                    "docker", "run", "-d",
                    "--name", container_name,
                    "-p", f"{port}:{port}",
                    "-v", f"{self.project_path}:/app",
                    "ai-agent-app",
                ],
                capture_output=True,
                text=True,
                timeout=30,
            )

            if result.returncode == 0:
                self.container_name = container_name
                self.is_running = True
                url = f"http://localhost:{port}"
                self.logger.info(f"Container started: {url}")
                return True, result.stdout.strip(), url
            else:
                self.logger.error(f"Start error: {result.stderr}")
                return False, result.stderr, None

        except subprocess.TimeoutExpired:
            self.logger.error("Startup timeout")
            return False, "Startup timeout", None
        except Exception as e:
            self.logger.error(f"Error: {e}")
            return False, str(e), None

    def stop_container(self) -> bool:
        if not self.container_name:
            return True

        try:
            self.logger.info(f"Stopping container {self.container_name}...")
            subprocess.run(["docker", "stop", self.container_name], capture_output=True, timeout=30)
            subprocess.run(["docker", "rm", self.container_name], capture_output=True, timeout=10)

            self.container_name = None
            self.is_running = False
            self.logger.info("Container stopped")
            return True

        except Exception as e:
            self.logger.error(f"Stop error: {e}")
            return False

    def get_logs(self, tail: int = 100) -> str:
        if not self.container_name:
            return "Container not running"

        try:
            result = subprocess.run(
                ["docker", "logs", "--tail", str(tail), self.container_name],
                capture_output=True,
                text=True,
                timeout=10,
            )
            return result.stdout + result.stderr
        except Exception as e:
            return f"Log retrieval error: {e}"

    def is_docker_available(self) -> bool:
        try:
            result = subprocess.run(
                ["docker", "--version"],
                capture_output=True,
                text=True,
                timeout=5,
            )
            return result.returncode == 0
        except Exception:
            return False

    def full_deploy(self) -> Tuple[bool, str, Optional[str]]:
        success, msg = self.create_docker_files()
        if not success:
            return False, msg, None

        success, msg = self.build_image()
        if not success:
            return False, msg, None

        success, msg, url = self.start_container()
        if not success:
            return False, msg, None

        return True, "Application deployed in Docker", url
