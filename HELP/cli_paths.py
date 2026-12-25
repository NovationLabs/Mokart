"""Constrain telemetry files to the working directory or project tree."""

from pathlib import Path


def data_path(value, suffix=".csv"):
    path = Path(value).resolve()
    if path.suffix.lower() != suffix:
        raise ValueError(f"Expected a {suffix} file")
    # Historical circuit inputs and their converted outputs live directly in HOME.
    if path.parent == Path.home() and path.stem in {
        "circuit_out_1", "circuit_in_1", "circuit_out_1_gpsvisualizer", "circuit_in_1_gpsvisualizer",
    }:
        return path
    if not (path.is_relative_to(Path.cwd()) or path.is_relative_to(Path(__file__).resolve().parents[1])):
        raise ValueError("File outside working directory and project")
    return path
