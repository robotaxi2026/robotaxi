"""Start a SUMO server inside the Docker Compose container and connect to it over TraCI.

SUMO runs in the `sumo` Compose service (see docker-compose.yml); the Python controller
runs on the host and talks to it through one of the forwarded TraCI ports (8813-8836).
Paths passed to SUMO must be container paths (sumo_projects/ is mounted at /projects).
"""
from __future__ import annotations

import subprocess
import time
from pathlib import Path

import traci

REPO_ROOT = Path(__file__).resolve().parents[2]
HOST_SUMO_DIR = REPO_ROOT / "sumo_projects"
CONTAINER_SUMO_DIR = "/projects"


def to_container_path(host_path: str | Path) -> str:
    """Map a host path under sumo_projects/ to its path inside the container."""
    rel = Path(host_path).resolve().relative_to(HOST_SUMO_DIR)
    return f"{CONTAINER_SUMO_DIR}/{rel.as_posix()}"


def start_sumo(sumocfg: str | Path, port: int, extra_args: list[str] | None = None,
               service: str = "sumo", gui: bool = False,
               label: str | None = None) -> traci.connection.Connection:
    """Launch `sumo -c <cfg> --remote-port <port>` in the container and return a TraCI connection.

    `sumocfg` is a host path under sumo_projects/. Output files named relatively in the
    .sumocfg are written next to it (SUMO resolves them relative to the config file).
    """
    cfg = to_container_path(sumocfg)
    binary = "sumo-gui" if gui else "sumo"
    cmd = ["docker", "compose", "exec", "-d", service, binary, "-c", cfg,
           "--remote-port", str(port), "--num-clients", "1", *(extra_args or [])]
    subprocess.run(cmd, check=True, cwd=REPO_ROOT)
    return _connect_with_handshake(port, label or f"sumo{port}")


def _connect_with_handshake(port: int, label: str, timeout_s: float = 60.0):
    """Connect and confirm SUMO really answers.

    Docker's port proxy accepts TCP connections on the host even before SUMO is listening
    inside the container, then drops them. So a successful socket connect is not enough:
    retry until a getVersion() round trip succeeds.
    """
    deadline = time.monotonic() + timeout_s
    while True:
        try:
            conn = traci.connect(port=port, host="localhost", numRetries=0, label=label)
            conn.getVersion()
            return conn
        except (traci.exceptions.FatalTraCIError, ConnectionError, OSError):
            try:
                traci.switch(label)
                traci.close(wait=False)
            except Exception:
                pass
            if time.monotonic() > deadline:
                raise RuntimeError(f"SUMO did not answer on port {port} within {timeout_s}s")
            time.sleep(0.5)


def stop_sumo_on_port(port: int, service: str = "sumo") -> None:
    """Kill the SUMO server listening on `port` (only the one this controller started)."""
    subprocess.run(["docker", "compose", "exec", "-T", service, "pkill", "-9", "-f",
                    f"remote-port {port} "], cwd=REPO_ROOT, check=False)


def stop_all_sumo(service: str = "sumo") -> None:
    """Kill every SUMO server in the container (cleanup after a crashed controller)."""
    subprocess.run(["docker", "compose", "exec", "-T", service, "pkill", "-9", "-x", "sumo"],
                   cwd=REPO_ROOT, check=False)
