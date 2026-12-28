# PyInstaller build of the backend:  pyinstaller backend.spec  (run from backend/)
from PyInstaller.utils.hooks import collect_submodules

analysis = Analysis(
    ["run_backend.py"],
    pathex=["."],
    datas=[("app/migrations", "app/migrations")],
    # Migration scripts are loaded from disk, so their imports must be named here.
    hiddenimports=["app.models", "logging.config", *collect_submodules("alembic")],
    excludes=["pytest"],
)
pyz = PYZ(analysis.pure)
exe = EXE(pyz, analysis.scripts, exclude_binaries=True, name="mobile-os-backend", console=True, upx=False)
COLLECT(exe, analysis.binaries, analysis.datas, name="mobile-os-backend", upx=False)
