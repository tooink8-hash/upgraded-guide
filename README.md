# 图片智能分析 Image Intelligence

## 安装和运行（Windows）

建议使用 Python 3.10 或更新版本。下载 ZIP 后解压，双击文件夹里的“启动 VisionAI.bat”；启动器会自动寻找 Python、安装所需依赖并打开软件。首次启动需要联网安装依赖。

也可以手动在项目文件夹打开命令提示符，运行：

```bat
python -m pip install --user -r requirements.txt
python main.py
```

若项目目录中有 `python` 子文件夹（开发用便携版），也可手动运行：

```bat
python\python.exe -m pip install --user -r requirements.txt
python\python.exe main.py
```

PySide6 和 Pillow 需要联网下载。本地像素分析在本机运行，不上传图片。

## 可选 GPT 图片分析

点击“GPT 深度分析（联网）”后，软件会先询问是否发送当前图片。确认后，图片会发送到 OpenAI API，API 账户可能产生费用。请只分析你有权分享的图片；未成年人应由家长或监护人协助管理 API 访问与费用。

软件从 `OPENAI_API_KEY` 环境变量读取 API 密钥，不会把密钥写进项目文件。不要把密钥提交到 GitHub，也不要发到聊天中。若尚未配置该变量，GPT 分析会提示缺少密钥。本地指标分析不受影响。

本地报告包括图片规格、色彩、明暗、清晰度线索和构图提示。GPT 在线分析还可描述人物数量、画面位置、可见穿着、姿势和动作；它不会识别真实身份，也不会从外貌推断敏感属性。人物分析需要先配置 `OPENAI_API_KEY`。

后续选模型前请补充 CPU 型号、内存容量及可用磁盘空间；AMD 核显型号也有助于判断加速选项。可在任务管理器“性能”中查看 CPU 和内存，使用 `dxdiag` 查看显示设备。
