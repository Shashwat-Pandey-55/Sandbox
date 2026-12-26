"""Describes what happened in a sandbox run and saves the files it produced."""

import io
import tarfile
from dataclasses import dataclass, field
from pathlib import Path


@dataclass
class ExecutionResult:
    stdout: str
    stderr: str
    exit_code: int | None  # None means the run was killed before finishing
    duration_seconds: float
    timed_out: bool = False
    out_of_memory: bool = False
    files: list[Path] = field(default_factory=list)
    notes: list[str] = field(default_factory=list)

    @property
    def succeeded(self):
        """True if the code ran without errors. The answer may still be wrong."""
        return self.exit_code == 0 and not self.timed_out


def save_files(archive, output_dir):
    """Unpack a tar archive from the container. Returns (files, notes).

    The archive comes from untrusted code. We keep only ordinary files: a link
    named "chart.png" could really point at a private file on this Mac.
    """
    files, notes = [], []
    try:
        with tarfile.open(fileobj=io.BytesIO(archive)) as tar:
            for member in tar:
                if member.isdir():
                    continue
                if not member.isfile():
                    notes.append(f"Skipped '{member.name}': not an ordinary file.")
                    continue
                # filter="data" also refuses paths that escape output_dir
                tar.extract(member, output_dir, filter="data")
                files.append(Path(output_dir) / member.name)
    except (tarfile.TarError, OSError) as error:
        notes.append(f"Some output files could not be saved: {error}")
    return sorted(files), notes
