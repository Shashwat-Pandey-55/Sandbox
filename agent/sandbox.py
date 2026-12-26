"""Runs Python code inside a locked-down, throwaway Docker container.

This is the only place in the project that executes generated code.
"""

import sys
import threading
import time
from contextlib import contextmanager
from datetime import datetime
from pathlib import Path

import docker
from docker.errors import APIError, DockerException, ImageNotFound, NotFound

from agent.config import PROJECT_ROOT, load_config
from agent.observer import ExecutionResult, save_files

IMAGE = "coding-agent-sandbox"
LABEL = "coding-agent-sandbox"
MAX_CODE_BYTES = 100_000
MAX_TEXT_BYTES = 100_000  # kept from each of stdout and stderr
WORKSPACE_MB = 64
MAX_ARCHIVE_BYTES = (WORKSPACE_MB + 8) * 1024 * 1024
COLLECT_SECONDS = 15


class SandboxError(Exception):
    """The sandbox itself failed. This is not an error in the generated code."""


def run_code(code, output_dir, config):
    """Run code in a new container and return an ExecutionResult."""
    if len(code.encode()) > MAX_CODE_BYTES or "\0" in code:
        raise SandboxError("The code is too long or contains invalid characters.")
    try:
        client = docker.from_env(timeout=config.sandbox_timeout_seconds + 30)
    except DockerException as error:
        raise SandboxError("Cannot reach Docker. Is Docker Desktop running?") from error

    container = None
    try:
        container = _create_container(client, config)
        container.start()
        _copy_code_in(container, code)
        return _run_and_observe(container, output_dir, config)
    except ImageNotFound as error:
        raise SandboxError(
            f"Image not found. Run: docker build -t {IMAGE} sandbox/"
        ) from error
    except DockerException as error:
        raise SandboxError(f"Docker error: {error}") from error
    finally:
        # Runs even after an error or Ctrl+C, so no container is left behind.
        if container is not None:
            _remove(container)
        client.close()


def _create_container(client, config):
    memory = f"{config.sandbox_memory_mb}m"
    return client.containers.create(
        IMAGE,
        # The container just waits while we run the code inside it. If our
        # program crashes, it stops and deletes itself soon after the timeout.
        command=["sleep", str(config.sandbox_timeout_seconds + 60)],
        auto_remove=True,
        labels=[LABEL],
        # Isolation
        network_mode="none",
        user="1000:1000",
        cap_drop=["ALL"],  # give up every special Linux privilege
        security_opt=["no-new-privileges"],  # and never regain them
        read_only=True,
        # The only writable places. They live in memory and have a size limit.
        tmpfs={
            "/workspace": f"size={WORKSPACE_MB}m,uid=1000,gid=1000,mode=700",
            "/tmp": "size=32m,mode=1777",
        },
        # Resource limits
        mem_limit=memory,
        memswap_limit=memory,  # same number = no extra swap memory
        nano_cpus=int(config.sandbox_cpus * 1_000_000_000),
        pids_limit=64,  # stops code that endlessly starts processes
    )


def _copy_code_in(container, code):
    script = (
        "mkdir output && cp -r /opt/matplotlib /tmp/matplotlib"
        ' && printf "%s" "$CODE" > script.py'
    )
    result = container.exec_run(["sh", "-c", script], environment={"CODE": code})
    if result.exit_code != 0:
        raise SandboxError(f"Could not prepare the sandbox: {result.output!r}")


def _run_and_observe(container, output_dir, config):
    api = container.client.api
    stdout, stderr = b"", b""
    started = time.monotonic()

    with _kill_after(container, config.sandbox_timeout_seconds) as timed_out:
        run_id = api.exec_create(container.id, ["python", "script.py"])["Id"]
        for out, err in api.exec_start(run_id, stream=True, demux=True):
            # Keep only the end: that is where Python prints its error, and it
            # stops endless printing from filling this Mac's memory.
            stdout = (stdout + (out or b""))[-MAX_TEXT_BYTES:]
            stderr = (stderr + (err or b""))[-MAX_TEXT_BYTES:]

    result = ExecutionResult(
        stdout=stdout.decode(errors="replace"),
        stderr=stderr.decode(errors="replace"),
        exit_code=None,
        duration_seconds=time.monotonic() - started,
        timed_out=timed_out.is_set(),
    )
    if result.timed_out:
        return result  # the container is gone, and its files with it

    result.exit_code = api.exec_inspect(run_id)["ExitCode"]
    events = container.exec_run(["cat", "/sys/fs/cgroup/memory.events"]).output
    result.out_of_memory = b"oom_kill 0" not in events
    result.files, result.notes = _copy_files_out(container, output_dir)
    return result


def _copy_files_out(container, output_dir):
    chunks, size, problems = [], 0, b""
    with _kill_after(container, COLLECT_SECONDS) as timed_out:
        command = ["tar", "-cf", "-", "-C", "/workspace/output", "."]
        for out, err in container.exec_run(command, stream=True, demux=True).output:
            chunks.append(out or b"")
            size += len(chunks[-1])
            problems = (problems + (err or b""))[:500]
            if size > MAX_ARCHIVE_BYTES:
                return [], ["Output files were too large, so none were saved."]
    if timed_out.is_set():
        return [], ["Copying the output files took too long, so none were saved."]

    archive = b"".join(chunks)
    files, notes = save_files(archive, output_dir) if archive else ([], [])
    if problems:
        text = problems.decode(errors="replace").strip()
        notes.append(f"Some output files could not be copied: {text}")
    return files, notes


@contextmanager
def _kill_after(container, seconds):
    """Kill the container if the 'with' block takes longer than this."""
    timed_out = threading.Event()

    def kill():
        timed_out.set()
        try:
            container.kill()
        except APIError:
            pass  # it had already stopped

    timer = threading.Timer(seconds, kill)
    timer.start()
    try:
        yield timed_out
    finally:
        timer.cancel()


def _remove(container):
    try:
        container.remove(force=True)
    except NotFound:
        pass  # already deleted
    except APIError as error:
        if error.status_code != 409:  # 409 = Docker is already deleting it
            raise
        try:
            container.wait(condition="removed", timeout=30)
        except NotFound:
            pass


if __name__ == "__main__":
    # Try it: python3 -m agent.sandbox examples/chart.py
    if len(sys.argv) != 2:
        raise SystemExit("Usage: python3 -m agent.sandbox path/to/script.py")
    folder = PROJECT_ROOT / "outputs" / datetime.now().strftime("%Y%m%d-%H%M%S")
    folder.mkdir(parents=True, exist_ok=True)
    try:
        result = run_code(Path(sys.argv[1]).read_text(), folder, load_config())
    except SandboxError as error:
        raise SystemExit(f"Sandbox error: {error}")

    print("Succeeded:    ", result.succeeded)
    print("Exit code:    ", result.exit_code)
    print("Timed out:    ", result.timed_out)
    print("Out of memory:", result.out_of_memory)
    print(f"Duration:      {result.duration_seconds:.1f} s")
    print("Files:        ", [str(f.relative_to(PROJECT_ROOT)) for f in result.files])
    for note in result.notes:
        print("Note:         ", note)
    print("--- stdout ---", result.stdout, "--- stderr ---", result.stderr, sep="\n")
