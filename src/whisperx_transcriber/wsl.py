"""Runs commands inside WSL."""

import os
import subprocess
from dataclasses import dataclass


@dataclass
class Result:
    code: int
    out: str
    err: str


def command(args: list[str], distro: str = "", root: bool = False, cwd: str = "") -> list[str]:
    """The Windows command line. --exec keeps a Linux shell from reading the
    arguments, so spaces, quotes and $ arrive unchanged."""
    return ["wsl.exe", *(["-d", distro] if distro else []), *(["-u", "root"] if root else []),
            *(["--cd", cwd] if cwd else []), "--exec", *args]


def run_hidden(args: list[str], stdin: str | None = None, timeout: float = 60, encoding: str = "utf-8") -> Result:
    """Run a Windows program without a console window flashing up."""
    try:
        done = subprocess.run(
            args, input=None if stdin is None else stdin.encode(), timeout=timeout, capture_output=True,
            stdin=subprocess.DEVNULL if stdin is None else None,
            env={**os.environ, "WSL_UTF8": "1"}, creationflags=subprocess.CREATE_NO_WINDOW)
    except subprocess.TimeoutExpired:
        return Result(-1, "", f"{args[0]} did not answer within {timeout:.0f} seconds")
    except OSError as error:
        return Result(-1, "", str(error))
    return Result(done.returncode, done.stdout.decode(encoding, "replace"), done.stderr.decode(encoding, "replace"))


def run(args: list[str], distro: str = "", root: bool = False, script: str | None = None,
        timeout: float = 60) -> Result:
    """Run a command in WSL. With `script`, args are its arguments."""
    if script is not None:
        args = ["bash", "-s", "--", *args]
    return run_hidden(command(args, distro, root), script, timeout)


def distributions() -> list[str]:
    result = run_hidden(["wsl.exe", "-l", "-q"], timeout=20)
    return [line.strip() for line in result.out.splitlines() if line.strip()] if result.code == 0 else []
