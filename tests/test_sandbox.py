"""Tries to break the sandbox with handwritten scripts. Needs Docker running."""

import os

import docker
import pytest

from agent.config import load_config
from agent.sandbox import LABEL, run_code


@pytest.fixture
def run(tmp_path):
    def _run(code, **settings):
        return run_code(code, tmp_path, load_config(settings))

    return _run


# --- Observation ---

def test_captures_output_and_files(run):
    result = run("print('hi')\nopen('output/a.txt', 'w').write('data')")
    assert result.succeeded
    assert result.stdout == "hi\n"
    assert [f.name for f in result.files] == ["a.txt"]
    assert result.files[0].read_text() == "data"


def test_libraries_work_and_chart_is_saved(run):
    result = run(
        "import pandas, requests\nimport matplotlib.pyplot as plt\n"
        "plt.plot([1, 2])\nplt.savefig('output/chart.png')"
    )
    assert result.succeeded, result.stderr
    assert result.files[0].read_bytes().startswith(b"\x89PNG")


def test_crash_gives_exit_code_and_traceback(run):
    result = run("print('before')\nprint(missing_name)")
    assert not result.succeeded
    assert result.exit_code == 1
    assert result.stdout == "before\n"
    assert "NameError" in result.stderr
    assert "line 2" in result.stderr


@pytest.mark.parametrize(
    "code",
    [
        "import os\nopen('output/a', 'w').write('x')\nos.chmod('output/a', 0)",
        "import os\nos.rmdir('output')",
    ],
)
def test_files_that_cannot_be_copied_are_reported(run, code):
    result = run(code)
    assert result.files == []
    assert "could not be copied" in result.notes[0]


# --- Limits ---

def test_infinite_loop_is_killed_and_output_kept(run):
    result = run("print('start')\nwhile True: pass", SANDBOX_TIMEOUT_SECONDS="3")
    assert result.timed_out
    assert not result.succeeded
    assert result.stdout == "start\n"
    assert 3 <= result.duration_seconds < 10


def test_endless_printing_is_cut_and_killed(run):
    result = run("while True: print('x' * 1000)", SANDBOX_TIMEOUT_SECONDS="3")
    assert result.timed_out
    assert len(result.stdout) <= 100_000


def test_using_too_much_memory_is_stopped(run):
    result = run("data = bytearray(300 * 1024 * 1024)", SANDBOX_MEMORY_MB="128")
    assert result.out_of_memory
    assert not result.succeeded


def test_limits_reach_the_container(run):
    result = run(
        "for name in ('memory.max', 'memory.swap.max', 'cpu.max', 'pids.max'):\n"
        "    print(open('/sys/fs/cgroup/' + name).read().strip())"
    )
    assert result.stdout.splitlines() == [
        str(512 * 1024 * 1024), "0", "100000 100000", "64",
    ]


def test_starting_too_many_processes_fails(run):
    result = run(
        "import subprocess\n"
        "for i in range(200): subprocess.Popen(['sleep', '20'])",
        SANDBOX_TIMEOUT_SECONDS="15",
    )
    assert not result.succeeded
    assert "BlockingIOError" in result.stderr


def test_filling_the_disk_fails(run):
    result = run("open('output/big', 'wb').write(bytes(100 * 1024 * 1024))")
    assert not result.succeeded
    assert "No space left" in result.stderr


# --- Isolation ---

def test_network_is_blocked(run):
    result = run(
        "import socket\n"
        "print([name for _, name in socket.if_nameindex()])\n"
        "socket.create_connection(('1.1.1.1', 443), timeout=5)"
    )
    assert "eth0" not in result.stdout
    assert not result.succeeded
    assert "Network is unreachable" in result.stderr


def test_runs_as_ordinary_user_without_privileges(run):
    result = run(
        "import os\nprint(os.getuid())\n"
        "print([l.split()[1] for l in open('/proc/self/status')"
        " if l.startswith(('CapEff', 'NoNewPrivs'))])"
    )
    assert result.stdout.splitlines() == ["1000", "['0000000000000000', '1']"]


def test_system_files_cannot_be_changed(run):
    result = run(
        "import os\n"
        "for path in ('/etc/passwd', '/usr/local/bin/python', '/new_file'):\n"
        "    try:\n"
        "        os.remove(path) if os.path.exists(path) else open(path, 'w')\n"
        "        print('CHANGED', path)\n"
        "    except OSError: print('blocked')"
    )
    assert result.stdout.split() == ["blocked"] * 3


def test_mac_files_secrets_and_docker_are_not_visible(run, monkeypatch):
    monkeypatch.setenv("DEEPSEEK_API_KEY", "fake-secret")
    home = os.path.expanduser("~")
    result = run(
        "import os\n"
        f"print(os.path.exists({home!r}), os.path.exists('/var/run/docker.sock'))\n"
        "print('fake-secret' in str(os.environ))"
    )
    assert result.stdout.split() == ["False", "False", "False"]


def test_links_are_not_copied_to_the_mac(run, tmp_path):
    result = run("import os\nos.symlink('/etc/passwd', 'output/chart.png')")
    assert result.files == []
    assert "Skipped" in result.notes[0]
    assert list(tmp_path.iterdir()) == []


def test_containers_are_removed(run):
    run("print('ok')")
    run("1 / 0")
    run("while True: pass", SANDBOX_TIMEOUT_SECONDS="1")
    client = docker.from_env()
    assert client.containers.list(all=True, filters={"label": LABEL}) == []
