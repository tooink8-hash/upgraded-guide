import sys
import os
import json
import base64
import html
import ctypes
import ctypes.wintypes
import subprocess
import urllib.request
import urllib.error
from collections import Counter
from pathlib import Path

from PIL import Image, ImageStat, ImageFilter, ImageOps, ExifTags
from PySide6.QtCore import Qt, QThread, Signal
from PySide6.QtGui import QPixmap
from PySide6.QtWidgets import (QApplication, QFileDialog, QLabel, QMainWindow,
                               QPushButton, QTextBrowser, QHBoxLayout, QVBoxLayout,
                               QWidget, QMessageBox, QComboBox,
                               QLineEdit, QDialog, QFormLayout, QDialogButtonBox)


class DataBlob(ctypes.Structure):
    _fields_ = [("cbData", ctypes.wintypes.DWORD),
                ("pbData", ctypes.POINTER(ctypes.c_byte))]


def stored_key_path(provider):
    folder = Path(os.environ.get("LOCALAPPDATA", str(Path.home()))) / "Image Intelligence"
    folder.mkdir(parents=True, exist_ok=True)
    return folder / (provider + ".key")


def load_provider_key(provider):
    variable = "OPENAI_API_KEY" if provider == "OpenAI GPT" else "DEEPSEEK_API_KEY"
    key = os.environ.get(variable, "").strip()
    if key:
        return key
    path = stored_key_path(provider)
    if not path.exists():
        return ""
    encrypted = path.read_bytes()
    source_buffer = ctypes.create_string_buffer(encrypted)
    source = DataBlob(len(encrypted), ctypes.cast(source_buffer, ctypes.POINTER(ctypes.c_byte)))
    result = DataBlob()
    if not ctypes.windll.crypt32.CryptUnprotectData(ctypes.byref(source), None, None, None, None, 1, ctypes.byref(result)):
        raise OSError("无法解密本机保存的 API 密钥。")
    try:
        return ctypes.string_at(result.pbData, result.cbData).decode("utf-8")
    finally:
        ctypes.windll.kernel32.LocalFree(result.pbData)


def save_provider_key(provider, key):
    key = key.strip()
    if not key:
        raise ValueError("API 密钥不能为空。")
    if not key.isascii() or any(character.isspace() or ord(character) < 33 or ord(character) > 126 for character in key):
        raise ValueError("API 密钥格式不正确：请只粘贴服务商提供的完整密钥，不要包含中文、空格、引号或说明文字。")
    raw = key.encode("utf-8")
    source_buffer = ctypes.create_string_buffer(raw)
    source = DataBlob(len(raw), ctypes.cast(source_buffer, ctypes.POINTER(ctypes.c_byte)))
    result = DataBlob()
    if not ctypes.windll.crypt32.CryptProtectData(ctypes.byref(source), "Image Intelligence API key", None, None, None, 1, ctypes.byref(result)):
        raise OSError("Windows 加密 API 密钥失败。")
    try:
        stored_key_path(provider).write_bytes(ctypes.string_at(result.pbData, result.cbData))
    finally:
        ctypes.windll.kernel32.LocalFree(result.pbData)


