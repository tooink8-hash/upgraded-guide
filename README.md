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

## AI 图片分析

在服务商菜单选择 OpenAI GPT 或 DeepSeek，点击“导入 API 密钥”，粘贴或从剪贴板粘贴密钥并保存即可。点击“清除当前密钥”可删除本机加密保存的密钥；环境变量中的密钥需在 Windows 环境变量设置中单独移除。密钥使用 Windows DPAPI 加密后保存在当前 Windows 用户的本机应用数据中；也可通过 `OPENAI_API_KEY` 或 `DEEPSEEK_API_KEY` 环境变量提供。不要把密钥提交到 GitHub。程序不会自动读取剪贴板或 DeepSeek Harness 的内部配置。

### GPT 密钥在哪里

GPT API 密钥由 OpenAI API Platform 管理，不在 ChatGPT 对话页面或 ChatGPT 设置中。可打开[OpenAI API 密钥页面](https://platform.openai.com/settings/organization/api-keys)查看密钥列表。出于安全考虑，完整密钥只在创建时显示一次；如果已有密钥只显示名称或部分字符，就无法再次查看原文，需要由该 API 账户所有者处理密钥更换。复制已安全保存的完整密钥，在本软件选择“OpenAI GPT”后点“导入 API 密钥”粘贴并保存。

ChatGPT 订阅与 API 采用独立计费；调用 API 可能产生额外用量费用。[OpenAI 计费说明](https://help.openai.com/en/articles/9039756-managing-billing-for-chatgpt-and-the-api-platform)。DeepSeek 密钥可从其[官方 API 密钥页](https://platform.deepseek.com/api_keys)管理。

确认后，选中的图片会发送给所选服务进行识别与联网查找，报告会显示来源链接。服务商可能按 API 用量收费。DeepSeek 图像识别与联网搜索使用其 `deepseek-flash` 接口；GPT 使用 OpenAI Responses API。

“在 DeepSeek Harness 中继续”会打开已安装的 DeepSeek Harness，并显示当前图片路径；需要你在 Harness 窗口中手动添加图片。程序不会自动上传图片，也不会读取 Harness 的登录状态。默认程序位置为 `E:\dsh\DeepSeek Harness.exe`；若找不到，可以在文件选择框中定位 Harness 的 `.exe` 文件。

本地报告包括图片规格、色彩、明暗、清晰度线索和构图提示。在线分析还可描述人物数量、画面位置、可见穿着、姿势和动作；不会识别真实身份，也不会从外貌推断敏感属性。

后续选模型前请补充 CPU 型号、内存容量及可用磁盘空间；AMD 核显型号也有助于判断加速选项。可在任务管理器“性能”中查看 CPU 和内存，使用 `dxdiag` 查看显示设备。
