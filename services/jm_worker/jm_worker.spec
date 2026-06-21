# PyInstaller spec for the JMDownloader worker.
#
# Produces a self-contained `jm_worker` folder (onedir) holding the worker
# executable plus every dependency, so it runs on machines without Python.
# Build with:  pyinstaller jm_worker.spec  (from services/jm_worker, inside venv)
#
# We collect jmcomic/curl_cffi/img2pdf/PIL fully because they ship data files
# (jmcomic YAML option templates, curl_cffi's bundled cacert + native libs)
# that a bare module scan would miss.

from PyInstaller.utils.hooks import collect_all

datas = []
binaries = []
hiddenimports = []

for pkg in ("jmcomic", "curl_cffi", "img2pdf", "PIL", "commonx", "yaml"):
    pkg_datas, pkg_binaries, pkg_hidden = collect_all(pkg)
    datas += pkg_datas
    binaries += pkg_binaries
    hiddenimports += pkg_hidden


a = Analysis(
    ["src/jm_worker/__main__.py"],
    pathex=["src"],
    binaries=binaries,
    datas=datas,
    hiddenimports=hiddenimports,
    hookspath=[],
    runtime_hooks=[],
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
