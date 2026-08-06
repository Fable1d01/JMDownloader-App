# PyInstaller spec for the JMDownloader worker.
#
# Produces a self-contained `jm_worker` folder (onedir) holding the worker
# executable plus every dependency, so it runs on machines without Python.
# Build with:  pyinstaller jm_worker.spec  (from services/jm_worker, inside venv)
#
# We collect jmcomic/curl_cffi/img2pdf/PIL fully because they ship data files
# (jmcomic YAML option templates, curl_cffi's bundled cacert + native libs)
# that a bare module scan would miss.

import sys
from pathlib import Path

from PyInstaller.utils.hooks import collect_all, collect_data_files

datas = collect_data_files("certifi")
binaries = []
hiddenimports = []

for pkg in ("jmcomic", "curl_cffi", "img2pdf", "PIL", "commonx", "yaml"):
    pkg_datas, pkg_binaries, pkg_hidden = collect_all(pkg)
    datas += pkg_datas
    binaries += pkg_binaries
    hiddenimports += pkg_hidden


# Conda-based Python builds keep several stdlib extension dependencies in
# Library/bin. PyInstaller can miss them when freezing from a venv layered on
# top of Anaconda, which breaks modules such as sqlite3 at runtime.
for dll_name in (
    "sqlite3.dll",
    "liblzma.dll",
    "libbz2.dll",
    "ffi.dll",
    "libexpat.dll",
    "tk86t.dll",
    "tcl86t.dll",
):
    for prefix in (Path(sys.prefix), Path(sys.base_prefix)):
        dll_path = prefix / "Library" / "bin" / dll_name
        if dll_path.exists():
            binaries.append((str(dll_path), "."))
            break


a = Analysis(
    ["src/jm_worker/__main__.py"],
    pathex=["src"],
    binaries=binaries,
    datas=datas,
    hiddenimports=hiddenimports,
    hookspath=[],
    runtime_hooks=["pyi_rth_ssl_cert.py"],
    excludes=["pytest", "PyInstaller"],
    noarchive=False,
)

pyz = PYZ(a.pure)

exe = EXE(
    pyz,
    a.scripts,
    [],
    exclude_binaries=True,
    name="jm_worker",
    console=True,
    disable_windowed_traceback=False,
)

coll = COLLECT(
    exe,
    a.binaries,
    a.datas,
    name="jm_worker",
)