class GPTWorker(QThread):
    completed = Signal(str)

    def __init__(self, path, provider):
        super().__init__()
        self.path = path
        self.provider = provider

    def run(self):
        try:
            api_key = load_provider_key(self.provider)
        except Exception as error:
            self.completed.emit(f"读取本机密钥失败：{error}")
            return
        if not api_key:
            self.completed.emit(f"尚未设置 {self.provider} API 密钥。请点击“设置 API 密钥”。")
            return
        if not api_key.isascii() or any(character.isspace() or ord(character) < 33 or ord(character) > 126 for character in api_key):
            self.completed.emit("API 密钥格式不正确：密钥中含有非英文字符、空格或不可见字符。请清除当前密钥后，从服务商页面复制完整密钥并重新导入。密钥内容不会显示在此提示中。")
            return
        try:
            with Image.open(self.path) as image:
                mime = Image.MIME.get(image.format, "image/jpeg")
            with open(self.path, "rb") as image_file:
                encoded = base64.b64encode(image_file.read()).decode("ascii")
            is_deepseek = self.provider == "DeepSeek"
            payload = {
                "model": "deepseek-flash" if is_deepseek else "gpt-6.2-astra",
                "tools": [{"type": "deepseek_web_search" if is_deepseek else "web_search"}],
                "tool_choice": "auto" if is_deepseek else "required",
                "input": [{"role": "user", "content": [
                    {"type": "input_text", "text": "请用中文详细分析这张图片，并联网查找图片内容相关的可靠资料。按小标题说明：画面内容与主体、人物信息、场景与环境、构图与视线、光线与色彩、细节和氛围、联网查找。人物信息只描述可见人物的大致数量、画面位置、可见穿着/配饰、姿势和动作；不要识别或猜测真实身份及个人敏感属性，也不要搜索图中人物身份。联网查找部分介绍图片中可验证的物品、地点、作品、动植物或主题；清楚区分图片可见内容与网络资料，无法确定时说明不确定。最后列出引用来源。"},
                    {"type": "input_image", "image_url": "data:" + mime + ";base64," + encoded, "detail": "high"}
                ]}]
            }
            endpoint = "https://api.deepseek.com/responses" if is_deepseek else "https://api.openai.com/v1/responses"
            request = urllib.request.Request(
                endpoint,
                data=json.dumps(payload).encode("utf-8"),
                headers={"Authorization": "Bearer " + api_key, "Content-Type": "application/json"},
                method="POST")
            with urllib.request.urlopen(request, timeout=120) as response:
                result = json.loads(response.read().decode("utf-8"))
            parts = []
            citations = []
            for item in result.get("output", []):
                for content in item.get("content", []):
                    if content.get("type") == "output_text":
                        parts.append(content.get("text", ""))
                    for annotation in content.get("annotations", []):
                        citation = annotation.get("url_citation", annotation)
                        url = citation.get("url")
                        if url and url.startswith(("https://", "http://")):
                            citations.append((citation.get("title") or url, url))
            body = html.escape("\n".join(parts).strip() or "GPT 没有返回可显示的文字。").replace("\n", "<br>")
            source_items = "".join(
                '<li><a href="' + html.escape(url, quote=True) + '">' + html.escape(title) + "</a></li>"
                for title, url in dict.fromkeys(citations))
            sources = "<h3>参考来源</h3><ul>" + source_items + "</ul>" if source_items else ""
            self.completed.emit("<div>" + body + sources + "</div>")
        except urllib.error.HTTPError as error:
            detail = error.read().decode("utf-8", "replace")[:1200]
            self.completed.emit(f"GPT 请求失败（HTTP {error.code}）：{detail}")
        except Exception as error:
            self.completed.emit(f"GPT 分析失败：{error}")


