"""Run the machine's existing dsh-baton launch command as a bundled MCP server."""

import os
from pathlib import Path
import subprocess
import sys
import tomllib


def main() -> int:
    codex_home = Path(os.environ.get("CODEX_HOME") or Path.home() / ".codex")
    try:
        with (codex_home / "config.toml").open("rb") as config:
            server = tomllib.load(config)["mcp_servers"]["dsh-baton"]
        return subprocess.run(
            [server["command"], *server.get("args", [])],
            stdin=sys.stdin,
            stdout=sys.stdout,
            stderr=sys.stderr,
            cwd=server.get("cwd") or Path.home(),
            env={**os.environ, **server.get("env", {})},
        ).returncode
    except (OSError, KeyError, TypeError, ValueError) as error:
        print(f"DSH Orchestrator could not start dsh-baton: {error}", file=sys.stderr)
        return 1


if __name__ == "__main__":
    sys.exit(main())
