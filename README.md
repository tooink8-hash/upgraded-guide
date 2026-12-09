# VisionAI 本地图片分析 MVP

## 安装和运行（Windows）

本项目兼容 Python 3.8 及以上版本。若使用便携版 Python，请用它的完整路径替换下面的 `python` 和 `py`。打开命令提示符进入本文件夹，运行：

```bat
python -m pip install --user -r requirements.txt
python main.py
```

若使用本目录里的便携版 Python，请在命令提示符中运行：

```bat
python\python.exe -m pip install --user -r requirements.txt
python\python.exe main.py
```

首次安装 PySide6 和 Pillow 需要联网下载；安装完成后，日常打开软件与分析图片均在本机运行，不上传图片。

当前提供图片预览、文件信息、尺寸、近似主色、亮度、对比度和基础方向提示。暂不具备物体识别或自然语言理解。

后续选模型前请补充 CPU 型号、内存容量及可用磁盘空间；AMD 核显型号也有助于判断加速选项。可在任务管理器“性能”中查看 CPU 和内存，使用 `dxdiag` 查看显示设备。
