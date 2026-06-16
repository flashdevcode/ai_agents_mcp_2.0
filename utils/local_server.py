import http.server
import socket
import socketserver
import threading
import webbrowser
from dataclasses import dataclass
from pathlib import Path
from typing import Optional

from utils.logger import get_logger

logger = get_logger("local_server")


@dataclass
class ServerInfo:
    host: str
    port: int
    directory: Path
    url: str
    is_running: bool = False


class QuietHandler(http.server.SimpleHTTPRequestHandler):
    """HTTP Handler with minimal logs"""

    def __init__(self, *args, directory=None, **kwargs):
        self.server_directory = directory
        super().__init__(*args, directory=directory, **kwargs)

    def log_message(self, format, *args):
        logger.debug(format % args)

    def log_error(self, format, *args):
        logger.error(format % args)

    def do_GET(self):
        if self.path == "/" or self.path == "":
            self.path = "/index.html"
        return super().do_GET()


class LocalServer:
    """Local HTTP server for previewing sites"""

    def __init__(self):
        self.server: Optional[socketserver.TCPServer] = None
        self.thread: Optional[threading.Thread] = None
        self.info: Optional[ServerInfo] = None
        self.logger = get_logger("local_server")

    def _find_free_port(self, start_port: int = 8080) -> int:
        for port in range(start_port, start_port + 100):
            try:
                with socket.socket(socket.AF_INET, socket.SOCK_STREAM) as s:
                    s.bind(("localhost", port))
                    return port
            except OSError:
                continue
        raise RuntimeError("Could not find free port")

    def _check_directory(self, directory: Path) -> bool:
        if not directory.exists():
            self.logger.error(f"Directory does not exist: {directory}")
            return False

        index_file = directory / "index.html"
        frontend_index = directory / "frontend" / "index.html"

        if index_file.exists():
            self.logger.info(f"index.html found: {index_file}")
            return True
        elif frontend_index.exists():
            self.logger.info(f"frontend/index.html found: {frontend_index}")
            return True
        else:
            self.logger.warning(f"index.html not found in {directory}")
            files = list(directory.rglob("*"))
            self.logger.info(f"Files in directory ({len(files)}):")
            for f in files[:20]:
                if f.is_file():
                    self.logger.info(f"  - {f.relative_to(directory)}")
            return False

    def start(self, directory: Path, port: int = 8080, open_browser: bool = True) -> ServerInfo:
        if self.is_running():
            self.stop()

        if not self._check_directory(directory):
            raise ValueError(f"Directory not ready: {directory}")

        serve_directory = directory
        if not (directory / "index.html").exists() and (directory / "frontend" / "index.html").exists():
            serve_directory = directory / "frontend"
            self.logger.info(f"Serving from frontend/ subdirectory: {serve_directory}")

        actual_port = self._find_free_port(port)
        directory_str = str(serve_directory.absolute())

        def handler_factory(*args, **kwargs):
            return QuietHandler(*args, directory=directory_str, **kwargs)

        socketserver.TCPServer.allow_reuse_address = True

        try:
            self.server = socketserver.TCPServer(("", actual_port), handler_factory)
        except Exception as e:
            raise RuntimeError(f"Could not start server: {e}")

        self.thread = threading.Thread(target=self.server.serve_forever, daemon=True)
        self.thread.start()

        url = f"http://localhost:{actual_port}"

        self.info = ServerInfo(
            host="localhost",
            port=actual_port,
            directory=directory,
            url=url,
            is_running=True,
        )

        self.logger.info(f"Server started: {url}")
        self.logger.info(f"Serving: {directory}")

        if open_browser:
            webbrowser.open(url)

        return self.info

    def stop(self) -> None:
        if self.server:
            try:
                self.server.shutdown()
                self.server.server_close()
            except Exception as e:
                self.logger.error(f"Server stop error: {e}")
            finally:
                self.server = None
                self.logger.info("Server stopped")

        if self.info:
            self.info.is_running = False

    def is_running(self) -> bool:
        return self.server is not None and self.info is not None and self.info.is_running

    def get_info(self) -> Optional[ServerInfo]:
        return self.info

    def get_url(self) -> Optional[str]:
        return self.info.url if self.info else None


local_server = LocalServer()
