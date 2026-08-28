# -*- mode: python ; coding: utf-8 -*-
from pathlib import Path
root=Path(SPECPATH).parent
a=Analysis([str(root/'app/main.py')], pathex=[str(root)], datas=[(str(root/'web'),'web'),(str(root/'resources/binaries'),'binaries'),(str(root/'resources/models'),'models')], hiddenimports=['app.jobs'], noarchive=False)
pyz=PYZ(a.pure)
exe=EXE(pyz,a.scripts,exclude_binaries=True,name='VideoTranscriber',console=False)
app=BUNDLE(exe,a.binaries,a.zipfiles,a.datas,name='VideoTranscriber.app',icon=str(root/'resources/VideoTranscriber.icns'),bundle_identifier='com.videotranscriber.app',info_plist={'CFBundleShortVersionString':'2.0.0','LSMinimumSystemVersion':'12.0'})
