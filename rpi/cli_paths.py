"""Constrain telemetry files to the working directory or project tree."""

from pathlib import Path


def data_path(value, suffix=".csv"):
    path = Path(value).resolve()
    if path.suffix.lower() != suffix:
        raise ValueError(f"Expected a {suffix} file")
    if not (path.is_relative_to(Path.cwd()) or path.is_relative_to(Path(__file__).resolve().parents[1])):
        raise ValueError("File outside working directory and project")
    return path
