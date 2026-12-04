"""Launch the public MCP authoring worker without private files or network access."""

import os
import shutil
import sys
import sysconfig
from pathlib import Path


def main() -> None:
    sandbox = shutil.which("bwrap")
    if sandbox is None:
        raise SystemExit("Isolated MCP rule authoring requires Bubblewrap.")

    public_code = Path(__file__).resolve().parent
    interpreter = Path(sys.executable).resolve()
    dependencies = Path(sysconfig.get_path("purelib")).resolve()
    args = [
        sandbox, "--unshare-all", "--die-with-parent", "--new-session", "--clearenv",
        "--tmpfs", "/tmp", "--dev", "/dev",
    ]
    runtime = {
        Path("/usr/lib"), Path("/usr/lib64"), Path("/lib"), Path("/lib64"),
        Path(sysconfig.get_path("stdlib")), interpreter,
    }
    for library in ("LDLIBRARY", "INSTSONAME"):
        if (directory := sysconfig.get_config_var("LIBDIR")) and (name := sysconfig.get_config_var(library)):
            runtime.add(Path(directory) / name)

    mounts: list[Path] = []
    for path in sorted(runtime):
        if path.exists() and not any(path.is_relative_to(parent) for parent in mounts):
            args.extend(("--ro-bind", str(path), str(path)))
            mounts.append(path)
    args.extend((
        "--ro-bind", str(dependencies), "/dependencies",
        "--ro-bind", str(public_code / "public_rule_tools.py"), "/public/app/public_rule_tools.py",
        "--ro-bind", str(public_code / "rules/reconciliation.py"), "/public/app/rules/reconciliation.py",
        "--chdir", "/public", "--", str(interpreter), "-I", "-S", "-c",
        "import runpy, sys; sys.path.extend(['/public', '/dependencies']); "
        "runpy.run_module('app.public_rule_tools', run_name='__main__')",
    ))
    os.execve(sandbox, args, {})


if __name__ == "__main__":
    main()
