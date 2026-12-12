import argparse
import os
import platform
import shutil
import subprocess
import sys
import zipfile
from pathlib import Path


ROOT = Path(__file__).resolve().parent
DIST_DIR = ROOT / "dist"
APPS = (
    ("wjfk", "wjfk.py", "icon/wjfk.ico", False),
    ("wjxz", "wjxz.py", "icon/wjxz.ico", True),
    ("wjfkxz", "main.py", "icon/wjfkxz.ico", True),
)
SOURCE_FILES = (
    "README.md",
    "LICENSE",
    "requirements.txt",
    "config.py",
    "main.py",
    "wjfk.py",
    "wjxz.py",
    "core.py",
    "utils.py",
    "icon/wjfk.ico",
    "icon/wjfk.png",
    "icon/wjfkxz.ico",
    "icon/wjfkxz.png",
    "icon/wjxz.ico",
    "icon/wjxz.png",
    "web/favicon.png",
    "web/index.html",
    "web/sw.js",
)
EXCLUDE_MODULES = (
    "pydoc", "pydoc_data", "doctest", "unittest", "test", "idlelib", "lib2to3",
    "distutils", "setuptools", "pkg_resources", "_distutils_hack", "packaging",
    "ensurepip", "venv", "pdb", "bdb", "cProfile", "pstats", "profile",
    "timeit", "trace", "tracemalloc",
    "tkinter.test", "turtle", "turtledemo", "curses",
    "argparse", "xmlrpc", "http.server", "socketserver", "sqlite3", "dbm", "shelve",
    "smtplib", "imaplib", "poplib", "ftplib", "nntplib", "mailbox",
    "multiprocessing", "concurrent",
    "statistics", "fractions", "decimal", "_pydecimal", "_decimal",
    "zoneinfo", "gettext", "difflib", "pickle",
    "compression", "bz2", "lzma", "tarfile", "xml",
)
ENHANCED_REQUIRED_MODULES = (
    "curl_cffi",
    "curl_cffi.requests",
    "asyncio",
    "concurrent.futures",
    "csv",
)


def _require_windows_x64():
    if (
        platform.system() != "Windows"
        or platform.machine().lower() not in ("amd64", "x86_64")
    ):
        raise RuntimeError("Application builds are supported on Windows x64 only.")


def _verify_enhanced_build(name, app_dir):
    executable = app_dir / f"{name}.exe"
    result = subprocess.run(
        [
            sys.executable,
            "-m",
            "PyInstaller.utils.cliutils.archive_viewer",
            "-l",
            "-r",
            str(executable),
        ],
        capture_output=True,
        text=True,
        timeout=300,
        check=True,
    )
    modules = set()
    for line in result.stdout.splitlines():
        parts = line.rsplit("'", 2)
        if len(parts) >= 3:
            modules.add(parts[-2].strip())
    missing = [module for module in ENHANCED_REQUIRED_MODULES if module not in modules]
    if missing:
        raise RuntimeError(f"{name} is missing enhanced-mode modules: {', '.join(missing)}")

    internal_dir = app_dir / "_internal"
    if not internal_dir.is_dir():
        internal_dir = app_dir
    extension_dir = internal_dir / "curl_cffi"
    if not list(extension_dir.glob("_wrapper*.pyd")):
        raise RuntimeError(f"{name} is missing the curl_cffi Windows extension.")
    libraries_dir = internal_dir / "curl_cffi.libs"
    if not any(path.suffix.lower() == ".dll" for path in libraries_dir.glob("*")):
        raise RuntimeError(f"{name} is missing the curl_cffi libcurl DLL.")


def _build_app(name, entry, icon, enhanced, dist_dir):
    build_dir = ROOT / "build" / name
    work_dir = build_dir / "work"
    spec_dir = build_dir / "spec"
    config_dir = build_dir / "pyinstaller-config"
    spec_dir.mkdir(parents=True, exist_ok=True)

    output_dir = dist_dir / name
    archive_path = dist_dir / f"{name}-windows-x64.zip"
    if output_dir.is_dir():
        shutil.rmtree(output_dir)
    elif output_dir.exists():
        output_dir.unlink()
    archive_path.unlink(missing_ok=True)

    command = [
        sys.executable, "-m", "PyInstaller",
        "--onedir",
        "--windowed",
        "--clean",
        "--noconfirm",
        "--log-level", "WARN",
        "--optimize", "2",
        "--name", name,
        "--distpath", str(dist_dir),
        "--workpath", str(work_dir),
        "--specpath", str(spec_dir),
        "--add-data", f"{ROOT / 'icon'}{os.pathsep}icon",
        "--noupx",
    ]
    command.extend(["--icon", str(ROOT / icon)])

    excluded = EXCLUDE_MODULES
    if enhanced:
        excluded = tuple(module for module in EXCLUDE_MODULES if module != "concurrent")
    for module in excluded:
        command.extend(["--exclude-module", module])
    if enhanced:
        command.extend(["--hidden-import", "curl_cffi"])
    command.append(str(ROOT / entry))

    environment = os.environ.copy()
    environment["PYINSTALLER_CONFIG_DIR"] = str(config_dir)
    subprocess.run(command, cwd=ROOT, env=environment, check=True)

    executable = output_dir / f"{name}.exe"
    if not executable.is_file():
        raise FileNotFoundError(f"PyInstaller did not create the expected app: {executable}")
    if enhanced:
        _verify_enhanced_build(name, output_dir)

    with zipfile.ZipFile(
        archive_path, "w", compression=zipfile.ZIP_DEFLATED, compresslevel=9
    ) as archive:
        for path in sorted(output_dir.rglob("*")):
            if path.is_file():
                archive.write(path, Path(output_dir.name) / path.relative_to(output_dir))
    shutil.rmtree(output_dir)
    print(f"Created {archive_path}")


def _create_source_zip(dist_dir):
    archive_path = dist_dir / "fkxz.zip"
    archive_path.unlink(missing_ok=True)
    with zipfile.ZipFile(
        archive_path, "w", compression=zipfile.ZIP_DEFLATED, compresslevel=9
    ) as archive:
        for relative_path in SOURCE_FILES:
            source = ROOT / relative_path
            if not source.is_file():
                raise FileNotFoundError(f"Missing source package file: {source}")
            archive.write(source, Path("fkxz") / relative_path)
    print(f"Created {archive_path}")


def main():
    parser = argparse.ArgumentParser(description="Build and package FKXZ applications.")
    parser.add_argument(
        "--dist-dir",
        type=Path,
        default=DIST_DIR,
        help="Directory for generated ZIP archives (default: dist/).",
    )
    parser.add_argument(
        "--source-only",
        action="store_true",
        help="Create only the fkxz.zip source archive.",
    )
    parser.add_argument(
        "--skip-source",
        action="store_true",
        help="Build application archives without creating fkxz.zip.",
    )
    args = parser.parse_args()
    if args.source_only and args.skip_source:
        parser.error("--source-only and --skip-source cannot be used together")

    dist_dir = args.dist_dir.resolve()
    dist_dir.mkdir(parents=True, exist_ok=True)
    if args.source_only:
        _create_source_zip(dist_dir)
        return 0

    _require_windows_x64()
    try:
        for app in APPS:
            _build_app(*app, dist_dir=dist_dir)
        if not args.skip_source:
            _create_source_zip(dist_dir)
    finally:
        shutil.rmtree(ROOT / "build", ignore_errors=True)
    return 0


if __name__ == "__main__":
    sys.exit(main())
