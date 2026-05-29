# -*- mode: python ; coding: utf-8 -*-

from pathlib import Path

from PyInstaller.utils.hooks import collect_data_files, collect_dynamic_libs, collect_submodules


block_cipher = None
project_dir = Path(SPECPATH)


def tree(name):
    return (str(project_dir / name), name)


datas = [
    tree("artifacts"),
    tree("config_templates"),
    tree("images"),
    tree("recorded_actions"),
    tree("utils"),
    tree("weights"),
    (str(project_dir / "action_mapping.json"), "."),
    (str(project_dir / "angle_settings.json"), "."),
    (str(project_dir / "courses_config.json"), "."),
    (str(project_dir / "sports_config.json"), "."),
    (str(project_dir / "骨骼点.png"), "."),
]

binaries = []
hiddenimports = [
    "PyQt5.QtMultimedia",
    "PyQt5.QtMultimediaWidgets",
    "cv2",
    "mediapipe",
    "mediapipe.python._framework_bindings",
    "mediapipe.python.solutions.pose",
    "mediapipe.python.solutions.drawing_utils",
    "mediapipe.python.solutions.drawing_styles",
    "onnxruntime",
    "torch",
]

for package in ("mediapipe", "cv2"):
    datas += collect_data_files(package, include_py_files=False)
    binaries += collect_dynamic_libs(package)

hiddenimports += collect_submodules("mediapipe.python.solutions")
hiddenimports += collect_submodules("mediapipe.modules.pose_landmark")
hiddenimports += collect_submodules("mediapipe.modules.pose_detection")


a = Analysis(
    ["main.py"],
    pathex=[str(project_dir)],
    binaries=binaries,
    datas=datas,
    hiddenimports=hiddenimports,
    hookspath=[],
    hooksconfig={},
    runtime_hooks=[str(project_dir / "packaging" / "rth_chdir_to_exe.py")],
    excludes=[
        "tkinter",
        "IPython",
        "notebook",
        "pytest",
        "jax",
        "jaxlib",
        "mediapipe.model_maker",
        "mediapipe.tasks.python.test",
        "onnx.backend",
        "onnx.reference",
        "onnxruntime.backend",
        "onnxruntime.datasets",
        "onnxruntime.quantization",
        "onnxruntime.tools",
        "onnxruntime.transformers",
        "torch.distributed",
        "torch.testing",
        "torch.utils.tensorboard",
    ],
    win_no_prefer_redirects=False,
    win_private_assemblies=False,
    cipher=block_cipher,
    noarchive=False,
)

pyz = PYZ(a.pure, a.zipped_data, cipher=block_cipher)

exe = EXE(
    pyz,
    a.scripts,
    [],
    exclude_binaries=True,
    name="PoseProDebug",
    debug=False,
    bootloader_ignore_signals=False,
    strip=False,
    upx=True,
    console=True,
    disable_windowed_traceback=False,
    argv_emulation=False,
    target_arch=None,
    codesign_identity=None,
    entitlements_file=None,
    icon=str(project_dir / "images" / "icon.ico"),
)

coll = COLLECT(
    exe,
    a.binaries,
    a.zipfiles,
    a.datas,
    strip=False,
    upx=True,
    upx_exclude=[],
    name="PoseProDebug",
    contents_directory=".",
)
