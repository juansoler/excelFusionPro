"""
Build script for Excel Fusion Pro Portable v2
Creates a self-contained portable executable using PyInstaller.
"""
import os
import sys
import shutil
import subprocess
from pathlib import Path


def build():
    """Build the portable executable."""

    # Project root
    root = Path(__file__).parent
    app_dir = root / "app"

    # Output directories
    dist_dir = root / "dist" / "ExcelFusionPro"
    build_dir = root / "build"

    # Clean previous builds
    for d in [dist_dir, build_dir]:
        if d.exists():
            shutil.rmtree(d, ignore_errors=True)

    print("=" * 60)
    print("  Building Excel Fusion Pro Portable v2")
    print("=" * 60)

    # Determine PyInstaller command
    pyinstaller_cmd = [
        sys.executable, "-m", "PyInstaller",
        "--onedir",
        "--name", "ExcelFusionPro",
        "--distpath", str(root / "dist"),
        "--workpath", str(build_dir),
        "--specpath", str(root),
        "--add-data", f"{app_dir / 'config' / 'default_rules.json'}{os.pathsep}app/config",
        "--add-data", f"{app_dir / 'ui' / 'styles' / 'app.qss'}{os.pathsep}app/ui/styles",
        "--hidden-import", "openpyxl",
        "--hidden-import", "xlrd",
        "--hidden-import", "xlsxwriter",
        "--hidden-import", "rapidfuzz",
        "--hidden-import", "pydantic",
        "--hidden-import", "jinja2",
        "--hidden-import", "reportlab",
        "--hidden-import", "dateutil",
        "--hidden-import", "defusedxml",
        "--hidden-import", "pandas",
        "--collect-submodules", "numpy",
        "--hidden-import", "numpy._core._multiarray_umath",
        "--hidden-import", "numpy.core._multiarray_umath",
        "--hidden-import", "numpy.linalg",
        "--hidden-import", "numpy.linalg._umath_linalg",
        "--hidden-import", "numpy.random",
        "--hidden-import", "numpy.random._common",
        "--hidden-import", "numpy.random.bit_generator",
        "--copy-metadata", "numpy",
        "--copy-metadata", "pandas",
        "--noconsole",
        str(app_dir / "main.py"),
    ]

    print("\nRunning PyInstaller...")
    result = subprocess.run(pyinstaller_cmd, capture_output=True, text=True)

    if result.returncode != 0:
        print("ERROR: PyInstaller failed!")
        print(result.stderr)
        return 1

    print(result.stdout)

    # Create portable data directories
    portable_dir = dist_dir
    data_dir = portable_dir / "data"

    for subdir in ["profiles", "templates", "logs", "cache"]:
        (data_dir / subdir).mkdir(parents=True, exist_ok=True)

    # Copy default rules
    src_rules = app_dir / "config" / "default_rules.json"
    if src_rules.exists():
        shutil.copy2(src_rules, data_dir / "default_rules.json")

    # Copy QSS style
    src_qss = app_dir / "ui" / "styles" / "app.qss"
    if src_qss.exists():
        styles_dir = portable_dir / "app" / "ui" / "styles"
        styles_dir.mkdir(parents=True, exist_ok=True)
        shutil.copy2(src_qss, styles_dir / "app.qss")

    # Create default settings
    import json
    default_settings = {
        "max_file_size_mb": 500,
        "max_files": 200,
        "max_rows": 500000,
        "auto_detect_headers": True,
        "add_audit_columns": True,
        "preview_rows": 100,
        "language": "es",
        "theme": "light",
        "recent_profiles": [],
        "recent_files": [],
        "last_used_template": None,
    }

    with open(data_dir / "settings.json", "w", encoding="utf-8") as f:
        json.dump(default_settings, f, indent=2, ensure_ascii=False)

    # Create a launcher batch file for convenience
    launcher_bat = portable_dir / "ExcelFusionPro.bat"
    with open(launcher_bat, "w") as f:
        f.write('@echo off\n')
        f.write('start "" "%~dp0ExcelFusionPro.exe"\n')

    print(f"\nBuild complete!")
    print(f"Portable application: {portable_dir}")
    print(f"Executable: {portable_dir / 'ExcelFusionPro.exe'}")
    print(f"Data directory: {data_dir}")

    # Estimate size
    total_size = sum(f.stat().st_size for f in portable_dir.rglob('*') if f.is_file())
    print(f"Total size: {total_size / (1024*1024):.1f} MB")

    return 0


if __name__ == "__main__":
    sys.exit(build())
