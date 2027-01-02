import logging
import signal
import socket
import subprocess
import sys
import threading
import time
from dataclasses import dataclass

import uvicorn

from src.api.app import create_app
from src.api.shared import Board
from src.config import Settings, get_settings

log = logging.getLogger("fheta.api")


def serve(settings: Settings, board: Board, number: int = 0) -> None:
    config = uvicorn.Config(
        create_app(settings, board, number),
        proxy_headers=True,
        forwarded_allow_ips=settings.forwarded_allow_ips,
        server_header=False,
        timeout_graceful_shutdown=3,
        backlog=4096,
        access_log=False,
    )
    with socket.socket(socket.AF_INET6 if ":" in settings.api_host else socket.AF_INET) as listener:
        listener.setsockopt(socket.SOL_SOCKET, socket.SO_REUSEADDR, 1)
        listener.setsockopt(socket.SOL_SOCKET, socket.SO_REUSEPORT, 1)
        listener.bind((settings.api_host, settings.api_port))
        uvicorn.Server(config).run(sockets=[listener])


@dataclass
class Worker:
    number: int
    process: subprocess.Popen
    started: float


class Supervisor:
    """Keeps api processes alive: a dead or frozen one is replaced while the others keep answering."""

    def __init__(self, settings: Settings, board: Board) -> None:
        self.settings = settings
        self.board = board
        self.stopping = threading.Event()

    def start(self, number: int) -> Worker:
        self.board.forget(number)
        command = [sys.executable, "-m", "src.api", str(self.board.fd), str(number)]
        return Worker(number, subprocess.Popen(command, pass_fds=[self.board.fd]), time.monotonic())  # noqa: S603

    def frozen(self, worker: Worker) -> bool:
        now, beat = time.monotonic(), self.board.beaten(worker.number)
        if not beat:
            return now - worker.started > self.settings.api_start_timeout
        return now - beat > self.settings.api_freeze_timeout

    def run(self) -> None:
        for name in (signal.SIGTERM, signal.SIGINT):
            signal.signal(name, lambda *_: self.stopping.set())
        workers = [self.start(number) for number in range(self.settings.api_workers)]
        while not self.stopping.wait(1):
            for index, worker in enumerate(workers):
                if worker.process.poll() is None:
                    if not self.frozen(worker):
                        continue
                    log.error("api process %s is frozen, killing it", worker.number)
                    worker.process.kill()
                    worker.process.wait()
                else:
                    log.error("api process %s exited with %s", worker.number, worker.process.returncode)
                workers[index] = self.start(worker.number)
        for worker in workers:
            worker.process.terminate()
        deadline = time.monotonic() + 8
        for worker in workers:
            try:
                worker.process.wait(max(0, deadline - time.monotonic()))
            except subprocess.TimeoutExpired:
                worker.process.kill()
                worker.process.wait()


def main() -> None:
    settings = get_settings()
    logging.basicConfig(level=logging.INFO, format="%(levelname)s %(name)s %(message)s")
    logging.getLogger("httpx").setLevel(logging.WARNING)
    if len(sys.argv) == 3:
        serve(settings, Board(int(sys.argv[1])), int(sys.argv[2]))
    elif settings.api_workers > 1:
        Supervisor(settings, Board()).run()
    else:
        serve(settings, Board())


if __name__ == "__main__":
    main()