def analyze(path):
    with Image.open(path) as source:
        image = source.convert("RGB")
        width, height = image.size
        sample = image.copy()
        sample.thumbnail((512, 512))
        gray = ImageOps.grayscale(sample)
        stat = ImageStat.Stat(gray)
        brightness = stat.mean[0]
        contrast = stat.stddev[0]
        ratio = width / height
        shape = "横向" if ratio > 1.15 else "纵向" if ratio < 0.87 else "接近正方形"
        colors = Counter(sample.resize((min(sample.width, 128), min(sample.height, 128))).quantize(colors=6).convert("RGB").getdata())
        color_names = ["黑色", "深灰", "灰色", "白色", "红色", "橙色", "黄色", "绿色", "青色", "蓝色", "紫色", "粉色", "棕色"]
        named_colors = []
        for rgb, count in colors.most_common(6):
            hue, saturation, value = Image.new("RGB", (1, 1), rgb).convert("HSV").getpixel((0, 0))
            if value < 55:
                name = "黑色/暗部"
            elif saturation < 35:
                name = "灰白色"
            else:
                name = color_names[min(int(hue / 256 * 10) + 4, 11)]
            named_colors.append(f"{name}（#{rgb[0]:02X}{rgb[1]:02X}{rgb[2]:02X}，约 {count / sum(colors.values()) * 100:.0f}%）")
        histogram = gray.histogram()
        pixel_count = max(1, sample.width * sample.height)
        dark = sum(histogram[:32]) / pixel_count * 100
        bright = sum(histogram[224:]) / pixel_count * 100
        sharpness = ImageStat.Stat(gray.filter(ImageFilter.FIND_EDGES)).mean[0]
        edge_ratio = sum(1 for value in gray.filter(ImageFilter.FIND_EDGES).getdata() if value > 48) / pixel_count * 100
        rgb_stat = ImageStat.Stat(sample)
        saturation = ImageStat.Stat(sample.convert("HSV").getchannel("S")).mean[0]
        channel_ranges = []
        for label, channel in zip(("红", "绿", "蓝"), rgb_stat.extrema):
            channel_ranges.append(f"{label}色 {channel[0]}–{channel[1]}")
        thirds_grid = []
        small_gray = gray.resize((3, 3))
        grid_values = list(small_gray.getdata())
        grid_labels = ["左上", "上中", "右上", "左中", "中心", "右中", "左下", "下中", "右下"]
        for label, value in zip(grid_labels, grid_values):
            thirds_grid.append(f"{label} {value}/255")
        exif_lines = []
        try:
            raw_exif = source.getexif()
            exif = {ExifTags.TAGS.get(tag, str(tag)): value for tag, value in raw_exif.items()}
            for tag, label in (("DateTimeOriginal", "拍摄时间"), ("Make", "相机厂商"),
                               ("Model", "相机型号"), ("FocalLength", "焦距"),
                               ("ExposureTime", "曝光时间"), ("FNumber", "光圈"),
                               ("ISOSpeedRatings", "ISO")):
                if tag in exif:
                    exif_lines.append(f"{label}：{exif[tag]}")
        except (AttributeError, OSError, TypeError, ValueError):
            pass
        if brightness < 75:
            exposure = "整体偏暗，阴影区域较多。"
        elif brightness > 185:
            exposure = "整体偏亮，画面明部较多。"
        else:
            exposure = "整体亮度处于中间范围。"
        if contrast < 35:
            contrast_note = "明暗差异较柔和，画面层次偏平缓。"
        elif contrast > 75:
            contrast_note = "明暗反差较强，层次和光影更突出。"
        else:
            contrast_note = "明暗反差适中。"
        clarity = "边缘细节较明显" if sharpness > 18 else "边缘细节中等" if sharpness > 8 else "边缘较柔和；可能是画面本身平滑，也可能存在轻微软焦"
        color_note = "色彩鲜艳" if saturation > 145 else "色彩较淡雅" if saturation < 75 else "色彩饱和度适中"
        thirds = ""
        if sample.width > 1 and sample.height > 1:
            pixels = list(gray.resize((64, 64)).getdata())
            weights = [max(0, 255 - value) for value in pixels]
            total = sum(weights) or 1
            center_x = sum((i % 64) * weight for i, weight in enumerate(weights)) / total / 63
            center_y = sum((i // 64) * weight for i, weight in enumerate(weights)) / total / 63
            thirds = f"暗部视觉重心约位于画面横向 {center_x * 100:.0f}%、纵向 {center_y * 100:.0f}%；它只是明暗估算，不等同于主体位置。"
        megapixels = width * height / 1_000_000
        return (f"文件：{Path(path).name}\n格式：{source.format or '未知'}\n"
                f"文件大小：{Path(path).stat().st_size / 1024:.1f} KB\n"
                f"色彩模式：{source.mode}\nEXIF 信息：{'；'.join(exif_lines) if exif_lines else '图片未包含可读取的相机拍摄信息'}\n\n"
                f"一、画面规格\n尺寸：{width} × {height} 像素（{megapixels:.2f} 百万像素）\n"
                f"方向：{shape}，宽高比 {ratio:.2f}:1\n\n"
                f"二、光线与明暗\n平均亮度：{brightness:.1f}/255。{exposure}\n"
                f"暗部像素：{dark:.1f}%（亮度低于 32）\n高光像素：{bright:.1f}%（亮度高于 223）\n"
                f"明暗对比：{contrast:.1f}/128。{contrast_note}\n\n"
                f"三、色彩\n平均饱和度：{saturation:.1f}/255，{color_note}。\n"
                f"主要颜色（近似）：{'；'.join(named_colors)}\n"
                f"RGB 通道范围：{'；'.join(channel_ranges)}\n\n"
                f"四、细节与构图线索\n清晰度线索：{clarity}（边缘强度 {sharpness:.1f}/255）\n"
                f"边缘占比：{edge_ratio:.1f}%（反映轮廓/纹理数量，不是画质评分）\n"
                f"3×3 区域亮度（灰度）：{'；'.join(thirds_grid)}\n"
                f"暗部视觉重心：{thirds}\n"
                "构图线索：3×3 亮度分布可辅助观察主体与明暗区域的位置，但不能直接判断主体、人物或物体。\n\n"
                "说明：本报告由本机图像像素及文件元数据生成，不会联网或上传图片。清晰度、颜色名称和构图线索均为近似估算；EXIF 可能缺失或不准确。")


class Window(QMainWindow):
    def __init__(self):
        super().__init__()
        self.setWindowTitle("图片智能分析 Image Intelligence")
        self.resize(1000, 680)
        self.setStyleSheet("""
            QMainWindow, QWidget { background: #ffffff; color: #171717; }
            QLabel { color: #171717; }
            QPushButton {
                background: #111111; color: #ffffff; border: 1px solid #111111;
                padding: 10px 12px; border-radius: 6px;
            }
            QPushButton:hover { background: #333333; border-color: #333333; }
            QPushButton:pressed { background: #555555; }
            QPushButton:disabled { background: #777777; border-color: #777777; color: #eeeeee; }
            QComboBox, QLineEdit {
                background: #ffffff; color: #171717; border: 1px solid #bdbdbd;
                padding: 8px; border-radius: 5px;
            }
            QTextBrowser, QTextEdit {
                background: #f5f5f5; color: #171717; border: 1px solid #dddddd;
                padding: 12px; border-radius: 6px;
            }
            QComboBox QAbstractItemView { background: #ffffff; color: #171717; selection-background-color: #222222; selection-color: #ffffff; }
        """)
        self.preview = QLabel("选择一张图片开始分析")
        self.preview.setAlignment(Qt.AlignmentFlag.AlignCenter)
        self.preview.setMinimumSize(420, 420)
        self.preview.setStyleSheet("background:#f2f2f2;border:1px solid #dddddd;border-radius:8px;color:#555555")
        self.report = QTextBrowser()
        self.report.setOpenExternalLinks(True)
        self.report.setPlaceholderText("分析结果会显示在这里")
        button = QPushButton("打开图片…")
        button.clicked.connect(self.open_image)
        self.gpt_button = QPushButton("GPT 深度与人物分析（联网）")
        self.gpt_button.clicked.connect(self.analyze_with_gpt)
        self.provider = QComboBox()
        self.provider.addItems(["OpenAI GPT", "DeepSeek"])
        self.provider.currentTextChanged.connect(self.update_provider_label)
        self.key_status = QLabel()
        self.update_provider_label(self.provider.currentText())
        self.key_button = QPushButton("导入 API 密钥")
        self.key_button.clicked.connect(self.configure_api_key)
        self.clear_key_button = QPushButton("清除当前密钥")
        self.clear_key_button.clicked.connect(self.clear_api_key)
        self.harness_button = QPushButton("在 DeepSeek Harness 中继续")
        self.harness_button.clicked.connect(self.open_deepseek_harness)
        self.current_path = None
        left = QVBoxLayout(); left.addWidget(self.preview, 1); left.addWidget(button); left.addWidget(self.provider); left.addWidget(self.key_status); left.addWidget(self.key_button); left.addWidget(self.clear_key_button); left.addWidget(self.gpt_button); left.addWidget(self.harness_button)
        layout = QHBoxLayout(); layout.addLayout(left, 3); layout.addWidget(self.report, 2)
        root = QWidget(); root.setLayout(layout); self.setCentralWidget(root)

    def open_image(self):
        path, _ = QFileDialog.getOpenFileName(self, "选择图片", "", "图片 (*.png *.jpg *.jpeg *.bmp *.webp *.tif)")
        if not path:
            return
        self.current_path = path
        pixmap = QPixmap(path)
        self.preview.setPixmap(pixmap.scaled(self.preview.size(), Qt.AspectRatioMode.KeepAspectRatio, Qt.TransformationMode.SmoothTransformation))
        try:
            self.report.setPlainText(analyze(path))
        except Exception as error:
            self.report.setPlainText(f"读取图片失败：{error}")

    def analyze_with_gpt(self):
        if not self.current_path:
            QMessageBox.information(self, "请先选择图片", "先点击“打开图片…”选择要分析的图片。")
            return
        provider = self.provider.currentText()
        answer = QMessageBox.question(
            self, "发送图片给 AI？",
            f"这会把当前图片发送到 {provider} API 进行识别，并联网查找相关资料。API 可能产生费用。只对你有权分享的图片继续。确定发送吗？",
            QMessageBox.StandardButton.Yes | QMessageBox.StandardButton.No,
            QMessageBox.StandardButton.No)
        if answer != QMessageBox.StandardButton.Yes:
            return
        self.gpt_button.setEnabled(False)
        self.gpt_button.setText(provider + " 正在分析…")
        self.worker = GPTWorker(self.current_path, provider)
        self.worker.completed.connect(self.finish_gpt_analysis)
        self.worker.start()

    def finish_gpt_analysis(self, result):
        self.gpt_button.setEnabled(True)
        self.update_provider_label(self.provider.currentText())
        previous = html.escape(self.report.toPlainText()).replace("\n", "<br>")
        self.report.setHtml(previous + "<br><br><h2>GPT 图片识别与联网查找</h2>" + result)

    def update_provider_label(self, provider):
        self.gpt_button.setText(provider + " 图片识别与联网查找")
        variable = "OPENAI_API_KEY" if provider == "OpenAI GPT" else "DEEPSEEK_API_KEY"
        configured = bool(os.environ.get(variable, "").strip()) or stored_key_path(provider).exists()
        self.key_status.setText("密钥已配置" if configured else "尚未配置密钥")

    def configure_api_key(self):
        provider = self.provider.currentText()
        dialog = QDialog(self)
        dialog.setWindowTitle("导入 API 密钥")
        form = QFormLayout(dialog)
        form.addRow(QLabel(provider + "：粘贴 API 密钥后保存。密钥会在本机加密。"))
        if provider == "OpenAI GPT":
            help_text = ('<a href="https://platform.openai.com/settings/organization/api-keys">打开 OpenAI API 密钥页面</a>'
                         "<br>GPT 密钥在 API Platform 管理，不在 ChatGPT 对话或设置中。完整密钥只在创建时显示；若现有密钥已隐藏，无法再次查看原文。")
        else:
            help_text = ('<a href="https://platform.deepseek.com/api_keys">打开 DeepSeek API 密钥页面</a>'
                         "<br>如果页面只显示密钥名称或部分字符，原密钥无法从本软件读取；请使用你安全保存的密钥。")
        help_label = QLabel(help_text)
        help_label.setOpenExternalLinks(True)
        help_label.setWordWrap(True)
        form.addRow(help_label)
        key_input = QLineEdit()
        key_input.setEchoMode(QLineEdit.EchoMode.Password)
        key_input.setPlaceholderText("粘贴 API 密钥")
        paste_button = QPushButton("从剪贴板粘贴")
        paste_button.clicked.connect(lambda: key_input.setText(QApplication.clipboard().text().strip()))
        key_row = QHBoxLayout()
        key_row.addWidget(key_input, 1)
        key_row.addWidget(paste_button)
        form.addRow("API 密钥", key_row)
        buttons = QDialogButtonBox(QDialogButtonBox.StandardButton.Save | QDialogButtonBox.StandardButton.Cancel)
        buttons.accepted.connect(dialog.accept)
        buttons.rejected.connect(dialog.reject)
        form.addRow(buttons)
        if dialog.exec() != QDialog.DialogCode.Accepted or not key_input.text().strip():
            return
        try:
            save_provider_key(provider, key_input.text().strip())
            self.update_provider_label(provider)
        except Exception as error:
            QMessageBox.critical(self, "保存失败", str(error))

    def clear_api_key(self):
        provider = self.provider.currentText()
        variable = "OPENAI_API_KEY" if provider == "OpenAI GPT" else "DEEPSEEK_API_KEY"
        path = stored_key_path(provider)
        if not path.exists():
            QMessageBox.information(self, "没有本机保存的密钥", "当前服务商没有本机加密保存的密钥。")
            return
        answer = QMessageBox.question(
            self, "清除 API 密钥？",
            "这会删除本机加密保存的 " + provider + " 密钥；如需使用，之后可以重新导入。是否继续？",
            QMessageBox.StandardButton.Yes | QMessageBox.StandardButton.No,
            QMessageBox.StandardButton.No)
        if answer != QMessageBox.StandardButton.Yes:
            return
        try:
            path.unlink()
            self.update_provider_label(provider)
            if os.environ.get(variable, "").strip():
                QMessageBox.information(self, "已清除本机密钥", "本机保存的密钥已删除，但环境变量中的密钥仍会继续使用。")
            else:
                QMessageBox.information(self, "已清除", "本机加密保存的密钥已删除。")
        except Exception as error:
            QMessageBox.critical(self, "清除失败", str(error))

    def open_deepseek_harness(self):
        if not self.current_path:
            QMessageBox.information(self, "请先选择图片", "先选择一张图片，再打开 DeepSeek Harness。")
            return
        app_path = Path(r"E:\dsh\DeepSeek Harness.exe")
        if not app_path.is_file():
            selected, _ = QFileDialog.getOpenFileName(
                self, "选择 DeepSeek Harness 程序", "", "DeepSeek Harness (*.exe)")
            if not selected:
                return
            app_path = Path(selected)
        try:
            subprocess.Popen([str(app_path)], cwd=str(app_path.parent))
            QMessageBox.information(
                self, "DeepSeek Harness 已打开",
                "请在 DeepSeek Harness 中手动添加这张图片：\n" + self.current_path)
        except Exception as error:
            QMessageBox.critical(self, "无法打开 DeepSeek Harness", str(error))


app = QApplication(sys.argv)
window = Window()
window.show()
sys.exit(app.exec())
