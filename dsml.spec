# -*- mode: python ; coding: utf-8 -*-
"""PyInstaller build. Run: pyinstaller dsml.spec --noconfirm"""

block_cipher = None

a = Analysis(
    ["dsml/__main__.py"],
    pathex=[],
    binaries=[],
    # The logo and icon are read at runtime through dsml.gui.assets, which
    # resolves sys._MEIPASS when frozen -- so they must be bundled, not just
    # sitting next to the exe.
    datas=[("assets/Contoso-logo.png", "assets"), ("assets/mail_icon.ico", "assets")],
    # keyring resolves its backend BY NAME at runtime, so PyInstaller's static
    # analysis never sees this import. Without it the frozen app reports "no
    # password stored" on a machine where one definitely is.
    hiddenimports=["keyring.backends.Windows"],
    hookspath=[],
    runtime_hooks=[],
    excludes=["tkinter", "matplotlib", "numpy", "PIL"],
    win_no_prefer_redirects=False,
    win_private_assemblies=False,
    cipher=block_cipher,
    noarchive=False,
)
pyz = PYZ(a.pure, a.zipped_data, cipher=block_cipher)

exe = EXE(
    pyz, a.scripts, a.binaries, a.zipfiles, a.datas, [],
    name="ContosoMailingLists",
    debug=False,
    bootloader_ignore_signals=False,
    strip=False,
    upx=False,
    runtime_tmpdir=None,
    console=False,
    icon="assets/mail_icon.ico",
)
