"""The only place external programs are started. Everything is allowlisted as read-only."""

import os
import re
import subprocess
import tempfile
from collections.abc import Callable, Mapping
from dataclasses import dataclass
from pathlib import Path

SERIAL_PATTERN = re.compile(r"^[A-Za-z0-9._:][A-Za-z0-9._:\-]{0,63}$")

FASTBOOT_VARIABLES = ("product", "unlocked", "secure", "is-userspace", "current-slot")

ADB_SHELL_COMMANDS = (
    ("getprop",),
    ("dumpsys", "battery"),
    ("df", "-k", "/data"),
)

USB_QUERY = (
    "$ErrorActionPreference='Stop';"
    "[Console]::OutputEncoding=[Text.Encoding]::UTF8;"
    "Get-PnpDevice -PresentOnly | Where-Object { $_.InstanceId -like 'USB\\VID_*' } | "
    "Select-Object InstanceId,FriendlyName,Class,Status,@{n='Problem';e={[string]$_.Problem}} | ConvertTo-Json -Compress"
)


class CommandError(Exception):
    """A tool could not be run or did not finish. The message is safe to show."""


@dataclass(frozen=True)
class CommandResult:
    returncode: int
    stdout: str
    stderr: str


def is_allowed(tool: str, args: tuple[str, ...]) -> bool:
    if tool == "adb":
        if args in (("start-server",), ("devices", "-l")):
            return True
        return (
            len(args) > 3
            and args[0] == "-s"
            and bool(SERIAL_PATTERN.match(args[1]))
            and args[2] == "shell"
            and args[3:] in ADB_SHELL_COMMANDS
        )
    if tool == "fastboot":
        if args == ("devices",):
            return True
        return (
            len(args) == 4
            and args[0] == "-s"
            and bool(SERIAL_PATTERN.match(args[1]))
            and args[2] == "getvar"
            and args[3] in FASTBOOT_VARIABLES
        )
    if tool == "powershell":
        return args == ("-NoProfile", "-NonInteractive", "-Command", USB_QUERY)
    return False


def find_tool(name: str, env: Mapping[str, str] = os.environ, windows: bool = os.name == "nt") -> Path | None:
    """Locate adb or fastboot. Never searches the current or a relative directory."""
    filename = f"{name}.exe" if windows else name
    override = env.get(f"MOS_{name.upper()}_PATH")
    if override:
        path = Path(override)
        return path if path.is_absolute() and path.is_file() else None
    directories = [
        Path(env[key]) / "platform-tools" for key in ("ANDROID_HOME", "ANDROID_SDK_ROOT") if env.get(key)
    ]
    if env.get("LOCALAPPDATA"):
        directories.append(Path(env["LOCALAPPDATA"]) / "Android" / "Sdk" / "platform-tools")
    directories += [Path(entry) for entry in env.get("PATH", "").split(os.pathsep) if entry]
    for directory in directories:
        candidate = directory / filename
        if directory.is_absolute() and candidate.is_file():
            return candidate
    return None


class CommandRunner:
    def __init__(self, tools_dir: Callable[[], str] = lambda: "") -> None:
        self.tools_dir = tools_dir

    def locate(self, tool: str) -> Path | None:
        if tool == "powershell":
            if os.name != "nt":
                return None
            root = os.environ.get("SystemRoot", r"C:\Windows")
            path = Path(root) / "System32" / "WindowsPowerShell" / "v1.0" / "powershell.exe"
            return path if path.is_file() else None
        chosen = self.tools_dir()
        if chosen:
            candidate = Path(chosen) / (f"{tool}.exe" if os.name == "nt" else tool)
            if candidate.is_absolute() and candidate.is_file():
                return candidate
        return find_tool(tool)

    def run(self, tool: str, args: tuple[str, ...], timeout: float = 8, capture: bool = True) -> CommandResult:
        if not is_allowed(tool, args):
            raise PermissionError(f"Command is not on the read-only allowlist: {tool} {' '.join(args)}")
        executable = self.locate(tool)
        if executable is None:
            raise CommandError(f"{tool} was not found")
        # adb start-server leaves a daemon behind; capturing its output could hang the call.
        sink = subprocess.PIPE if capture else subprocess.DEVNULL
        try:
            done = subprocess.run(
                [str(executable), *args],
                stdin=subprocess.DEVNULL,
                # The adb server outlives the app: it must not hold the install folder or see the token.
                cwd=tempfile.gettempdir(),
                env={k: v for k, v in os.environ.items() if k != "MOS_API_TOKEN"},
                stdout=sink,
                stderr=sink,
                timeout=timeout,
                encoding="utf-8",
                errors="replace",
                creationflags=getattr(subprocess, "CREATE_NO_WINDOW", 0),
            )
        except subprocess.TimeoutExpired as error:
            raise CommandError(f"{tool} did not respond in time") from error
        except OSError as error:
            raise CommandError(f"{tool} could not be started") from error
        return CommandResult(done.returncode, done.stdout or "", done.stderr or "")
