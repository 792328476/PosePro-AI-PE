import time
import os

# 设置MediaPipe环境变量，避免GPU相关冲突
os.environ['TF_CPP_MIN_LOG_LEVEL'] = '3'  # 减少TensorFlow日志
os.environ['GLOG_minloglevel'] = '2'  # 减少Google日志
os.environ['MEDIAPIPE_DISABLE_GPU'] = '1'  # 强制使用CPU

from typing import Any, Dict, List, Optional
import queue
import asyncio
import tempfile
import winsound
import shutil
import numpy as np
import mediapipe as mp
import cv2


try:
    import pyttsx3
except ImportError:
    pyttsx3 = None

try:
    import edge_tts
except ImportError:
    edge_tts = None

try:
    from playsound import playsound
except ImportError:
    playsound = None

# 中文转拼音映射表
def chinese_to_pinyin(chinese_text):
    """将中文转换为拼音文件夹名"""
    # 常用动作的拼音映射
    pinyin_map = {
        '俯卧撑': 'fuwochen',
        '仰卧起坐': 'yangwoqizuo',
        '引体向上': 'yintixiangshang',
        '深蹲': 'shendunsquat',
        '开合跳': 'kaihetiao',
        '平板支撑': 'pingbanzhicheng',
        '波比跳': 'bobotiao',
        '卷腹': 'juanfu',
        '高抬腿': 'gaotaitui',
        '登山跑': 'dengshanpao',
        '深蹲跳': 'shenduntiao',
        '俯卧撑跳': 'fuwochengtiao',
        '交替箭步蹲': 'jiaotichibusquan',
        '侧平板支撑': 'cepingbanzhicheng',
        '单腿硬拉': 'dantuiyingla',
        '臀桥': 'tunqiao',
        '蛙跳': 'watiao',
        '熊爬': 'xiongpa',
        '螃蟹步': 'pangxiebu',
        '星星跳': 'xingxingtiao'
    }

    # 如果在映射表中，直接返回
    if chinese_text in pinyin_map:
        return pinyin_map[chinese_text]

    # 如果不在映射表中，尝试简单转换（移除特殊字符，保留字母数字）
    result = ""
    for char in chinese_text:
        if '\u4e00' <= char <= '\u9fff':  # 中文字符范围
            # 对于不在映射表中的中文，使用默认前缀加索引
            result += "action"
        elif char.isalnum():  # 保留字母和数字
            result += char.lower()

    # 如果结果为空或只有action，添加原文本的hash
    if not result or result == "action":
        import hashlib
        result = "action_" + hashlib.md5(chinese_text.encode('utf-8')).hexdigest()[:8]

    return result

from ui.ui_main import Ui_Form
from pathlib import Path
from datetime import datetime
from PyQt5.QtCore import pyqtSignal
import os
from PyQt5 import QtWidgets, QtCore, QtGui
try:
    from PyQt5 import sip
except Exception:
    sip = None
import sys
from module.portable_log import (
    LOG_PATH,
    install_exception_hooks,
    install_qt_message_handler,
    start_log,
    write_exception,
    write_log,
)

start_log()
install_exception_hooks()
install_qt_message_handler(QtCore)
write_log("main.py 已启动")
from module.video_thread import (
    VideoThread,
    update_onnx_model,
    create_onnx_session,
    load_action_names_from_file,
    set_action_names,
    update_pytorch_model,
    get_active_pytorch_model,
    DEFAULT_PTH_MODEL_PATH,
)
from module.angle_annotation_dialog import AngleAnnotationWidget
from module.angle_measurement import build_angle_measurement
from tools.export_mobile_package import export_mobile_package
from utils.skeleton_loader import load_default_landmarks

try:
    import onnx
    print('ONNX available:', onnx.__version__)
except Exception as exc:
    print('ONNX import failed at startup:', exc)
    import sys, traceback
    print('sys.path =')
    for p in sys.path:
        print('  ', p)
    print('PATH=', os.environ.get('PATH'))
    traceback.print_exc()

from module.train_thread import TrainThread
import warnings
warnings.filterwarnings("ignore", category=DeprecationWarning)

ARTIFACTS_DIR = 'artifacts'
WEIGHTS_DIR = 'weights'

SETTINGS_LABEL = '\u8bbe\u7f6e'
MODEL_DISABLE_MENU_LABEL = '\u6a21\u578b\u7981\u7528'
MODEL_DISABLED_TAG = '\u221a \u6a21\u578b\u7981\u7528'
AUTO_DETECT_LABEL = '\u81ea\u52a8\u8bc6\u522b'
from PyQt5.QtWidgets import QFileDialog, QGraphicsDropShadowEffect, QApplication, QMessageBox, QInputDialog, QListWidgetItem, QMenu, QDialog, QVBoxLayout, QLabel, QLineEdit, QPushButton, QHBoxLayout
from PyQt5.QtCore import  pyqtSlot,Qt,QEvent,QDir,QThread,pyqtSignal
from PyQt5.QtGui import QIcon, QColor, QMouseEvent

class AngleWaveDialog(QtWidgets.QDialog):
    """角度波线图弹窗。"""
    angle_value_selected = pyqtSignal(str, float)

    LINE_CONFIG = {
        'max_angle': ('最大角度', '#d32f2f'),
        'ideal_max_angle': ('理想最大角度', '#f57c00'),
        'min_angle': ('最小角度', '#1976d2'),
        'ideal_min_angle': ('理想最小角度', '#2e7d32'),
    }

    def __init__(self, angle_values, parent=None, action_name=None, angle_settings=None, line_config=None):
        super().__init__(parent)
        self.angle_values = [float(v) for v in angle_values]
        self.action_name = action_name
        self.angle_settings = dict(angle_settings or {})
        self.line_config = line_config or self.LINE_CONFIG
        self.reference_lines = {}
        self.line_checkboxes = {}
        self.setWindowTitle("角度波线图")
        self.resize(980, 620)

        layout = QtWidgets.QVBoxLayout(self)
        layout.setContentsMargins(10, 10, 10, 10)

        try:
            import matplotlib
            matplotlib.use("Qt5Agg")
            matplotlib.rcParams["font.sans-serif"] = ["SimHei", "Microsoft YaHei", "Arial Unicode MS"]
            matplotlib.rcParams["axes.unicode_minus"] = False
            from matplotlib.backends.backend_qt5agg import FigureCanvasQTAgg
            from matplotlib.figure import Figure

            self.value_label = QtWidgets.QLabel("把鼠标移动到曲线上查看对应周期和角度")
            self.value_label.setMinimumHeight(34)
            self.value_label.setAlignment(QtCore.Qt.AlignCenter)
            self.value_label.setStyleSheet("""
                QLabel {
                    background-color: #F5F8FF;
                    border: 1px solid #C9D7F2;
                    border-radius: 5px;
                    padding: 6px 10px;
                    font-size: 15px;
                    font-weight: bold;
                    color: #0D47A1;
                }
            """)
            layout.addWidget(self.value_label)

            controls = QtWidgets.QHBoxLayout()
            controls.setSpacing(12)
            for field, (label, color) in self.line_config.items():
                checkbox = QtWidgets.QCheckBox(label)
                checkbox.setStyleSheet(f"QCheckBox {{ color: {color}; font-weight: bold; }}")
                checkbox.setChecked(self.angle_settings.get(field) is not None)
                checkbox.stateChanged.connect(self.update_reference_lines)
                self.line_checkboxes[field] = checkbox
                controls.addWidget(checkbox)
            controls.addStretch()
            layout.addLayout(controls)

            self.figure = Figure(figsize=(9, 5), dpi=100, tight_layout=True)
            self.canvas = FigureCanvasQTAgg(self.figure)
            self.canvas.setMouseTracking(True)
            self.ax = self.figure.add_subplot(111)
            layout.addWidget(self.canvas)

            self.hover_marker = None
            self.hover_line = None
            self.annotation = self.ax.annotate(
                "",
                xy=(0, 0),
                xytext=(14, 18),
                textcoords="offset points",
                bbox=dict(boxstyle="round,pad=0.35", fc="#fff7cc", ec="#999999", alpha=0.95),
                arrowprops=dict(arrowstyle="->", color="#666666"),
            )
            self.annotation.set_visible(False)
            self.canvas.mpl_connect("motion_notify_event", self.on_hover)
            self.canvas.mpl_connect("button_press_event", self.on_click)
            self.draw_plot()
        except Exception as exc:
            message = QtWidgets.QLabel(f"波线图加载失败：{exc}")
            message.setWordWrap(True)
            message.setStyleSheet("color: #c62828; font-size: 15px; padding: 18px;")
            layout.addWidget(message)

    def draw_plot(self):
        self.ax.clear()
        x_data = list(range(1, len(self.angle_values) + 1))
        self.ax.plot(x_data, self.angle_values, color="#1976d2", linewidth=1.8, marker="o", markersize=3, picker=6)
        self.hover_line = self.ax.axvline(1, color="#d32f2f", linewidth=1.2, alpha=0.0)
        self.hover_marker, = self.ax.plot([], [], "o", color="#d32f2f", markersize=9, zorder=5)
        self.reference_lines = {}
        for field, (label, color) in self.LINE_CONFIG.items():
            value = self.angle_settings.get(field)
            visible = bool(self.line_checkboxes.get(field) and self.line_checkboxes[field].isChecked() and value is not None)
            line = self.ax.axhline(
                float(value) if value is not None else 0.0,
                color=color,
                linewidth=1.8,
                linestyle="--",
                alpha=0.9 if visible else 0.0,
                label=label,
            )
            self.reference_lines[field] = line
        self.ax.set_title("角度变化波线图", fontsize=14, fontweight="bold")
        self.ax.set_xlabel("周期")
        self.ax.set_ylabel("角度")
        self.ax.grid(True, alpha=0.28)
        if self.angle_values:
            self.ax.set_xlim(1, max(2, len(self.angle_values)))
            min_value = min(self.angle_values)
            max_value = max(self.angle_values)
            padding = max(8.0, (max_value - min_value) * 0.15)
            self.ax.set_ylim(max(0, min_value - padding), min(180, max_value + padding))
        self.canvas.draw()

    def update_reference_lines(self):
        for field, line in self.reference_lines.items():
            value = self.angle_settings.get(field)
            visible = bool(self.line_checkboxes.get(field) and self.line_checkboxes[field].isChecked() and value is not None)
            if value is not None:
                line.set_ydata([float(value), float(value)])
            line.set_alpha(0.9 if visible else 0.0)
        self.canvas.draw_idle()

    def set_reference_value(self, field, value):
        self.angle_settings[field] = float(value)
        checkbox = self.line_checkboxes.get(field)
        if checkbox is not None:
            checkbox.setChecked(True)
        self.update_reference_lines()
        self.angle_value_selected.emit(field, float(value))

    def _nearest_point(self, xdata):
        if xdata is None or not self.angle_values:
            return None
        index = int(round(xdata)) - 1
        if index < 0 or index >= len(self.angle_values):
            return None
        return index + 1, self.angle_values[index]

    def on_click(self, event):
        if event.button != 1 or event.inaxes != self.ax:
            return
        point = self._nearest_point(event.xdata)
        if point is None:
            return
        x_value, y_value = point
        menu = QtWidgets.QMenu(self)
        for field, (label, color) in self.line_config.items():
            action_label = f"设为{label} ({y_value:.1f}°)"
            if field == 'target_angle':
                action_label = f"设为目标角度 ({y_value:.1f}°)"
            action = menu.addAction(action_label)
            action.triggered.connect(lambda checked=False, f=field, v=y_value: self.set_reference_value(f, v))
        global_pos = QtGui.QCursor.pos()
        menu.exec_(global_pos)

    def on_hover(self, event):
        if event.inaxes != self.ax or event.xdata is None or not self.angle_values:
            if self.annotation.get_visible():
                self.annotation.set_visible(False)
                self.hover_marker.set_data([], [])
                self.hover_line.set_alpha(0.0)
                self.canvas.draw_idle()
            return

        point = self._nearest_point(event.xdata)
        if point is None:
            if self.annotation.get_visible():
                self.annotation.set_visible(False)
                self.hover_marker.set_data([], [])
                self.hover_line.set_alpha(0.0)
                self.canvas.draw_idle()
            return

        x_value, y_value = point
        self.value_label.setText(f"周期 {x_value}    角度 {y_value:.1f}°")
        self.hover_marker.set_data([x_value], [y_value])
        self.hover_line.set_xdata([x_value, x_value])
        self.hover_line.set_alpha(0.75)
        self.annotation.xy = (x_value, y_value)
        self.annotation.set_text(f"周期 {x_value}\n角度 {y_value:.1f}°")
        self.annotation.set_visible(True)
        self.canvas.draw_idle()

class VideoPreviewDialog(QtWidgets.QDialog):
    """视频预览对话框"""

    def __init__(self, video_path, video_name, current_action, action_list, parent=None):
        super().__init__(parent)
        self.video_path = video_path
        self.video_name = video_name
        self.current_action = current_action
        self.action_list = action_list
        self.selected_action = current_action

        self.setWindowTitle(f"视频预览 - {video_name}")
        self.setMinimumSize(600, 400)

        layout = QtWidgets.QVBoxLayout(self)

        # 视频信息
        info_label = QtWidgets.QLabel(f"视频文件: {video_name}")
        info_label.setStyleSheet("font-weight: bold; font-size: 14px;")
        layout.addWidget(info_label)

        # 动作选择
        action_layout = QtWidgets.QHBoxLayout()
        action_layout.addWidget(QtWidgets.QLabel("标注动作:"))

        self.action_combo = QtWidgets.QComboBox()
        self.action_combo.addItems(action_list)
        current_index = action_list.index(current_action) if current_action in action_list else 0
        self.action_combo.setCurrentIndex(current_index)
        self.action_combo.currentTextChanged.connect(self.on_action_changed)
        action_layout.addWidget(self.action_combo)

        layout.addLayout(action_layout)

        # 按钮
        button_layout = QtWidgets.QHBoxLayout()

        self.btn_confirm = QtWidgets.QPushButton("确认")
        self.btn_confirm.clicked.connect(self.accept)
        button_layout.addWidget(self.btn_confirm)

        self.btn_cancel = QtWidgets.QPushButton("取消")
        self.btn_cancel.clicked.connect(self.reject)
        button_layout.addWidget(self.btn_cancel)

        layout.addLayout(button_layout)

    def on_action_changed(self, action):
        """动作选择改变"""
        self.selected_action = action

    def get_action(self):
        """获取选择的动作"""
        return self.selected_action


class OneClickTrainingDialog(QtWidgets.QDialog):
    """一键训练向导弹窗。"""

    VIDEO_FILTER = "Video Files (*.mp4 *.avi *.mov *.mkv *.MP4 *.AVI *.MOV *.MKV);;All Files (*)"

    def __init__(self, action_list, parent=None):
        super().__init__(parent)
        self.action_list = list(action_list or [])
        self.action_videos: Dict[str, List[str]] = {action: [] for action in self.action_list}

        self.setWindowTitle("多动作联合训练")
        self.resize(820, 620)

        layout = QtWidgets.QVBoxLayout(self)
        layout.setContentsMargins(14, 14, 14, 14)
        layout.setSpacing(10)

        title = QtWidgets.QLabel("勾选两个或以上动作，右键动作导入对应训练视频")
        title.setStyleSheet("font-size: 18px; font-weight: 600; color: #202124;")
        layout.addWidget(title)

        self.action_list_widget = QtWidgets.QListWidget()
        self.action_list_widget.setMinimumHeight(380)
        self.action_list_widget.setContextMenuPolicy(QtCore.Qt.CustomContextMenu)
        self.action_list_widget.customContextMenuRequested.connect(self.show_action_context_menu)
        layout.addWidget(self.action_list_widget, stretch=1)
        self.refresh_action_items()

        button_row_top = QtWidgets.QHBoxLayout()
        self.btn_new_action = QtWidgets.QPushButton("新建动作类目")
        self.btn_new_action.clicked.connect(self.create_action)
        button_row_top.addWidget(self.btn_new_action)
        button_row_top.addStretch(1)
        layout.addLayout(button_row_top)

        button_row = QtWidgets.QHBoxLayout()
        button_row.addStretch(1)
        self.btn_start = QtWidgets.QPushButton("开始训练")
        self.btn_start.setMinimumWidth(120)
        self.btn_start.clicked.connect(self.accept_training)
        button_row.addWidget(self.btn_start)

        self.btn_cancel = QtWidgets.QPushButton("取消训练")
        self.btn_cancel.clicked.connect(self.reject)
        button_row.addWidget(self.btn_cancel)
        layout.addLayout(button_row)

    def refresh_action_items(self):
        self.action_list_widget.clear()
        for action_name in self.action_list:
            videos = self.action_videos.setdefault(action_name, [])
            item = QListWidgetItem(f"{action_name}    已导入 {len(videos)} 个视频")
            item.setFlags(item.flags() | Qt.ItemIsUserCheckable)
            item.setCheckState(Qt.Unchecked)
            item.setData(Qt.UserRole, action_name)
            if videos:
                item.setToolTip("\n".join(videos))
            self.action_list_widget.addItem(item)

    def get_item_action(self, item):
        return item.data(Qt.UserRole) if item is not None else ""

    def show_action_context_menu(self, pos):
        item = self.action_list_widget.itemAt(pos)
        if item is None:
            return
        action_name = self.get_item_action(item)
        menu = QtWidgets.QMenu(self.action_list_widget)
        import_action = menu.addAction("选择视频路径")
        clear_action = menu.addAction("清空该动作视频")
        selected = menu.exec_(self.action_list_widget.mapToGlobal(pos))
        if selected == import_action:
            item.setCheckState(Qt.Checked)
            self.import_videos_for_action(action_name)
        elif selected == clear_action:
            self.action_videos[action_name] = []
            self.refresh_action_items()

    def import_videos_for_action(self, action_name):
        file_names, _ = QFileDialog.getOpenFileNames(
            self,
            f"选择 {action_name} 的训练视频",
            "./",
            self.VIDEO_FILTER,
            options=QFileDialog.Options()
        )
        if not file_names:
            return
        videos = self.action_videos.setdefault(action_name, [])
        existing = set(videos)
        for file_name in file_names:
            if file_name not in existing:
                videos.append(file_name)
                existing.add(file_name)
        checked_actions = self.get_checked_actions()
        self.refresh_action_items()
        self.restore_checked_actions(set(checked_actions) | {action_name})

    def create_action(self):
        action_name, ok = QInputDialog.getText(
            self,
            "新建动作类目",
            "请输入新动作名称:",
            QLineEdit.Normal,
            ""
        )
        if not ok:
            return
        action_name = action_name.strip()
        if not action_name:
            QMessageBox.information(self, "提示", "动作名称不能为空。")
            return
        if action_name not in self.action_list:
            self.action_list.append(action_name)
            self.action_videos[action_name] = []
            self.refresh_action_items()
            self.restore_checked_actions({action_name})

    def get_checked_actions(self):
        actions = []
        for row in range(self.action_list_widget.count()):
            item = self.action_list_widget.item(row)
            if item.checkState() == Qt.Checked:
                actions.append(self.get_item_action(item))
        return actions

    def restore_checked_actions(self, checked_actions):
        checked_actions = set(checked_actions)
        for row in range(self.action_list_widget.count()):
            item = self.action_list_widget.item(row)
            if self.get_item_action(item) in checked_actions:
                item.setCheckState(Qt.Checked)

    def accept_training(self):
        checked_actions = self.get_checked_actions()
        if len(checked_actions) < 2:
            QMessageBox.information(self, "提示", "联合训练至少需要勾选两个动作。")
            return
        missing = [action for action in checked_actions if not self.action_videos.get(action)]
        if missing:
            QMessageBox.information(self, "提示", f"以下动作还没有导入视频：{', '.join(missing)}")
            return
        self.accept()

    def get_training_request(self):
        checked_actions = set(self.get_checked_actions())
        return {
            action: list(self.action_videos.get(action, []))
            for action in self.action_list
            if action in checked_actions
        }


class CorrectionRuleDialog(QtWidgets.QDialog):
    """子角度纠错条件配置弹窗。"""

    def __init__(self, parent=None, *, rule=None, joint_points=None):
        super().__init__(parent)
        self.setWindowTitle("子角度纠错条件")
        self.resize(460, 300)
        self.rule = dict(rule or {})
        self.joint_points = list(joint_points or self.rule.get('joint_points') or [])

        layout = QtWidgets.QVBoxLayout(self)
        form = QtWidgets.QFormLayout()

        joint_text = " -> ".join(self.joint_points) if self.joint_points else "未选择"
        self.label_joints = QtWidgets.QLabel(joint_text)
        self.label_joints.setWordWrap(True)
        form.addRow("关键点", self.label_joints)

        self.edit_name = QtWidgets.QLineEdit(self.rule.get('name', ''))
        self.edit_name.setPlaceholderText("例如：膝盖角度、背部姿态")
        form.addRow("名称", self.edit_name)

        self.spin_min = QtWidgets.QDoubleSpinBox()
        self.spin_min.setRange(0, 360)
        self.spin_min.setDecimals(1)
        self.spin_min.setSuffix("°")
        self.spin_min.setValue(float(self.rule.get('min_angle', 0) or 0))
        form.addRow("最小角度", self.spin_min)

        self.spin_max = QtWidgets.QDoubleSpinBox()
        self.spin_max.setRange(0, 360)
        self.spin_max.setDecimals(1)
        self.spin_max.setSuffix("°")
        self.spin_max.setValue(float(self.rule.get('max_angle', 180) or 180))
        form.addRow("最大角度", self.spin_max)

        self.edit_prompt = QtWidgets.QTextEdit()
        self.edit_prompt.setMinimumHeight(76)
        self.edit_prompt.setPlaceholderText("例如：膝盖弯曲幅度不够，请继续下蹲")
        self.edit_prompt.setPlainText(self.rule.get('voice_prompt', ''))
        form.addRow("语音提示", self.edit_prompt)

        layout.addLayout(form)

        button_row = QtWidgets.QHBoxLayout()
        button_row.addStretch(1)
        self.btn_ok = QtWidgets.QPushButton("保存")
        self.btn_ok.clicked.connect(self.accept_rule)
        button_row.addWidget(self.btn_ok)
        self.btn_cancel = QtWidgets.QPushButton("取消")
        self.btn_cancel.clicked.connect(self.reject)
        button_row.addWidget(self.btn_cancel)
        layout.addLayout(button_row)

    def accept_rule(self):
        if len(self.joint_points) != 3:
            QMessageBox.information(self, "提示", "子角度条件需要选择3个关键点。")
            return
        if self.spin_min.value() > self.spin_max.value():
            QMessageBox.information(self, "提示", "最小角度不能大于最大角度。")
            return
        if not self.edit_prompt.toPlainText().strip():
            QMessageBox.information(self, "提示", "请填写不达标时的语音提示。")
            return
        self.accept()

    def get_rule(self):
        name = self.edit_name.text().strip()
        if not name:
            name = "子角度纠错"
        return {
            "name": name,
            "joint_points": list(self.joint_points),
            "min_angle": float(self.spin_min.value()),
            "max_angle": float(self.spin_max.value()),
            "voice_prompt": self.edit_prompt.toPlainText().strip(),
            "enabled": True,
        }


class DataExtractionThread(QThread):
    """数据标注后台线程"""
    log_signal = pyqtSignal(str)  # 日志信号
    progress_signal = pyqtSignal(str, int, int, int)  # 进度信号: 视频名, 当前帧, 总帧数, 有效帧数
    finished_signal = pyqtSignal()  # 完成信号
    error_signal = pyqtSignal(str)  # 错误信号

    def __init__(self, video_list, video_action_mapping):
        super().__init__()
        self.video_list = video_list  # [(video_path, action_type), ...]
        self.video_action_mapping = video_action_mapping
        self.is_cancelled = False

    def run(self):
        """在后台线程中运行数据标注"""
        try:
            for video_path, action_type in self.video_list:
                if self.is_cancelled:
                    break

                video_name = os.path.basename(video_path)
                if action_type == "未标注":
                    self.log_signal.emit(f"⚠ 跳过未标注的视频: {video_name}")
                    continue

                self.log_signal.emit(f"📹 正在处理: {video_name} -> {action_type}")
                self.extract_pose_data(video_path, action_type)

            if not self.is_cancelled:
                self.log_signal.emit("🎉 数据标注完成！")
                self.finished_signal.emit()

        except Exception as e:
            self.error_signal.emit(f"数据标注出错: {str(e)}")

    def extract_pose_data(self, video_path, action_type):
        """从视频中提取姿态数据"""
        mp_pose = mp.solutions.pose
        pose_detector = mp_pose.Pose()

        cap = cv2.VideoCapture(video_path)
        if not cap.isOpened():
            self.log_signal.emit(f"无法打开视频文件: {video_path}")
            return

        # 创建输出文件夹
        video_name = os.path.splitext(os.path.basename(video_path))[0]

        # 使用内嵌的统一映射（与训练和识别完全一致）
        def get_folder_name_for_action(chinese_name):
            """内嵌的中文名到文件夹名映射"""
            import json
            import os

            ACTION_MAPPING_FILE = 'action_mapping.json'

            try:
                if os.path.exists(ACTION_MAPPING_FILE):
                    with open(ACTION_MAPPING_FILE, 'r', encoding='utf-8') as f:
                        config = json.load(f)
                        mapping = config.get('action_mapping', [])

                        # 查找对应的文件夹名
                        for item in mapping:
                            if item['chinese_name'] == chinese_name:
                                return item['folder_name']
            except:
                pass

            # 默认映射
            default_mapping = {
                '俯卧撑': 'fuwochen',
                '仰卧起坐': 'yangwoqizuo',
                '引体向上': 'yintixiangshang',
                '深蹲': 'shendunsquat',
                '开合跳': 'kaihetiao'
            }

            return default_mapping.get(chinese_name, chinese_to_pinyin(chinese_name))

        folder_name = get_folder_name_for_action(action_type)

        output_folder = os.path.join('./utils/video', folder_name)
        os.makedirs(output_folder, exist_ok=True)

        frame_count = 0
        processed_frames = 0
        total_frames = int(cap.get(cv2.CAP_PROP_FRAME_COUNT))
        self.log_signal.emit(f"开始提取 {action_type} 动作数据: {video_name} (共{total_frames}帧)")

        while cap.isOpened() and not self.is_cancelled:
            ret, frame = cap.read()
            if not ret:
                break

            rgb_frame = cv2.cvtColor(frame, cv2.COLOR_BGR2RGB)
            results = pose_detector.process(rgb_frame)

            if results.pose_landmarks:
                landmarks = []
                for landmark in results.pose_landmarks.landmark:
                    landmarks.append([landmark.x, landmark.y, landmark.z])
                landmarks = np.array(landmarks)

                output_file = os.path.join(output_folder, f"{video_name}_{frame_count}.npy")
                np.save(output_file, landmarks)
                processed_frames += 1

            frame_count += 1

            # 每处理50帧发送一次进度更新
            if frame_count % 50 == 0:
                self.progress_signal.emit(video_name, frame_count, total_frames, processed_frames)

        cap.release()
        pose_detector.close()

        # 显示完成信息
        success_rate = (processed_frames / frame_count) * 100 if frame_count > 0 else 0
        self.log_signal.emit(f"✓ 提取完成: {os.path.basename(video_path)}")
        self.log_signal.emit(f"  总帧数: {frame_count}, 有效姿态: {processed_frames} ({success_rate:.1f}%)")
        self.log_signal.emit(f"  输出目录: ./utils/video/{folder_name}/")
        self.log_signal.emit("―――――――――――――――――――――――――――――――――――――――")

    def cancel_extraction(self):
        """取消数据标注"""
        self.is_cancelled = True

class ScoreItemDialog(QtWidgets.QDialog):
    """评分项配置对话框"""

    def __init__(self, parent=None, *, joint_points=None, measured_angle=None, data=None):
        super().__init__(parent)
        self.setWindowTitle('评分项配置')
        if data and data.get('joint_points'):
            source_points = data.get('joint_points', [])
        elif joint_points:
            source_points = joint_points
        else:
            source_points = []
        self.joint_points = list(source_points)
        self.measured_angle = measured_angle

        layout = QtWidgets.QVBoxLayout(self)
        form = QtWidgets.QFormLayout()

        default_name = ''
        if data and data.get('name'):
            default_name = data['name']
        elif self.joint_points:
            default_name = '评分项-' + '->'.join(self.joint_points)
        else:
            default_name = '评分项'

        self.line_name = QtWidgets.QLineEdit(default_name)
        form.addRow('名称', self.line_name)

        joints_text = ' -> '.join(self.joint_points) if self.joint_points else '未指定'
        self.label_joints = QtWidgets.QLabel(joints_text)
        form.addRow('关节', self.label_joints)

        self.spin_min = QtWidgets.QSpinBox()
        self.spin_min.setRange(0, 360)
        if data and data.get('min_angle') is not None:
            default_min = float(data.get('min_angle', 60))
        elif measured_angle is not None:
            default_min = float(measured_angle)
        else:
            default_min = 60.0
        self.spin_min.setValue(int(round(default_min)))
        form.addRow('目标最小角度', self.spin_min)

        self.spin_max = QtWidgets.QSpinBox()
        self.spin_max.setRange(0, 360)
        if data and data.get('max_angle') is not None:
            default_max = float(data.get('max_angle', 160))
        elif measured_angle is not None:
            default_max = float(measured_angle)
        else:
            default_max = 160.0
        self.spin_max.setValue(int(round(default_max)))
        form.addRow('目标最大角度', self.spin_max)

        self.spin_weight = QtWidgets.QDoubleSpinBox()
        self.spin_weight.setRange(0.1, 5.0)
        self.spin_weight.setDecimals(2)
        self.spin_weight.setSingleStep(0.1)
        self.spin_weight.setValue(float(data.get('weight', 1.0)) if data else 1.0)
        form.addRow('权重', self.spin_weight)

        layout.addLayout(form)

        if measured_angle is not None:
            info_label = QtWidgets.QLabel(f'当前测量角度约为 {measured_angle:.1f}°')
            layout.addWidget(info_label)

        button_box = QtWidgets.QDialogButtonBox(QtWidgets.QDialogButtonBox.Ok | QtWidgets.QDialogButtonBox.Cancel)
        button_box.accepted.connect(self.accept)
        button_box.rejected.connect(self.reject)
        layout.addWidget(button_box)

    def get_data(self) -> Dict[str, Any]:
        return {
            'name': self.line_name.text().strip() or '评分项',
            'joint_points': list(self.joint_points),
            'min_angle': self.spin_min.value(),
            'max_angle': self.spin_max.value(),
            'weight': float(self.spin_weight.value()),
        }

    def accept(self) -> None:
        if not self.joint_points:
            QtWidgets.QMessageBox.warning(self, '提示', '请先选择关节')
            return
        if self.spin_min.value() > self.spin_max.value():
            QtWidgets.QMessageBox.warning(self, '提示', '目标最小角度不能大于最大角度')
            return
        super().accept()


class CourseActionEditDialog(QtWidgets.QDialog):
    """Edit one course action's training plan fields."""

    PROMPT_FIELDS = [
        ('intro_prompt', '开始前提示语'),
        ('keypoint_prompt', '动作要点提示语'),
        ('safety_prompt', '安全提醒提示语'),
        ('rest_prompt', '组间休息提示语'),
        ('finish_prompt', '完成提示语'),
    ]

    def __init__(self, parent=None, *, action=None):
        super().__init__(parent)
        self.action = dict(action or {})
        self.setWindowTitle("编辑课程动作")
        self.resize(560, 640)

        layout = QtWidgets.QVBoxLayout(self)
        form = QtWidgets.QFormLayout()

        self.label_name = QtWidgets.QLabel(self.action.get('name', '--'))
        form.addRow("动作名称", self.label_name)

        self.spin_target_count = QtWidgets.QSpinBox()
        self.spin_target_count.setRange(1, 999)
        self.spin_target_count.setValue(int(self.action.get('target_count', 20) or 20))
        form.addRow("动作数量", self.spin_target_count)

        self.spin_sets = QtWidgets.QSpinBox()
        self.spin_sets.setRange(1, 99)
        self.spin_sets.setValue(int(self.action.get('sets', 1) or 1))
        form.addRow("动作组数", self.spin_sets)

        self.spin_rest_seconds = QtWidgets.QSpinBox()
        self.spin_rest_seconds.setRange(0, 3600)
        self.spin_rest_seconds.setSuffix(" 秒")
        self.spin_rest_seconds.setValue(int(self.action.get('rest_seconds', 30) or 0))
        form.addRow("组间休息时间", self.spin_rest_seconds)

        self.edit_note = QtWidgets.QTextEdit()
        self.edit_note.setMinimumHeight(70)
        self.edit_note.setPlainText(self.action.get('note', ''))
        form.addRow("备注", self.edit_note)

        layout.addLayout(form)

        prompt_group = QtWidgets.QGroupBox("语音提示")
        prompt_layout = QtWidgets.QFormLayout(prompt_group)
        self.prompt_edits: Dict[str, QtWidgets.QTextEdit] = {}
        for field, label in self.PROMPT_FIELDS:
            editor = QtWidgets.QTextEdit()
            editor.setMinimumHeight(58)
            editor.setPlaceholderText("移动端可读取这段文本并通过 TTS 播放")
            editor.setPlainText(str(self.action.get(field, '') or ''))
            prompt_layout.addRow(label, editor)
            self.prompt_edits[field] = editor
        layout.addWidget(prompt_group)

        button_box = QtWidgets.QDialogButtonBox(QtWidgets.QDialogButtonBox.Ok | QtWidgets.QDialogButtonBox.Cancel)
        button_box.accepted.connect(self.accept)
        button_box.rejected.connect(self.reject)
        layout.addWidget(button_box)

    def get_data(self) -> Dict[str, Any]:
        return {
            'target_count': int(self.spin_target_count.value()),
            'sets': int(self.spin_sets.value()),
            'rest_seconds': int(self.spin_rest_seconds.value()),
            'note': self.edit_note.toPlainText().strip(),
            **{field: editor.toPlainText().strip() for field, editor in self.prompt_edits.items()},
        }


class BaseSpeechWorker(QtCore.QThread):
    error = QtCore.pyqtSignal(str)
    ready = QtCore.pyqtSignal()

    def __init__(self, rate: int = 200, volume: float = 1.0, parent: Optional[QtCore.QObject] = None):
        super().__init__(parent)
        self.rate = rate
        self.volume = volume
        self._queue: "queue.Queue[str]" = queue.Queue()

    def enqueue(self, text: str) -> None:
        if text is not None:
            self._queue.put(text)

    def update_parameters(self, rate: int, volume: float) -> None:
        self.rate = rate
        self.volume = volume

    def shutdown(self) -> None:
        self.requestInterruption()
        self._queue.put(None)


class PyttsxSpeechWorker(BaseSpeechWorker):
    def __init__(self, rate: int = 200, volume: float = 1.0, parent: Optional[QtCore.QObject] = None):
        super().__init__(rate=rate, volume=volume, parent=parent)
        self._engine: Optional[Any] = None

    def run(self):
        if pyttsx3 is None:
            self.error.emit('pyttsx3 is not installed; local speech engine unavailable')
            return
        try:
            self._engine = pyttsx3.init()
            self._engine.setProperty('rate', self.rate)
            self._engine.setProperty('volume', self.volume)
            try:
                voices = self._engine.getProperty('voices')
                preferred = None
                for voice in voices or []:
                    voice_id = getattr(voice, 'id', '') or ''
                    voice_name = getattr(voice, 'name', '') or ''
                    languages = getattr(voice, 'languages', []) or []
                    if any('zh' in str(lang).lower() for lang in languages) or 'zh' in voice_id.lower() or 'chinese' in voice_name.lower():
                        preferred = voice.id
                        break
                if preferred:
                    self._engine.setProperty('voice', preferred)
            except Exception:
                pass
            self.ready.emit()
        except Exception as exc:
            self.error.emit(str(exc))
            return

        while not self.isInterruptionRequested():
            try:
                text = self._queue.get(timeout=0.1)
            except queue.Empty:
                continue
            if text is None:
                break
            try:
                self._engine.say(text)
                self._engine.runAndWait()
            except Exception as exc:
                self.error.emit(str(exc))
        try:
            if self._engine is not None:
                self._engine.stop()
        except Exception:
            pass
        self._engine = None

    def update_parameters(self, rate: int, volume: float) -> None:
        super().update_parameters(rate, volume)
        if self._engine is not None:
            try:
                self._engine.setProperty('rate', self.rate)
                self._engine.setProperty('volume', self.volume)
            except Exception:
                pass


class EdgeSpeechWorker(BaseSpeechWorker):
    def __init__(self, rate: int = 200, volume: float = 1.0, parent: Optional[QtCore.QObject] = None, voice: str = 'zh-CN-XiaoxiaoNeural'):
        super().__init__(rate=rate, volume=volume, parent=parent)
        self.voice = voice
        self._loop: Optional[asyncio.AbstractEventLoop] = None

    def _rate_param(self) -> str:
        delta = int((self.rate - 200) / 2)
        delta = max(-50, min(50, delta))
        return f"{delta:+d}%"

    def _volume_param(self) -> str:
        vol_percent = int((self.volume - 1.0) * 100)
        vol_percent = max(-50, min(50, vol_percent))
        return f"{vol_percent:+d}%"

    async def _synthesize(self, message: str, output_path: str) -> None:
        communicate = edge_tts.Communicate(message, voice=self.voice, rate=self._rate_param(), volume=self._volume_param())
        await communicate.save(output_path)

    def run(self):
        if edge_tts is None or playsound is None:
            missing = []
            if edge_tts is None:
                missing.append('edge-tts')
            if playsound is None:
                missing.append('playsound')
            self.error.emit('Missing dependencies: ' + ', '.join(missing))
            return
        self._loop = asyncio.new_event_loop()
        asyncio.set_event_loop(self._loop)
        self.ready.emit()
        while not self.isInterruptionRequested():
            try:
                text = self._queue.get(timeout=0.1)
            except queue.Empty:
                continue
            if text is None:
                break
            try:
                fd, path = tempfile.mkstemp(suffix='.mp3')
                os.close(fd)
                try:
                    self._loop.run_until_complete(self._synthesize(text, path))
                    playsound(path, block=True)
                finally:
                    try:
                        os.remove(path)
                    except OSError:
                        pass
            except Exception as exc:
                self.error.emit(str(exc))
        if self._loop is not None and not self._loop.is_closed():
            self._loop.close()
        self._loop = None

    def update_parameters(self, rate: int, volume: float) -> None:
        super().update_parameters(rate, volume)


class WidgetResizeFilter(QtCore.QObject):
    """控件调整大小的事件过滤器"""

    def __init__(self, widget, display_name):
        super().__init__(widget)
        self.widget = widget
        self.display_name = display_name
        self.resizing = False
        self.resize_edge = None
        self.start_pos = None
        self.start_geometry = None
        self.edge_margin = 20  # 边缘检测范围（像素），增加到20让用户更容易拖动

    def eventFilter(self, obj, event):
        """事件过滤器"""
        if obj != self.widget:
            return False

        event_type = event.type()

        if event_type == QtCore.QEvent.MouseButtonPress:
            # 改用左键，按住Ctrl键或直接在边缘拖动
            if event.button() == QtCore.Qt.LeftButton:
                pos = event.pos()
                edge = self.get_resize_edge(pos)
                if edge:  # 只有在边缘才响应
                    # print(f"[{self.display_name}] 检测到左键按下在边缘")
                    result = self.handle_mouse_press(event)
                    # if result:
                    #     print(f"[{self.display_name}] 开始调整大小")
                    return result

        elif event_type == QtCore.QEvent.MouseMove:
            if self.resizing:
                return self.handle_mouse_move(event)
            else:
                # 更新鼠标样式
                self.update_cursor(event.pos())
                return False

        elif event_type == QtCore.QEvent.MouseButtonRelease:
            if event.button() == QtCore.Qt.LeftButton and self.resizing:
                # print(f"[{self.display_name}] 释放左键")
                return self.handle_mouse_release(event)

        return False

    def handle_mouse_press(self, event):
        """处理鼠标按下"""
        pos = event.pos()
        edge = self.get_resize_edge(pos)

        # print(f"[{self.display_name}] 鼠标位置: {pos.x()}, {pos.y()}")
        # print(f"[{self.display_name}] 控件尺寸: {self.widget.width()}x{self.widget.height()}")
        # print(f"[{self.display_name}] 检测到边缘: {edge}")

        if edge:
            self.resizing = True
            self.resize_edge = edge
            self.start_pos = event.globalPos()
            self.start_geometry = self.widget.geometry()
            # print(f"[{self.display_name}] ✓ 进入调整模式，边缘={edge}")
            return True

        # print(f"[{self.display_name}] ✗ 未在边缘，无法调整")
        return False

    def handle_mouse_move(self, event):
        """处理鼠标移动"""
        if not self.resizing or not self.start_pos:
            return False

        delta = event.globalPos() - self.start_pos
        new_geometry = QtCore.QRect(self.start_geometry)

        # 根据拖动的边缘调整尺寸
        if 'right' in self.resize_edge:
            new_width = max(100, self.start_geometry.width() + delta.x())
            new_geometry.setWidth(new_width)

        if 'bottom' in self.resize_edge:
            new_height = max(100, self.start_geometry.height() + delta.y())
            new_geometry.setHeight(new_height)

        if 'left' in self.resize_edge:
            new_x = self.start_geometry.x() + delta.x()
            new_width = max(100, self.start_geometry.width() - delta.x())
            new_geometry.setX(new_x)
            new_geometry.setWidth(new_width)

        if 'top' in self.resize_edge:
            new_y = self.start_geometry.y() + delta.y()
            new_height = max(100, self.start_geometry.height() - delta.y())
            new_geometry.setY(new_y)
            new_geometry.setHeight(new_height)

        # 应用新尺寸
        self.widget.setMinimumSize(new_geometry.width(), new_geometry.height())
        self.widget.setMaximumSize(new_geometry.width(), new_geometry.height())

        return True

    def handle_mouse_release(self, event):
        """处理鼠标释放"""
        if self.resizing:
            self.resizing = False
            self.resize_edge = None
            self.start_pos = None
            self.start_geometry = None
            self.widget.setCursor(QtCore.Qt.ArrowCursor)
            # print(f"✓ {self.display_name} 调整完成: {self.widget.width()}x{self.widget.height()}")
            return True
        return False

    def get_resize_edge(self, pos):
        """获取鼠标位置对应的边缘"""
        rect = self.widget.rect()
        margin = self.edge_margin

        edges = []

        if pos.x() <= margin:
            edges.append('left')
        elif pos.x() >= rect.width() - margin:
            edges.append('right')

        if pos.y() <= margin:
            edges.append('top')
        elif pos.y() >= rect.height() - margin:
            edges.append('bottom')

        return '_'.join(edges) if edges else None

    def update_cursor(self, pos):
        """更新鼠标样式"""
        edge = self.get_resize_edge(pos)

        if not edge:
            self.widget.setCursor(QtCore.Qt.ArrowCursor)
        elif edge in ['left', 'right']:
            self.widget.setCursor(QtCore.Qt.SizeHorCursor)
        elif edge in ['top', 'bottom']:
            self.widget.setCursor(QtCore.Qt.SizeVerCursor)
        elif edge in ['left_top', 'right_bottom']:
            self.widget.setCursor(QtCore.Qt.SizeFDiagCursor)
        elif edge in ['right_top', 'left_bottom']:
            self.widget.setCursor(QtCore.Qt.SizeBDiagCursor)


class myWindow(QtWidgets.QWidget,Ui_Form):
    maxAngle = pyqtSignal(int)
    minAngle = pyqtSignal(int)
    minDet = pyqtSignal(float)
    minTra = pyqtSignal(float)
    def __init__(self):
        super().__init__()
        self.setupUi(self)
        self.model_disabled = False
        self.manual_action_override: Optional[str] = None
        self.validation_manual_override: Optional[str] = None
        
        # 初始化原始阈值变量（用于滑块缩放计算）
        self.original_max_threshold = 160  # 默认最大角度
        self.original_min_threshold = 60   # 默认最小角度
        
        self._init_global_settings_ui()
        self.hide_legacy_parameter_group()

        # 延迟加载LSTM禁用状态（确保UI已初始化完成）
        QtCore.QTimer.singleShot(100, self.load_model_disabled_state)

        # 延迟加载控件尺寸设置
        QtCore.QTimer.singleShot(200, self.load_widget_sizes)

        self.validation_thread = None
        self.validation_package = None
        self.validation_selected_folder = None
        self.validation_action_names = {}
        self.validation_angle_manager = None
        self.validation_onnx_session = None
        self.validation_selected_action = AUTO_DETECT_LABEL
        self.validation_max_angle = 160
        self.validation_min_angle = 60
        self.angle_preview_widget = None
        if hasattr(self, 'groupBox_train') and hasattr(self, 'verticalLayout_train'):
            if not hasattr(self, 'btn_export_mobile_package'):
                self.btn_export_mobile_package = QtWidgets.QPushButton('导出移动端包', self.groupBox_train)
                self.btn_export_mobile_package.setObjectName('btn_export_mobile_package')
                self.verticalLayout_train.addWidget(self.btn_export_mobile_package)
                self.btn_export_mobile_package.clicked.connect(self.on_export_mobile_package_clicked)
        self.angle_preview_group = None
        self.angle_layout_rearranged = False
        self.model_paths = {}
        self.current_model_path = None
        self.current_selected_joint_points = []
        self.current_measured_angle = None
        self.pending_correction_rule_mode = False
        self.active_angle_item_type = 'main'
        self.active_correction_rule_index = None
        self.angle_value_buffers: Dict[str, List[float]] = {}
        self.keypoint_panel = None
        self.keypoint_panel_scroll_area = None
        self.last_selection_signature = None
        self.current_score_items: List[Dict[str, Any]] = []
        self.last_score_details: Optional[Dict[str, Any]] = None
        self.evaluation_history: List[Dict[str, Any]] = []
        self.voice_rate = 200
        self.voice_volume = 1.0
        self.speech_backend: Optional[str] = None
        self.speech_worker: Optional[BaseSpeechWorker] = None
        self.speech_ready = False
        self.configuration_summary_labels = {}
        self.last_preview_angle = None
        self.pending_speech_messages: List[str] = []
        self.voice_broadcast_enabled = False
        if hasattr(self, 'checkBox'):
            self.voice_broadcast_enabled = self.checkBox.isChecked()
            self.checkBox.stateChanged.connect(self.on_voice_checkbox_changed)
        self._determine_speech_backend()
        if self.voice_broadcast_enabled:
            self._ensure_speech_worker()
        self.video_thread = None
        self.current_video_path = None  # 记录当前视频路径
        self.minDet_conf = 0.5
        self.minTra_conf = 0.5
        #当前动作类型
        self.current_sports = None
        #信号与槽
        self.btn_local.clicked.connect(self.openFileNameDialog)   #本地
        self.btn_camera.clicked.connect(self.camera) #摄像头
        self.btn_replay.clicked.connect(self.replay) #重播
        self.add_keypoint_panel_button()
        #
        self.spb_maxAngle.valueChanged.connect(self.adjust_Angle)  #角度
        self.spb_minAngle.valueChanged.connect(self.adjust_Angle)
        self.dsb_minDet_conf.valueChanged.connect(self.adjust_conf)  #置信度
        self.dsb_minTra_conf.valueChanged.connect(self.adjust_conf)
        #模型选择
        self.comboBox.currentTextChanged.connect(self.on_model_selection_changed)
        #模式
        self.sports_list = ['俯卧撑','仰卧起坐','引体向上','深蹲']
        # 加载保存的动作库
        self.load_sports_list()
        #
        self.read_weights()

        # 连接训练相关信号
        self.setup_training_ui()
        # 延迟初始化动作库列表
        QtCore.QTimer.singleShot(100, self.delayed_initialize_actions)
        # 训练相关参数
        self.training_params = {
            'batch_size': 32,
            'hidden_size': 64,
            'num_layers': 2,
            'learning_rate': 0.001,
            'num_epochs': 10
        }
        # 训练线程
        self.training_thread = None
        # 数据标注线程
        self.extraction_thread = None
        self.pending_auto_train = False
        self.pending_training_actions: List[str] = []
        # 视频-动作映射记录
        self.video_action_mapping = {}  # {video_path: action_name}

        # 角度评估设置管理器
        from utils.angle_settings_manager import AngleSettingsManager
        self.angle_settings_manager = AngleSettingsManager()
        
        # 课程管理器
        from utils.course_manager import CourseManager, ActionRecorder, CourseExporter
        self.course_manager = CourseManager()
        self.action_recorder = ActionRecorder()
        self.course_exporter = CourseExporter()
        self.current_selected_course = None  # 当前选中的课程

        # 删除角度评估设置Tab页面（暂时不需要）
        if hasattr(self, 'tabWidget'):
            # 找到"角度评估设置"Tab并删除
            for i in range(self.tabWidget.count()):
                if '角度' in self.tabWidget.tabText(i):
                    self.tabWidget.removeTab(i)
                    print(f"已删除Tab页面: {self.tabWidget.tabText(i)}")
                    break

        # 注释掉角度评估设置UI初始化（不再需要UI，但保留管理器用于实时识别）
        # self.setup_angle_settings_ui()
        self.setup_validation_tab()
        
        # 设置课程编辑Tab
        self.setup_course_editor_tab()

        # 重新组织实时识别与评价页面布局
        # 添加简化版本的骨架组件
        self.add_simple_skeleton_widget()

        #语音
        #self.label_14.hide()
        #self.checkBox.hide()

    def hide_legacy_parameter_group(self) -> None:
        """Hide obsolete parameter controls while keeping their values available."""
        try:
            if hasattr(self, 'groupBox_4') and self.groupBox_4 is not None:
                self.groupBox_4.setVisible(False)
        except Exception as exc:
            print(f"隐藏旧参数设置控件失败: {exc}")

    def add_keypoint_panel_button(self) -> None:
        try:
            if hasattr(self, 'btn_keypoint_panel'):
                return
            parent = getattr(self, 'groupBox', self)
            self.btn_keypoint_panel = QtWidgets.QPushButton("人体关键点与角度设置", parent)
            self.btn_keypoint_panel.setMinimumHeight(42)
            self.btn_keypoint_panel.setCursor(QtGui.QCursor(QtCore.Qt.PointingHandCursor))
            self.btn_keypoint_panel.setStyleSheet("""
                QPushButton {
                    background-color: #1976D2;
                    color: white;
                    border: none;
                    border-radius: 5px;
                    padding: 8px;
                    font-size: 15px;
                    font-weight: bold;
                }
                QPushButton:hover { background-color: #1565C0; }
                QPushButton:pressed { background-color: #0D47A1; }
            """)
            self.btn_keypoint_panel.clicked.connect(self.show_keypoint_panel)
            if hasattr(self, 'verticalLayout_4') and self.verticalLayout_4 is not None:
                self.verticalLayout_4.addWidget(self.btn_keypoint_panel)
            elif hasattr(self, 'verticalLayout_5') and self.verticalLayout_5 is not None:
                self.verticalLayout_5.insertWidget(0, self.btn_keypoint_panel)
        except Exception as exc:
            print(f"添加关键点设置按钮失败: {exc}")

    def show_keypoint_panel(self) -> None:
        panel = self.ensure_keypoint_panel_ready()
        if panel is None:
            QMessageBox.information(self, "提示", "人体关键点设置窗口创建失败，请查看运行日志。")
            return
        panel.show()
        try:
            panel.setWindowState(panel.windowState() & ~QtCore.Qt.WindowMinimized)
            panel.raise_()
            panel.activateWindow()
        except Exception:
            pass

    def is_qt_object_deleted(self, obj) -> bool:
        if obj is None:
            return True
        if sip is not None:
            try:
                return bool(sip.isdeleted(obj))
            except Exception:
                return True
        try:
            obj.objectName()
            return False
        except RuntimeError:
            return True

    def reset_keypoint_panel(self) -> None:
        panel = getattr(self, 'keypoint_panel', None)
        if panel is not None and not self.is_qt_object_deleted(panel):
            try:
                panel.close()
                panel.deleteLater()
            except Exception:
                pass
        self.keypoint_panel = None
        self.keypoint_panel_scroll_area = None

    def ensure_keypoint_panel_ready(self):
        panel = getattr(self, 'keypoint_panel', None)
        if panel is not None and self.is_qt_object_deleted(panel):
            self.keypoint_panel = None
            panel = None
        if panel is not None and self.is_keypoint_panel_content_ready():
            return panel

        if panel is not None:
            write_log("人体关键点设置窗口内容不可用，准备重建", "WARN")
            self.reset_keypoint_panel()

        try:
            self.create_keypoint_panel_from_scroll_area()
        except Exception as exc:
            write_exception("从现有滚动区创建人体关键点窗口失败", exc)

        panel = getattr(self, 'keypoint_panel', None)
        if panel is not None and self.is_keypoint_panel_content_ready():
            return panel

        write_log("人体关键点设置窗口尚未初始化，尝试重新创建", "WARN")
        self.reset_keypoint_panel()
        try:
            self.add_simple_skeleton_widget()
        except Exception as exc:
            write_exception("重新创建人体关键点设置窗口失败", exc)
            QMessageBox.warning(self, "提示", f"人体关键点设置窗口创建失败：{exc}")
            return None

        panel = getattr(self, 'keypoint_panel', None)
        if panel is not None and self.is_keypoint_panel_content_ready():
            return panel

        write_log("人体关键点设置窗口重建后仍不可用", "ERROR")
        return None

    def is_keypoint_panel_content_ready(self) -> bool:
        scroll_area = getattr(self, 'keypoint_panel_scroll_area', None)
        if self.is_qt_object_deleted(scroll_area):
            return False
        try:
            return bool(scroll_area is not None and scroll_area.widget() is not None)
        except RuntimeError:
            return False

    def create_keypoint_panel_from_scroll_area(self) -> None:
        scroll_area = getattr(self, 'keypoint_panel_scroll_area', None)
        if self.is_qt_object_deleted(scroll_area):
            self.keypoint_panel_scroll_area = None
            return
        if scroll_area is None or scroll_area.widget() is None:
            return
        panel = getattr(self, 'keypoint_panel', None)
        if panel is not None and self.is_qt_object_deleted(panel):
            self.keypoint_panel = None
            panel = None
        if panel is not None:
            return
        parent_widget = scroll_area.parentWidget()
        if parent_widget is not None and parent_widget.layout() is not None:
            parent_widget.layout().removeWidget(scroll_area)
        scroll_area.setParent(None)
        self.keypoint_panel = QtWidgets.QDialog(self)
        self.keypoint_panel.setWindowTitle("人体关键点与角度设置")
        self.keypoint_panel.setWindowFlags(
            self.keypoint_panel.windowFlags()
            | QtCore.Qt.Tool
            | QtCore.Qt.WindowMinMaxButtonsHint
        )
        panel_layout = QtWidgets.QVBoxLayout(self.keypoint_panel)
        panel_layout.setContentsMargins(6, 6, 6, 6)
        panel_layout.addWidget(scroll_area)
        self.keypoint_panel.resize(700, 880)
        self.keypoint_panel.hide()
        write_log("人体关键点设置窗口已创建")

    def _init_global_settings_ui(self) -> None:
        try:
            layout = getattr(self, "horizontalLayout_3", None)
            container = getattr(self, "widget_2", None)
            if layout is None or container is None:
                return
            if hasattr(self, "btn_global_settings"):
                return
            self.btn_global_settings = QtWidgets.QPushButton(SETTINGS_LABEL, container)
            self.btn_global_settings.setObjectName("btn_global_settings")
            self.btn_global_settings.setCursor(QtGui.QCursor(QtCore.Qt.PointingHandCursor))
            self.settings_menu = QMenu(self)
            self.action_toggle_model = self.settings_menu.addAction(MODEL_DISABLE_MENU_LABEL)
            self.action_toggle_model.setCheckable(True)
            self.action_toggle_model.toggled.connect(self.on_model_disable_toggled)

            # 添加控件设置选项
            self.action_widget_settings = self.settings_menu.addAction("📐 控件设置")
            self.action_widget_settings.setCheckable(True)
            self.action_widget_settings.toggled.connect(self.on_widget_settings_toggled)

            self.btn_global_settings.clicked.connect(self.show_settings_menu)
            self.label_model_disabled_flag = QtWidgets.QLabel("", container)
            self.label_model_disabled_flag.setObjectName("label_model_disabled_flag")
            bold_font = self.label_model_disabled_flag.font()
            bold_font.setBold(True)
            self.label_model_disabled_flag.setFont(bold_font)
            self.label_model_disabled_flag.setStyleSheet("color: #d32f2f;")
            self.label_model_disabled_flag.setVisible(False)
            layout.addWidget(self.btn_global_settings)
            layout.addWidget(self.label_model_disabled_flag)
            self.update_model_disabled_indicator()
        except Exception as exc:
            print(f"初始化设置菜单失败: {exc}")

    def show_settings_menu(self) -> None:
        if not hasattr(self, "settings_menu") or not hasattr(self, "btn_global_settings"):
            return
        point = self.btn_global_settings.mapToGlobal(QtCore.QPoint(0, self.btn_global_settings.height()))
        self.settings_menu.exec_(point)

    def on_model_disable_toggled(self, checked: bool) -> None:
        self.model_disabled = bool(checked)
        self.manual_action_override = None
        self.validation_manual_override = None

        # 保存模型禁用状态
        self.save_model_disabled_state()

        # 注意：不禁用训练页面，因为用户可能需要添加动作和管理数据
        # 只禁用与LSTM模型直接相关的功能
        # 启用/禁用模型选择（但允许用户添加动作数据）
        if hasattr(self, 'comboBox'):
            try:
                self.comboBox.setEnabled(not self.model_disabled)
            except Exception:
                pass
        if hasattr(self, 'comboBox_action_select'):
            try:
                if self.model_disabled:
                    self.comboBox_action_select.setCurrentIndex(-1)
                elif self.comboBox_action_select.count() > 0:
                    self.comboBox_action_select.setCurrentIndex(0)
            except Exception:
                pass
        self.update_model_disabled_indicator()
        self.update_validation_auto_mode_state()
        self.apply_manual_action_to_threads()

    def on_widget_settings_toggled(self, checked: bool) -> None:
        """切换控件设置模式"""
        try:
            if checked:
                # 进入控件设置模式
                self.enable_widget_resize_mode()
                print("✓ 已进入控件设置模式，可以调整控件大小")
            else:
                # 退出控件设置模式并保存
                self.disable_widget_resize_mode()
                self.save_widget_sizes()
                print("✓ 已保存控件设置并退出编辑模式")
        except Exception as e:
            print(f"切换控件设置模式失败: {e}")
            import traceback
            traceback.print_exc()

    def enable_widget_resize_mode(self):
        """启用控件调整模式"""
        try:
            # 存储原始样式
            if not hasattr(self, 'original_widget_styles'):
                self.original_widget_styles = {}

            # 主要可调整的控件列表
            resizable_widgets = []

            # 添加主显示区域
            if hasattr(self, 'label_show'):
                resizable_widgets.append(('label_show', self.label_show, '视频显示区域'))

            # 添加右侧控制面板
            if hasattr(self, 'groupBox'):
                resizable_widgets.append(('groupBox', self.groupBox, '控制面板'))

            # 添加评价结果表格
            if hasattr(self, 'groupBox_3'):
                resizable_widgets.append(('groupBox_3', self.groupBox_3, '评价结果'))

            # 为每个控件添加可调整边框
            for name, widget, display_name in resizable_widgets:
                if widget is not None:
                    # 保存原始样式
                    self.original_widget_styles[name] = widget.styleSheet()

                    # 添加高亮边框
                    current_style = widget.styleSheet()
                    new_style = current_style + "\nborder: 3px dashed #ff9800; background-color: rgba(255, 152, 0, 30);"
                    widget.setStyleSheet(new_style)

                    # 设置工具提示
                    widget.setToolTip(f"🔧 {display_name}\n右键拖动边角调整大小")

                    # 启用鼠标追踪
                    widget.setMouseTracking(True)

                    # 安装事件过滤器实现拖动调整
                    if not hasattr(widget, '_resize_filter'):
                        resize_filter = WidgetResizeFilter(widget, display_name)
                        widget.installEventFilter(resize_filter)
                        widget._resize_filter = resize_filter
                        print(f"✓ 已为 {display_name} 安装调整过滤器")

            # 显示提示信息
            if hasattr(self, 'plainTextEdit'):
                self.plainTextEdit.appendPlainText("\n" + "="*50)
                self.plainTextEdit.appendPlainText("📐 控件设置模式已激活")
                self.plainTextEdit.appendPlainText("")
                self.plainTextEdit.appendPlainText("使用方法：")
                self.plainTextEdit.appendPlainText("• 带橙色虚线边框的控件可以调整大小")
                self.plainTextEdit.appendPlainText("• 将鼠标移动到控件的边缘（20像素范围内）")
                self.plainTextEdit.appendPlainText("• 鼠标会变成调整大小的样式 ↔ ↕")
                self.plainTextEdit.appendPlainText("• 右键按住并拖动即可调整大小")
                self.plainTextEdit.appendPlainText("• 再次点击'控件设置'保存更改")
                self.plainTextEdit.appendPlainText("")
                self.plainTextEdit.appendPlainText("💡 提示：控件四周边缘都可以拖动调整")
                self.plainTextEdit.appendPlainText("="*50 + "\n")

        except Exception as e:
            print(f"启用控件调整模式失败: {e}")
            import traceback
            traceback.print_exc()

    def disable_widget_resize_mode(self):
        """禁用控件调整模式"""
        try:
            if not hasattr(self, 'original_widget_styles'):
                return

            # 恢复所有控件的原始样式
            widget_map = {
                'label_show': getattr(self, 'label_show', None),
                'groupBox': getattr(self, 'groupBox', None),
                'groupBox_3': getattr(self, 'groupBox_3', None)
            }

            for name, widget in widget_map.items():
                if widget is not None and name in self.original_widget_styles:
                    widget.setStyleSheet(self.original_widget_styles[name])
                    widget.setToolTip("")

                    # 移除事件过滤器
                    if hasattr(widget, '_resize_filter'):
                        widget.removeEventFilter(widget._resize_filter)
                        delattr(widget, '_resize_filter')

            # 清除样式缓存
            self.original_widget_styles.clear()

            # 显示提示信息
            if hasattr(self, 'plainTextEdit'):
                self.plainTextEdit.appendPlainText("✓ 控件设置已保存")

        except Exception as e:
            print(f"禁用控件调整模式失败: {e}")
            import traceback
            traceback.print_exc()

    def save_widget_sizes(self):
        """保存控件尺寸到配置文件"""
        try:
            import json
            import os

            config_path = os.path.join(os.path.dirname(__file__), "widget_sizes.json")

            sizes = {}

            # 保存主显示区域尺寸
            if hasattr(self, 'label_show') and self.label_show is not None:
                sizes['label_show'] = {
                    'width': self.label_show.width(),
                    'height': self.label_show.height()
                }

            # 保存控制面板宽度
            if hasattr(self, 'groupBox') and self.groupBox is not None:
                sizes['groupBox'] = {
                    'width': self.groupBox.width(),
                    'height': self.groupBox.height()
                }

            # 保存评价结果表格高度
            if hasattr(self, 'groupBox_3') and self.groupBox_3 is not None:
                sizes['groupBox_3'] = {
                    'width': self.groupBox_3.width(),
                    'height': self.groupBox_3.height()
                }

            with open(config_path, 'w', encoding='utf-8') as f:
                json.dump(sizes, f, indent=2)

            print(f"✓ 控件尺寸已保存到: {config_path}")

        except Exception as e:
            print(f"保存控件尺寸失败: {e}")
            import traceback
            traceback.print_exc()

    def load_widget_sizes(self):
        """从配置文件加载控件尺寸"""
        try:
            import json
            import os

            config_path = os.path.join(os.path.dirname(__file__), "widget_sizes.json")

            if not os.path.exists(config_path):
                return

            with open(config_path, 'r', encoding='utf-8') as f:
                sizes = json.load(f)

            # 应用保存的尺寸
            if 'label_show' in sizes and hasattr(self, 'label_show'):
                size = sizes['label_show']
                self.label_show.setMinimumSize(size['width'], size['height'])
                self.label_show.setMaximumSize(size['width'], size['height'])
                print(f"✓ 已加载视频显示区域尺寸: {size['width']}x{size['height']}")

            if 'groupBox' in sizes and hasattr(self, 'groupBox'):
                size = sizes['groupBox']
                self.groupBox.setMinimumWidth(size['width'])
                print(f"✓ 已加载控制面板宽度: {size['width']}")

            if 'groupBox_3' in sizes and hasattr(self, 'groupBox_3'):
                size = sizes['groupBox_3']
                self.groupBox_3.setMinimumHeight(size['height'])
                print(f"✓ 已加载评价结果表格高度: {size['height']}")

        except Exception as e:
            print(f"加载控件尺寸失败: {e}")

    def update_model_disabled_indicator(self) -> None:
        label = getattr(self, 'label_model_disabled_flag', None)
        if label is None:
            return
        if self.model_disabled:
            label.setText(MODEL_DISABLED_TAG)
            label.setVisible(True)
        else:
            label.clear()
            label.setVisible(False)

    def update_validation_auto_mode_state(self) -> None:
        combo = getattr(self, 'combo_validation_action', None)
        if combo is None or combo.count() == 0:
            return
        target_text = AUTO_DETECT_LABEL
        index = combo.findText(target_text)
        if index < 0:
            return
        role = QtCore.Qt.UserRole - 1
        enabled_flag = QtCore.Qt.ItemIsEnabled
        if self.model_disabled:
            combo.setItemData(index, 0, role)
            if combo.currentIndex() == index:
                combo.setCurrentIndex(-1)
                self.validation_selected_action = AUTO_DETECT_LABEL
        else:
            combo.setItemData(index, enabled_flag, role)
            if combo.currentIndex() == -1:
                combo.setCurrentIndex(index)
                self.validation_selected_action = AUTO_DETECT_LABEL

    def get_manual_action_selection(self) -> Optional[str]:
        if not self.model_disabled:
            return None
        if self.manual_action_override:
            return self.manual_action_override
        return None

    def get_validation_manual_action(self) -> Optional[str]:
        if not self.model_disabled:
            return None
        if self.validation_manual_override:
            return self.validation_manual_override
        if getattr(self, 'validation_selected_action', AUTO_DETECT_LABEL) != AUTO_DETECT_LABEL:
            return self.validation_selected_action
        combo = getattr(self, 'combo_validation_action', None)
        if combo is not None:
            text = combo.currentText()
            if text and text != AUTO_DETECT_LABEL:
                return text
        return None

    def _prompt_action_choice(self, title: str, prompt: str, candidates: List[str], current: Optional[str] = None) -> Optional[str]:
        items = [c for c in candidates if c]
        if not items:
            QMessageBox.warning(self, '提示', '没有可用的动作，请先在角度设置页添加。')
            return None
        index = 0
        if current and current in items:
            index = items.index(current)
        action, ok = QInputDialog.getItem(self, title, prompt, items, index, False)
        if ok and action:
            return action
        return None

    def _apply_manual_action_selection(self, action: str) -> None:
        self.manual_action_override = action
        self.current_sports = action
        if hasattr(self, 'comboBox_action_select') and self.comboBox_action_select is not None:
            try:
                idx = self.comboBox_action_select.findText(action)
                if idx >= 0:
                    self.comboBox_action_select.blockSignals(True)
                    self.comboBox_action_select.setCurrentIndex(idx)
                    self.comboBox_action_select.blockSignals(False)
            except Exception:
                pass

    def _apply_validation_action_selection(self, action: str) -> None:
        self.validation_manual_override = action
        self.validation_selected_action = action
        combo = getattr(self, 'combo_validation_action', None)
        if combo is not None:
            try:
                idx = combo.findText(action)
                if idx >= 0:
                    combo.blockSignals(True)
                    combo.setCurrentIndex(idx)
                    combo.blockSignals(False)
            except Exception:
                pass
        self.update_validation_threshold_fields(action)

    def apply_manual_action_to_threads(self) -> None:
        live_action = self.get_manual_action_selection() if self.model_disabled else None
        validation_action = self.get_validation_manual_action() if self.model_disabled else None
        self.manual_action_override = live_action
        if live_action:
            self.current_sports = live_action
        if getattr(self, 'video_thread', None):
            try:
                if hasattr(self.video_thread, 'set_model_disabled'):
                    self.video_thread.set_model_disabled(self.model_disabled)
                if hasattr(self.video_thread, 'set_manual_action'):
                    self.video_thread.set_manual_action(live_action)
            except Exception:
                pass
        if getattr(self, 'validation_thread', None):
            try:
                if hasattr(self.validation_thread, 'set_model_disabled'):
                    self.validation_thread.set_model_disabled(self.model_disabled)
                if hasattr(self.validation_thread, 'set_manual_action'):
                    self.validation_thread.set_manual_action(validation_action)
            except Exception:
                pass
        if validation_action:
            self.validation_manual_override = validation_action

    def _determine_speech_backend(self) -> Optional[str]:
        if getattr(self, 'speech_backend', None) == 'edge' and (edge_tts is None or playsound is None):
            self.speech_backend = None
        if getattr(self, 'speech_backend', None) == 'pyttsx' and pyttsx3 is None:
            self.speech_backend = None
        if getattr(self, 'speech_backend', None):
            return self.speech_backend
        if edge_tts is not None and playsound is not None:
            self.speech_backend = 'edge'
        elif pyttsx3 is not None:
            self.speech_backend = 'pyttsx'
        else:
            self.speech_backend = None
        return self.speech_backend

    def _ensure_speech_worker(self) -> bool:
        backend = self._determine_speech_backend()
        if backend is None:
            if hasattr(self, 'plainTextEdit'):
                self.plainTextEdit.appendPlainText('No speech backend available. Install edge-tts + playsound or pyttsx3.')
            return False

        if self.speech_worker and self.speech_worker.isRunning():
            if self.speech_ready:
                self.speech_worker.update_parameters(self.voice_rate, self.voice_volume)
                return True
            return False

        self._stop_speech_worker()
        try:
            self.speech_ready = False
            if backend == 'edge':
                self.speech_worker = EdgeSpeechWorker(rate=self.voice_rate, volume=self.voice_volume)
            else:
                self.speech_worker = PyttsxSpeechWorker(rate=self.voice_rate, volume=self.voice_volume)
            self.speech_worker.ready.connect(self.on_speech_worker_ready)
            self.speech_worker.error.connect(self.on_speech_worker_error)
            self.speech_worker.start()
            return True
        except Exception as exc:
            self.on_speech_worker_error(str(exc))
            return False

    def _stop_speech_worker(self) -> None:
        if self.speech_worker:
            try:
                self.speech_worker.error.disconnect(self.on_speech_worker_error)
            except Exception:
                pass
            try:
                self.speech_worker.ready.disconnect(self.on_speech_worker_ready)
            except Exception:
                pass
            try:
                self.speech_worker.shutdown()
                self.speech_worker.wait(2000)
            except Exception:
                pass
            self.speech_worker = None
        self.speech_ready = False

    def on_speech_worker_ready(self) -> None:
        self.speech_ready = True
        if self.speech_worker:
            while self.pending_speech_messages:
                self.speech_worker.enqueue(self.pending_speech_messages.pop(0))

    def on_speech_worker_error(self, message: str) -> None:
        if hasattr(self, 'plainTextEdit') and message:
            self.plainTextEdit.appendPlainText(f"Speech error: {message}")
        try:
            winsound.MessageBeep()
        except Exception:
            pass
        self._stop_speech_worker()
        if getattr(self, 'speech_backend', None) == 'edge' and pyttsx3 is not None:
            self.speech_backend = 'pyttsx'
            if self.voice_broadcast_enabled:
                self._ensure_speech_worker()


    '''--------------------------------------------------------------------'''
    def speak_realtime(self, text, force=False):
        if not text:
            return
        if not force and not getattr(self, 'voice_broadcast_enabled', False):
            return
        message = str(text)
        if not self._ensure_speech_worker():
            if len(self.pending_speech_messages) < 5:
                self.pending_speech_messages.append(message)
            return
        if not self.speech_ready:
            if len(self.pending_speech_messages) < 5:
                self.pending_speech_messages.append(message)
            return
        try:
            self.speech_worker.enqueue(message)
            if hasattr(self, 'plainTextEdit'):
                self.plainTextEdit.appendPlainText(f"Speech: {message}")
        except Exception as e:
            buffered = [message] + list(self.pending_speech_messages)
            self.pending_speech_messages = buffered[:5]
            self.on_speech_worker_error(str(e))


    def on_voice_checkbox_changed(self, state):
        self.voice_broadcast_enabled = (state == Qt.Checked)
        if self.voice_broadcast_enabled:
            self._determine_speech_backend()
            self._ensure_speech_worker()
        else:
            self._stop_speech_worker()




    def on_video_count_signal(self, count):
        try:
            if hasattr(self, 'lineEdit_count'):
                self.lineEdit_count.setText(f'第{count}个')
            self.update_angle_evaluation_display(None, None, None, count)
            is_voice_enabled = getattr(self, 'voice_broadcast_enabled', False)
            if hasattr(self, 'checkBox'):
                current_state = self.checkBox.isChecked()
                if current_state != self.voice_broadcast_enabled:
                    self.voice_broadcast_enabled = current_state
                is_voice_enabled = current_state
            if is_voice_enabled:
                if hasattr(self, 'plainTextEdit'):
                    self.plainTextEdit.appendPlainText(f'Speech trigger: #{count}')
                self.speak_realtime(str(count))
        except Exception as e:
            print(f"处理计数信号失败: {e}")
            if hasattr(self, 'plainTextEdit'):
                self.plainTextEdit.appendPlainText(f"处理计数信号失败: {e}")

    def setup_training_ui(self):
        """Setup training related UI connections"""
        # 连接训练相关按钮（如果存在）
        try:
            # 查找训练相关的UI组件
            self.simplify_training_page_for_one_click()
            if hasattr(self, 'btn_extract_data'):
                self.btn_extract_data.setVisible(False)
            if hasattr(self, 'btn_train_model'):
                self.btn_train_model.clicked.connect(self.on_train_model_clicked)
                self.btn_train_model.setText("一键训练模型")
                self.btn_train_model.setMinimumHeight(42)
            # 训练参数变化信号
            if hasattr(self, 'spb_batch_size'):
                self.spb_batch_size.valueChanged.connect(self.update_training_params)
            if hasattr(self, 'spb_hidden_size'):
                self.spb_hidden_size.valueChanged.connect(self.update_training_params)
            if hasattr(self, 'spb_num_layers'):
                self.spb_num_layers.valueChanged.connect(self.update_training_params)
            if hasattr(self, 'dsb_learning_rate'):
                self.dsb_learning_rate.valueChanged.connect(self.update_training_params)
            if hasattr(self, 'spb_num_epochs'):
                self.spb_num_epochs.valueChanged.connect(self.update_training_params)
            # 视频列表管理信号连接
            if hasattr(self, 'btn_add_videos'):
                self.btn_add_videos.setVisible(False)
            if hasattr(self, 'listWidget_videos'):
                self.listWidget_videos.itemDoubleClicked.connect(self.on_video_double_clicked)
                self.listWidget_videos.setContextMenuPolicy(Qt.CustomContextMenu)
                self.listWidget_videos.customContextMenuRequested.connect(self.show_video_context_menu)
            # 动作库管理信号连接
            if hasattr(self, 'listWidget_actions'):
                self.listWidget_actions.setContextMenuPolicy(Qt.CustomContextMenu)
                self.listWidget_actions.customContextMenuRequested.connect(self.show_actions_context_menu)
        except Exception as e:
            print(f"UI连接错误: {e}")

    def simplify_training_page_for_one_click(self):
        """Keep the training page focused on the one-click workflow."""
        widgets_to_hide = [
            'label_batch_size',
            'spb_batch_size',
            'label_hidden_size',
            'spb_hidden_size',
            'label_num_layers',
            'spb_num_layers',
            'label_learning_rate',
            'dsb_learning_rate',
            'label_num_epochs',
            'spb_num_epochs',
            'btn_extract_data',
            'btn_add_videos',
            'groupBox_actions',
            'groupBox_videos',
        ]
        for name in widgets_to_hide:
            widget = getattr(self, name, None)
            if widget is not None:
                widget.setVisible(False)
        if hasattr(self, 'groupBox_train') and self.groupBox_train is not None:
            self.groupBox_train.setTitle("模型训练")

    def setup_angle_settings_ui(self):
        """角度评估设置UI（已删除，保留空方法避免报错）"""
        pass

    def initialize_angle_settings_ui(self):
        """初始化角度评估设置界面（已删除）"""
        pass

    def setup_configuration_summary_group(self):
        """设置配置摘要组（已删除）"""
        pass

    def setup_score_items_group(self):
        """设置评分项组（已删除）"""
        pass

    def refresh_score_items_table(self):
        """刷新评分项表格（已删除）"""
        pass

    def on_score_item_selection_changed(self):
        """评分项选择变化（已删除）"""
        pass

    def on_add_score_item_clicked(self):
        """添加评分项（已删除）"""
        pass

    def on_edit_score_item_clicked(self):
        """编辑评分项（已删除）"""
        pass

    def on_remove_score_item_clicked(self):
        """删除评分项（已删除）"""
        pass

    def on_score_item_requested(self, payload: Dict[str, Any]):
        """评分项请求（已删除）"""
        pass

    def on_angle_analysis_applied(self, max_angle: float, min_angle: float, cycles: int):
        """处理角度分析结果应用（已删除，此功能在Tab页面中）"""
        pass

    def open_score_item_dialog(self, defaults: Optional[Dict[str, Any]] = None) -> Optional[Dict[str, Any]]:
        """打开评分项对话框（已删除）"""
        return None

    def update_configuration_summary(self, action_name: Optional[str] = None, live_angle: Optional[float] = None) -> None:
        """更新配置摘要（已删除）"""
        pass

    def setup_angle_evaluation_connections(self):
        """设置角度评估连接（已删除）"""
        pass

    def on_angle_selection_state_changed(self, joint_names, angle, ready):
        """骨架选点状态变化（已删除，此功能在Tab页面中）"""
        pass

    def on_angle_apply_requested(self, joint_names, angle):
        """应用选点配置到当前动作（已删除）"""
        pass

    def on_angle_action_changed(self, action_name):
        """当角度评估页面的动作选择改变时（已删除）"""
        pass

    def load_action_angle_settings(self, action_name):
        """加载指定动作的角度设置（已删除，但保留方法避免报错）"""
        pass

    def save_angle_settings(self):
        """保存当前的角度设置（已删除）"""
        pass

    def reset_angle_settings(self):
        """重置当前动作的角度设置为默认值（已删除）"""
        pass

    def load_angle_settings(self):
        """从文件加载角度设置（已删除）"""
        pass

    def update_angle_preview(self):
        """更新角度预览（已删除）"""
        pass

    def clear_evaluation_results(self):
        """清空评估结果（已删除）"""
        pass

    def update_angle_evaluation_display(self, action_name=None, angle=None, stage=None, count=None):
        """更新角度评估显示页面的实时数据（已删除）"""
        pass

    def add_evaluation_result(self, count, action_name, max_angle, min_angle, score):
        """向评估结果表格添加一条记录（已删除）"""
        pass

    def add_evaluation_to_table(self, evaluation_data):
        """添加评估结果到表格（已删除）"""
        pass

    def initialize_angle_settings_ui(self):
        """初始化角度评估设置界面（已删除）"""
        pass

    def setup_configuration_summary_group(self):
        """设置配置摘要组（已删除）"""
        pass

    def setup_score_items_group(self):
        """设置评分项组（已删除）"""
        pass

    def refresh_score_items_table(self):
        """刷新评分项表格（已删除）"""
        pass

    def on_score_item_selection_changed(self):
        """评分项选择变化（已删除）"""
        pass

    def on_add_score_item_clicked(self):
        """添加评分项（已删除）"""
        pass

    def on_edit_score_item_clicked(self):
        """编辑评分项（已删除）"""
        pass

    def on_remove_score_item_clicked(self):
        """删除评分项（已删除）"""
        pass

    def on_score_item_requested(self, payload: Dict[str, Any]):
        """评分项请求（已删除）"""
        pass


    def on_angle_analysis_applied(self, max_angle: float, min_angle: float, cycles: int):
        """处理角度分析结果应用"""
        try:
            # 获取当前选择的动作
            current_action = None
            if hasattr(self, 'comboBox_action_select'):
                current_action = self.comboBox_action_select.currentText()

            if not current_action:
                self.showMessage("请先选择一个动作")
                return

            # 应用分析结果
            if hasattr(self, 'spb_max_angle_setting'):
                self.spb_max_angle_setting.setValue(max_angle)
            if hasattr(self, 'spb_min_angle_setting'):
                self.spb_min_angle_setting.setValue(min_angle)

            # 保存到角度设置管理器
            if hasattr(self, 'angle_settings_manager'):
                settings = self.angle_settings_manager.get_action_settings(current_action)
                if settings:
                    settings['max_angle'] = max_angle
                    settings['min_angle'] = min_angle
                    self.angle_settings_manager.save_settings()

            # 显示成功消息
            self.showMessage(f"已应用分析结果到 '{current_action}': 最大{max_angle:.1f}°, 最小{min_angle:.1f}° ({cycles}个循环)")

            # 重新加载设置
            self.load_action_angle_settings(current_action)

            print(f"角度分析结果已应用: 动作={current_action}, 最大角度={max_angle:.1f}°, 最小角度={min_angle:.1f}°, 循环={cycles}次")

        except Exception as e:
            print(f"应用角度分析结果失败: {e}")
            self.showMessage(f"应用角度分析结果失败: {str(e)}")

    def open_score_item_dialog(self, defaults: Optional[Dict[str, Any]] = None) -> Optional[Dict[str, Any]]:
        defaults = defaults or {}
        joint_points = defaults.get('joint_points') or getattr(self, 'current_selected_joint_points', [])
        measured_angle = defaults.get('angle', getattr(self, 'current_measured_angle', None))
        existing = defaults.get('data')
        dialog = ScoreItemDialog(self, joint_points=joint_points, measured_angle=measured_angle, data=existing)
        if dialog.exec_() == QtWidgets.QDialog.Accepted:
            return dialog.get_data()
        return None

    def update_configuration_summary(self, action_name: Optional[str] = None, live_angle: Optional[float] = None) -> None:
        try:
            if not hasattr(self, 'configuration_summary_labels'):
                return
            if action_name is None:
                if hasattr(self, 'comboBox_action_select') and self.comboBox_action_select.currentText():
                    action_name = self.comboBox_action_select.currentText()
                else:
                    action_name = self.current_sports or ''
            labels = self.configuration_summary_labels
            action_display = action_name or '未选择'
            if 'action' in labels:
                labels['action'].setText(action_display)
            settings = self.angle_settings_manager.get_action_settings(action_display) if action_display else {}
            joints = settings.get('joint_points') if isinstance(settings, dict) else None
            if 'joints' in labels:
                labels['joints'].setText(' -> '.join(joints) if joints else '未设置')
            min_angle = settings.get('min_angle') if isinstance(settings, dict) else None
            max_angle = settings.get('max_angle') if isinstance(settings, dict) else None
            if 'angle_range' in labels:
                if min_angle is not None and max_angle is not None:
                    labels['angle_range'].setText('最小 {:.1f}° / 最大 {:.1f}°'.format(float(min_angle), float(max_angle)))
                else:
                    labels['angle_range'].setText('未设置')
            if live_angle is not None:
                self.last_preview_angle = float(live_angle)
            angle_value = getattr(self, "last_preview_angle", None)
            if 'live_angle' in labels:
                labels['live_angle'].setText('{:.1f}°'.format(angle_value) if angle_value is not None else '—')
            score_items = settings.get('score_items', []) if isinstance(settings, dict) else []
            if 'score_items' in labels:
                labels['score_items'].setText('{} 项'.format(len(score_items)) if score_items else '未添加')
            configured = bool(joints and min_angle is not None and max_angle is not None)
            if configured:
                self.label_summary_status.setText('已配置')
                self.label_summary_status.setStyleSheet('color: #2e7d32; font-weight: 600;')
            else:
                self.label_summary_status.setText('未完成')
                self.label_summary_status.setStyleSheet('color: #c62828; font-weight: 600;')
        except Exception as exc:
            print('更新配置摘要失败: {}'.format(exc))

    def setup_angle_evaluation_connections(self):
        """设置与角度评估相关的连接"""
        # 这些连接将在视频线程启动时建立
        pass

    def on_angle_selection_state_changed(self, joint_names, angle, ready):
        """骨架选点状态变化"""
        if ready and joint_names:
            self.current_selected_joint_points = joint_names
            self.current_measured_angle = angle
            signature = (tuple(joint_names), round(angle, 1))
            if getattr(self, "last_selection_signature", None) != signature:
                self.last_selection_signature = signature
                if hasattr(self, "plainTextEdit"):
                    joints_text = ' -> '.join(joint_names)
                    self.plainTextEdit.appendPlainText(f"选中了：{joints_text}，角度约 {angle:.1f}°")
            self.update_configuration_summary(live_angle=angle)
        else:
            self.current_measured_angle = None
            self.last_selection_signature = None
            self.last_preview_angle = None
            self.update_configuration_summary()


    def on_angle_apply_requested(self, joint_names, angle):
        """应用选点配置到当前动作"""
        if not joint_names:
            return
        action_name = None
        if hasattr(self, 'comboBox_action_select') and self.comboBox_action_select.currentText():
            action_name = self.comboBox_action_select.currentText()
        elif self.current_sports:
            action_name = self.current_sports
        if not action_name:
            if getattr(self, 'angle_preview_widget', None):
                self.angle_preview_widget.status_label.setText('未找到要应用的动作，请先选择动作')
            return

        settings = {}
        if hasattr(self, 'spb_max_angle_setting'):
            settings['max_angle'] = self.spb_max_angle_setting.value()
        if hasattr(self, 'spb_min_angle_setting'):
            settings['min_angle'] = self.spb_min_angle_setting.value()
        settings['ideal_max_angle'] = self._get_angle_editor_value('ideal_max_angle', settings.get('max_angle', 160))
        settings['ideal_min_angle'] = self._get_angle_editor_value('ideal_min_angle', settings.get('min_angle', 60))
        if hasattr(self, 'dsb_angle_weight'):
            settings['angle_weight'] = self.dsb_angle_weight.value()
        if hasattr(self, 'dsb_stability_weight'):
            settings['stability_weight'] = self.dsb_stability_weight.value()
        settings['joint_points'] = joint_names

        try:
            self.angle_settings_manager.update_action_settings(action_name, settings)
            self.angle_settings_manager.save_settings()
            self.current_selected_joint_points = joint_names
            self.current_measured_angle = angle
            self.last_selection_signature = (tuple(joint_names), round(angle, 1))
            self.load_action_angle_settings(action_name)
            if self.current_sports == action_name:
                if hasattr(self, 'spb_maxAngle'):
                    self._set_spinbox_int_value(self.spb_maxAngle, settings.get('max_angle'), self.spb_maxAngle.value())
                if hasattr(self, 'spb_minAngle'):
                    self._set_spinbox_int_value(self.spb_minAngle, settings.get('min_angle'), self.spb_minAngle.value())
            joints_text = ' -> '.join(joint_names)
            message = f"已保存 {action_name} 的关节配置: {joints_text}"
            if hasattr(self, 'plainTextEdit'):
                self.plainTextEdit.appendPlainText(message)
            if getattr(self, 'angle_preview_widget', None):
                self.angle_preview_widget.status_label.setText(message)
            if hasattr(self, 'update_angle_preview'):
                try:
                    self.update_angle_preview()
                except Exception:
                    pass
            self.update_configuration_summary(action_name, angle)
        except Exception as exc:
            if hasattr(self, 'plainTextEdit'):
                self.plainTextEdit.appendPlainText(f'保存关节配置失败: {exc}')
            if getattr(self, 'angle_preview_widget', None):
                self.angle_preview_widget.status_label.setText(f'保存关节配置失败: {exc}')

    def on_angle_action_changed(self, action_name):
        """当角度评估页面的动作选择改变时"""
        if action_name and action_name.strip():
            self.manual_action_override = action_name
            self.load_action_angle_settings(action_name)
        elif self.model_disabled:
            self.manual_action_override = None

    def load_action_angle_settings(self, action_name):
        """加载指定动作的角度设置"""
        try:
            if hasattr(self, 'angle_settings_manager'):
                self.angle_settings_manager.reload()
            settings = self.angle_settings_manager.get_action_settings(action_name)

            joint_points = settings.get('joint_points') or []
            self.current_score_items = [dict(item) for item in settings.get('score_items', []) if isinstance(item, dict)]
            if joint_points:
                self.current_selected_joint_points = joint_points
                self.current_measured_angle = None
                if getattr(self, 'angle_preview_widget', None):
                    joints_text = ' -> '.join(joint_points)
                    self.angle_preview_widget.set_preselected_joints(joint_points, f'当前动作已配置关节: {joints_text}')
            else:
                self.current_selected_joint_points = []
                self.current_measured_angle = None
                if getattr(self, 'angle_preview_widget', None):
                    self.angle_preview_widget.set_preselected_joints([], '当前动作尚未配置关节')

            self.refresh_score_items_table()

            # 更新UI控件的值
            if hasattr(self, 'spb_max_angle_setting'):
                self.spb_max_angle_setting.setValue(settings.get('max_angle', 160))
            if hasattr(self, 'spb_min_angle_setting'):
                self.spb_min_angle_setting.setValue(settings.get('min_angle', 60))
            if hasattr(self, 'spb_ideal_max_angle'):
                self.spb_ideal_max_angle.setValue(settings.get('ideal_max_angle', settings.get('max_angle', 160)))
            if hasattr(self, 'spb_ideal_min_angle'):
                self.spb_ideal_min_angle.setValue(settings.get('ideal_min_angle', settings.get('min_angle', 60)))
            if hasattr(self, 'dsb_angle_weight'):
                self.dsb_angle_weight.setValue(settings.get('angle_weight', 1.0))
            if hasattr(self, 'dsb_stability_weight'):
                self.dsb_stability_weight.setValue(settings.get('stability_weight', 0.5))
            self.update_configuration_summary(action_name)

        except Exception as e:
            print(f"加载动作角度设置错误: {e}")

    def save_angle_settings(self):
        """保存当前的角度设置"""
        try:
            if not hasattr(self, 'comboBox_action_select'):
                return

            current_action = self.comboBox_action_select.currentText()
            if not current_action:
                return

            # 收集当前UI中的设置
            settings = {}
            if hasattr(self, 'spb_max_angle_setting'):
                settings['max_angle'] = self.spb_max_angle_setting.value()
            if hasattr(self, 'spb_min_angle_setting'):
                settings['min_angle'] = self.spb_min_angle_setting.value()
            settings['ideal_max_angle'] = self._get_angle_editor_value('ideal_max_angle', settings.get('max_angle', 160))
            settings['ideal_min_angle'] = self._get_angle_editor_value('ideal_min_angle', settings.get('min_angle', 60))
            if hasattr(self, 'dsb_angle_weight'):
                settings['angle_weight'] = self.dsb_angle_weight.value()
            if hasattr(self, 'dsb_stability_weight'):
                settings['stability_weight'] = self.dsb_stability_weight.value()

            if getattr(self, 'current_selected_joint_points', None):
                settings['joint_points'] = list(self.current_selected_joint_points)
            if hasattr(self, 'current_score_items'):
                settings['score_items'] = [dict(item) for item in self.current_score_items]

            # 更新设置管理器
            self.angle_settings_manager.update_action_settings(current_action, settings)
            self.angle_settings_manager.save_settings()
            self.update_configuration_summary(current_action)

            # 更新主界面的角度设置（如果当前动作匹配）
            if self.current_sports == current_action:
                if hasattr(self, 'spb_maxAngle'):
                    self._set_spinbox_int_value(self.spb_maxAngle, settings.get('max_angle'), 160)
                if hasattr(self, 'spb_minAngle'):
                    self._set_spinbox_int_value(self.spb_minAngle, settings.get('min_angle'), 60)

            self.plainTextEdit.appendPlainText(f"✓ 已保存 {current_action} 的角度设置")

        except Exception as e:
            self.plainTextEdit.appendPlainText(f"保存角度设置失败: {e}")
            print(f"保存角度设置错误: {e}")

    def reset_angle_settings(self):
        """重置当前动作的角度设置为默认值"""
        try:
            if not hasattr(self, 'comboBox_action_select'):
                return

            current_action = self.comboBox_action_select.currentText()
            if not current_action:
                return

            # 重置为默认设置
            self.angle_settings_manager.reset_action_to_default(current_action)
            self.angle_settings_manager.save_settings()

            # 重新加载UI
            self.load_action_angle_settings(current_action)

            self.plainTextEdit.appendPlainText(f"✓ 已重置 {current_action} 的角度设置为默认值")

        except Exception as e:
            self.plainTextEdit.appendPlainText(f"重置角度设置失败: {e}")
            print(f"重置角度设置错误: {e}")

    def load_angle_settings(self):
        """从文件加载角度设置"""
        try:
            from PyQt5.QtWidgets import QFileDialog
            options = QFileDialog.Options()
            file_path, _ = QFileDialog.getOpenFileName(
                self,
                "选择角度设置文件",
                "./",
                "JSON文件 (*.json);;所有文件 (*)",
                options=options
            )

            if file_path:
                self.angle_settings_manager.import_settings(file_path)
                # 重新初始化界面
                self.initialize_angle_settings_ui()
                self.plainTextEdit.appendPlainText(f"✓ 已从 {file_path} 加载角度设置")

        except Exception as e:
            self.plainTextEdit.appendPlainText(f"加载角度设置失败: {e}")
            print(f"加载角度设置错误: {e}")

    def update_angle_preview(self):
        """更新角度预览（已删除）"""
        pass

    def clear_evaluation_results(self):
        """清空评估结果（已删除）"""
        pass

    def update_angle_evaluation_display(self, action_name=None, angle=None, stage=None, count=None):
        """更新角度评估显示页面的实时数据（已删除）"""
        pass

    def add_evaluation_result(self, count, action_name, max_angle, min_angle, score):
        """向评估结果表格添加一条记录（已删除）"""
        pass

    def add_evaluation_to_table(self, evaluation_data):
        """添加评估结果到表格（从视频线程接收）"""
        try:
            if isinstance(evaluation_data, dict):
                count = evaluation_data.get('count', 0)
                action_name = evaluation_data.get('action_name', '未知')
                max_angle = evaluation_data.get('max_angle', 0)
                min_angle = evaluation_data.get('min_angle', 0)
                score = evaluation_data.get('score', 0)

                # 添加到角度评估页面的表格
                self.add_evaluation_result(count, action_name, max_angle, min_angle, score)


                score_details = evaluation_data.get('score_details')
                if not score_details and hasattr(self, 'angle_settings_manager'):
                    extra_items = evaluation_data.get('extra_items')
                    try:
                        score_details = self.angle_settings_manager.calculate_score(
                            action_name,
                            max_angle,
                            min_angle,
                            extra_items=extra_items,
                        )
                    except Exception as exc:
                        score_details = None
                        print(f'评分计算失败: {exc}')
                if score_details:
                    evaluation_data['score_details'] = score_details
                    self.last_score_details = score_details
                    feedback = evaluation_data.get('advice') or score_details.get('feedback') or ''
                    print(f'评分反馈: {feedback}')
                    if hasattr(self, 'plainTextEdit') and feedback:
                        self.plainTextEdit.appendPlainText(f"评分反馈：{feedback}")
                if hasattr(self, 'evaluation_history'):
                    record = dict(evaluation_data)
                    self.evaluation_history.append(record)
                    if len(self.evaluation_history) > 200:
                        self.evaluation_history = self.evaluation_history[-200:]

        except Exception as e:
            print(f"添加评估到表格错误: {e}")

    def delayed_initialize_actions(self):
        """延迟初始化动作库列表"""
        self.initialize_actions_list()

    def initialize_actions_list(self):
        """初始化动作库列表"""
        try:
            if hasattr(self, 'comboBox_train_action'):
                current_text = self.comboBox_train_action.currentText()
                self.comboBox_train_action.clear()
                self.comboBox_train_action.addItems(self.sports_list)

                # 恢复之前的选择
                if current_text in self.sports_list:
                    self.comboBox_train_action.setCurrentText(current_text)
                elif self.sports_list:
                    self.comboBox_train_action.setCurrentIndex(0)

                # print("训练动作列表已初始化")

            if hasattr(self, 'combo_validation_action'):
                current_text = self.combo_validation_action.currentText()
                self.combo_validation_action.clear()

                # 添加自动检测选项
                self.combo_validation_action.addItem(AUTO_DETECT_LABEL)
                self.combo_validation_action.addItems(self.sports_list)

                # 恢复之前的选择
                if current_text:
                    index = self.combo_validation_action.findText(current_text)
                    if index >= 0:
                        self.combo_validation_action.setCurrentIndex(index)
                else:
                    self.combo_validation_action.setCurrentIndex(0)

                # print("验证动作列表已初始化")

            # 填充动作库列表控件（listWidget_actions），显示已标记的角度
            if hasattr(self, 'listWidget_actions'):
                self.listWidget_actions.clear()
                for action in self.sports_list:
                    # 获取该动作的角度设置
                    if hasattr(self, 'angle_settings_manager'):
                        settings = self.angle_settings_manager.get_action_settings(action)
                        if settings and 'max_angle' in settings and 'min_angle' in settings:
                            max_angle = settings['max_angle']
                            min_angle = settings['min_angle']
                            display_text = f"{action} [{int(min_angle)}°-{int(max_angle)}°]"
                        else:
                            display_text = action
                    else:
                        display_text = action
                    self.listWidget_actions.addItem(display_text)
                # print(f"动作库列表已初始化，共 {len(self.sports_list)} 个动作")

            # 同步动作到角度设置
            self.sync_actions_to_angle_settings()

        except Exception as e:
            print(f"初始化动作列表失败: {e}")
            import traceback
            traceback.print_exc()

    def update_training_params(self):
        """Update training parameters from UI"""
        try:
            if hasattr(self, 'spb_batch_size'):
                self.training_params['batch_size'] = self.spb_batch_size.value()
            if hasattr(self, 'spb_hidden_size'):
                self.training_params['hidden_size'] = self.spb_hidden_size.value()
            if hasattr(self, 'spb_num_layers'):
                self.training_params['num_layers'] = self.spb_num_layers.value()
            if hasattr(self, 'dsb_learning_rate'):
                self.training_params['learning_rate'] = self.dsb_learning_rate.value()
            if hasattr(self, 'spb_num_epochs'):
                self.training_params['num_epochs'] = self.spb_num_epochs.value()
        except Exception as e:
            print(f"参数更新错误: {e}")

    def on_extract_data_clicked(self):
        """对训练视频列表中的视频进行数据标注"""
        if not hasattr(self, 'listWidget_videos') or self.listWidget_videos.count() == 0:
            QMessageBox.information(self, "提示", "请先导入训练视频！")
            return

        # 获取当前选中的视频
        selected_items = self.listWidget_videos.selectedItems()

        if not selected_items:
            # 如果没有选中，询问是否对所有视频进行标注
            reply = QMessageBox.question(self, '批量数据标注',
                                       f'未选中任何视频，是否对列表中所有 {self.listWidget_videos.count()} 个视频进行数据标注?',
                                       QMessageBox.Yes | QMessageBox.No,
                                       QMessageBox.No)
            if reply == QMessageBox.Yes:
                # 对所有视频进行标注
                self.extract_all_videos_in_list()
        else:
            # 对选中的视频进行标注
            self.extract_selected_videos(selected_items)

    def extract_selected_videos(self, selected_items):
        """对选中的视频进行数据标注"""
        if self.extraction_thread and self.extraction_thread.isRunning():
            QMessageBox.information(self, "提示", "数据标注正在进行中...")
            return

        # 准备视频列表
        video_list = []
        for item in selected_items:
            video_path = item.data(Qt.UserRole)
            action_type = self.video_action_mapping.get(video_path, "未标注")
            video_list.append((video_path, action_type))

        if hasattr(self, 'plainTextEdit_train'):
            self.plainTextEdit_train.appendPlainText(f"开始对选中的 {len(selected_items)} 个视频进行数据标注...")

        # 启动后台线程
        self.start_extraction_thread(video_list)

    def extract_all_videos_in_list(self):
        """对列表中所有视频进行数据标注"""
        if self.extraction_thread and self.extraction_thread.isRunning():
            QMessageBox.information(self, "提示", "数据标注正在进行中...")
            return

        # 准备视频列表
        video_list = []
        for i in range(self.listWidget_videos.count()):
            item = self.listWidget_videos.item(i)
            video_path = item.data(Qt.UserRole)
            action_type = self.video_action_mapping.get(video_path, "未标注")
            video_list.append((video_path, action_type))

        if hasattr(self, 'plainTextEdit_train'):
            self.plainTextEdit_train.appendPlainText(f"开始对所有 {self.listWidget_videos.count()} 个视频进行数据标注...")

        # 启动后台线程
        self.start_extraction_thread(video_list)

    def start_extraction_thread(self, video_list):
        """启动数据标注后台线程"""
        # 创建新的数据标注线程
        self.extraction_thread = DataExtractionThread(video_list, self.video_action_mapping)

        # 连接信号
        self.extraction_thread.log_signal.connect(self.on_extraction_log)
        self.extraction_thread.progress_signal.connect(self.on_extraction_progress)
        self.extraction_thread.finished_signal.connect(self.on_extraction_finished)
        self.extraction_thread.error_signal.connect(self.on_extraction_error)

        # 启动线程
        self.extraction_thread.start()

    def on_extraction_log(self, message):
        """接收数据标注日志"""
        if hasattr(self, 'plainTextEdit_train'):
            self.plainTextEdit_train.appendPlainText(message)
        else:
            self.plainTextEdit.appendPlainText(message)

    def on_extraction_progress(self, video_name, current_frame, total_frames, processed_frames):
        """接收数据标注进度"""
        progress = (current_frame / total_frames) * 100 if total_frames > 0 else 0
        message = f"  进度: {current_frame}/{total_frames} 帧 ({progress:.1f}%) - 已提取 {processed_frames} 个有效姿态"
        if hasattr(self, 'plainTextEdit_train'):
            self.plainTextEdit_train.appendPlainText(message)

    def on_extraction_finished(self):
        """数据标注完成"""
        self.extraction_thread = None
        if getattr(self, 'pending_auto_train', False):
            self.pending_auto_train = False
            if hasattr(self, 'plainTextEdit_train'):
                self.plainTextEdit_train.appendPlainText("姿态数据提取完成，开始训练默认模型...")
            self.train_model()

    def on_extraction_error(self, error_msg):
        """数据标注出错"""
        if hasattr(self, 'plainTextEdit_train'):
            self.plainTextEdit_train.appendPlainText(error_msg)
        self.extraction_thread = None
        self.pending_auto_train = False
        if hasattr(self, 'btn_train_model'):
            self.btn_train_model.setText("一键训练模型")

    def single_video_annotation(self):
        """单个视频标注"""
        options = QFileDialog.Options()
        fileName, _ = QFileDialog.getOpenFileName(self, "选择训练视频", "./",
                                                  "Video Files (*.mp4 *.avi *.MP4 *.AVI);;All Files (*)", options=options)
        if fileName:
            # 检查是否已经标注过
            current_action = self.video_action_mapping.get(fileName, self.sports_list[0])
            current_index = self.sports_list.index(current_action) if current_action in self.sports_list else 0

            # 获取动作类型
            action_type, ok = QtWidgets.QInputDialog.getItem(self, '选择动作类型',
                                                           f'请选择视频的动作类型:\n{os.path.basename(fileName)}',
                                                           self.sports_list, current_index, False)
            if ok:
                # 保存映射关系
                self.video_action_mapping[fileName] = action_type
                self.extract_pose_data(fileName, action_type)

    def batch_video_annotation(self):
        """批量视频标注"""
        options = QFileDialog.Options()
        fileNames, _ = QFileDialog.getOpenFileNames(self, "选择多个训练视频", "./",
                                                   "Video Files (*.mp4 *.avi *.MP4 *.AVI);;All Files (*)", options=options)
        if not fileNames:
            return

        self.plainTextEdit.appendPlainText(f"开始批量标注 {len(fileNames)} 个视频...")

        # 为每个视频选择动作类型
        for fileName in fileNames:
            video_name = os.path.basename(fileName)
            current_action = self.video_action_mapping.get(fileName, self.sports_list[0])
            current_index = self.sports_list.index(current_action) if current_action in self.sports_list else 0

            action_type, ok = QtWidgets.QInputDialog.getItem(self, f'标注视频 {len(fileNames)}个中的第{fileNames.index(fileName)+1}个',
                                                           f'请为以下视频选择动作类型:\n{video_name}',
                                                           self.sports_list, current_index, False)
            if ok:
                # 保存映射关系
                self.video_action_mapping[fileName] = action_type
                self.plainTextEdit.appendPlainText(f"{video_name} -> {action_type}")
            else:
                self.plainTextEdit.appendPlainText(f"跳过视频: {video_name}")
                continue

        # 批量处理
        self.plainTextEdit.appendPlainText("开始批量处理视频...")
        for fileName in fileNames:
            if fileName in self.video_action_mapping:
                action_type = self.video_action_mapping[fileName]
                self.extract_pose_data(fileName, action_type)

        self.plainTextEdit.appendPlainText("批量处理完成！")

    def show_annotated_videos(self):
        """显示已标注的视频列表"""
        if not self.video_action_mapping:
            self.plainTextEdit.appendPlainText("没有已标注的视频")
            return

        self.plainTextEdit.appendPlainText("已标注的视频列表:")
        for video_path, action in self.video_action_mapping.items():
            video_name = os.path.basename(video_path)
            self.plainTextEdit.appendPlainText(f"  {video_name} -> {action}")
        self.plainTextEdit.appendPlainText(f"共 {len(self.video_action_mapping)} 个视频")


    def on_export_mobile_package_clicked(self):
        # 模型禁用模式下，允许不使用模型直接导出角度配置
        if self.model_disabled:
            # 检查是否有角度配置可以导出
            if hasattr(self, 'angle_settings_manager'):
                self.angle_settings_manager.reload()
                available_actions = list(self.angle_settings_manager.get_all_actions().keys())
                if not available_actions:
                    QMessageBox.warning(self, '提示', '模型禁用模式下，请先配置至少一个动作的角度设置。')
                    return
            else:
                QMessageBox.warning(self, '提示', '角度设置管理器未初始化，无法导出。')
                return

            # 直接调用导出工具，不依赖模型
            self.export_mobile_package_without_model()
            return

        # 正常模式下检查模型
        if not hasattr(self, 'model_paths') or not self.model_paths:
            QMessageBox.warning(self, '提示', '请先训练或选择一个模型。')
            return
        selected_name = None
        if hasattr(self, 'comboBox'):
            selected_name = self.comboBox.currentText().strip()
        if not selected_name or selected_name == '' or selected_name == '手动选择模型...':
            QMessageBox.warning(self, '提示', '请先在模型列表中选择要导出的模型。')
            return
        model_path_str = self.model_paths.get(selected_name)
        if not model_path_str:
            QMessageBox.warning(self, '提示', '未找到所选模型文件，请先训练或重新选择。')
            return
        weights_path = Path(model_path_str)
        if not weights_path.exists():
            QMessageBox.warning(self, '提示', f'模型文件不存在: {weights_path}')
            return

        angle_settings_path = Path('angle_settings.json')
        action_mapping_path = Path('action_mapping.json')
        if not angle_settings_path.exists() or not action_mapping_path.exists():
            QMessageBox.warning(self, '提示', '缺少 angle_settings.json 或 action_mapping.json，无法导出。')
            return

        dest_folder = QFileDialog.getExistingDirectory(self, '选择导出目录', str(Path.cwd()))
        if not dest_folder:
            return

        output_dir = Path(dest_folder) / f"pose_mobile_{datetime.now().strftime('%Y%m%d_%H%M%S')}"
        extra_files = {}
        sports_config = Path('sports_config.json')
        if sports_config.exists():
            extra_files['sports_config.json'] = sports_config


        try:
            export_mobile_package(
                weights_path=weights_path,
                output_dir=output_dir,
                angle_settings_path=angle_settings_path,
                action_mapping_path=action_mapping_path,
                extra_files=extra_files,
            )
        except SystemExit as exc:
            if output_dir.exists():
                try:
                    shutil.rmtree(output_dir)
                except Exception:
                    pass
            QMessageBox.critical(self, '导出失败', str(exc))
            return
        except Exception as exc:
            if output_dir.exists():
                try:
                    shutil.rmtree(output_dir)
                except Exception:
                    pass
            QMessageBox.critical(self, '导出失败', str(exc))
            return

        if hasattr(self, 'plainTextEdit_train'):
            self.plainTextEdit_train.appendPlainText(f'移动端包已导出到: {output_dir}')
        QMessageBox.information(self, '导出成功', f'移动端包已导出到:\n{output_dir}')

    def export_mobile_package_without_model(self):
        """在模型禁用模式下导出移动端包（不包含LSTM模型）"""
        try:
            from tools.export_mobile_package import export_mobile_package
            from pathlib import Path
            import shutil
            from datetime import datetime

            # 创建输出目录
            timestamp = datetime.now().strftime("%Y%m%d_%H%M%S")
            output_dir = Path(f"mobile_package_angle_only_{timestamp}")
            if output_dir.exists():
                shutil.rmtree(output_dir)
            output_dir.mkdir(parents=True)

            # 准备文件
            angle_settings_path = Path('angle_settings.json')
            action_mapping_path = Path('action_mapping.json')

            if not angle_settings_path.exists():
                QMessageBox.warning(self, '提示', 'angle_settings.json 文件不存在，请先配置动作角度。')
                return

            extra_files = {}
            sports_config = Path('sports_config.json')
            if sports_config.exists():
                extra_files['sports_config.json'] = sports_config

            # 导出不包含模型的移动端包
            export_mobile_package(
                weights_path=None,  # 不包含LSTM模型
                output_dir=output_dir,
                angle_settings_path=angle_settings_path,
                action_mapping_path=action_mapping_path,
                extra_files=extra_files,
            )

            if hasattr(self, 'plainTextEdit_train'):
                self.plainTextEdit_train.appendPlainText(f'角度配置包已导出到: {output_dir}（不包含LSTM模型）')
            QMessageBox.information(self, '导出成功', f'角度配置包已导出到:\n{output_dir}\n\n注意：此包不包含LSTM模型，仅适用于角度计数模式。')

        except SystemExit as exc:
            if output_dir.exists():
                try:
                    shutil.rmtree(output_dir)
                except Exception:
                    pass
            QMessageBox.critical(self, '导出失败', str(exc))
        except Exception as exc:
            if output_dir.exists():
                try:
                    shutil.rmtree(output_dir)
                except Exception:
                    pass
            QMessageBox.critical(self, '导出失败', f'导出过程中发生错误:\n{exc}')

    def on_train_model_clicked(self):
        """Handle one-click train model button click."""
        if self.extraction_thread and self.extraction_thread.isRunning():
            self.stop_training()
            return
        if self.training_thread and self.training_thread.isRunning():
            self.stop_training()
        else:
            self.open_one_click_training_dialog()

    def open_one_click_training_dialog(self):
        if self.extraction_thread and self.extraction_thread.isRunning():
            QMessageBox.information(self, "提示", "数据提取正在进行中，请稍候。")
            return
        dialog = OneClickTrainingDialog(self.sports_list, self)
        if dialog.exec_() != QDialog.Accepted:
            return
        action_video_map = dialog.get_training_request()
        self.start_one_click_training(action_video_map)

    def start_one_click_training(self, action_video_map):
        if not isinstance(action_video_map, dict) or not action_video_map:
            QMessageBox.information(self, "提示", "请先选择动作并导入训练视频。")
            return
        selected_actions = [action for action in self.sports_list if action in action_video_map]
        for action in action_video_map:
            if action not in selected_actions:
                selected_actions.append(action)
        if len(selected_actions) < 2:
            QMessageBox.information(self, "提示", "联合训练至少需要两个动作。")
            return
        for action_name in selected_actions:
            if not self.ensure_training_action_exists(action_name):
                return
            if not action_video_map.get(action_name):
                QMessageBox.information(self, "提示", f"{action_name} 还没有导入训练视频。")
                return

        if hasattr(self, 'listWidget_videos'):
            self.listWidget_videos.clear()
        video_list = []
        self.pending_training_actions = list(selected_actions)
        self.sync_training_action_mapping(self.pending_training_actions)
        self.prepare_one_click_training_data_dir(self.pending_training_actions)
        for action_name in selected_actions:
            for video_path in action_video_map.get(action_name, []):
                self.video_action_mapping[video_path] = action_name
                video_list.append((video_path, action_name))
                if hasattr(self, 'listWidget_videos'):
                    item = QListWidgetItem(f"{os.path.basename(video_path)} -> {action_name}")
                    item.setData(Qt.UserRole, video_path)
                    self.listWidget_videos.addItem(item)

        if hasattr(self, 'plainTextEdit_train'):
            self.plainTextEdit_train.clear()
            self.plainTextEdit_train.appendPlainText(f"联合训练：已选择 {len(selected_actions)} 个动作，共 {len(video_list)} 个视频")
            for index, action_name in enumerate(selected_actions):
                self.plainTextEdit_train.appendPlainText(
                    f"类别 {index} -> {action_name}，视频 {len(action_video_map.get(action_name, []))} 个"
                )
            self.plainTextEdit_train.appendPlainText("开始自动提取姿态数据...")

        self.pending_auto_train = True
        if hasattr(self, 'btn_train_model'):
            self.btn_train_model.setText("停止训练")
        self.start_extraction_thread(video_list)

    def stop_training(self):
        """停止训练"""
        if self.extraction_thread and self.extraction_thread.isRunning():
            if hasattr(self, 'plainTextEdit_train'):
                self.plainTextEdit_train.appendPlainText("正在停止数据提取...")
            self.pending_auto_train = False
            self.extraction_thread.cancel_extraction()
            if hasattr(self, 'btn_train_model'):
                self.btn_train_model.setText("一键训练模型")
            return
        if self.training_thread and self.training_thread.isRunning():
            self.plainTextEdit.appendPlainText("正在停止训练...")
            self.training_thread.cancel_training()
            self.training_thread = None
            self.plainTextEdit.appendPlainText("训练已停止")
            # 恢复按钮文本
            if hasattr(self, 'btn_train_model'):
                self.btn_train_model.setText("一键训练模型")

    def get_action_folder_name(self, action_name: str) -> str:
        try:
            from utils.action_manager import get_chinese_to_folder_mapping
            mapping = get_chinese_to_folder_mapping()
            folder_name = mapping.get(action_name)
            if folder_name:
                return folder_name
        except Exception:
            pass
        return chinese_to_pinyin(action_name)

    def sync_training_action_mapping(self, action_names: List[str]) -> Dict[int, str]:
        """Write the class order used by the next training run and return recognition names."""
        unique_actions = []
        for action_name in action_names:
            action_name = (action_name or "").strip()
            if action_name and action_name not in unique_actions:
                unique_actions.append(action_name)
        if not unique_actions:
            return load_action_names_from_file('action_mapping.json')

        import json
        mapping_items = []
        for index, action_name in enumerate(unique_actions):
            mapping_items.append({
                "index": index,
                "chinese_name": action_name,
                "folder_name": self.get_action_folder_name(action_name),
            })
        data = {
            "action_mapping": mapping_items,
            "version": "1.0",
            "last_updated": datetime.now().strftime("%Y-%m-%d %H:%M:%S"),
        }
        with open('action_mapping.json', 'w', encoding='utf-8') as f:
            json.dump(data, f, ensure_ascii=False, indent=2)
        recognition_mapping = {item["index"]: item["chinese_name"] for item in mapping_items}
        set_action_names(recognition_mapping)
        write_log(f"训练动作映射已同步: {recognition_mapping}")
        return recognition_mapping

    def prepare_one_click_training_data_dir(self, action_names: List[str]) -> None:
        """Remove old one-click samples outside the selected classes before extraction."""
        allowed_folders = {self.get_action_folder_name(action_name) for action_name in action_names if action_name}
        data_root = Path('utils') / 'video'
        data_root.mkdir(parents=True, exist_ok=True)
        for child in data_root.iterdir():
            if child.is_dir() and child.name not in allowed_folders:
                try:
                    shutil.rmtree(child)
                except Exception as exc:
                    write_log(f"清理旧训练数据失败: {child} {exc}", "WARN")
        for folder_name in allowed_folders:
            target = data_root / folder_name
            if target.exists():
                try:
                    shutil.rmtree(target)
                except Exception as exc:
                    write_log(f"清理本次训练旧样本失败: {target} {exc}", "WARN")
            target.mkdir(parents=True, exist_ok=True)

    def refresh_runtime_action_mapping(self):
        try:
            action_names = load_action_names_from_file('action_mapping.json')
            set_action_names(action_names)
            if hasattr(self, 'plainTextEdit_train'):
                mapping_text = "，".join(f"{idx}->{name}" for idx, name in sorted(action_names.items()))
                self.plainTextEdit_train.appendPlainText(f"识别映射已刷新：{mapping_text}")
            return action_names
        except Exception as exc:
            write_exception("刷新识别动作映射失败", exc)
            return {}

    def _apply_selected_model(self, model_name: str):
        path = self.model_paths.get(model_name)
        if not path:
            return
        try:
            if path.lower().endswith('.onnx'):
                if update_onnx_model(path):
                    if hasattr(self, 'plainTextEdit'):
                        self.plainTextEdit.appendPlainText(f'已加载 ONNX 模型: {os.path.basename(path)}')
            elif path.lower().endswith('.pth'):
                if update_pytorch_model(path):
                    self.refresh_runtime_action_mapping()
                    if hasattr(self, 'plainTextEdit'):
                        self.plainTextEdit.appendPlainText(f'已加载 PyTorch 模型: {os.path.basename(path)}')
            else:
                if hasattr(self, 'plainTextEdit'):
                    self.plainTextEdit.appendPlainText(f'未知的模型格式: {path}')
        except Exception as exc:
            if hasattr(self, 'plainTextEdit'):
                self.plainTextEdit.appendPlainText(f'模型加载失败: {exc}')

    def read_weights(self):
        self.load_model_selection()
        if hasattr(self, 'comboBox'):
            self.comboBox.clear()
        self.model_paths = {}
        weights_dir = WEIGHTS_DIR
        if os.path.isdir(weights_dir):
            for file in sorted(os.listdir(weights_dir)):
                if file.lower().endswith('.pth'):
                    path_file = os.path.join(weights_dir, file)
                    display = file
                    self.model_paths[display] = path_file
                    if hasattr(self, 'comboBox'):
                        if self.comboBox.findText(display) == -1:
                            self.comboBox.addItem(display)
        artifacts_dir = ARTIFACTS_DIR
        if os.path.isdir(artifacts_dir):
            for file in sorted(os.listdir(artifacts_dir)):
                if file.lower().endswith('.onnx'):
                    display = file
                    if display in self.model_paths:
                        display = f'onnx::{file}'
                    self.model_paths[display] = os.path.join(artifacts_dir, file)
                    if hasattr(self, 'comboBox'):
                        if self.comboBox.findText(display) == -1:
                            self.comboBox.addItem(display)
        if hasattr(self, 'comboBox'):
            self.comboBox.addItem('手动选择模型...')
        default_key = getattr(self, 'saved_model_choice', None)
        if default_key in self.model_paths:
            if hasattr(self, 'comboBox'):
                index = self.comboBox.findText(default_key)
                if index >= 0:
                    self.comboBox.setCurrentIndex(index)
            self._apply_selected_model(default_key)
        elif self.model_paths:
            first_key = next(iter(self.model_paths.keys()))
            if hasattr(self, 'comboBox'):
                index = self.comboBox.findText(first_key)
                if index >= 0:
                    self.comboBox.setCurrentIndex(index)
            self._apply_selected_model(first_key)

    def load_model_selection(self):
        """加载保存的模型选择"""
        try:
            import json
            config_file = 'sports_config.json'
            if os.path.exists(config_file):
                with open(config_file, 'r', encoding='utf-8') as f:
                    data = json.load(f)
                    if 'selected_model' in data:
                        self.saved_model_choice = data['selected_model']
                        print(f"加载模型选择: {self.saved_model_choice}")
                    else:
                        self.saved_model_choice = None
            else:
                self.saved_model_choice = None
        except Exception as e:
            print(f"加载模型选择失败: {e}")
            self.saved_model_choice = None

    def save_model_selection(self, model_name):
        """保存模型选择"""
        try:
            import json
            config_file = 'sports_config.json'
            data = {}
            # 先读取现有数据
            if os.path.exists(config_file):
                with open(config_file, 'r', encoding='utf-8') as f:
                    data = json.load(f)

            # 更新模型选择
            data['selected_model'] = model_name

            # 保存回文件
            with open(config_file, 'w', encoding='utf-8') as f:
                json.dump(data, f, ensure_ascii=False, indent=2)
            print(f"保存模型选择: {model_name}")
        except Exception as e:
            print(f"保存模型选择失败: {e}")

    def on_model_selection_changed(self, selected_text):
        """处理模型选择变化"""
        if selected_text == "手动选择模型...":
            # 打开文件选择对话框
            options = QFileDialog.Options()
            file_path, _ = QFileDialog.getOpenFileName(
                self,
                "选择模型文件",
                "./",
                "模型文件 (*.pth *.onnx);;所有文件 (*)",
                options=options
            )

            if file_path:
                # 获取文件名
                model_name = os.path.basename(file_path)

                # 检查是否已经在列表中
                existing_index = -1
                for i in range(self.comboBox.count()):
                    if self.comboBox.itemText(i) == model_name:
                        existing_index = i
                        break

                if existing_index == -1:
                    # 在"手动选择"项之前插入新模型
                    insert_index = self.comboBox.count() - 1
                    self.comboBox.insertItem(insert_index, model_name)
                    self.comboBox.setCurrentIndex(insert_index)
                else:
                    # 选择已存在的项
                    self.comboBox.setCurrentIndex(existing_index)

                # 保存选择
                dest_dir = ARTIFACTS_DIR if model_name.lower().endswith('.onnx') else WEIGHTS_DIR
                os.makedirs(dest_dir, exist_ok=True)
                dest_path = os.path.join(dest_dir, model_name)
                try:
                    if os.path.abspath(file_path) != os.path.abspath(dest_path):
                        import shutil
                        shutil.copy2(file_path, dest_path)
                except Exception as exc:
                    print(f'复制模型文件失败: {exc}')
                    dest_path = file_path
                self.model_paths[model_name] = dest_path
                self.save_model_selection(model_name)
                self._apply_selected_model(model_name)
                # print(f"已选择模型: {dest_path}")
            else:
                # 用户取消了选择，恢复到之前的选择
                if hasattr(self, 'saved_model_choice') and self.saved_model_choice:
                    index = self.comboBox.findText(self.saved_model_choice)
                    if index >= 0:
                        self.comboBox.setCurrentIndex(index)
                else:
                    # 选择第一个有效模型
                    if self.comboBox.count() > 1:
                        self.comboBox.setCurrentIndex(0)
        else:
            # 选择了具体的模型文件
            if selected_text and selected_text != "":
                self.save_model_selection(selected_text)
                self._apply_selected_model(selected_text)
                # print(f"当前选择模型: {selected_text}")

    def _coerce_spinbox_int(self, value, fallback):
        """Return a safe integer for QSpinBox values loaded from JSON."""
        try:
            if value is None:
                return int(fallback)
            return int(round(float(value)))
        except (TypeError, ValueError):
            return int(fallback)

    def _set_spinbox_int_value(self, spinbox, value, fallback=None):
        if fallback is None:
            fallback = spinbox.value()
        coerced_value = self._coerce_spinbox_int(value, fallback)
        spinbox.setValue(coerced_value)
        return coerced_value

    def get_class(self,name):
        previous_sports = self.current_sports
        self.current_sports = name
        action_changed = previous_sports != name
        previous_angle_item_type = getattr(self, 'active_angle_item_type', 'main')
        previous_correction_index = getattr(self, 'active_correction_rule_index', None)
        if self.model_disabled and name != self.manual_action_override:
            self.manual_action_override = name
        # 检查动作是否在动作列表中
        if name in self.sports_list:
            # 从角度设置管理器获取配置
            if hasattr(self, 'angle_settings_manager'):
                settings = self.angle_settings_manager.get_action_settings(name)
                max_angle = settings.get('max_angle', 160)
                min_angle = settings.get('min_angle', 60)

                if action_changed:
                    max_angle = self._set_spinbox_int_value(self.spb_maxAngle, max_angle, 160)
                    min_angle = self._set_spinbox_int_value(self.spb_minAngle, min_angle, 60)
                    self.load_main_angle_editor_settings(name)
                    self.refresh_correction_rules_list()
                    self.refresh_angle_item_tabs()
                    if previous_angle_item_type == 'correction':
                        rules = self.get_current_correction_rules(name)
                        if previous_correction_index is not None and 0 <= previous_correction_index < len(rules):
                            self.select_angle_item('correction', previous_correction_index)
                        else:
                            self.select_angle_item('main', None)
                    else:
                        self.select_angle_item('main', None)

                    # 保存原始阈值（用于滑块缩放计算）
                    self.original_max_threshold = max_angle
                    self.original_min_threshold = min_angle

                # 【新增】动作切换时，自动更新高亮关节点
                if action_changed:
                    try:
                        joint_points = settings.get('joint_points', [])
                        if joint_points:
                            from utils.skeleton_loader import get_landmark_indices_from_names
                            joint_indices = get_landmark_indices_from_names(joint_points)
                            self.current_selected_joint_points = list(joint_points)

                            # 更新静态骨架的橙色高亮
                            if hasattr(self, 'main_skeleton_widget') and self.main_skeleton_widget:
                                self.main_skeleton_widget.set_annotated_points(joint_indices)

                                # 更新实时视频的黄色+红色高亮（合并用户选择的点和动作配置的点）
                                if hasattr(self, 'video_thread') and self.video_thread:
                                    selected = getattr(self.main_skeleton_widget, 'selected_points', [])
                                    combined = list(set(selected + joint_indices))
                                    self.video_thread.set_highlighted_points(combined)
                            elif hasattr(self, 'video_thread') and self.video_thread:
                                # 如果没有静态骨架组件，只更新视频
                                self.video_thread.set_highlighted_points(joint_indices)
                        else:
                            self.current_selected_joint_points = []
                            # 如果没有配置关节点，清除高亮
                            if hasattr(self, 'main_skeleton_widget') and self.main_skeleton_widget:
                                self.main_skeleton_widget.set_annotated_points([])
                            if hasattr(self, 'video_thread') and self.video_thread:
                                self.video_thread.set_highlighted_points([])
                            print(f"[动作切换] 动作 {name} 没有配置关节点，已清除高亮")
                    except Exception as e:
                        print(f"更新高亮关节点失败: {e}")
            else:
                # 如果管理器不存在，使用默认预设
                angle_settings = {
                    '俯卧撑': {'max': 160, 'min': 60},
                    '仰卧起坐': {'max': 130, 'min': 60},
                    '引体向上': {'max': 160, 'min': 70},
                    '深蹲': {'max': 160, 'min': 140}
                }

                if name in angle_settings:
                    max_angle = angle_settings[name]['max']
                    min_angle = angle_settings[name]['min']
                    self.spb_maxAngle.setValue(max_angle)
                    self.spb_minAngle.setValue(min_angle)
                    
                    # 保存原始阈值（用于滑块缩放计算）
                    self.original_max_threshold = max_angle
                    self.original_min_threshold = min_angle
                    
                    # 重置阈值缩放滑块为1.0
                    if hasattr(self, 'threshold_slider'):
                        self.threshold_slider.blockSignals(True)
                        self.threshold_slider.setValue(100)
                        self.threshold_slider.blockSignals(False)
                else:
                    # 新动作使用默认角度设置
                    self.spb_maxAngle.setValue(160)
                    self.spb_minAngle.setValue(60)

            if action_changed:
                self.plainTextEdit.appendPlainText(f'当前姿势状态：{name}')

            # 更新角度评估页面的动作选择
            if hasattr(self, 'comboBox_action_select'):
                index = self.comboBox_action_select.findText(name)
                if index >= 0:
                    self.comboBox_action_select.blockSignals(True)
                    self.comboBox_action_select.setCurrentIndex(index)
                    self.comboBox_action_select.blockSignals(False)
        else:
            # 未知动作，使用默认设置
            self.spb_maxAngle.setValue(160)
            self.spb_minAngle.setValue(60)

            self.plainTextEdit.appendPlainText(f'当前姿势状态：{name}（未知动作）')


    def adjust_conf(self):
        self.minDet_conf = self.dsb_minDet_conf.value()
        self.minTra_conf = self.dsb_minTra_conf.value()
        self.minDet.emit(self.minDet_conf)
        self.minTra.emit(self.minTra_conf)

    def adjust_Angle(self):
        maxAngle = self.spb_maxAngle.value()
        minAngle = self.spb_minAngle.value()
        self.maxAngle.emit(maxAngle)
        self.minAngle.emit(minAngle)

    def openFileNameDialog(self):
        options = QFileDialog.Options()
        # 设置文件对话框的标题
        options |= QFileDialog.DontUseNativeDialog
        # 设置默认的文件格式过滤器
        fileName, _ = QFileDialog.getOpenFileName(self, "QFileDialog.getOpenFileName()", "./video",
                                                  "Video Files (*.mp4 *.avi);;All Files (*)", options=options)
        if fileName:
            # 获取当前脚本的路径
            scriptDir = QDir().currentPath()
            # 获取文件的相对路径
            relativeFilePath = QDir(scriptDir).relativeFilePath(fileName)
            self.localVideo(relativeFilePath)
            self.lineEdit.setText(fileName)


    def localVideo(self,path):
        write_log(f"准备播放本地视频: {path}")
        if self.video_thread == None:
            self.start_video(path)
        else:
            write_log("已有视频线程，先停止旧线程")
            self.video_thread.stop()
            time.sleep(0.5)
            self.start_video(path)

    def camera(self):
        if self.video_thread == None:
            self.start_video('0')
        else:
            self.video_thread.stop()
            time.sleep(0.5)
            self.start_video('0')

    def clear_replay_runtime_outputs(self):
        """Clear run-only output before replay so logs and wave data are rebuilt."""
        try:
            if hasattr(self, 'plainTextEdit') and self.plainTextEdit is not None:
                self.plainTextEdit.clear()
        except Exception as exc:
            write_log(f"重播前清空日志窗失败: {exc}", "WARN")

        self.angle_values = []
        self.angle_value_buffers = {}
        try:
            if hasattr(self, 'angle_wave_dialog') and self.angle_wave_dialog is not None:
                self.angle_wave_dialog.close()
                self.angle_wave_dialog = None
        except Exception:
            self.angle_wave_dialog = None

    def replay(self):
        """重播当前视频或摄像头"""
        if self.current_video_path is None:
            # 如果没有当前视频路径，提示用户先选择视频
            if hasattr(self, 'plainTextEdit'):
                self.plainTextEdit.appendPlainText("请先选择视频或打开摄像头")
            return

        self.clear_replay_runtime_outputs()

        # 停止当前视频线程
        if self.video_thread is not None:
            self.video_thread.stop()
            time.sleep(0.5)

        # 重新播放
        self.start_video(self.current_video_path)

    def start_video(self,path):
        write_log(f"start_video 调用: path={path}, model_disabled={self.model_disabled}, current_sports={self.current_sports}")
        # 保存当前视频路径
        self.current_video_path = path

        # 【新增】清理高亮状态，避免切换视频时出现异常
        if hasattr(self, 'main_skeleton_widget'):
            try:
                # 通知清除高亮（但不清除选择）
                if hasattr(self.main_skeleton_widget, 'highlighted_points_changed'):
                    self.main_skeleton_widget.highlighted_points_changed.emit([])
                    # print("已清除旧视频的高亮状态")  # 注释掉频繁日志
            except Exception as e:
                pass  # print(f"清除高亮状态失败（忽略）: {e}")

        if path == '0':
            path = 0
        else:
            path = path
            # if not (path.endswith('.mp4') or path.endswith('.avi') or path.endswith('.MP4')):
            #     self.horizontalSlider.hide()

        # 清空实时识别显示
        if hasattr(self, 'lineEdit_currentAngle'):
            self.lineEdit_currentAngle.clear()
        if hasattr(self, 'lineEdit_status'):
            self.lineEdit_status.clear()
        if hasattr(self, 'lineEdit_count'):
            self.lineEdit_count.clear()
        if hasattr(self, 'lineEdit_currentName'):
            self.lineEdit_currentName.clear()
        if hasattr(self, 'lineEdit_current_action'):
            self.lineEdit_current_action.clear()
        if hasattr(self, 'lineEdit_current_angle_display'):
            self.lineEdit_current_angle_display.clear()
        if hasattr(self, 'lineEdit_action_stage'):
            self.lineEdit_action_stage.clear()
        if hasattr(self, 'lineEdit_current_count'):
            self.lineEdit_current_count.clear()
        self.angle_values = []

        # 强制新视频重新识别动作
        manual_action = None
        if self.model_disabled:
            # 在模型禁用模式下，总是弹出动作选择对话框，让用户确认或重新选择动作
            current_action = self.get_manual_action_selection()
            candidate_actions = getattr(self, 'sports_list', [])
            if not candidate_actions and hasattr(self, 'angle_settings_manager'):
                candidate_actions = list(self.angle_settings_manager.get_all_actions().keys())

            manual_action = self._prompt_action_choice('选择动作', '模型禁用模式下，请选择用于计数的动作：', candidate_actions, current_action)
            write_log(f"动作选择结果: {manual_action}")
            if manual_action is None:
                write_log("用户取消动作选择，停止播放")
                return
            self._apply_manual_action_selection(manual_action)
            if hasattr(self, 'angle_settings_manager'):
                try:
                    self.angle_settings_manager.reload()
                except Exception:
                    pass
            try:
                self.load_action_angle_settings(manual_action)
            except Exception:
                pass
        else:
            self.current_sports = None
            if hasattr(self, 'angle_settings_manager'):
                try:
                    self.angle_settings_manager.reload()
                except Exception:
                    pass

        max_angle = self.spb_maxAngle.value()
        min_angle = self.spb_minAngle.value()

        # 从debug_logger导入logger
        from debug_logger import logger

        try:
            self.video_thread = VideoThread(path, self.label_show, max_angle, min_angle, self.current_sports, getattr(self, 'angle_settings_manager', None), model_disabled=self.model_disabled, manual_action=manual_action)
            write_log(f"VideoThread 创建成功: action={self.current_sports}, manual_action={manual_action}, min={min_angle}, max={max_angle}")
        except Exception as create_exc:
            logger.log_error('VideoThread创建失败', create_exc)
            write_exception("VideoThread 创建失败", create_exc)
            return
        # 动态单位显示函数
        def update_angle_display(angle):
            """显示当前三点角度。"""
            try:
                self.lineEdit_currentAngle.setText(f'角度: {str(angle)}°')
                self.append_angle_value(angle)
            except Exception as e:
                self.lineEdit_currentAngle.setText(f'{str(angle)}°')
        
        #从子线程接收信号
        self.video_thread.angle.connect(update_angle_display)
        self.video_thread.state.connect(lambda state: self.lineEdit_status.setText(state))
        self.video_thread.count.connect(self.on_video_count_signal)
        self.video_thread.frame_ready.connect(
            lambda frame, thread=self.video_thread, label=self.label_show: self.update_video_frame(thread, label, frame)
        )
        self.video_thread.current_name.connect(lambda name:self.lineEdit_currentName.setText(f'{name}'))
        self.video_thread.current_name.connect(lambda name: self.get_class(f'{name}'))
        self.video_thread.score_list.connect(lambda score:self.update_table(score))

        # 连接角度评估页面的信号
        self.video_thread.angle.connect(lambda angle: self.update_angle_evaluation_display(
            self.current_sports or "未知动作", angle, None, None))
        self.video_thread.state.connect(lambda state: self.update_angle_evaluation_display(
            None, None, state, None))
        # 连接到评估结果表格
        self.video_thread.evaluation_result.connect(self.add_evaluation_to_table)
        self.video_thread.correction_feedback.connect(self.on_correction_feedback)
        # 连接骨架数据信号到实时骨架组件
        if hasattr(self, 'main_skeleton_widget'):
            # 【修复】先断开旧的连接（如果存在），避免重复连接导致闪退
            try:
                self.video_thread.skeleton_data.disconnect(self.main_skeleton_widget.update_frame)
            except:
                pass  # 如果没有旧连接，忽略错误
            
            try:
                self.main_skeleton_widget.highlighted_points_changed.disconnect()
            except:
                pass  # 如果没有旧连接，忽略错误
            
            # 重新连接信号
            self.video_thread.skeleton_data.connect(self.main_skeleton_widget.update_frame)
            self.video_thread.skeleton_data.connect(lambda landmarks, image: self.append_active_correction_angle_from_landmarks(landmarks))
            # print("骨架数据信号已连接到main_skeleton_widget")  # 注释掉启动日志
            
            # 连接高亮信号：静态骨架选点 -> 视频线程高亮显示
            self.main_skeleton_widget.highlighted_points_changed.connect(self.video_thread.set_highlighted_points)
            # print("高亮信号已连接：静态骨架 -> 视频线程")  # 注释掉启动日志
        else:
            print("警告：未找到main_skeleton_widget，骨架数据信号未连接")
        #self.video_thread.count.connect(self.read_count)
        # 连接update_slider信号到槽函数，用于更新滑块位置
        #self.video_thread.update_slider.connect(self.update_slider_position)
        #发送给子线程
        self.maxAngle.connect(self.video_thread.set_maxAngle) #角度
        self.minAngle.connect(self.video_thread.set_minAngle)
        self.minDet.connect(self.video_thread.set_min_detection_confidence)
        self.minTra.connect(self.video_thread.set_min_tracking_confidence)
        #启动
        if self.model_disabled:
            self.apply_manual_action_to_threads()

        # 【新增】根据当前动作，自动高亮已配置的关节点
        try:
            current_action = manual_action if manual_action else self.current_sports
            if current_action and hasattr(self, 'angle_settings_manager'):
                settings = self.angle_settings_manager.get_action_settings(current_action)
                if settings:
                    joint_points = settings.get('joint_points', [])
                    if joint_points:
                        from utils.skeleton_loader import get_landmark_indices_from_names
                        joint_indices = get_landmark_indices_from_names(joint_points)
                        self.current_selected_joint_points = list(joint_points)

                        # 设置静态骨架的橙色高亮
                        if hasattr(self, 'main_skeleton_widget') and self.main_skeleton_widget:
                            self.main_skeleton_widget.set_annotated_points(joint_indices)

                            # 设置实时视频的黄色+红色高亮（合并用户选择的点和动作配置的点）
                            selected = getattr(self.main_skeleton_widget, 'selected_points', [])
                            combined = list(set(selected + joint_indices))
                            self.video_thread.set_highlighted_points(combined)
                        else:
                            # 如果没有静态骨架组件，只更新视频
                            self.video_thread.set_highlighted_points(joint_indices)
                    else:
                        self.current_selected_joint_points = []
                        # 如果没有配置关节点，清除高亮（这不影响视频播放）
                        if hasattr(self, 'main_skeleton_widget') and self.main_skeleton_widget:
                            self.main_skeleton_widget.set_annotated_points([])
                        self.video_thread.set_highlighted_points([])
                        logger.log_warning(f"动作 '{current_action}' 没有配置关节点，视频仍会正常播放")
        except Exception as e:
            logger.log_error('设置高亮关节点失败', e)
            logger.log_warning(f"设置高亮失败但不影响视频播放: {e}")

        print("[video] preparing to start video thread...")
        try:
            self.video_thread.start()
            write_log("VideoThread 已启动")
            print("[video] video thread started")
        except Exception as start_exc:
            logger.log_error('VideoThread启动失败', start_exc)
            write_exception("VideoThread 启动失败", start_exc)
            print(f"[video] failed to start video thread: {start_exc}")
            import traceback
            traceback.print_exc()
            return

    def update_table(self, score):
        if len(score) == 4:
            # 获取表格的当前行数
            row_count = self.tableWidget.rowCount()
            # 在表格末尾插入新行
            self.tableWidget.insertRow(row_count)

            # 将列表中的元素分别写入表格的第0，1，2，3列
            for col, value in enumerate(score):
                item = QtWidgets.QTableWidgetItem(str(value))
                self.tableWidget.setItem(row_count, col, item)

            # 滚动表格到底部
            scroll_bar = self.tableWidget.verticalScrollBar()
            scroll_bar.setValue(scroll_bar.maximum())

    def append_angle_value(self, angle):
        if not hasattr(self, 'angle_values'):
            return
        try:
            values = list(getattr(self, 'angle_value_buffers', {}).get('main', []))
            values.append(float(angle))
            if len(values) > 1000:
                values = values[-1000:]
            self.angle_value_buffers['main'] = values
            if self.get_active_angle_buffer_key() == 'main':
                self.angle_values = list(values)
        except Exception as exc:
            write_log(f"追加角度数字失败: {exc}", "WARN")

    def append_active_correction_angle_from_landmarks(self, landmarks):
        if getattr(self, 'active_angle_item_type', 'main') != 'correction':
            return
        index = getattr(self, 'active_correction_rule_index', None)
        if index is None:
            return
        rules = self.get_current_correction_rules()
        if not (0 <= index < len(rules)):
            return
        joint_names = rules[index].get('joint_points', [])
        if not isinstance(joint_names, list) or len(joint_names) != 3:
            return
        try:
            from utils.skeleton_loader import get_landmark_indices_from_names
            point_indices = get_landmark_indices_from_names(joint_names)
            if len(point_indices) != 3:
                return
            points = []
            landmark_list = landmarks.landmark if hasattr(landmarks, 'landmark') else landmarks
            for point_idx in point_indices:
                landmark = landmark_list[point_idx]
                if hasattr(landmark, 'x'):
                    points.append([landmark.x, landmark.y])
                else:
                    points.append([landmark['x'], landmark['y']])
            result = build_angle_measurement(points)
            if result is None:
                return
            value = float(result.get('value'))
            key = self.get_active_angle_buffer_key()
            values = getattr(self, 'angle_value_buffers', {}).get(key, [])
            values.append(value)
            if len(values) > 1000:
                values = values[-1000:]
            self.angle_value_buffers[key] = values
            self.angle_values = list(values)
        except Exception as exc:
            write_log(f"追加子角度波线失败: {exc}", "WARN")

    def get_active_angle_buffer_key(self):
        if getattr(self, 'active_angle_item_type', 'main') == 'correction':
            index = getattr(self, 'active_correction_rule_index', None)
            if index is not None:
                return f'correction:{index}'
        return 'main'

    def load_active_angle_buffer(self):
        key = self.get_active_angle_buffer_key()
        self.angle_values = list(getattr(self, 'angle_value_buffers', {}).get(key, []))

    def open_angle_wave_dialog(self):
        self.load_active_angle_buffer()
        values = getattr(self, 'angle_values', [])
        if not values:
            QtWidgets.QMessageBox.information(self, "提示", "暂无角度数据，请先播放视频。")
            return
        line_config = None
        if getattr(self, 'active_angle_item_type', 'main') == 'correction':
            threshold_mode = 'max'
            rules = self.get_current_correction_rules()
            index = getattr(self, 'active_correction_rule_index', None)
            if index is not None and 0 <= index < len(rules):
                threshold_mode = rules[index].get('threshold_mode', 'max')
            line_config = {
                'target_angle': ('目标角度', '#d32f2f' if threshold_mode == 'max' else '#1976d2'),
            }
        dialog = AngleWaveDialog(values, self, self.current_sports, self.get_current_angle_line_values(), line_config=line_config)
        dialog.angle_value_selected.connect(self.on_angle_wave_value_selected)
        dialog.exec_()

    def get_current_angle_line_values(self):
        settings = {}
        action_name = getattr(self, 'current_sports', None)
        try:
            if action_name and hasattr(self, 'angle_settings_manager'):
                settings = self.angle_settings_manager.get_action_settings(action_name) or {}
                if getattr(self, 'active_angle_item_type', 'main') == 'correction':
                    rules = settings.get('correction_rules', [])
                    index = getattr(self, 'active_correction_rule_index', None)
                    if isinstance(rules, list) and index is not None and 0 <= index < len(rules):
                        rule = rules[index]
                        target_angle = rule.get('target_angle')
                        if target_angle is None:
                            mode = rule.get('threshold_mode')
                            target_angle = rule.get('min_angle') if mode == 'min' else rule.get('max_angle')
                        return {
                            'target_angle': target_angle,
                        }
        except Exception:
            settings = {}
        return {
            'max_angle': settings.get('max_angle'),
            'min_angle': settings.get('min_angle'),
            'ideal_max_angle': settings.get('ideal_max_angle', settings.get('max_angle')),
            'ideal_min_angle': settings.get('ideal_min_angle', settings.get('min_angle')),
        }

    def _get_angle_editor_value(self, field, fallback=0):
        spinbox = getattr(self, f'spb_{field}', None)
        if spinbox is not None:
            return float(spinbox.value())
        values = self.get_current_angle_line_values()
        value = values.get(field)
        try:
            return float(value)
        except (TypeError, ValueError):
            return float(fallback)

    def load_main_angle_editor_settings(self, action_name=None):
        action_name = action_name or getattr(self, 'current_sports', None)
        if not action_name or not hasattr(self, 'angle_settings_manager'):
            return
        try:
            self.angle_settings_manager.reload()
            settings = self.angle_settings_manager.get_action_settings(action_name) or {}
            field_defaults = self.get_current_angle_line_values()
            if getattr(self, 'active_angle_item_type', 'main') == 'main':
                field_defaults.update({
                    'ideal_max_angle': settings.get('ideal_max_angle', settings.get('max_angle', 160)),
                    'ideal_min_angle': settings.get('ideal_min_angle', settings.get('min_angle', 60)),
                })
            for field, value in field_defaults.items():
                spinbox = getattr(self, f'spb_{field}', None)
                if spinbox is not None:
                    spinbox.blockSignals(True)
                    spinbox.setValue(self._coerce_spinbox_int(value, spinbox.value()))
                    spinbox.blockSignals(False)
            self.update_angle_editor_mode()
        except Exception as exc:
            print(f"加载主界面角度编辑框失败: {exc}")

    def save_main_angle_editor_settings(self, replay=False):
        action_name = getattr(self, 'current_sports', None)
        if not action_name:
            QtWidgets.QMessageBox.information(self, "提示", "请先播放视频并识别/选择当前动作。")
            return
        if not hasattr(self, 'angle_settings_manager'):
            return
        try:
            if getattr(self, 'active_angle_item_type', 'main') == 'correction':
                self.save_active_correction_rule_settings(replay=replay)
                return
            settings = {
                'max_angle': self._get_angle_editor_value('max_angle', 160),
                'min_angle': self._get_angle_editor_value('min_angle', 60),
                'ideal_max_angle': self._get_angle_editor_value('ideal_max_angle', self._get_angle_editor_value('max_angle', 160)),
                'ideal_min_angle': self._get_angle_editor_value('ideal_min_angle', self._get_angle_editor_value('min_angle', 60)),
            }
            self.angle_settings_manager.update_action_settings(action_name, settings)
            self.angle_settings_manager.save_settings()
            self.load_main_angle_editor_settings(action_name)
            self._set_spinbox_int_value(self.spb_maxAngle, settings['max_angle'], 160)
            self._set_spinbox_int_value(self.spb_minAngle, settings['min_angle'], 60)
            if hasattr(self, 'video_thread') and self.video_thread:
                self.video_thread.set_maxAngle(settings['max_angle'])
                self.video_thread.set_minAngle(settings['min_angle'])
            if hasattr(self, 'plainTextEdit'):
                self.plainTextEdit.appendPlainText(
                    f"已保存 {action_name} 角度设置：计数 {settings['min_angle']:.0f}-{settings['max_angle']:.0f}°，"
                    f"评分 {settings['ideal_min_angle']:.0f}-{settings['ideal_max_angle']:.0f}°"
                )
            if replay and getattr(self, 'current_video_path', None):
                self.replay()
        except Exception as exc:
            QtWidgets.QMessageBox.warning(self, "保存失败", f"保存角度设置失败：{exc}")

    def save_active_correction_rule_settings(self, replay=False):
        action_name = getattr(self, 'current_sports', None)
        index = getattr(self, 'active_correction_rule_index', None)
        if index is None:
            return
        settings = self.angle_settings_manager.get_action_settings(action_name) or {}
        rules = settings.get('correction_rules', [])
        if not isinstance(rules, list) or not (0 <= index < len(rules)):
            return
        rule = dict(rules[index])
        mode_widget = getattr(self, 'combo_correction_threshold_mode', None)
        threshold_mode = mode_widget.currentData() if mode_widget is not None else rule.get('threshold_mode', 'max')
        if threshold_mode not in ('max', 'min'):
            threshold_mode = 'max'
        rule['threshold_mode'] = threshold_mode
        rule['target_angle'] = self._get_angle_editor_value('target_angle', rule.get('max_angle', 180) if threshold_mode == 'max' else rule.get('min_angle', 0))
        if threshold_mode == 'max':
            rule['max_angle'] = rule['target_angle']
        else:
            rule['min_angle'] = rule['target_angle']
        fail_count_widget = getattr(self, 'spb_fail_count_threshold', None)
        if fail_count_widget is not None:
            rule['fail_count_threshold'] = int(fail_count_widget.value())
        else:
            rule['fail_count_threshold'] = max(1, int(rule.get('fail_count_threshold', 1) or 1))
        success_count_widget = getattr(self, 'spb_success_count_threshold', None)
        if success_count_widget is not None:
            rule['success_count_threshold'] = int(success_count_widget.value())
        else:
            rule['success_count_threshold'] = max(1, int(rule.get('success_count_threshold', 2) or 2))
        prompt_widget = getattr(self, 'edit_correction_prompt', None)
        if prompt_widget is not None:
            rule['voice_prompt'] = prompt_widget.toPlainText().strip()
        recovery_widget = getattr(self, 'edit_recovery_prompt', None)
        if recovery_widget is not None:
            rule['recovery_prompt'] = recovery_widget.toPlainText().strip()
        name_widget = getattr(self, 'edit_correction_name', None)
        if name_widget is not None and name_widget.text().strip():
            rule['name'] = name_widget.text().strip()
        rules[index] = rule
        settings['correction_rules'] = rules
        self.angle_settings_manager.update_action_settings(action_name, settings)
        self.angle_settings_manager.save_settings()
        self.refresh_angle_item_tabs()
        self.select_angle_item('correction', index)
        if hasattr(self, 'plainTextEdit'):
            mode_text = "最大角度至少达到" if threshold_mode == 'max' else "最小角度至多达到"
            self.plainTextEdit.appendPlainText(
                f"已保存 {action_name} 的 {rule.get('name', f'子角度条件{index + 1}')}："
                f"{mode_text} {float(rule['target_angle']):.0f}°，"
                f"连续不达标 {int(rule.get('fail_count_threshold', 1))} 次提示，"
                f"连续达标 {int(rule.get('success_count_threshold', 2))} 次恢复"
            )
        if replay and getattr(self, 'current_video_path', None):
            self.replay()

    def on_angle_wave_value_selected(self, field, value):
        spinbox = getattr(self, f'spb_{field}', None)
        if spinbox is not None:
            spinbox.setValue(self._coerce_spinbox_int(value, spinbox.value()))
        self.save_main_angle_editor_settings(replay=False)

    def on_correction_feedback(self, payload):
        prompt = str(payload.get('voice_prompt') or '').strip()
        if not prompt:
            return
        rule_name = payload.get('rule_name', '子角度')
        angle = payload.get('angle')
        target_angle = payload.get('target_angle')
        threshold_mode = payload.get('threshold_mode', 'max')
        mode_text = "最大角度" if threshold_mode == 'max' else "最小角度"
        compare_text = "应达到" if threshold_mode == 'max' else "应低于"
        feedback_type = payload.get('feedback_type', 'fail')
        if hasattr(self, 'plainTextEdit'):
            try:
                if feedback_type == 'recovery':
                    self.plainTextEdit.appendPlainText(
                        f"动作纠正恢复：{rule_name} 连续达标，"
                        f"本次{mode_text}{float(angle):.1f}°，提示：{prompt}"
                    )
                else:
                    fail_count = payload.get('fail_count')
                    fail_threshold = payload.get('fail_count_threshold')
                    count_text = f"连续{fail_count}/{fail_threshold}次，" if fail_count and fail_threshold else ""
                    self.plainTextEdit.appendPlainText(
                        f"动作纠正：{rule_name} {count_text}本次{mode_text}{float(angle):.1f}°，"
                        f"{compare_text}{float(target_angle):.0f}°，提示：{prompt}"
                    )
            except Exception:
                self.plainTextEdit.appendPlainText(f"动作纠正：{prompt}")
        self.speak_realtime(prompt, force=True)

    def apply_selected_joint_points_from_panel(self, point_indices):
        if not point_indices or len(point_indices) != 3:
            return
        if getattr(self, 'active_angle_item_type', 'main') == 'correction':
            self.apply_selected_points_to_active_correction_rule(point_indices)
            return
        if getattr(self, 'pending_correction_rule_mode', False):
            self.add_correction_rule_from_panel_points(point_indices)
            return
        action_name = getattr(self, 'current_sports', None)
        if not action_name:
            if hasattr(self, 'plainTextEdit'):
                self.plainTextEdit.appendPlainText("请先播放视频并识别/选择当前动作，再保存三点配置。")
            return
        if not hasattr(self, 'angle_settings_manager'):
            return
        try:
            from utils.skeleton_loader import get_landmark_names_from_indices
            joint_names = get_landmark_names_from_indices(list(point_indices))
            if len(joint_names) != 3:
                raise ValueError(f"无法转换关节点编号: {point_indices}")
            settings = self.angle_settings_manager.get_action_settings(action_name) or {}
            settings['joint_points'] = joint_names
            self.angle_settings_manager.update_action_settings(action_name, settings)
            self.angle_settings_manager.save_settings()
            self.current_selected_joint_points = joint_names
            if hasattr(self, 'main_skeleton_widget'):
                self.main_skeleton_widget.annotated_points = list(point_indices)
                self.main_skeleton_widget.selected_points = []
                self.main_skeleton_widget.set_annotated_points(list(point_indices))
                if hasattr(self.main_skeleton_widget, 'update_button_styles'):
                    self.main_skeleton_widget.update_button_styles()
            self.angle_values = []
            if hasattr(self, 'plainTextEdit'):
                self.plainTextEdit.appendPlainText(
                    f"已保存 {action_name} 的三点配置：{' -> '.join(joint_names)}，已清空旧波线数据并重播。"
                )
            if getattr(self, 'current_video_path', None):
                self.replay()
        except Exception as exc:
            if hasattr(self, 'plainTextEdit'):
                self.plainTextEdit.appendPlainText(f"保存三点配置失败: {exc}")

    def apply_selected_points_to_active_correction_rule(self, point_indices):
        action_name = getattr(self, 'current_sports', None)
        index = getattr(self, 'active_correction_rule_index', None)
        if not action_name or index is None or not hasattr(self, 'angle_settings_manager'):
            return
        try:
            from utils.skeleton_loader import get_landmark_names_from_indices
            joint_names = get_landmark_names_from_indices(list(point_indices))
            if len(joint_names) != 3:
                raise ValueError(f"无法转换关节点编号: {point_indices}")
            settings = self.angle_settings_manager.get_action_settings(action_name) or {}
            rules = settings.get('correction_rules', [])
            if not isinstance(rules, list) or not (0 <= index < len(rules)):
                return
            rule = dict(rules[index])
            rule['joint_points'] = joint_names
            if not rule.get('name'):
                rule['name'] = f"子角度条件{index + 1}"
            rules[index] = rule
            settings['correction_rules'] = rules
            self.angle_settings_manager.update_action_settings(action_name, settings)
            self.angle_settings_manager.save_settings()
            if hasattr(self, 'main_skeleton_widget'):
                self.main_skeleton_widget.selected_points = []
                self.main_skeleton_widget.set_annotated_points(list(point_indices))
            key = self.get_active_angle_buffer_key()
            self.angle_value_buffers[key] = []
            self.angle_values = []
            self.select_angle_item('correction', index)
            self.refresh_angle_item_tabs()
            self.select_angle_item('correction', index)
            if hasattr(self, 'plainTextEdit'):
                self.plainTextEdit.appendPlainText(
                    f"已保存 {action_name} 的 {rule.get('name')} 关键点：{' -> '.join(joint_names)}，已清空该子角度波线并重播。"
                )
            if getattr(self, 'current_video_path', None):
                self.replay()
        except Exception as exc:
            if hasattr(self, 'plainTextEdit'):
                self.plainTextEdit.appendPlainText(f"保存子角度关键点失败: {exc}")

    def get_current_correction_rules(self, action_name=None):
        action_name = action_name or getattr(self, 'current_sports', None)
        if not action_name or not hasattr(self, 'angle_settings_manager'):
            return []
        try:
            settings = self.angle_settings_manager.get_action_settings(action_name) or {}
            rules = settings.get('correction_rules', [])
            return [dict(rule) for rule in rules if isinstance(rule, dict)]
        except Exception:
            return []

    def refresh_angle_item_tabs(self):
        tab_bar = getattr(self, 'angle_item_tabs', None)
        if tab_bar is None:
            return
        tab_bar.blockSignals(True)
        while tab_bar.count() > 0:
            tab_bar.removeTab(0)
        tab_bar.addTab("主角度")
        for idx, rule in enumerate(self.get_current_correction_rules(), start=1):
            tab_bar.addTab(rule.get('name') or f"子角度条件{idx}")
        tab_bar.addTab("+")
        active_type = getattr(self, 'active_angle_item_type', 'main')
        active_index = getattr(self, 'active_correction_rule_index', None)
        if active_type == 'correction' and active_index is not None and active_index + 1 < tab_bar.count() - 1:
            tab_bar.setCurrentIndex(active_index + 1)
        else:
            tab_bar.setCurrentIndex(0)
        tab_bar.blockSignals(False)

    def on_angle_item_tab_changed(self, tab_index):
        rules = self.get_current_correction_rules()
        if tab_index == 0:
            self.select_angle_item('main', None)
            return
        if tab_index == len(rules) + 1:
            self.create_correction_rule_tab()
            return
        self.select_angle_item('correction', tab_index - 1)

    def on_angle_item_tab_context_menu(self, pos):
        tab_bar = getattr(self, 'angle_item_tabs', None)
        if tab_bar is None:
            return
        tab_index = tab_bar.tabAt(pos)
        rules = self.get_current_correction_rules()
        if tab_index <= 0 or tab_index >= len(rules) + 1:
            return
        menu = QtWidgets.QMenu(tab_bar)
        delete_action = menu.addAction("删除该配置")
        global_pos = tab_bar.mapToGlobal(pos)
        selected_action = menu.exec_(global_pos)
        if selected_action == delete_action:
            self.delete_correction_rule_by_index(tab_index - 1)

    def delete_correction_rule_by_index(self, index):
        action_name = getattr(self, 'current_sports', None)
        if not action_name or not hasattr(self, 'angle_settings_manager'):
            return
        settings = self.angle_settings_manager.get_action_settings(action_name) or {}
        rules = self.get_current_correction_rules(action_name)
        if not (0 <= index < len(rules)):
            return
        removed = rules.pop(index)
        settings['correction_rules'] = rules
        self.angle_settings_manager.update_action_settings(action_name, settings)
        self.angle_settings_manager.save_settings()

        old_buffers = dict(getattr(self, 'angle_value_buffers', {}))
        rebuilt_buffers = {}
        for key, values in old_buffers.items():
            if key == f'correction:{index}':
                continue
            if key.startswith('correction:'):
                try:
                    old_index = int(key.split(':', 1)[1])
                    if old_index > index:
                        rebuilt_buffers[f'correction:{old_index - 1}'] = values
                    else:
                        rebuilt_buffers[key] = values
                except Exception:
                    continue
            else:
                rebuilt_buffers[key] = values
        self.angle_value_buffers = rebuilt_buffers

        self.active_angle_item_type = 'main'
        self.active_correction_rule_index = None
        self.angle_values = []
        self.refresh_correction_rules_list()
        self.refresh_angle_item_tabs()
        self.select_angle_item('main', None)
        if hasattr(self, 'plainTextEdit'):
            self.plainTextEdit.appendPlainText(f"已删除子角度配置：{removed.get('name', '')}")
        if getattr(self, 'current_video_path', None):
            self.replay()

    def create_correction_rule_tab(self):
        action_name = getattr(self, 'current_sports', None)
        if not action_name or not hasattr(self, 'angle_settings_manager'):
            QMessageBox.information(self, "提示", "请先播放视频并识别/选择当前动作。")
            self.refresh_angle_item_tabs()
            return
        rules = self.get_current_correction_rules(action_name)
        new_index = len(rules)
        rule = {
            "name": f"子角度条件{new_index + 1}",
            "joint_points": [],
            "threshold_mode": "max",
            "target_angle": 180.0,
            "fail_count_threshold": 1,
            "success_count_threshold": 2,
            "voice_prompt": "",
            "recovery_prompt": "",
            "enabled": True,
        }
        settings = self.angle_settings_manager.get_action_settings(action_name) or {}
        rules.append(rule)
        settings['correction_rules'] = rules
        self.angle_settings_manager.update_action_settings(action_name, settings)
        self.angle_settings_manager.save_settings()
        self.refresh_angle_item_tabs()
        self.select_angle_item('correction', new_index)

    def select_angle_item(self, item_type='main', index=None):
        self.active_angle_item_type = item_type
        self.active_correction_rule_index = index
        self.load_active_angle_buffer()
        self.load_main_angle_editor_settings()
        self.update_angle_editor_mode()
        self.update_active_angle_highlight()

    def update_active_angle_highlight(self):
        if not hasattr(self, 'main_skeleton_widget'):
            return
        try:
            if getattr(self, 'active_angle_item_type', 'main') == 'correction':
                rules = self.get_current_correction_rules()
                index = getattr(self, 'active_correction_rule_index', None)
                if index is not None and 0 <= index < len(rules):
                    from utils.skeleton_loader import get_landmark_indices_from_names
                    point_indices = get_landmark_indices_from_names(rules[index].get('joint_points', []))
                    self.main_skeleton_widget.set_annotated_points(point_indices)
                    return
            action_name = getattr(self, 'current_sports', None)
            settings = self.angle_settings_manager.get_action_settings(action_name) if action_name and hasattr(self, 'angle_settings_manager') else {}
            from utils.skeleton_loader import get_landmark_indices_from_names
            self.main_skeleton_widget.set_annotated_points(get_landmark_indices_from_names(settings.get('joint_points', [])))
        except Exception as exc:
            print(f"更新当前角度项高亮失败: {exc}")

    def update_angle_editor_mode(self):
        is_correction = getattr(self, 'active_angle_item_type', 'main') == 'correction'
        for field in ('max_angle', 'min_angle', 'ideal_max_angle', 'ideal_min_angle'):
            widget = getattr(self, f'spb_{field}', None)
            label = getattr(self, f'label_{field}', None)
            if widget is not None:
                widget.setVisible(not is_correction)
            if label is not None:
                label.setVisible(not is_correction)
        prompt_widget = getattr(self, 'edit_correction_prompt', None)
        prompt_label = getattr(self, 'label_correction_prompt', None)
        name_widget = getattr(self, 'edit_correction_name', None)
        name_label = getattr(self, 'label_correction_name', None)
        target_widget = getattr(self, 'spb_target_angle', None)
        target_label = getattr(self, 'label_target_angle', None)
        mode_widget = getattr(self, 'combo_correction_threshold_mode', None)
        mode_label = getattr(self, 'label_correction_threshold_mode', None)
        fail_count_widget = getattr(self, 'spb_fail_count_threshold', None)
        fail_count_label = getattr(self, 'label_fail_count_threshold', None)
        success_count_widget = getattr(self, 'spb_success_count_threshold', None)
        success_count_label = getattr(self, 'label_success_count_threshold', None)
        recovery_widget = getattr(self, 'edit_recovery_prompt', None)
        recovery_label = getattr(self, 'label_recovery_prompt', None)
        for widget in (
            prompt_widget, prompt_label, name_widget, name_label,
            target_widget, target_label, mode_widget, mode_label,
            fail_count_widget, fail_count_label, success_count_widget, success_count_label,
            recovery_widget, recovery_label
        ):
            if widget is not None:
                widget.setVisible(is_correction)
        if is_correction:
            rules = self.get_current_correction_rules()
            index = getattr(self, 'active_correction_rule_index', None)
            rule = rules[index] if index is not None and 0 <= index < len(rules) else {}
            threshold_mode = rule.get('threshold_mode', 'max')
            if threshold_mode not in ('max', 'min'):
                threshold_mode = 'max'
            target_angle = rule.get('target_angle')
            if target_angle is None:
                target_angle = rule.get('min_angle') if threshold_mode == 'min' else rule.get('max_angle')
            if target_angle is None:
                target_angle = 0 if threshold_mode == 'min' else 180
            if mode_widget is not None:
                mode_widget.blockSignals(True)
                mode_index = mode_widget.findData(threshold_mode)
                mode_widget.setCurrentIndex(max(0, mode_index))
                mode_widget.blockSignals(False)
            if target_widget is not None:
                target_widget.blockSignals(True)
                target_widget.setValue(self._coerce_spinbox_int(target_angle, target_widget.value()))
                target_widget.blockSignals(False)
            if fail_count_widget is not None:
                fail_count_widget.blockSignals(True)
                fail_count_widget.setValue(max(1, self._coerce_spinbox_int(rule.get('fail_count_threshold', 1), 1)))
                fail_count_widget.blockSignals(False)
            if success_count_widget is not None:
                success_count_widget.blockSignals(True)
                success_count_widget.setValue(max(1, self._coerce_spinbox_int(rule.get('success_count_threshold', 2), 2)))
                success_count_widget.blockSignals(False)
            if target_label is not None:
                target_label.setStyleSheet(
                    f"color: {'#d32f2f' if threshold_mode == 'max' else '#1976d2'}; font-weight: bold;"
                )
            if prompt_widget is not None:
                prompt_widget.blockSignals(True)
                prompt_widget.setPlainText(rule.get('voice_prompt', ''))
                prompt_widget.blockSignals(False)
            if recovery_widget is not None:
                recovery_widget.blockSignals(True)
                recovery_widget.setPlainText(rule.get('recovery_prompt', ''))
                recovery_widget.blockSignals(False)
            if name_widget is not None:
                name_widget.blockSignals(True)
                name_widget.setText(rule.get('name', f"子角度条件{(index or 0) + 1}"))
                name_widget.blockSignals(False)
        self.update_correction_target_style()

    def update_correction_target_style(self):
        target_label = getattr(self, 'label_target_angle', None)
        mode_widget = getattr(self, 'combo_correction_threshold_mode', None)
        if target_label is None or mode_widget is None:
            return
        threshold_mode = mode_widget.currentData() or 'max'
        target_label.setStyleSheet(
            f"color: {'#d32f2f' if threshold_mode == 'max' else '#1976d2'}; font-weight: bold;"
        )

    def refresh_correction_rules_list(self):
        list_widget = getattr(self, 'list_correction_rules', None)
        if list_widget is None:
            return
        list_widget.clear()
        for idx, rule in enumerate(self.get_current_correction_rules(), start=1):
            joints = " -> ".join(rule.get('joint_points', []))
            mode = rule.get('threshold_mode', 'max')
            target = rule.get('target_angle')
            if target is None:
                target = rule.get('min_angle') if mode == 'min' else rule.get('max_angle')
            mode_text = "最大≥" if mode == 'max' else "最小≤"
            fail_count = max(1, int(rule.get('fail_count_threshold', 1) or 1))
            success_count = max(1, int(rule.get('success_count_threshold', 2) or 2))
            prompt = rule.get('voice_prompt', '')
            text = f"{idx}. {rule.get('name', '子角度')} [{mode_text}{float(target or 0):.0f}° 失败{fail_count}次/恢复{success_count}次] {joints}｜{prompt}"
            item = QListWidgetItem(text)
            item.setData(Qt.UserRole, idx - 1)
            list_widget.addItem(item)

    def begin_add_correction_rule(self):
        action_name = getattr(self, 'current_sports', None)
        if not action_name:
            QMessageBox.information(self, "提示", "请先播放视频并识别/选择当前动作。")
            return
        self.pending_correction_rule_mode = True
        if hasattr(self, 'main_skeleton_widget'):
            self.main_skeleton_widget.selected_points = []
            self.main_skeleton_widget.update_button_styles()
        if hasattr(self, 'plainTextEdit'):
            self.plainTextEdit.appendPlainText("请在人体关键点图中选择3个点，作为新的子角度纠错条件。")

    def add_correction_rule_from_panel_points(self, point_indices):
        try:
            from utils.skeleton_loader import get_landmark_names_from_indices
            joint_names = get_landmark_names_from_indices(list(point_indices))
            if len(joint_names) != 3:
                raise ValueError(f"无法转换关节点编号: {point_indices}")
            dialog = CorrectionRuleDialog(self, joint_points=joint_names)
            if dialog.exec_() != QDialog.Accepted:
                return
            self.save_correction_rule(dialog.get_rule())
        except Exception as exc:
            QMessageBox.warning(self, "保存失败", f"新增子角度条件失败：{exc}")
        finally:
            self.pending_correction_rule_mode = False
            if hasattr(self, 'main_skeleton_widget'):
                self.main_skeleton_widget.selected_points = []
                self.main_skeleton_widget.update_button_styles()

    def save_correction_rule(self, rule, index=None):
        action_name = getattr(self, 'current_sports', None)
        if not action_name or not hasattr(self, 'angle_settings_manager'):
            return
        settings = self.angle_settings_manager.get_action_settings(action_name) or {}
        rules = settings.get('correction_rules', [])
        if not isinstance(rules, list):
            rules = []
        rules = [dict(item) for item in rules if isinstance(item, dict)]
        if index is None:
            rules.append(rule)
        elif 0 <= index < len(rules):
            rules[index] = rule
        settings['correction_rules'] = rules
        self.angle_settings_manager.update_action_settings(action_name, settings)
        self.angle_settings_manager.save_settings()
        self.refresh_correction_rules_list()
        if hasattr(self, 'plainTextEdit'):
            self.plainTextEdit.appendPlainText(f"已保存 {action_name} 的子角度纠错条件：{rule.get('name')}")

    def edit_selected_correction_rule(self):
        list_widget = getattr(self, 'list_correction_rules', None)
        if list_widget is None or not list_widget.currentItem():
            QMessageBox.information(self, "提示", "请先选择一个子角度条件。")
            return
        index = int(list_widget.currentItem().data(Qt.UserRole))
        rules = self.get_current_correction_rules()
        if index < 0 or index >= len(rules):
            return
        dialog = CorrectionRuleDialog(self, rule=rules[index])
        if dialog.exec_() == QDialog.Accepted:
            self.save_correction_rule(dialog.get_rule(), index=index)

    def delete_selected_correction_rule(self):
        list_widget = getattr(self, 'list_correction_rules', None)
        if list_widget is None or not list_widget.currentItem():
            QMessageBox.information(self, "提示", "请先选择一个子角度条件。")
            return
        index = int(list_widget.currentItem().data(Qt.UserRole))
        self.delete_correction_rule_by_index(index)

    def clear_active_correction_points(self):
        action_name = getattr(self, 'current_sports', None)
        index = getattr(self, 'active_correction_rule_index', None)
        if not action_name or index is None or not hasattr(self, 'angle_settings_manager'):
            return
        settings = self.angle_settings_manager.get_action_settings(action_name) or {}
        rules = settings.get('correction_rules', [])
        if isinstance(rules, list) and 0 <= index < len(rules):
            rule = dict(rules[index])
            rule['joint_points'] = []
            rules[index] = rule
            settings['correction_rules'] = rules
            self.angle_settings_manager.update_action_settings(action_name, settings)
            self.angle_settings_manager.save_settings()
            self.angle_value_buffers[self.get_active_angle_buffer_key()] = []
            self.angle_values = []
            self.select_angle_item('correction', index)
            if hasattr(self, 'plainTextEdit'):
                self.plainTextEdit.appendPlainText(f"已清除 {rule.get('name', '子角度条件')} 的关键点。")

    def setup_validation_tab(self):
        self.tab_validation = QtWidgets.QWidget()
        layout = QtWidgets.QVBoxLayout(self.tab_validation)
        layout.setSpacing(12)
        layout.setContentsMargins(12, 12, 12, 12)
        instruction = QtWidgets.QLabel('校验模式：请选择移动端导出包进行验证，随后可使用本地视频或摄像头检验动作识别效果。')
        instruction.setWordWrap(True)
        layout.addWidget(instruction)

        path_layout = QtWidgets.QHBoxLayout()
        self.btn_validation_select_folder = QtWidgets.QPushButton('选择导出包文件夹')
        path_layout.addWidget(self.btn_validation_select_folder)
        self.lineEdit_validation_folder = QtWidgets.QLineEdit()
        self.lineEdit_validation_folder.setReadOnly(True)
        path_layout.addWidget(self.lineEdit_validation_folder, 1)
        layout.addLayout(path_layout)

        status_group = QtWidgets.QGroupBox('资源文件状态')
        status_layout = QtWidgets.QFormLayout(status_group)
        self.label_validation_model = QtWidgets.QLabel('未加载')
        status_layout.addRow('模型文件:', self.label_validation_model)
        self.label_validation_angle = QtWidgets.QLabel('未加载')
        status_layout.addRow('角度参数:', self.label_validation_angle)
        self.label_validation_mapping = QtWidgets.QLabel('未加载')
        status_layout.addRow('动作映射:', self.label_validation_mapping)
        self.label_validation_sports = QtWidgets.QLabel('未提供')
        status_layout.addRow('自定义动作:', self.label_validation_sports)
        layout.addWidget(status_group)

        action_layout = QtWidgets.QHBoxLayout()
        action_layout.addWidget(QtWidgets.QLabel('校验模式:'))
        self.combo_validation_action = QtWidgets.QComboBox()
        self.combo_validation_action.addItem(AUTO_DETECT_LABEL)
        action_layout.addWidget(self.combo_validation_action, 1)
        layout.addLayout(action_layout)

        threshold_form = QtWidgets.QFormLayout()
        self.lineEdit_validation_max_angle = QtWidgets.QLineEdit('--')
        self.lineEdit_validation_max_angle.setReadOnly(True)
        threshold_form.addRow('最大阈值:', self.lineEdit_validation_max_angle)
        self.lineEdit_validation_min_angle = QtWidgets.QLineEdit('--')
        self.lineEdit_validation_min_angle.setReadOnly(True)
        threshold_form.addRow('最小阈值:', self.lineEdit_validation_min_angle)
        layout.addLayout(threshold_form)

        controls_layout = QtWidgets.QHBoxLayout()
        self.btn_validation_local_video = QtWidgets.QPushButton('打开本地视频')
        controls_layout.addWidget(self.btn_validation_local_video)
        self.btn_validation_camera = QtWidgets.QPushButton('启动摄像头')
        controls_layout.addWidget(self.btn_validation_camera)
        self.btn_validation_stop = QtWidgets.QPushButton('停止校验')
        controls_layout.addWidget(self.btn_validation_stop)
        controls_layout.addStretch()
        layout.addLayout(controls_layout)

        self.label_validation_preview = QtWidgets.QLabel('请先选择导出包')
        self.label_validation_preview.setMinimumHeight(320)
        self.label_validation_preview.setAlignment(QtCore.Qt.AlignCenter)
        self.label_validation_preview.setStyleSheet('background-color: #202020; border: 1px dashed #555; color: #bbbbbb;')
        layout.addWidget(self.label_validation_preview)

        info_form = QtWidgets.QFormLayout()
        self.lineEdit_validation_detected_action = QtWidgets.QLineEdit('--')
        self.lineEdit_validation_detected_action.setReadOnly(True)
        info_form.addRow('识别动作:', self.lineEdit_validation_detected_action)
        self.lineEdit_validation_stage = QtWidgets.QLineEdit('--')
        self.lineEdit_validation_stage.setReadOnly(True)
        info_form.addRow('阶段:', self.lineEdit_validation_stage)
        self.lineEdit_validation_angle = QtWidgets.QLineEdit('--')
        self.lineEdit_validation_angle.setReadOnly(True)
        info_form.addRow('关节角度:', self.lineEdit_validation_angle)
        self.lineEdit_validation_count = QtWidgets.QLineEdit('--')
        self.lineEdit_validation_count.setReadOnly(True)
        info_form.addRow('动作计数:', self.lineEdit_validation_count)
        layout.addLayout(info_form)

        self.plainTextEdit_validation_log = QtWidgets.QPlainTextEdit()
        self.plainTextEdit_validation_log.setReadOnly(True)
        self.plainTextEdit_validation_log.setPlaceholderText('校验日志')
        layout.addWidget(self.plainTextEdit_validation_log, 1)

        self.tabWidget.addTab(self.tab_validation, '校验模式')
        self.btn_validation_select_folder.clicked.connect(self.on_validation_select_folder)
        self.combo_validation_action.currentTextChanged.connect(self.on_validation_action_changed)
        self.btn_validation_local_video.clicked.connect(self.on_validation_open_video)
        self.btn_validation_camera.clicked.connect(self.on_validation_open_camera)
        self.btn_validation_stop.clicked.connect(self.on_validation_stop)
        self.set_validation_controls_enabled(False)

    def set_validation_controls_enabled(self, enabled: bool):
        widgets = [
            getattr(self, 'btn_validation_local_video', None),
            getattr(self, 'btn_validation_camera', None),
            getattr(self, 'combo_validation_action', None)
        ]
        for widget in widgets:
            if widget is not None:
                widget.setEnabled(enabled)
        if hasattr(self, 'btn_validation_stop'):
            self.btn_validation_stop.setEnabled(enabled and bool(getattr(self, 'validation_thread', None)))

    def append_validation_log(self, message: str):
        if not hasattr(self, 'plainTextEdit_validation_log'):
            return
        timestamp = time.strftime('%H:%M:%S')
        self.plainTextEdit_validation_log.appendPlainText(f'[{timestamp}] {message}')

    def on_validation_select_folder(self):
        folder = QFileDialog.getExistingDirectory(self, '选择导出包文件夹', self.validation_selected_folder or QtCore.QDir.currentPath())
        if not folder:
            return
        package = self.load_mobile_package(folder)
        if not package:
            return
        self.on_validation_stop()
        self.validation_package = package
        self.validation_selected_folder = folder
        self.validation_action_names = package['action_names']
        self.validation_angle_manager = package['angle_manager']
        self.validation_onnx_session = package['session']
        self.lineEdit_validation_folder.setText(folder)
        self.label_validation_model.setText(os.path.basename(package['model_path']))
        self.label_validation_angle.setText(os.path.basename(package['angle_file']))
        self.label_validation_mapping.setText(os.path.basename(package['mapping_file']))
        sports_file = package.get('sports_file')
        self.label_validation_sports.setText(os.path.basename(sports_file) if sports_file else '未提供')

        action_candidates = sorted({name for name in package['action_names'].values() if name})
        if not action_candidates and self.validation_angle_manager:
            try:
                action_candidates = sorted(self.validation_angle_manager.get_all_actions())
            except Exception:
                action_candidates = []
        actions = action_candidates
        self.combo_validation_action.blockSignals(True)
        self.combo_validation_action.clear()
        self.combo_validation_action.addItem(AUTO_DETECT_LABEL)
        for action in actions:
            self.combo_validation_action.addItem(action)
        self.combo_validation_action.blockSignals(False)
        self.combo_validation_action.setCurrentIndex(0)
        self.validation_selected_action = AUTO_DETECT_LABEL
        self.validation_manual_override = None
        self.update_validation_threshold_fields(None)
        self.lineEdit_validation_detected_action.setText('--')
        self.lineEdit_validation_stage.setText('--')
        self.lineEdit_validation_angle.setText('--')
        self.lineEdit_validation_count.setText('--')
        self.label_validation_preview.setText('准备就绪，选择视频或摄像头开始校验')
        self.update_validation_auto_mode_state()
        self.set_validation_controls_enabled(True)
        self.append_validation_log(f'已加载导出包: {folder}')

    def load_mobile_package(self, folder_path: str):
        folder = Path(folder_path)
        if not folder_path or not folder.is_dir():
            QMessageBox.warning(self, '提示', '请选择有效的文件夹。')
            return None

        model_candidates = [folder / 'lstm_model.onnx', folder / 'model' / 'lstm_model.onnx']
        model_path: Optional[Path] = None
        for candidate in model_candidates:
            if candidate.exists():
                model_path = candidate
                break

        angle_path = folder / 'angle_settings.json'
        mapping_path = folder / 'action_mapping.json'

        missing = []
        if model_path is None:
            missing.append('lstm_model.onnx')
        for config_path, name in ((angle_path, 'angle_settings.json'), (mapping_path, 'action_mapping.json')):
            if not config_path.exists():
                missing.append(name)
        if missing:
            QMessageBox.warning(self, '提示', f"以下文件缺失: {', '.join(missing)}")
            return None

        session = create_onnx_session(str(model_path))
        if session is None:
            QMessageBox.warning(self, '提示', '无法加载 ONNX 模型，请检查文件是否有效。')
            return None

        try:
            action_names = load_action_names_from_file(str(mapping_path))
        except Exception as exc:
            QMessageBox.warning(self, '提示', f'动作映射读取失败: {exc}')
            return None
        if not action_names:
            QMessageBox.warning(self, '提示', '动作映射为空，无法进行校验。')
            return None

        from utils.angle_settings_manager import AngleSettingsManager
        angle_manager = AngleSettingsManager(config_file=str(angle_path))
        angle_manager.reload()

        sports_path = folder / 'sports_config.json'
        sports_file = str(sports_path) if sports_path.exists() else None
        if sports_file is None:
            sports_list = None
        else:
            import json
            try:
                with open(sports_file, 'r', encoding='utf-8') as f:
                    data = json.load(f)
                sports_list = data.get('sports_list')
            except Exception as exc:
                sports_list = None
                self.append_validation_log(f'读取 sports_config.json 失败: {exc}')

        return {
            'folder': str(folder),
            'model_path': str(model_path),
            'angle_file': str(angle_path),
            'mapping_file': str(mapping_path),
            'sports_file': sports_file,
            'session': session,
            'action_names': action_names,
            'angle_manager': angle_manager,
            'sports_list': sports_list
        }
    def on_validation_action_changed(self, action_name: str):
        if not getattr(self, 'validation_package', None):
            return
        action_name = action_name or AUTO_DETECT_LABEL
        self.validation_selected_action = action_name
        if action_name == AUTO_DETECT_LABEL:
            self.validation_manual_override = None
            self.update_validation_threshold_fields(None)
        else:
            self._apply_validation_action_selection(action_name)
        if self.model_disabled:
            self.apply_manual_action_to_threads()

    def update_validation_threshold_fields(self, action_name):
        if not getattr(self, 'validation_angle_manager', None) or not action_name:
            self.validation_max_angle = 160
            self.validation_min_angle = 60
            self.lineEdit_validation_max_angle.setText('--')
            self.lineEdit_validation_min_angle.setText('--')
            # 清除高亮
            self._highlight_annotated_joints([])
            return
        settings = self.validation_angle_manager.get_action_settings(action_name) or {}
        max_angle = settings.get('max_angle')
        min_angle = settings.get('min_angle')
        if isinstance(max_angle, (int, float)):
            self.validation_max_angle = float(max_angle)
            self.lineEdit_validation_max_angle.setText(f'{self.validation_max_angle:.0f}')
        else:
            self.lineEdit_validation_max_angle.setText('--')
        if isinstance(min_angle, (int, float)):
            self.validation_min_angle = float(min_angle)
            self.lineEdit_validation_min_angle.setText(f'{self.validation_min_angle:.0f}')
        else:
            self.lineEdit_validation_min_angle.setText('--')

        # 【新增】自动高亮已标注的关节点
        joint_points = settings.get('joint_points', [])
        if joint_points:
            self._highlight_annotated_joints(joint_points)
        else:
            # 如果没有配置关节点，清除高亮
            self._highlight_annotated_joints([])

    def _highlight_annotated_joints(self, joint_names):
        """高亮显示已标注的关节点

        参数:
            joint_names: 关节点名称列表，如 ["LEFT_SHOULDER", "LEFT_ELBOW", "LEFT_WRIST"]
        """
        try:
            # 导入关节点名称映射工具
            from utils.skeleton_loader import get_landmark_indices_from_names

            # 将关节点名称转换为索引
            joint_indices = get_landmark_indices_from_names(joint_names) if joint_names else []

            # 更新静态骨架的高亮显示
            if hasattr(self, 'main_skeleton_widget') and self.main_skeleton_widget:
                self.main_skeleton_widget.set_annotated_points(joint_indices)

                # 更新实时视频的高亮显示（合并用户选择的点和动作配置的点）
                if hasattr(self, 'validation_thread') and self.validation_thread:
                    selected = getattr(self.main_skeleton_widget, 'selected_points', [])
                    combined = list(set(selected + joint_indices))
                    self.validation_thread.set_highlighted_points(combined)
            elif hasattr(self, 'validation_thread') and self.validation_thread:
                # 如果没有静态骨架组件，只更新视频
                self.validation_thread.set_highlighted_points(joint_indices)

            print(f"[主窗口] 已高亮标注关节点: {joint_names} -> 索引: {joint_indices}")
        except Exception as e:
            print(f"高亮标注关节点失败: {e}")
            import traceback
            traceback.print_exc()

    def on_validation_open_video(self):
        if not getattr(self, 'validation_package', None):
            QMessageBox.warning(self, '提示', '请先选择导出包文件夹。')
            return
        options = QFileDialog.Options()
        options |= QFileDialog.DontUseNativeDialog
        file_path, _ = QFileDialog.getOpenFileName(self, '选择测试视频', self.validation_selected_folder or QtCore.QDir.currentPath(), 'Video Files (*.mp4 *.avi);;All Files (*)', options=options)
        if not file_path:
            return
        self.start_validation_video(file_path)

    def on_validation_open_camera(self):
        if not getattr(self, 'validation_package', None):
            QMessageBox.warning(self, '提示', '请先选择导出包文件夹。')
            return
        self.start_validation_video('0')

    def start_validation_video(self, source):
        if not getattr(self, 'validation_package', None):
            QMessageBox.warning(self, '提示', '请先选择导出包文件夹。')
            return
        self.on_validation_stop()
        path = 0 if source == '0' else source
        current_action = None if self.validation_selected_action == AUTO_DETECT_LABEL else self.validation_selected_action
        if self.model_disabled:
            if current_action is None:
                current_action = self.get_validation_manual_action()
            if current_action is None:
                candidate_set = []
                if getattr(self, 'validation_action_names', None):
                    try:
                        candidate_set = sorted({name for name in self.validation_action_names.values() if name})
                    except Exception:
                        candidate_set = []
                if not candidate_set and hasattr(self, 'sports_list'):
                    candidate_set = list(self.sports_list)
                current_action = self._prompt_action_choice('选择动作', '模型禁用模式下，请选择用于校验的动作：', candidate_set, self.validation_manual_override or current_action)
            if current_action is None:
                return
            self._apply_validation_action_selection(current_action)
        else:
            self.validation_manual_override = None
        max_angle = float(self.validation_max_angle or 160)
        min_angle = float(self.validation_min_angle or 60)
        self.label_validation_preview.setText('')
        self.validation_thread = VideoThread(
            path,
            self.label_validation_preview,
            max_angle,
            min_angle,
            current_action,
            self.validation_angle_manager,
            onnx_session_override=self.validation_onnx_session,
            action_names=self.validation_action_names,
            model_disabled=self.model_disabled,
            manual_action=current_action
        )
        self.validation_thread.angle.connect(lambda angle: self.lineEdit_validation_angle.setText(f'{int(angle)}°'))
        self.validation_thread.state.connect(self.lineEdit_validation_stage.setText)
        self.validation_thread.count.connect(lambda count: self.lineEdit_validation_count.setText(str(count)))
        self.validation_thread.current_name.connect(self.on_validation_detected_action)
        self.validation_thread.score_list.connect(self.on_validation_score_list)
        self.validation_thread.evaluation_result.connect(self.on_validation_evaluation_result)
        self.validation_thread.frame_ready.connect(
            lambda frame, thread=self.validation_thread, label=self.label_validation_preview: self.update_video_frame(thread, label, frame)
        )
        self.validation_thread.finished.connect(self.on_validation_thread_finished)
        self.btn_validation_stop.setEnabled(True)
        if self.model_disabled:
            self.apply_manual_action_to_threads()

        # 【新增】启动视频后，立即设置高亮关节点
        if current_action:
            settings = self.validation_angle_manager.get_action_settings(current_action) or {}
            joint_points = settings.get('joint_points', [])
            if joint_points:
                try:
                    from utils.skeleton_loader import get_landmark_indices_from_names
                    joint_indices = get_landmark_indices_from_names(joint_points)

                    # 合并用户选择的点和动作配置的点
                    if hasattr(self, 'main_skeleton_widget') and self.main_skeleton_widget:
                        selected = getattr(self.main_skeleton_widget, 'selected_points', [])
                        combined = list(set(selected + joint_indices))
                        self.validation_thread.set_highlighted_points(combined)
                        print(f"[视频启动] 已设置高亮关节点: {joint_points} -> {joint_indices}, 合并用户选择: {combined}")
                    else:
                        self.validation_thread.set_highlighted_points(joint_indices)
                        print(f"[视频启动] 已设置高亮关节点: {joint_points} -> {joint_indices}")
                except Exception as e:
                    print(f"设置视频高亮失败: {e}")

        self.validation_thread.start()
        source_desc = '摄像头' if path == 0 else os.path.basename(str(source))
        self.append_validation_log(f'开始校验: {source_desc}')

    def update_video_frame(self, thread, label, frame):
        try:
            if thread is not None and label is not None:
                thread.show_image_in_label(frame, label)
        except Exception as exc:
            try:
                from debug_logger import logger
                logger.log_error('主线程显示视频帧失败', exc)
            except Exception:
                pass

    def on_validation_detected_action(self, action_name: str):
        if hasattr(self, 'lineEdit_validation_detected_action'):
            self.lineEdit_validation_detected_action.setText(action_name or '--')
        if self.validation_selected_action == AUTO_DETECT_LABEL and action_name:
            self.update_validation_threshold_fields(action_name)

    def on_validation_score_list(self, score):
        try:
            if isinstance(score, list) and len(score) >= 4:
                self.append_validation_log(f"计数{score[0]} {score[1]} 当前分数 {score[3]}")
        except Exception:
            pass

    def on_validation_evaluation_result(self, data):
        if not isinstance(data, dict):
            return
        action_name = data.get('action_name', '--')
        count = data.get('count', '--')
        score = data.get('score', '--')
        self.append_validation_log(f"评分 [{action_name}] 第{count}次 得分 {score}")

    def on_validation_stop(self):
        if getattr(self, 'validation_thread', None):
            try:
                self.validation_thread.stop()
            except Exception:
                pass
            self.validation_thread = None
    def setup_course_editor_tab(self):
        """设置课程编辑Tab页面"""
        try:
            # 创建课程编辑Tab
            self.tab_course_editor = QtWidgets.QWidget()
            main_layout = QtWidgets.QHBoxLayout(self.tab_course_editor)
            main_layout.setSpacing(10)
            main_layout.setContentsMargins(10, 10, 10, 10)

            course_list_style = """
                QListWidget {
                    border: 1px solid #d6dbe1;
                    border-radius: 4px;
                    background-color: #ffffff;
                    outline: none;
                }
                QListWidget::item {
                    padding: 8px;
                    border-bottom: 1px solid #edf0f2;
                    color: #2f3a45;
                }
                QListWidget::item:selected {
                    background-color: #eaf2ff;
                    color: #1f5f9f;
                }
                QListWidget::item:hover {
                    background-color: #f6f8fa;
                }
            """
            course_button_style = """
                QPushButton {
                    min-height: 30px;
                    padding: 4px 10px;
                    border: 1px solid #c9d1d9;
                    border-radius: 4px;
                    background-color: #f6f8fa;
                    color: #2f3a45;
                }
                QPushButton:hover {
                    background-color: #eef2f6;
                    border-color: #aeb8c2;
                }
                QPushButton:pressed {
                    background-color: #e3e8ef;
                }
                QPushButton:disabled {
                    color: #9aa3ad;
                    background-color: #f3f4f6;
                    border-color: #d8dde3;
                }
            """
            course_primary_button_style = """
                QPushButton {
                    min-height: 34px;
                    padding: 6px 14px;
                    border: 1px solid #1565c0;
                    border-radius: 4px;
                    background-color: #1976d2;
                    color: #ffffff;
                    font-weight: bold;
                }
                QPushButton:hover {
                    background-color: #1565c0;
                }
                QPushButton:pressed {
                    background-color: #0d47a1;
                }
                QPushButton:disabled {
                    background-color: #d8dde3;
                    border-color: #c9d1d9;
                    color: #7d8790;
                }
            """
            course_group_style = """
                QGroupBox {
                    font-weight: bold;
                    color: #2f3a45;
                    border: 1px solid #d6dbe1;
                    border-radius: 4px;
                    margin-top: 8px;
                    padding-top: 8px;
                }
                QGroupBox::title {
                    subcontrol-origin: margin;
                    left: 8px;
                    padding: 0 4px;
                    background-color: palette(window);
                }
            """
            
            # === 最左侧：视频管理面板 ===
            video_panel = QtWidgets.QWidget()
            video_panel.setVisible(False)
            video_layout = QtWidgets.QVBoxLayout(video_panel)
            video_layout.setSpacing(8)
            
            # 视频管理标题
            video_title = QtWidgets.QLabel('📹 视频管理')
            video_title.setStyleSheet("font-size: 16px; font-weight: bold; color: #FF5722; padding: 5px;")
            video_layout.addWidget(video_title)
            
            # 视频列表控件
            self.course_video_list = QtWidgets.QListWidget()
            self.course_video_list.setMinimumWidth(220)
            self.course_video_list.setStyleSheet("""
                QListWidget {
                    border: 2px solid #ddd;
                    border-radius: 5px;
                    background-color: white;
                }
                QListWidget::item {
                    padding: 8px;
                    border-bottom: 1px solid #eee;
                }
                QListWidget::item:selected {
                    background-color: #FFEBEE;
                    color: #D32F2F;
                }
                QListWidget::item:hover {
                    background-color: #FFF3E0;
                }
            """)
            self.course_video_list.setContextMenuPolicy(QtCore.Qt.CustomContextMenu)
            self.course_video_list.customContextMenuRequested.connect(self.show_course_video_context_menu)
            self.course_video_list.itemClicked.connect(self.on_course_video_clicked)
            video_layout.addWidget(self.course_video_list)
            
            # 视频操作按钮
            video_btn_layout1 = QtWidgets.QHBoxLayout()
            
            self.btn_import_videos = QtWidgets.QPushButton('📂 导入视频')
            self.btn_import_videos.setStyleSheet("""
                QPushButton {
                    background-color: #FF5722;
                    color: white;
                    font-weight: bold;
                    padding: 8px;
                    border-radius: 4px;
                }
                QPushButton:hover { background-color: #E64A19; }
            """)
            self.btn_import_videos.clicked.connect(self.on_import_course_videos)
            video_btn_layout1.addWidget(self.btn_import_videos)
            
            video_layout.addLayout(video_btn_layout1)
            
            # NPY提取按钮
            video_btn_layout2 = QtWidgets.QHBoxLayout()
            
            self.btn_extract_npy = QtWidgets.QPushButton('⚙️ 批量提取NPY')
            self.btn_extract_npy.setStyleSheet("""
                QPushButton {
                    background-color: #9C27B0;
                    color: white;
                    font-weight: bold;
                    padding: 8px;
                    border-radius: 4px;
                }
                QPushButton:hover { background-color: #7B1FA2; }
            """)
            self.btn_extract_npy.clicked.connect(self.on_batch_extract_npy)
            self.btn_extract_npy.setEnabled(False)
            video_btn_layout2.addWidget(self.btn_extract_npy)
            
            video_layout.addLayout(video_btn_layout2)
            
            # 添加说明标签
            info_label = QtWidgets.QLabel(
                "📝 使用流程:\n"
                "1. 导入教练视频\n"
                "2. 右键标注动作\n"
                "3. 批量提取NPY\n"
                "4. 录制课程动作"
            )
            info_label.setStyleSheet("""
                QLabel {
                    background-color: #FFF3E0;
                    border: 1px solid #FFB74D;
                    border-radius: 4px;
                    padding: 8px;
                    font-size: 11px;
                    color: #E65100;
                }
            """)
            info_label.setWordWrap(True)
            video_layout.addWidget(info_label)
            
            # === 左侧：课程列表 ===
            left_panel = QtWidgets.QGroupBox('课程列表')
            left_panel.setStyleSheet(course_group_style)
            left_layout = QtWidgets.QVBoxLayout(left_panel)
            left_layout.setSpacing(8)
            
            # 课程列表控件
            self.course_list_widget = QtWidgets.QListWidget()
            self.course_list_widget.setMinimumWidth(250)
            self.course_list_widget.setStyleSheet(course_list_style)
            self.course_list_widget.itemClicked.connect(self.on_course_selected)
            left_layout.addWidget(self.course_list_widget)
            
            # 课程操作按钮
            course_btn_layout = QtWidgets.QHBoxLayout()
            
            self.btn_add_course = QtWidgets.QPushButton('新建课程')
            self.btn_add_course.setStyleSheet(course_button_style)
            self.btn_add_course.clicked.connect(self.on_add_course_clicked)
            course_btn_layout.addWidget(self.btn_add_course)
            
            self.btn_delete_course = QtWidgets.QPushButton('删除课程')
            self.btn_delete_course.setStyleSheet(course_button_style)
            self.btn_delete_course.clicked.connect(self.on_delete_course_clicked)
            self.btn_delete_course.setEnabled(False)
            course_btn_layout.addWidget(self.btn_delete_course)
            
            left_layout.addLayout(course_btn_layout)
            
            # === 中间：动作列表 ===
            middle_panel = QtWidgets.QGroupBox('课程动作')
            middle_panel.setStyleSheet(course_group_style)
            middle_layout = QtWidgets.QVBoxLayout(middle_panel)
            middle_layout.setSpacing(8)
            
            # 动作列表控件
            self.action_list_widget = QtWidgets.QListWidget()
            self.action_list_widget.setMinimumWidth(300)
            self.action_list_widget.setContextMenuPolicy(QtCore.Qt.CustomContextMenu)
            self.action_list_widget.setStyleSheet(course_list_style)
            self.action_list_widget.itemClicked.connect(self.on_action_selected)
            self.action_list_widget.customContextMenuRequested.connect(self.show_course_action_context_menu)
            middle_layout.addWidget(self.action_list_widget)
            
            # 动作操作按钮
            action_btn_layout1 = QtWidgets.QHBoxLayout()
            
            self.btn_add_action = QtWidgets.QPushButton('添加动作')
            self.btn_add_action.setStyleSheet(course_button_style)
            self.btn_add_action.clicked.connect(self.on_add_action_from_library)
            self.btn_add_action.setEnabled(False)
            action_btn_layout1.addWidget(self.btn_add_action)
            
            self.btn_extract_action = QtWidgets.QPushButton('插入视频')
            self.btn_extract_action.setStyleSheet(course_button_style)
            self.btn_extract_action.clicked.connect(self.on_attach_video_to_selected_action)
            self.btn_extract_action.setEnabled(False)
            action_btn_layout1.addWidget(self.btn_extract_action)
            
            self.btn_remove_action = QtWidgets.QPushButton('删除动作')
            self.btn_remove_action.setStyleSheet(course_button_style)
            self.btn_remove_action.clicked.connect(self.on_remove_action_clicked)
            self.btn_remove_action.setEnabled(False)
            action_btn_layout1.addWidget(self.btn_remove_action)
            
            middle_layout.addLayout(action_btn_layout1)
            
            # 排序按钮
            action_btn_layout2 = QtWidgets.QHBoxLayout()
            
            self.btn_move_up = QtWidgets.QPushButton('上移')
            self.btn_move_up.setStyleSheet(course_button_style)
            self.btn_move_up.clicked.connect(lambda: self.move_action('up'))
            self.btn_move_up.setEnabled(False)
            action_btn_layout2.addWidget(self.btn_move_up)
            
            self.btn_move_down = QtWidgets.QPushButton('下移')
            self.btn_move_down.setStyleSheet(course_button_style)
            self.btn_move_down.clicked.connect(lambda: self.move_action('down'))
            self.btn_move_down.setEnabled(False)
            action_btn_layout2.addWidget(self.btn_move_down)
            
            middle_layout.addLayout(action_btn_layout2)
            
            # === 右侧：预览面板 ===
            right_panel = QtWidgets.QGroupBox('动作详情')
            right_panel.setStyleSheet(course_group_style)
            right_layout = QtWidgets.QVBoxLayout(right_panel)
            right_layout.setSpacing(8)
            
            # 预览显示区域
            self.action_preview_label = QtWidgets.QLabel('选择课程动作查看详情')
            self.action_preview_label.setMinimumSize(400, 500)
            self.action_preview_label.setAlignment(QtCore.Qt.AlignCenter)
            self.action_preview_label.setStyleSheet("""
                QLabel {
                    border: 1px dashed #b8c0cc;
                    border-radius: 4px;
                    background-color: #f6f8fa;
                    color: #6b7280;
                }
            """)
            right_layout.addWidget(self.action_preview_label)

            self.btn_preview_course_video = QtWidgets.QPushButton('浏览带教视频')
            self.btn_preview_course_video.setStyleSheet(course_button_style)
            self.btn_preview_course_video.clicked.connect(self.on_preview_course_action_video)
            self.btn_preview_course_video.setEnabled(False)
            right_layout.addWidget(self.btn_preview_course_video)
            
            # 动作信息显示
            info_group = QtWidgets.QGroupBox('动作信息')
            info_layout = QtWidgets.QFormLayout(info_group)
            
            self.label_action_name = QtWidgets.QLabel('--')
            info_layout.addRow('名称:', self.label_action_name)
            
            self.label_action_frames = QtWidgets.QLabel('--')
            info_layout.addRow('帧数:', self.label_action_frames)
            
            self.label_action_duration = QtWidgets.QLabel('--')
            info_layout.addRow('时长:', self.label_action_duration)
            
            right_layout.addWidget(info_group)
            
            # 导出按钮
            self.btn_export_course = QtWidgets.QPushButton('导出课程')
            self.btn_export_course.setStyleSheet(course_primary_button_style)
            self.btn_export_course.clicked.connect(self.on_export_course_clicked)
            self.btn_export_course.setEnabled(False)
            right_layout.addWidget(self.btn_export_course)
            
            # 添加面板到主布局
            main_layout.addWidget(left_panel, stretch=2)
            main_layout.addWidget(middle_panel, stretch=3)
            main_layout.addWidget(right_panel, stretch=3)
            
            # 添加Tab到主窗口
            self.tabWidget.addTab(self.tab_course_editor, '课程编辑')
            
            # 加载课程列表
            self.refresh_course_list()
            
            print("Course editor tab created")
            
        except Exception as e:
            print(f"创建课程编辑Tab失败: {e}")
            import traceback
            traceback.print_exc()
    
    def refresh_course_list(self):
        """刷新课程列表"""
        try:
            self.course_list_widget.clear()
            courses = self.course_manager.get_all_courses()
            
            for course in courses:
                item_text = f"{course['name']} ({len(course['actions'])}个动作)"
                item = QtWidgets.QListWidgetItem(item_text)
                item.setData(QtCore.Qt.UserRole, course['id'])
                self.course_list_widget.addItem(item)
            
            if not courses:
                self.course_list_widget.addItem('暂无课程，点击"新建课程"开始')
                
        except Exception as e:
            print(f"刷新课程列表失败: {e}")
    
    def on_course_selected(self, item):
        """课程选中事件"""
        try:
            course_id = item.data(QtCore.Qt.UserRole)
            if not course_id:
                return
            
            self.current_selected_course = self.course_manager.get_course(course_id)
            if self.current_selected_course:
                self.btn_delete_course.setEnabled(True)
                self.btn_add_action.setEnabled(True)
                self.btn_export_course.setEnabled(True)
                self.refresh_action_list()
            
        except Exception as e:
            print(f"课程选择失败: {e}")
    
    def refresh_action_list(self):
        """刷新动作列表"""
        try:
            self.action_list_widget.clear()
            
            if not self.current_selected_course:
                return
            
            actions = self.current_selected_course.get('actions', [])
            for idx, action in enumerate(actions):
                action_name = action.get('name', f'动作{idx+1}')
                target_count = int(action.get('target_count', 20) or 20)
                sets = int(action.get('sets', 1) or 1)
                rest_seconds = int(action.get('rest_seconds', 0) or 0)
                video_mark = "有视频" if action.get('coach_video_path') else "无视频"

                item_text = f"{idx+1}. {action_name}  {sets}组 x {target_count}次  休息{rest_seconds}秒  [{video_mark}]"
                item = QtWidgets.QListWidgetItem(item_text)
                item.setData(QtCore.Qt.UserRole, idx)
                self.action_list_widget.addItem(item)
            
            if not actions:
                self.action_list_widget.addItem('暂无动作，点击"添加动作"从动作库选择')
                
        except Exception as e:
            print(f"刷新动作列表失败: {e}")
    
    def on_action_selected(self, item):
        """动作选中事件"""
        try:
            action_idx = item.data(QtCore.Qt.UserRole)
            if action_idx is None:
                return
            
            self.btn_remove_action.setEnabled(True)
            self.btn_extract_action.setEnabled(True)
            self.btn_move_up.setEnabled(True)
            self.btn_move_down.setEnabled(True)
            
            # 显示动作信息
            if self.current_selected_course:
                actions = self.current_selected_course.get('actions', [])
                if 0 <= action_idx < len(actions):
                    action = actions[action_idx]
                    self.label_action_name.setText(action.get('name', '--'))
                    self.label_action_frames.setText(f"{action.get('sets', 1)}组 x {action.get('target_count', 20)}次")
                    self.label_action_duration.setText(f"组间休息 {action.get('rest_seconds', 0)}秒")

                    video_path = action.get('coach_video_path') or '未插入'
                    self.action_preview_label.setText(f"课程动作\n{action.get('name', '')}\n带教视频：{os.path.basename(video_path) if video_path != '未插入' else video_path}")
                    has_video = video_path != '未插入' and os.path.exists(video_path)
                    if hasattr(self, 'btn_preview_course_video'):
                        self.btn_preview_course_video.setEnabled(has_video)
                        self.btn_preview_course_video.setToolTip(video_path if has_video else '当前动作尚未插入可浏览的带教视频')
                    
        except Exception as e:
            print(f"动作选择失败: {e}")

    def on_preview_course_action_video(self):
        """Open the selected course action's coach video with the system player."""
        try:
            item = self.action_list_widget.currentItem()
            if not item or not self.current_selected_course:
                QMessageBox.information(self, '提示', '请先选择一个课程动作')
                return

            action_idx = item.data(QtCore.Qt.UserRole)
            actions = self.current_selected_course.get('actions', [])
            if action_idx is None or not (0 <= int(action_idx) < len(actions)):
                QMessageBox.information(self, '提示', '请先选择一个课程动作')
                return

            action = actions[int(action_idx)]
            video_path = action.get('coach_video_path') or ''
            if not video_path:
                QMessageBox.information(self, '提示', '当前动作尚未插入带教视频')
                return
            if not os.path.exists(video_path):
                QMessageBox.warning(self, '提示', f'带教视频文件不存在:\n{video_path}')
                return

            opened = QtGui.QDesktopServices.openUrl(QtCore.QUrl.fromLocalFile(video_path))
            if not opened:
                os.startfile(video_path)
        except Exception as e:
            print(f"浏览带教视频失败: {e}")
            QMessageBox.critical(self, '错误', f'浏览带教视频失败:\n{str(e)}')
    
    def on_add_course_clicked(self):
        """新建课程按钮点击"""
        try:
            name, ok = QInputDialog.getText(self, '新建课程', '请输入课程名称:')
            if ok and name.strip():
                description, ok2 = QInputDialog.getText(self, '课程描述', '请输入课程描述（可选）:')
                course = self.course_manager.create_course(name.strip(), description if ok2 else "")
                self.refresh_course_list()
                self.plainTextEdit.appendPlainText(f"✓ 已创建课程: {name}")
                
        except Exception as e:
            print(f"新建课程失败: {e}")
            QMessageBox.critical(self, '错误', f'新建课程失败:\n{str(e)}')
    
    def on_delete_course_clicked(self):
        """删除课程按钮点击"""
        try:
            if not self.current_selected_course:
                return
            
            course_name = self.current_selected_course['name']
            reply = QMessageBox.question(
                self, '确认删除',
                f'确定要删除课程 "{course_name}" 吗？\n此操作不可恢复！',
                QMessageBox.Yes | QMessageBox.No
            )
            
            if reply == QMessageBox.Yes:
                course_id = self.current_selected_course['id']
                if self.course_manager.delete_course(course_id):
                    self.current_selected_course = None
                    self.refresh_course_list()
                    self.action_list_widget.clear()
                    self.btn_delete_course.setEnabled(False)
                    self.btn_add_action.setEnabled(False)
                    self.btn_export_course.setEnabled(False)
                    self.plainTextEdit.appendPlainText(f"✓ 已删除课程: {course_name}")
                    
        except Exception as e:
            print(f"删除课程失败: {e}")
            QMessageBox.critical(self, '错误', f'删除课程失败:\n{str(e)}')

    def on_add_action_from_library(self):
        """Add an action from the existing action library into the selected course."""
        try:
            if not self.current_selected_course:
                QMessageBox.warning(self, '提示', '请先选择一个课程')
                return
            actions = [name for name in getattr(self, 'sports_list', []) if name]
            if not actions:
                QMessageBox.warning(self, '提示', '动作库为空，请先创建动作')
                return
            action_name, ok = QInputDialog.getItem(
                self,
                '选择动作',
                '请选择要加入课程的动作:',
                actions,
                0,
                False
            )
            if not ok or not action_name:
                return
            course_action = {
                'id': f"course_action_{datetime.now().strftime('%Y%m%d%H%M%S%f')}",
                'name': action_name,
                'action_name': action_name,
                'target_count': 20,
                'sets': 1,
                'rest_seconds': 30,
                'coach_video_path': '',
                'note': '',
                'intro_prompt': '',
                'keypoint_prompt': '',
                'safety_prompt': '',
                'rest_prompt': '',
                'finish_prompt': '',
            }
            course_id = self.current_selected_course['id']
            if self.course_manager.add_action_to_course(course_id, course_action):
                self.current_selected_course = self.course_manager.get_course(course_id)
                self.refresh_action_list()
                self.refresh_course_list()
                self.plainTextEdit.appendPlainText(f"✓ 已加入课程动作: {action_name}")
        except Exception as e:
            print(f"添加课程动作失败: {e}")
            QMessageBox.critical(self, '错误', f'添加课程动作失败:\n{str(e)}')

    def show_course_action_context_menu(self, position):
        item = self.action_list_widget.itemAt(position)
        if not item or not self.current_selected_course:
            return
        action_idx = item.data(QtCore.Qt.UserRole)
        if action_idx is None:
            return
        menu = QMenu(self)
        attach_action = menu.addAction("插入视频")
        edit_action = menu.addAction("编辑训练参数")
        menu.addSeparator()
        delete_action = menu.addAction("删除动作")
        selected = menu.exec_(self.action_list_widget.mapToGlobal(position))
        if selected == attach_action:
            self.attach_video_to_course_action(int(action_idx))
        elif selected == edit_action:
            self.edit_course_action(int(action_idx))
        elif selected == delete_action:
            self.remove_course_action_by_index(int(action_idx))

    def on_attach_video_to_selected_action(self):
        item = self.action_list_widget.currentItem()
        if not item:
            QMessageBox.information(self, '提示', '请先选择一个课程动作')
            return
        action_idx = item.data(QtCore.Qt.UserRole)
        if action_idx is not None:
            self.attach_video_to_course_action(int(action_idx))

    def attach_video_to_course_action(self, action_idx: int):
        try:
            actions = self.current_selected_course.get('actions', []) if self.current_selected_course else []
            if not (0 <= action_idx < len(actions)):
                return
            video_path, _ = QFileDialog.getOpenFileName(
                self,
                f"选择 {actions[action_idx].get('name', '')} 的带教视频",
                './',
                'Video Files (*.mp4 *.avi *.mov *.mkv *.MP4 *.AVI *.MOV *.MKV);;All Files (*)'
            )
            if not video_path:
                return
            actions[action_idx]['coach_video_path'] = video_path
            self.course_manager.save_courses()
            self.refresh_action_list()
            self.action_list_widget.setCurrentRow(action_idx)
            self.plainTextEdit.appendPlainText(
                f"✓ 已为 {actions[action_idx].get('name')} 插入带教视频: {os.path.basename(video_path)}"
            )
        except Exception as e:
            print(f"插入带教视频失败: {e}")
            QMessageBox.critical(self, '错误', f'插入带教视频失败:\n{str(e)}')

    def edit_course_action(self, action_idx: int):
        try:
            actions = self.current_selected_course.get('actions', []) if self.current_selected_course else []
            if not (0 <= action_idx < len(actions)):
                return
            dialog = CourseActionEditDialog(self, action=actions[action_idx])
            if dialog.exec_() != QDialog.Accepted:
                return
            actions[action_idx].update(dialog.get_data())
            self.course_manager.save_courses()
            self.refresh_action_list()
            self.action_list_widget.setCurrentRow(action_idx)
            self.plainTextEdit.appendPlainText(f"✓ 已更新课程动作参数: {actions[action_idx].get('name')}")
        except Exception as e:
            print(f"编辑课程动作失败: {e}")
            QMessageBox.critical(self, '错误', f'编辑课程动作失败:\n{str(e)}')

    def remove_course_action_by_index(self, action_idx: int):
        try:
            actions = self.current_selected_course.get('actions', []) if self.current_selected_course else []
            if not (0 <= action_idx < len(actions)):
                return
            action_name = actions[action_idx].get('name', f'动作{action_idx+1}')
            reply = QMessageBox.question(
                self, '确认删除',
                f'确定要删除动作 "{action_name}" 吗？',
                QMessageBox.Yes | QMessageBox.No
            )
            if reply != QMessageBox.Yes:
                return
            course_id = self.current_selected_course['id']
            if self.course_manager.remove_action_from_course(course_id, action_idx):
                self.current_selected_course = self.course_manager.get_course(course_id)
                self.refresh_action_list()
                self.refresh_course_list()
                self.plainTextEdit.appendPlainText(f"✓ 已删除动作: {action_name}")
        except Exception as e:
            print(f"删除课程动作失败: {e}")
            QMessageBox.critical(self, '错误', f'删除课程动作失败:\n{str(e)}')
    
    def on_record_action_clicked(self):
        """录制动作按钮点击 - 从NPY文件读取"""
        try:
            if not self.current_selected_course:
                QMessageBox.warning(self, '提示', '请先选择一个课程')
                return
            
            # 步骤1：选择动作类型（从动作库中选择）
            action_type, ok = QInputDialog.getItem(
                self, '选择动作类型',
                '请选择要录制的动作类型\n(将从对应的NPY文件夹中读取数据):',
                self.sports_list, 0, False
            )
            if not ok or not action_type:
                return
            
            # 步骤2：获取对应的NPY文件夹名称
            def get_folder_name_for_action(chinese_name):
                """获取中文动作名对应的文件夹名"""
                import json
                ACTION_MAPPING_FILE = 'action_mapping.json'
                
                try:
                    if os.path.exists(ACTION_MAPPING_FILE):
                        with open(ACTION_MAPPING_FILE, 'r', encoding='utf-8') as f:
                            config = json.load(f)
                            mapping = config.get('action_mapping', [])
                            for item in mapping:
                                if item['chinese_name'] == chinese_name:
                                    return item['folder_name']
                except:
                    pass
                
                # 默认映射
                default_mapping = {
                    '俯卧撑': 'fuwochen',
                    '仰卧起坐': 'yangwoqizuo',
                    '引体向上': 'yintixiangshang',
                    '深蹲': 'shendunsquat',
                    '开合跳': 'kaihetiao'
                }
                return default_mapping.get(chinese_name, chinese_to_pinyin(chinese_name))
            
            action_folder = get_folder_name_for_action(action_type)
            npy_dir = os.path.join('./utils/video', action_folder)
            
            # 检查NPY目录是否存在
            if not os.path.exists(npy_dir):
                QMessageBox.critical(
                    self, '错误',
                    f'NPY文件夹不存在:\n{npy_dir}\n\n'
                    f'请先使用"数据标注"功能提取视频的NPY文件！'
                )
                return
            
            # 步骤3：扫描该目录中的所有视频名称（去重）
            video_names = set()
            for filename in os.listdir(npy_dir):
                if filename.endswith('.npy'):
                    # 文件名格式：视频名_帧号.npy
                    parts = filename.rsplit('_', 1)
                    if len(parts) == 2:
                        video_name = parts[0]
                        video_names.add(video_name)
            
            if not video_names:
                QMessageBox.warning(
                    self, '提示',
                    f'在 {action_folder}/ 文件夹中没有找到NPY文件\n\n'
                    f'请先使用"数据标注"功能处理视频！'
                )
                return
            
            video_names_list = sorted(list(video_names))
            
            # 步骤4：让用户选择视频名称
            video_name, ok = QInputDialog.getItem(
                self, '选择视频',
                f'从 {action_type} 动作的NPY文件中选择视频:\n({len(video_names_list)}个可用)',
                video_names_list, 0, False
            )
            if not ok or not video_name:
                return
            
            # 步骤5：输入动作名称（用于课程显示）
            action_display_name, ok = QInputDialog.getText(
                self, '动作显示名称',
                f'请输入动作的显示名称:\n(默认使用: {action_type})',
                text=action_type
            )
            if not ok or not action_display_name.strip():
                return
            
            # 显示进度对话框
            progress = QMessageBox(self)
            progress.setWindowTitle('录制中')
            progress.setText(
                f'正在从NPY文件录制动作:\n'
                f'动作类型: {action_type}\n'
                f'视频名称: {video_name}\n'
                f'请稍候...'
            )
            progress.setStandardButtons(QMessageBox.NoButton)
            progress.show()
            QApplication.processEvents()
            
            # 步骤6：从NPY文件录制动作
            action_data = self.action_recorder.record_action_from_npy(
                video_name,
                action_display_name.strip(),
                action_folder
            )
            
            progress.close()
            
            if action_data:
                # 添加到课程
                course_id = self.current_selected_course['id']
                if self.course_manager.add_action_to_course(course_id, action_data):
                    self.current_selected_course = self.course_manager.get_course(course_id)
                    self.refresh_action_list()
                    self.refresh_course_list()
                    
                    frames = action_data.get('total_frames', 0)
                    duration = action_data.get('duration_seconds', 0)
                    self.plainTextEdit.appendPlainText(
                        f"✓ 已从NPY添加动作: {action_display_name}\n"
                        f"  来源: {action_type}/{video_name}\n"
                        f"  帧数: {frames}, 时长: {duration:.2f}秒"
                    )
                else:
                    QMessageBox.warning(self, '错误', '添加动作到课程失败')
            else:
                QMessageBox.critical(
                    self, '错误',
                    f'动作录制失败\n\n'
                    f'可能原因:\n'
                    f'1. NPY文件损坏\n'
                    f'2. 文件格式不正确\n'
                    f'3. 没有找到匹配的NPY文件'
                )
                
        except Exception as e:
            print(f"录制动作失败: {e}")
            import traceback
            traceback.print_exc()
            QMessageBox.critical(self, '错误', f'录制动作失败:\n{str(e)}')
    
    def on_remove_action_clicked(self):
        """删除动作按钮点击"""
        try:
            current_item = self.action_list_widget.currentItem()
            if not current_item or not self.current_selected_course:
                return
            
            action_idx = current_item.data(QtCore.Qt.UserRole)
            if action_idx is None:
                return
            self.remove_course_action_by_index(int(action_idx))
                        
        except Exception as e:
            print(f"删除动作失败: {e}")
            QMessageBox.critical(self, '错误', f'删除动作失败:\n{str(e)}')
    
    def move_action(self, direction):
        """移动动作位置"""
        try:
            current_item = self.action_list_widget.currentItem()
            if not current_item or not self.current_selected_course:
                return
            
            action_idx = current_item.data(QtCore.Qt.UserRole)
            if action_idx is None:
                return
            
            actions = self.current_selected_course.get('actions', [])
            if direction == 'up' and action_idx > 0:
                # 上移
                actions[action_idx], actions[action_idx-1] = actions[action_idx-1], actions[action_idx]
                new_idx = action_idx - 1
            elif direction == 'down' and action_idx < len(actions) - 1:
                # 下移
                actions[action_idx], actions[action_idx+1] = actions[action_idx+1], actions[action_idx]
                new_idx = action_idx + 1
            else:
                return
            
            # 保存更改
            self.course_manager.save_courses()
            self.refresh_action_list()
            
            # 重新选中移动后的项
            self.action_list_widget.setCurrentRow(new_idx)
            
        except Exception as e:
            print(f"移动动作失败: {e}")
    
    def on_export_course_clicked(self):
        """Export the ordered course plan for mobile."""
        try:
            if not self.current_selected_course:
                QMessageBox.warning(self, '提示', '请先选择一个课程')
                return
            
            actions = self.current_selected_course.get('actions', [])
            if not actions:
                QMessageBox.warning(self, '提示', '课程中没有动作，无法导出')
                return
            
            # 选择导出目录
            export_dir = QFileDialog.getExistingDirectory(self, '选择导出目录', './')
            if not export_dir:
                return
            
            missing_video = [action.get('name', '') for action in actions if not action.get('coach_video_path')]
            if missing_video:
                reply = QMessageBox.question(
                    self,
                    '提示',
                    f'以下动作尚未插入带教视频：\n{", ".join(missing_video)}\n\n仍然继续导出？',
                    QMessageBox.Yes | QMessageBox.No
                )
                if reply != QMessageBox.Yes:
                    return

            progress = QMessageBox(self)
            progress.setWindowTitle('导出中')
            progress.setText(
                f'正在导出课程: {self.current_selected_course["name"]}\n'
                f'格式: 动作序列 + 带教视频 + 识别配置\n'
                f'请稍候...'
            )
            progress.setStandardButtons(QMessageBox.NoButton)
            progress.setWindowModality(QtCore.Qt.ApplicationModal)
            progress.show()
            QApplication.processEvents()

            model_path = None
            try:
                selected_name = self.comboBox.currentText().strip() if hasattr(self, 'comboBox') else ''
                model_path = self.model_paths.get(selected_name) if selected_name else None
            except Exception:
                model_path = None

            try:
                output_path = self.course_exporter.export_training_plan(
                    self.current_selected_course,
                    export_dir,
                    include_model=bool(model_path),
                    model_weights_path=model_path
                )
            finally:
                progress.done(0)
                progress.hide()
                progress.deleteLater()
                QApplication.processEvents()
            
            if output_path:
                QMessageBox.information(
                    self, '导出成功',
                    f'课程已成功导出到:\n{output_path}\n\n'
                    f'导出格式: 动作序列 + 带教视频 + 识别配置\n'
                    f'• course_manifest.json 保存课程顺序和训练参数\n'
                    f'• coach_videos/ 保存跟练视频\n'
                    f'• angle_settings.json 保存计数和纠错配置\n\n'
                    f'可以将此文件夹复制到安卓设备使用'
                )
                self.plainTextEdit.appendPlainText(f"✓ 课程计划已导出: {output_path}")
            else:
                QMessageBox.critical(self, '错误', '课程导出失败')
                
        except Exception as e:
            print(f"导出课程失败: {e}")
            import traceback
            traceback.print_exc()
            QMessageBox.critical(self, '错误', f'导出课程失败:\n{str(e)}')
    
    def on_import_course_videos(self):
        """导入视频到课程编辑"""
        try:
            options = QFileDialog.Options()
            video_files, _ = QFileDialog.getOpenFileNames(
                self, '选择教练示范视频', './',
                'Video Files (*.mp4 *.avi *.MP4 *.AVI);;All Files (*)',
                options=options
            )
            
            if not video_files:
                return
            
            # 添加视频到列表
            for video_path in video_files:
                video_name = os.path.basename(video_path)
                
                # 检查是否已存在
                exists = False
                for i in range(self.course_video_list.count()):
                    item = self.course_video_list.item(i)
                    if item.data(QtCore.Qt.UserRole) == video_path:
                        exists = True
                        break
                
                if not exists:
                    # 获取或设置动作类型（默认"未标注"）
                    action_type = self.video_action_mapping.get(video_path, "未标注")
                    display_text = f"{video_name} -> {action_type}"
                    
                    item = QtWidgets.QListWidgetItem(display_text)
                    item.setData(QtCore.Qt.UserRole, video_path)
                    self.course_video_list.addItem(item)
                    
                    # 保存映射
                    if video_path not in self.video_action_mapping:
                        self.video_action_mapping[video_path] = "未标注"
            
            # 启用提取按钮
            if self.course_video_list.count() > 0:
                self.btn_extract_npy.setEnabled(True)
            
            self.plainTextEdit.appendPlainText(f"✓ 已导入 {len(video_files)} 个视频")
            
        except Exception as e:
            print(f"导入视频失败: {e}")
            import traceback
            traceback.print_exc()
            QMessageBox.critical(self, '错误', f'导入视频失败:\n{str(e)}')
    
    def show_course_video_context_menu(self, position):
        """显示视频右键菜单"""
        try:
            item = self.course_video_list.itemAt(position)
            if not item:
                return
            
            menu = QMenu(self)
            
            # 标注动作类型
            annotate_action = menu.addAction("🏷️ 标注动作类型")
            annotate_action.triggered.connect(lambda: self.on_annotate_course_video(item))
            
            # 删除视频
            menu.addSeparator()
            delete_action = menu.addAction("🗑️ 从列表删除")
            delete_action.triggered.connect(lambda: self.on_remove_course_video(item))
            
            # 显示菜单
            menu.exec_(self.course_video_list.mapToGlobal(position))
            
        except Exception as e:
            print(f"显示右键菜单失败: {e}")
    
    def on_annotate_course_video(self, item):
        """标注视频的动作类型"""
        try:
            video_path = item.data(QtCore.Qt.UserRole)
            video_name = os.path.basename(video_path)
            current_action = self.video_action_mapping.get(video_path, "未标注")
            
            # 让用户选择动作类型
            action_type, ok = QInputDialog.getItem(
                self, '标注动作类型',
                f'为视频标注动作类型:\n{video_name}',
                self.sports_list,
                self.sports_list.index(current_action) if current_action in self.sports_list else 0,
                False
            )
            
            if ok and action_type:
                # 更新映射
                self.video_action_mapping[video_path] = action_type
                
                # 更新显示
                display_text = f"{video_name} -> {action_type}"
                item.setText(display_text)
                
                self.plainTextEdit.appendPlainText(f"✓ 已标注: {video_name} -> {action_type}")
            
        except Exception as e:
            print(f"标注视频失败: {e}")
            import traceback
            traceback.print_exc()
    
    def on_remove_course_video(self, item):
        """从列表中删除视频"""
        try:
            video_path = item.data(QtCore.Qt.UserRole)
            video_name = os.path.basename(video_path)
            
            reply = QMessageBox.question(
                self, '确认删除',
                f'确定要从列表中删除:\n{video_name}？',
                QMessageBox.Yes | QMessageBox.No
            )
            
            if reply == QMessageBox.Yes:
                row = self.course_video_list.row(item)
                self.course_video_list.takeItem(row)
                
                # 从映射中删除
                if video_path in self.video_action_mapping:
                    del self.video_action_mapping[video_path]
                
                # 如果列表为空，禁用提取按钮
                if self.course_video_list.count() == 0:
                    self.btn_extract_npy.setEnabled(False)
                
                self.plainTextEdit.appendPlainText(f"✓ 已删除: {video_name}")
            
        except Exception as e:
            print(f"删除视频失败: {e}")
    
    def on_batch_extract_npy(self):
        """批量提取NPY文件"""
        try:
            if self.course_video_list.count() == 0:
                QMessageBox.warning(self, '提示', '请先导入视频')
                return
            
            # 收集需要提取的视频
            video_list = []
            for i in range(self.course_video_list.count()):
                item = self.course_video_list.item(i)
                video_path = item.data(QtCore.Qt.UserRole)
                action_type = self.video_action_mapping.get(video_path, "未标注")
                
                if action_type == "未标注":
                    # 跳过未标注的视频
                    continue
                
                video_list.append((video_path, action_type))
            
            if not video_list:
                QMessageBox.warning(
                    self, '提示',
                    '没有已标注的视频！\n\n请右键点击视频选择"标注动作类型"'
                )
                return
            
            # 确认提取
            reply = QMessageBox.question(
                self, '确认提取',
                f'即将提取 {len(video_list)} 个已标注视频的NPY数据\n\n'
                f'未标注的视频将被跳过\n继续？',
                QMessageBox.Yes | QMessageBox.No
            )
            
            if reply != QMessageBox.Yes:
                return
            
            # 启动提取线程
            self.extraction_thread = DataExtractionThread(video_list, self.video_action_mapping)
            
            # 连接信号
            self.extraction_thread.log_signal.connect(self.on_extraction_log)
            self.extraction_thread.progress_signal.connect(self.on_extraction_progress)
            self.extraction_thread.finished_signal.connect(self.on_extraction_finished)
            self.extraction_thread.error_signal.connect(self.on_extraction_error)
            
            # 禁用按钮
            self.btn_extract_npy.setEnabled(False)
            self.btn_import_videos.setEnabled(False)
            
            # 启动线程
            self.extraction_thread.start()
            
            self.plainTextEdit.appendPlainText(f"🚀 开始批量提取NPY数据，共 {len(video_list)} 个视频...")
            
        except Exception as e:
            print(f"批量提取NPY失败: {e}")
            import traceback
            traceback.print_exc()
            QMessageBox.critical(self, '错误', f'批量提取NPY失败:\n{str(e)}')

    def on_course_video_clicked(self, item):
        """点击视频列表项时的处理"""
        try:
            video_path = item.data(QtCore.Qt.UserRole)
            video_name = os.path.basename(video_path)
            action_type = self.video_action_mapping.get(video_path, "未标注")
            
            self.plainTextEdit.appendPlainText(f"选中视频: {video_name} -> {action_type}")
        except Exception as e:
            print(f"视频点击处理失败: {e}")
    
    def on_import_videos_to_course(self):
        """导入视频到当前课程"""
        try:
            if not self.current_selected_course:
                QMessageBox.warning(self, '提示', '请先选择一个课程')
                return
            
            # 选择视频文件
            options = QFileDialog.Options()
            video_files, _ = QFileDialog.getOpenFileNames(
                self, '选择动作视频', './',
                'Video Files (*.mp4 *.avi *.MP4 *.AVI);;All Files (*)',
                options=options
            )
            
            if not video_files:
                return
            
            # 为每个视频添加动作
            for video_path in video_files:
                video_name = os.path.basename(video_path)
                
                # 让用户输入动作名称
                action_name, ok = QInputDialog.getText(
                    self, '动作名称',
                    f'请为视频输入动作名称:\n{video_name}',
                    text=os.path.splitext(video_name)[0]
                )
                
                if not ok or not action_name.strip():
                    continue
                
                # TODO: 这里应该从视频中提取关键点数据并添加到课程
                # 暂时使用占位符
                self.plainTextEdit.appendPlainText(f"TODO: 从视频提取动作 '{action_name.strip()}'")
            
        except Exception as e:
            print(f"导入视频到课程失败: {e}")
            import traceback
            traceback.print_exc()
            QMessageBox.critical(self, '错误', f'导入视频失败:\n{str(e)}')
    
    def on_extract_action_from_video(self):
        """从视频提取动作（使用NPY文件）"""
        try:
            if not self.current_selected_course:
                QMessageBox.warning(self, '提示', '请先选择一个课程')
                return
            
            # 调用录制动作的方法（从NPY文件）
            self.on_record_action_clicked()
            
        except Exception as e:
            print(f"提取动作失败: {e}")
            import traceback
            traceback.print_exc()
            QMessageBox.critical(self, '错误', f'提取动作失败:\n{str(e)}')

        if hasattr(self, 'btn_validation_stop'):
            self.btn_validation_stop.setEnabled(False)
        if hasattr(self, 'label_validation_preview'):
            self.label_validation_preview.setText('校验已停止')

    def on_validation_thread_finished(self):
        self.validation_thread = None
        if hasattr(self, 'btn_validation_stop'):
            self.btn_validation_stop.setEnabled(False)
        self.append_validation_log('校验线程结束')

    def closeEvent(self, event):  # 窗体关闭时
        # 关闭视频线程
        if self.video_thread is not None:
            self.video_thread.stop()
        if getattr(self, 'validation_thread', None):
            try:
                self.validation_thread.stop()
            except Exception:
                pass
            self.validation_thread = None
        # 关闭训练线程
        if self.training_thread and self.training_thread.isRunning():
            self.training_thread.cancel_training()
        # 关闭数据标注线程
        if self.extraction_thread and self.extraction_thread.isRunning():
            self.extraction_thread.cancel_extraction()

        # 停止角度标注预览线程
        if getattr(self, 'angle_preview_widget', None):
            self.angle_preview_widget.cleanup()
        self._stop_speech_worker()
        self.pending_speech_messages.clear()


    # 数据标注功能
    def extract_pose_data(self, video_path, action_type):
        """从视频中提取姿态数据用于训练"""
        mp_pose = mp.solutions.pose
        pose_detector = mp_pose.Pose()

        cap = cv2.VideoCapture(video_path)
        if not cap.isOpened():
            if hasattr(self, 'plainTextEdit_train'):
                self.plainTextEdit_train.appendPlainText(f"无法打开视频文件: {video_path}")
            else:
                self.plainTextEdit.appendPlainText(f"无法打开视频文件: {video_path}")
            return

        # 创建输出文件夹
        video_name = os.path.splitext(os.path.basename(video_path))[0]
        # 使用内嵌的统一映射（与训练和识别完全一致）
        def get_folder_name_for_action(chinese_name):
            """内嵌的中文名到文件夹名映射"""
            import json
            import os

            ACTION_MAPPING_FILE = 'action_mapping.json'

            try:
                if os.path.exists(ACTION_MAPPING_FILE):
                    with open(ACTION_MAPPING_FILE, 'r', encoding='utf-8') as f:
                        config = json.load(f)
                        mapping = config.get('action_mapping', [])

                        # 查找对应的文件夹名
                        for item in mapping:
                            if item['chinese_name'] == chinese_name:
                                return item['folder_name']
            except:
                pass

            # 默认映射
            default_mapping = {
                '俯卧撑': 'fuwochen',
                '仰卧起坐': 'yangwoqizuo',
                '引体向上': 'yintixiangshang',
                '深蹲': 'shendunsquat',
                '开合跳': 'kaihetiao'
            }

            return default_mapping.get(chinese_name, chinese_to_pinyin(chinese_name))

        folder_name = get_folder_name_for_action(action_type)

        output_folder = os.path.join('./utils/video', folder_name)
        os.makedirs(output_folder, exist_ok=True)

        frame_count = 0
        total_frames = int(cap.get(cv2.CAP_PROP_FRAME_COUNT))
        if hasattr(self, 'plainTextEdit_train'):
            self.plainTextEdit_train.appendPlainText(f"开始提取 {action_type} 动作数据: {video_name} (共{total_frames}帧)")
        else:
            self.plainTextEdit.appendPlainText(f"开始提取 {action_type} 动作数据...")

        processed_frames = 0
        while cap.isOpened():
            ret, frame = cap.read()
            if not ret:
                break

            rgb_frame = cv2.cvtColor(frame, cv2.COLOR_BGR2RGB)
            results = pose_detector.process(rgb_frame)

            if results.pose_landmarks:
                landmarks = []
                for landmark in results.pose_landmarks.landmark:
                    landmarks.append([landmark.x, landmark.y, landmark.z])
                landmarks = np.array(landmarks)

                output_file = os.path.join(output_folder, f"{video_name}_{frame_count}.npy")
                np.save(output_file, landmarks)
                processed_frames += 1

            frame_count += 1

            # 每处理100帧显示一次进度
            if frame_count % 100 == 0:
                progress = (frame_count / total_frames) * 100 if total_frames > 0 else 0
                if hasattr(self, 'plainTextEdit_train'):
                    self.plainTextEdit_train.appendPlainText(f"  进度: {frame_count}/{total_frames} 帧 ({progress:.1f}%) - 已提取 {processed_frames} 个有效姿态")

        cap.release()
        pose_detector.close()
        cap.release()
        pose_detector.close()

        # 根据动作类型决定文件夹名
        folder_mapping = {
            '俯卧撑': 'fuwo',
            '仰卧起坐': 'yanwo',
            '引体向上': 'yinti',
            '深蹲': 'shendun'
        }
        folder_name = folder_mapping.get(action_type, action_type.lower())

        # 显示完成信息
        success_rate = (processed_frames / frame_count) * 100 if frame_count > 0 else 0
        if hasattr(self, 'plainTextEdit_train'):
            self.plainTextEdit_train.appendPlainText(f"✓ 提取完成: {os.path.basename(video_path)}")
            self.plainTextEdit_train.appendPlainText(f"  总帧数: {frame_count}, 有效姿态: {processed_frames} ({success_rate:.1f}%)")
            self.plainTextEdit_train.appendPlainText(f"  输出目录: ./utils/video/{folder_name}/")
            self.plainTextEdit_train.appendPlainText("―――――――――――――――――――――――――――――――――――――――")
        else:
            self.plainTextEdit.appendPlainText(f"提取完成：{os.path.basename(video_path)} 共处理 {frame_count} 帧 -> {folder_name}/")

        # 保存映射关系到内存
        self.video_action_mapping[video_path] = action_type

    # 训练模型功能
    def train_model(self):
        """训练LSTM模型（后台线程）"""
        # 检查是否已经在训练
        if self.training_thread and self.training_thread.isRunning():
            if hasattr(self, 'plainTextEdit_train'):
                self.plainTextEdit_train.appendPlainText("⚠ 训练已在进行中...")
            else:
                self.plainTextEdit.appendPlainText("训练已在进行中...")
            return

        if hasattr(self, 'plainTextEdit_train'):
            self.plainTextEdit_train.appendPlainText("🚀 准备开始训练模型...")
        else:
            self.plainTextEdit.appendPlainText("开始训练模型...")

        # 创建训练线程
        self.training_thread = TrainThread(self.training_params)

        # 连接信号到槽函数
        self.training_thread.training_log.connect(self.on_training_log)
        self.training_thread.training_finished.connect(self.on_training_finished)
        self.training_thread.training_error.connect(self.on_training_error)

        # 更新按钮文本
        if hasattr(self, 'btn_train_model'):
            self.btn_train_model.setText("停止训练")

        # 启动训练线程
        self.training_thread.start()

    def on_training_log(self, message):
        """接收训练日志"""
        if hasattr(self, 'plainTextEdit_train'):
            self.plainTextEdit_train.appendPlainText(message)
        else:
            self.plainTextEdit.appendPlainText(message)

    def on_training_finished(self):
        """训练完成"""
        if hasattr(self, 'plainTextEdit_train'):
            self.plainTextEdit_train.appendPlainText("🎉 模型训练完成！")
        else:
            self.plainTextEdit.appendPlainText("模型训练完成！")
        self.training_thread = None
        # 恢复按钮文本
        if hasattr(self, 'btn_train_model'):
            self.btn_train_model.setText("一键训练模型")
        self.refresh_runtime_action_mapping()
        self.load_default_trained_model()
        self.pending_training_actions = []

    def on_training_error(self, error_msg):
        """训练出错"""
        if hasattr(self, 'plainTextEdit_train'):
            self.plainTextEdit_train.appendPlainText(f"❌ 训练出错: {error_msg}")
        else:
            self.plainTextEdit.appendPlainText(f"训练出错: {error_msg}")
        self.training_thread = None
        # 恢复按钮文本
        if hasattr(self, 'btn_train_model'):
            self.btn_train_model.setText("一键训练模型")

    def load_default_trained_model(self):
        """Refresh model list and load the single default trained model."""
        default_model = 'lstm_model_weights.pth'
        try:
            self.save_model_selection(default_model)
            self.saved_model_choice = default_model
            self.read_weights()
            if default_model in self.model_paths:
                self._apply_selected_model(default_model)
                if hasattr(self, 'plainTextEdit_train'):
                    self.plainTextEdit_train.appendPlainText(f"默认模型已更新并加载: {default_model}")
        except Exception as exc:
            if hasattr(self, 'plainTextEdit_train'):
                self.plainTextEdit_train.appendPlainText(f"默认模型加载失败: {exc}")

    # === 视频列表管理功能 ===
    def add_videos_to_list(self):
        """导入视频到列表"""
        options = QFileDialog.Options()
        fileNames, _ = QFileDialog.getOpenFileNames(self, "选择训练视频", "./",
                                                   "Video Files (*.mp4 *.avi *.MP4 *.AVI);;All Files (*)",
                                                   options=options)
        if fileNames:
            for fileName in fileNames:
                # 检查是否已经在列表中
                video_name = os.path.basename(fileName)
                existing_items = [self.listWidget_videos.item(i).text().split(" -> ")[0]
                                 for i in range(self.listWidget_videos.count())]

                if video_name not in existing_items:
                    # 获取或设置默认动作类型
                    current_action = self.video_action_mapping.get(fileName, "未标注")
                    display_text = f"{video_name} -> {current_action}"

                    item = QListWidgetItem(display_text)
                    item.setData(Qt.UserRole, fileName)  # 存储完整路径
                    self.listWidget_videos.addItem(item)

                    # 如果还没有标注，设置为未标注状态
                    if fileName not in self.video_action_mapping:
                        self.video_action_mapping[fileName] = "未标注"

            self.plainTextEdit.appendPlainText(f"已导入 {len(fileNames)} 个视频到列表")

    def on_video_double_clicked(self, item):
        """双击视频项目时打开预览对话框"""
        video_path = item.data(Qt.UserRole)
        video_name = os.path.basename(video_path)
        current_action = self.video_action_mapping.get(video_path, "未标注")

        dialog = VideoPreviewDialog(video_path, video_name, current_action, self.sports_list, self)
        if dialog.exec_() == QDialog.Accepted:
            # 更新动作标注
            new_action = dialog.get_action()
            self.video_action_mapping[video_path] = new_action
            # 更新列表显示
            item.setText(f"{video_name} -> {new_action}")
            self.plainTextEdit.appendPlainText(f"视频标注更新: {video_name} -> {new_action}")

    def show_video_context_menu(self, position):
        """显示视频列表右键菜单"""
        item = self.listWidget_videos.itemAt(position)
        if item is None:
            return

        menu = QMenu(self)

        # 浏览视频动作
        preview_action = menu.addAction("浏览视频")
        preview_action.triggered.connect(lambda: self.on_video_double_clicked(item))

        # 删除视频动作
        delete_action = menu.addAction("从列表删除")
        delete_action.triggered.connect(lambda: self.remove_video_from_list(item))

        # 显示菜单
        menu.exec_(self.listWidget_videos.mapToGlobal(position))

    def remove_video_from_list(self, item):
        """从列表中删除视频"""
        video_path = item.data(Qt.UserRole)
        video_name = os.path.basename(video_path)

        # 确认删除
        reply = QMessageBox.question(self, '确认删除',
                                   f'确定要从列表中删除视频:\n{video_name}?',
                                   QMessageBox.Yes | QMessageBox.No,
                                   QMessageBox.No)

        if reply == QMessageBox.Yes:
            # 从列表中移除
            row = self.listWidget_videos.row(item)
            self.listWidget_videos.takeItem(row)

            # 从映射中移除
            if video_path in self.video_action_mapping:
                del self.video_action_mapping[video_path]

            self.plainTextEdit.appendPlainText(f"已从列表删除: {video_name}")

    # === 动作库管理功能 ===
    def load_sports_list(self):
        """加载保存的动作库"""
        try:
            import json
            config_file = 'sports_config.json'
            if os.path.exists(config_file):
                with open(config_file, 'r', encoding='utf-8') as f:
                    data = json.load(f)
                    if 'sports_list' in data and isinstance(data['sports_list'], list):
                        self.sports_list = data['sports_list']
                        # print(f"加载动作库: {self.sports_list}")
        except Exception as e:
            print(f"加载动作库失败: {e}")

    def load_model_disabled_state(self):
        """加载LSTM禁用状态"""
        try:
            import json
            config_file = 'sports_config.json'
            if os.path.exists(config_file):
                with open(config_file, 'r', encoding='utf-8') as f:
                    data = json.load(f)
                    if 'model_disabled' in data:
                        self.model_disabled = data['model_disabled']
                        print(f"加载LSTM禁用状态: {self.model_disabled}")
                        # 更新UI
                        if hasattr(self, 'action_toggle_model'):
                            self.action_toggle_model.setChecked(self.model_disabled)
                        self.update_model_disabled_indicator()
        except Exception as e:
            print(f"加载LSTM禁用状态失败: {e}")

    def save_sports_list(self):
        """保存动作库到文件"""
        try:
            import json
            config_file = 'sports_config.json'
            data = {
                'sports_list': self.sports_list,
                'model_disabled': self.model_disabled
            }
            with open(config_file, 'w', encoding='utf-8') as f:
                json.dump(data, f, ensure_ascii=False, indent=2)
            # print(f"保存动作库: {self.sports_list}")
            # print(f"保存模型禁用状态: {self.model_disabled}")
        except Exception as e:
            print(f"保存动作库失败: {e}")

    def save_model_disabled_state(self):
        """单独保存模型禁用状态"""
        try:
            import json
            config_file = 'sports_config.json'
            data = {}
            # 先读取现有数据
            if os.path.exists(config_file):
                with open(config_file, 'r', encoding='utf-8') as f:
                    data = json.load(f)

            # 更新模型禁用状态
            data['model_disabled'] = self.model_disabled

            # 保存回文件
            with open(config_file, 'w', encoding='utf-8') as f:
                json.dump(data, f, ensure_ascii=False, indent=2)
            # print(f"保存模型禁用状态: {self.model_disabled}")
        except Exception as e:
            print(f"保存模型禁用状态失败: {e}")

    def ensure_training_action_exists(self, action_name: str) -> bool:
        """Ensure an action exists in every config used by one-click training."""
        action_name = (action_name or "").strip()
        if not action_name:
            QMessageBox.information(self, "提示", "动作名称不能为空。")
            return False

        try:
            if action_name not in self.sports_list:
                self.sports_list.append(action_name)
                self.save_sports_list()

            try:
                from utils.action_manager import add_new_action, get_chinese_to_folder_mapping
                mapping = get_chinese_to_folder_mapping()
                if action_name not in mapping:
                    add_new_action(action_name)
                    mapping = get_chinese_to_folder_mapping()
                    if action_name not in mapping:
                        raise RuntimeError("动作映射未写入")
            except Exception as exc:
                print(f"同步 action_mapping.json 失败: {exc}")
                import json
                mapping_path = 'action_mapping.json'
                data = {"action_mapping": []}
                if os.path.exists(mapping_path):
                    with open(mapping_path, 'r', encoding='utf-8') as f:
                        data = json.load(f)
                mapping = data.setdefault("action_mapping", [])
                if not any(item.get("chinese_name") == action_name for item in mapping):
                    used_folders = {item.get("folder_name") for item in mapping}
                    folder_name = chinese_to_pinyin(action_name)
                    base_folder = folder_name
                    suffix = 1
                    while folder_name in used_folders:
                        suffix += 1
                        folder_name = f"{base_folder}_{suffix}"
                    next_index = max([int(item.get("index", -1)) for item in mapping], default=-1) + 1
                    mapping.append({
                        "index": next_index,
                        "chinese_name": action_name,
                        "folder_name": folder_name,
                    })
                    with open(mapping_path, 'w', encoding='utf-8') as f:
                        json.dump(data, f, ensure_ascii=False, indent=2)

            if hasattr(self, 'angle_settings_manager'):
                self.angle_settings_manager.reload()
                if action_name not in self.angle_settings_manager.get_all_actions():
                    self.add_action_to_angle_settings(action_name)
            self.initialize_actions_list()
            return True
        except Exception as exc:
            QMessageBox.critical(self, "错误", f"创建动作类目失败:\n{exc}")
            return False

    def add_action_to_angle_settings(self, action_name: str):
        """将新动作添加到角度评估设置中"""
        try:
            if hasattr(self, 'angle_settings_manager'):
                # 创建新动作的默认角度设置
                default_settings = {
                    "max_angle": 160,  # 默认最大角度
                    "min_angle": 60,   # 默认最小角度
                    "angle_weight": 1.0,
                    "stability_weight": 0.5,
                    "joint_points": ["RIGHT_SHOULDER", "RIGHT_ELBOW", "RIGHT_WRIST"],  # 默认关节点
                    "correction_rules": [],
                    "score_items": []
                }

                # 更新角度设置管理器
                self.angle_settings_manager.update_action_settings(action_name, default_settings)
                self.angle_settings_manager.save_settings()

                self.plainTextEdit.appendPlainText(f"✓ 已为 '{action_name}' 创建默认角度设置")
            else:
                print("角度设置管理器未初始化，无法同步角度设置")
        except Exception as e:
            print(f"同步角度设置失败: {e}")

    def refresh_angle_settings_combobox(self):
        """刷新角度评估页面的动作选择下拉框"""
        try:
            if hasattr(self, 'comboBox_action_select') and hasattr(self, 'angle_settings_manager'):
                # print("开始刷新角度评估下拉框...")

                # 保存当前选择
                current_text = self.comboBox_action_select.currentText()
                # print(f"当前选择: {current_text}")

                # 清空下拉框
                self.comboBox_action_select.clear()
                # print("已清空下拉框")

                # 获取所有动作（包括新添加的）
                self.angle_settings_manager.reload()
                all_actions = list(self.angle_settings_manager.get_all_actions().keys())
                # print(f"获取到所有动作: {all_actions}")

                if all_actions:
                    # 添加到下拉框
                    self.comboBox_action_select.addItems(all_actions)
                    # print(f"已添加动作到下拉框，总数: {len(all_actions)}")

                    # 尝试恢复之前的选择
                    if current_text and current_text in all_actions:
                        self.comboBox_action_select.setCurrentText(current_text)
                        # print(f"恢复选择: {current_text}")
                    else:
                        # 选择第一个动作
                        self.comboBox_action_select.setCurrentIndex(0)
                        self.load_action_angle_settings(all_actions[0])
                        # print(f"选择第一个动作: {all_actions[0]}")

                    # print(f"下拉框项目数量: {self.comboBox_action_select.count()}")
                    self.plainTextEdit.appendPlainText(f"✓ 角度评估动作列表已更新，共 {len(all_actions)} 个动作")
                else:
                    # print("没有找到任何动作")
                    self.plainTextEdit.appendPlainText("⚠ 角度评估设置中没有找到任何动作")
        except Exception as e:
            print(f"刷新角度评估下拉框失败: {e}")
            import traceback
            traceback.print_exc()

    def rename_action_in_angle_settings(self, old_name: str, new_name: str):
        """在角度评估设置中重命名动作"""
        try:
            if hasattr(self, 'angle_settings_manager'):
                # 获取旧的动作设置
                old_settings = self.angle_settings_manager.get_action_settings(old_name)

                if old_settings:
                    # 为新名称创建相同的设置
                    self.angle_settings_manager.update_action_settings(new_name, old_settings)
                    # 删除旧的设置
                    self.angle_settings_manager.delete_action_settings(old_name)
                    # 保存设置
                    self.angle_settings_manager.save_settings()

                    self.plainTextEdit.appendPlainText(f"✓ 角度评估设置已重命名: {old_name} -> {new_name}")
                else:
                    # 如果旧设置不存在，创建新设置
                    self.add_action_to_angle_settings(new_name)
                    self.plainTextEdit.appendPlainText(f"✓ 已为重命名的动作 '{new_name}' 创建默认角度设置")
            else:
                print("角度设置管理器未初始化，无法重命名角度设置")
        except Exception as e:
            print(f"重命名角度设置失败: {e}")

    def remove_action_from_angle_settings(self, action_name: str):
        """从角度评估设置中删除动作"""
        try:
            if hasattr(self, 'angle_settings_manager'):
                # 删除动作的角度设置
                self.angle_settings_manager.delete_action_settings(action_name)
                self.angle_settings_manager.save_settings()

                self.plainTextEdit.appendPlainText(f"✓ 已从角度评估设置中删除动作: {action_name}")
            else:
                print("角度设置管理器未初始化，无法删除角度设置")
        except Exception as e:
            print(f"删除角度设置失败: {e}")

    def sync_actions_to_angle_settings(self):
        """同步动作库中的所有动作到角度评估设置"""
        try:
            if hasattr(self, 'angle_settings_manager') and hasattr(self, 'sports_list'):
                # 获取角度设置中的所有动作
                angle_actions = set(self.angle_settings_manager.get_all_actions())
                # 获取动作库中的所有动作
                sports_actions = set(self.sports_list)

                # 找出动作库中有但角度设置中没有的动作
                missing_actions = sports_actions - angle_actions

                if missing_actions:
                    for action in missing_actions:
                        # 为缺失的动作创建默认角度设置
                        self.add_action_to_angle_settings(action)

                    # 重新初始化下拉框
                    if hasattr(self, 'comboBox_action_select'):
                        self.refresh_angle_settings_combobox()

                    self.plainTextEdit.appendPlainText(f"✓ 已同步 {len(missing_actions)} 个新动作到角度评估设置: {', '.join(missing_actions)}")

                # 强制刷新一次下拉框
                self.force_refresh_combobox()

        except Exception as e:
            print(f"同步动作到角度设置失败: {e}")

    def setup_video_angle_analyzer(self):
        """设置视频角度分析器 - 初始化但不显示按钮"""
        try:
            from utils.video_angle_analyzer import VideoAngleAnalyzerWidget
            self.video_angle_analyzer = VideoAngleAnalyzerWidget(self)
            print("视频角度分析器初始化完成")
        except Exception as e:
            print(f"初始化视频角度分析器失败: {e}")


    def show_actions_context_menu(self):
        """显示动作列表右键菜单"""
        from PyQt5.QtWidgets import QMenu
        from PyQt5.QtCore import Qt
        from PyQt5.QtGui import QCursor

        menu = QMenu(self)

        # 添加菜单项
        add_action = menu.addAction("新增动作")
        menu.addSeparator()
        refresh_action = menu.addAction("刷新列表")
        edit_action = menu.addAction("编辑动作")
        delete_action = menu.addAction("删除动作")

        # 连接信号
        add_action.triggered.connect(self.add_action_to_library)
        refresh_action.triggered.connect(self.force_refresh_combobox)
        edit_action.triggered.connect(self.edit_current_action)
        delete_action.triggered.connect(self.delete_current_action)

        # 显示菜单
        menu.exec_(QCursor.pos())

    def add_action_to_library(self):
        """新增动作到动作库"""
        try:
            # 弹出输入对话框
            action_name, ok = QInputDialog.getText(
                self,
                "新增动作",
                "请输入新动作的名称:",
                QLineEdit.Normal,
                ""
            )

            # 用户取消或输入为空
            if not ok or not action_name.strip():
                return

            action_name = action_name.strip()

            # 检查动作是否已存在
            if action_name in self.sports_list:
                QMessageBox.warning(self, "提示", f"动作 '{action_name}' 已经存在！")
                return

            # 添加到动作库
            self.sports_list.append(action_name)

            # 保存到配置文件
            self.save_sports_list()

            # 同步到角度设置（为新动作创建默认角度配置）
            # 注意：必须先创建角度设置，再刷新UI，否则列表中不会显示角度
            self.add_action_to_angle_settings(action_name)

            # 刷新UI显示（此时角度设置已存在，会显示默认角度）
            self.initialize_actions_list()

            # 刷新角度评估下拉框（如果存在）
            if hasattr(self, 'comboBox_action_select'):
                self.refresh_angle_settings_combobox()

            # 显示成功消息
            if hasattr(self, 'plainTextEdit'):
                self.plainTextEdit.appendPlainText(f"✓ 已成功添加新动作: {action_name}")

            print(f"成功添加新动作: {action_name}")

        except Exception as e:
            print(f"添加动作失败: {e}")
            if hasattr(self, 'plainTextEdit'):
                self.plainTextEdit.appendPlainText(f"添加动作失败: {e}")
            QMessageBox.critical(self, "错误", f"添加动作时出错:\n{str(e)}")

    def edit_current_action(self):
        """编辑当前选中的动作"""
        current_action = self.comboBox_action_select.currentText()
        if current_action:
            self.showMessage(f"编辑动作: {current_action}")
        else:
            self.showMessage("请先选择一个动作")

    def delete_current_action(self):
        """删除当前选中的动作"""
        current_action = self.comboBox_action_select.currentText()
        if current_action:
            from PyQt5.QtWidgets import QMessageBox
            reply = QMessageBox.question(self, "确认删除",
                                       f"确定要删除动作 '{current_action}' 吗？",
                                       QMessageBox.Yes | QMessageBox.No)
            if reply == QMessageBox.Yes:
                self.showMessage(f"已删除动作: {current_action}")
                self.force_refresh_combobox()
        else:
            self.showMessage("请先选择一个动作")

    def force_refresh_combobox(self):
        """强制刷新动作下拉框"""
        try:
            if hasattr(self, 'comboBox_action_select'):
                current_text = self.comboBox_action_select.currentText()
                self.comboBox_action_select.clear()

                # 重新加载动作列表
                if hasattr(self, 'angle_settings_manager'):
                    actions = list(self.angle_settings_manager.settings.keys())
                    self.comboBox_action_select.addItems(actions)

                    # 恢复之前的选择
                    if current_text in actions:
                        self.comboBox_action_select.setCurrentText(current_text)

                print("动作列表已刷新")
            else:
                print("未找到动作选择下拉框")
        except Exception as e:
            print(f"刷新下拉框失败: {e}")

    def add_simple_skeleton_widget(self):
        """添加简化版本的骨架组件"""
        try:
            write_log("开始创建人体关键点设置内容")
            from PyQt5 import QtWidgets
            # print("正在添加简化版骨架组件...")

            # 创建一个可点击的标签类
            class ClickableLabel(QtWidgets.QLabel):
                # 定义信号，用于通知主窗口选中的关键点
                selected_points_changed = QtCore.pyqtSignal(list)  # 发送选中的关节点索引列表
                highlighted_points_changed = QtCore.pyqtSignal(list)  # 新增：通知视频线程高亮显示的关键点

                def __init__(self, parent=None):
                    super().__init__(parent)
                    self.current_landmarks = None
                    self.current_landmarks_pixels = []  # 保存关节点的像素坐标
                    self.raw_landmarks_pixels = []  # 保存未偏移的原始像素坐标
                    self.selected_points = []
                    self.annotated_points = []  # 【新增】保存已标注的关节点索引（来自动作配置）
                    self.current_image = None
                    self.current_skeleton_qimage = None  # 保存QImage格式的骨架图像
                    self.coord_image_size = None  # 保存坐标时使用的图像尺寸 (width, height)
                    self.static_skeleton_generated = False  # 标记是否已生成静态骨架图片
                    self.static_pixmap = None  # 保存静态骨架图片
                    self.joint_buttons = {}  # 保存关节点按钮字典 {landmark_idx: button}
                    self.skeleton_offset = (0, 0)  # 静态骨架绘制使用的像素偏移
                    self.setAlignment(QtCore.Qt.AlignCenter)

                    # 延迟生成默认骨架（等待UI完全初始化）
                    QtCore.QTimer.singleShot(500, self.generate_default_skeleton)

                def update_frame(self, landmarks, image):
                    """更新骨架显示 - 使用静态图片模式"""
                    try:
                        # 保存landmark数据（现在是字典列表而不是MediaPipe对象）
                        self.current_landmarks = landmarks

                        # 如果没有landmark数据，显示提示信息
                        if landmarks is None:
                            if not self.static_skeleton_generated:
                                self.setText("等待骨架数据中...\n(将在第一帧生成静态骨架图)")
                            return

                        # 如果image为None但有landmarks（来自默认骨架生成），跳过image检查

                        # 如果还没有生成静态骨架图片，生成一张
                        if not self.static_skeleton_generated:
                            from PyQt5 import QtGui, QtCore

                            # print("=== 生成静态骨架图片 ===")

                            # 使用固定尺寸的白色背景（与编辑器相同）
                            static_w, static_h = 1235, 694  # 固定画布尺寸
                            display_image = np.ones((static_h, static_w, 3), dtype=np.uint8) * 255  # 白色背景

                            # 保存像素坐标（基于标准尺寸）
                            self.current_landmarks_pixels = []
                            self.coord_image_size = (static_w, static_h)

                            # 获取landmark列表
                            landmark_list = landmarks.landmark if hasattr(landmarks, 'landmark') else landmarks

                            # 不使用拉伸因子，直接使用原始坐标
                            # 记录每个关节点的像素坐标
                            self.raw_landmarks_pixels = []
                            for idx, landmark in enumerate(landmark_list):
                                if hasattr(landmark, 'x'):
                                    x_norm = landmark.x
                                    y_norm = landmark.y
                                else:
                                    x_norm = landmark['x']
                                    y_norm = landmark['y']

                                # 直接转换为像素坐标（不进行拉伸）
                                lm_x = int(x_norm * static_w)
                                lm_y = int(y_norm * static_h)

                                self.raw_landmarks_pixels.append((lm_x, lm_y))

                            self.current_landmarks_pixels = list(self.raw_landmarks_pixels)
                            self.skeleton_offset = (0, 0)

                            # 根据像素坐标将骨架居中显示（仅处理字典数据，避免影响实时流）
                            if landmark_list and isinstance(landmark_list[0], dict):
                                xs = [x for x, _ in self.raw_landmarks_pixels]
                                ys = [y for _, y in self.raw_landmarks_pixels]
                                min_x, max_x = min(xs), max(xs)
                                min_y, max_y = min(ys), max(ys)
                                width = max_x - min_x
                                height = max_y - min_y

                                offset_x = int((static_w - width) / 2 - min_x) if width > 0 else 0
                                offset_y = int((static_h - height) / 2 - min_y) if height > 0 else 0

                                if offset_x or offset_y:
                                    adjusted_pixels = []
                                    for (px, py) in self.raw_landmarks_pixels:
                                        new_x = max(0, min(static_w, px + offset_x))
                                        new_y = max(0, min(static_h, py + offset_y))
                                        adjusted_pixels.append((new_x, new_y))
                                    self.current_landmarks_pixels = adjusted_pixels
                                    self.skeleton_offset = (offset_x, offset_y)
                                else:
                                    self.current_landmarks_pixels = list(self.raw_landmarks_pixels)
                                    self.skeleton_offset = (0, 0)
                            # print(f"✓ 已保存 {len(self.current_landmarks_pixels)} 个关节点坐标 (图像尺寸: {static_w}x{static_h})")

                            # 绘制骨架 - 自定义颜色
                            try:
                                # 定义身体骨架连接（绿色）
                                body_connections = [
                                    # 面部椭圆
                                    (0, 1), (1, 2), (2, 3), (3, 7),  # 右眼区域
                                    (0, 4), (4, 5), (5, 6), (6, 8),  # 左眼区域
                                    (0, 9), (0, 10), (9, 10),  # 嘴巴
                                    (7, 0), (8, 0),  # 耳朵到鼻子

                                    # 躯干
                                    (11, 12),  # 肩膀水平线
                                    (11, 13),  # 右肩-右肘
                                    (12, 14),  # 左肩-左肘
                                    (13, 15),  # 右肘-右腕
                                    (14, 16),  # 左肘-左腕
                                    (11, 23),  # 右肩-右臀
                                    (12, 24),  # 左肩-左臀
                                    (23, 24),  # 臀部水平线

                                    # 腿部
                                    (23, 25),  # 右臀-右膝
                                    (24, 26),  # 左臀-左膝
                                    (25, 27),  # 右膝-右踝
                                    (26, 28),  # 左膝-左踝
                                ]

                                # 定义手部三角形连接（蓝色）
                                hand_connections = [
                                    # 右手三角形: 15(腕)-17(小拇指)-19(食指)-21(拇指)-15
                                    (15, 17), (17, 19), (19, 21), (21, 15),
                                    # 左手三角形: 16(腕)-18(小拇指)-20(食指)-22(拇指)-16
                                    (16, 18), (18, 20), (20, 22), (22, 16),
                                ]

                                # 定义脚部三角形连接（蓝色）
                                foot_connections = [
                                    # 右脚三角形: 27(踝)-29(跟)-31(尖)-27
                                    (27, 29), (29, 31), (31, 27),
                                    # 左脚三角形: 28(踝)-30(跟)-32(尖)-28
                                    (28, 30), (30, 32), (32, 28),
                                ]

                                # 绘制绿色身体骨架
                                for connection in body_connections:
                                    start_idx, end_idx = connection
                                    if start_idx < len(self.current_landmarks_pixels) and end_idx < len(self.current_landmarks_pixels):
                                        start_x, start_y = self.current_landmarks_pixels[start_idx]
                                        end_x, end_y = self.current_landmarks_pixels[end_idx]
                                        cv2.line(display_image, (start_x, start_y), (end_x, end_y), (0, 200, 0), 2)  # 绿色

                                # 绘制蓝色手部三角形
                                for connection in hand_connections:
                                    start_idx, end_idx = connection
                                    if start_idx < len(self.current_landmarks_pixels) and end_idx < len(self.current_landmarks_pixels):
                                        start_x, start_y = self.current_landmarks_pixels[start_idx]
                                        end_x, end_y = self.current_landmarks_pixels[end_idx]
                                        cv2.line(display_image, (start_x, start_y), (end_x, end_y), (255, 0, 0), 2)  # 蓝色

                                # 绘制蓝色脚部三角形
                                for connection in foot_connections:
                                    start_idx, end_idx = connection
                                    if start_idx < len(self.current_landmarks_pixels) and end_idx < len(self.current_landmarks_pixels):
                                        start_x, start_y = self.current_landmarks_pixels[start_idx]
                                        end_x, end_y = self.current_landmarks_pixels[end_idx]
                                        cv2.line(display_image, (start_x, start_y), (end_x, end_y), (255, 0, 0), 2)  # 蓝色

                                # 不再绘制关节点圆圈，改用按钮显示
                                # print("✓ 自定义骨架绘制完成（绿色身体 + 蓝色手脚）")

                            except Exception as draw_error:
                                print(f"骨架绘制失败: {draw_error}")
                                import traceback
                                traceback.print_exc()

                            # 转换为Qt图像并保存
                            rgb_image = cv2.cvtColor(display_image, cv2.COLOR_BGR2RGB)
                            h, w, ch = rgb_image.shape
                            bytes_per_line = ch * w
                            qt_image = QtGui.QImage(rgb_image.data, w, h, bytes_per_line, QtGui.QImage.Format_RGB888)
                            self.static_pixmap = QtGui.QPixmap.fromImage(qt_image.copy())

                            # 显示静态图片 - 使用KeepAspectRatioByExpanding填充更多空间
                            contents_rect = self.contentsRect()
                            scaled_pixmap = self.static_pixmap.scaled(
                                contents_rect.size(),
                                QtCore.Qt.KeepAspectRatioByExpanding,  # 改为扩展模式，填满UI
                                QtCore.Qt.SmoothTransformation
                            )
                            self.setPixmap(scaled_pixmap)

                            # 保存实际显示的pixmap尺寸，供点击事件使用
                            self.actual_pixmap_size = (scaled_pixmap.width(), scaled_pixmap.height())
                            # print(f"✓ 已保存pixmap尺寸: {self.actual_pixmap_size}")

                            self.static_skeleton_generated = True
                            # print("=== 静态骨架图片已生成并显示 ===")

                            # 创建关节点按钮
                            self.create_joint_buttons()
                            return

                        # 如果静态图片已生成，只更新选中点的显示
                        self.update_selected_points_display()

                        # 只在选择3个点后显示角度测量结果
                        if len(self.selected_points) > 0 and hasattr(self, 'angle_display'):
                            measurement_result = self.calculate_measurement_from_landmarks()
                            if measurement_result is not None:
                                mode_name = measurement_result.get('mode', '未知模式')
                                description = measurement_result.get('description', '')

                                text = f"【{mode_name}】\n{description}\n已选择关节点: {self.selected_points}"
                                self.angle_display.setText(text)
                    except Exception as e:
                        print(f"更新骨架显示失败: {e}")

                def update_selected_points_display(self):
                    """更新选中点的显示 - 现在通过按钮样式实现"""
                    # 不再需要在图片上绘制，按钮颜色会自动显示选中状态
                    pass

                def mousePressEvent(self, event):
                    """处理鼠标点击事件 - 已禁用，现在使用按钮"""
                    # 旧的坐标转换逻辑已被按钮系统替代
                    # 不再需要复杂的坐标变换计算
                    pass

                def calculate_angle_from_landmarks(self):
                    """兼容旧方法：计算三个关节点之间的角度"""
                    result = self.calculate_measurement_from_landmarks()
                    if result and result.get('mode') == '3点-角度':
                        return result.get('value')
                    return None

                def calculate_measurement_from_landmarks(self):
                    """只计算三点角度。"""
                    try:
                        if self.current_landmarks is None or len(self.selected_points) != 3:
                            return None

                        points = []
                        if hasattr(self.current_landmarks, 'landmark'):
                            for idx in self.selected_points:
                                landmark = self.current_landmarks.landmark[idx]
                                points.append([landmark.x, landmark.y])
                        else:
                            for idx in self.selected_points:
                                landmark = self.current_landmarks[idx]
                                points.append([landmark['x'], landmark['y']])

                        return build_angle_measurement(points)

                    except Exception as e:
                        print(f"测量计算失败: {e}")
                        import traceback
                        traceback.print_exc()
                        return None

                def clear_selection(self):
                    """清除所有高亮，并永久删除当前动作的标注点配置数据"""
                    self.selected_points.clear()
                    self.annotated_points.clear()

                    # 【新增】永久删除配置文件中的 joint_points（设置为空列表）
                    if hasattr(self, 'main_window') and self.main_window:
                        if getattr(self.main_window, 'active_angle_item_type', 'main') == 'correction':
                            self.main_window.clear_active_correction_points()
                            self.highlighted_points_changed.emit([])
                            return
                        current_action = getattr(self.main_window, 'current_sports', None)
                        if current_action and hasattr(self.main_window, 'angle_settings_manager'):
                            try:
                                # 获取当前动作的设置
                                settings = self.main_window.angle_settings_manager.get_action_settings(current_action)
                                if settings:
                                    # 设置为空列表而不是删除字段（更安全）
                                    settings['joint_points'] = []
                                    # 保存到配置文件
                                    self.main_window.angle_settings_manager.save_settings()
                                    self.main_window.current_selected_joint_points = []
                                    self.main_window.angle_values = []
                                    print(f"🗑️ [永久删除] 已从配置中删除动作 '{current_action}' 的标注点")
                            except Exception as e:
                                print(f"删除标注点配置失败: {e}")
                                import traceback
                                traceback.print_exc()

                    print(f"🧹[清除所有选点] 已清空")

                    # 更新按钮样式（所有按钮恢复为绿色）
                    if hasattr(self, 'joint_buttons'):
                        self.update_button_styles()

                    # 更新角度显示
                    if hasattr(self, 'update_angle_display') and self.update_angle_display:
                        self.update_angle_display()

                    # 【修改】清除视频线程中的所有高亮
                    self.highlighted_points_changed.emit([])

                def generate_default_skeleton(self):
                    """生成默认的骨架图（无需视频输入）"""
                    try:
                        # print("=== 生成默认骨架（启动时） ===")

                        default_landmarks = load_default_landmarks()
                        if not default_landmarks:
                            raise ValueError("未获取到默认骨架关键点数据")

                        # print(f"✓ 已创建 {len(default_landmarks)} 个默认关键点（标准人体布局）")

                        # 调用 update_frame 方法来生成骨架图
                        # 传入 None 作为 image 参数，因为我们会在 update_frame 中创建白色背景
                        self.update_frame(default_landmarks, None)

                        # print("=== 默认骨架生成完成 ===")

                    except Exception as e:
                        print(f"生成默认骨架失败: {e}")
                        import traceback
                        traceback.print_exc()
                        # 如果失败，显示提示信息
                        self.setText("默认骨架生成失败\n请载入视频查看骨架")

                def create_joint_buttons(self):
                    """创建关节点按钮"""
                    try:
                        from PyQt5 import QtWidgets, QtCore, QtGui

                        # print("=== 开始创建关节点按钮 ===")  # 注释掉启动日志

                        # 清除现有按钮
                        for button in self.joint_buttons.values():
                            button.deleteLater()
                        self.joint_buttons.clear()

                        # 获取必要的尺寸信息
                        if not self.coord_image_size or not hasattr(self, 'actual_pixmap_size'):
                            # print("缺少尺寸信息，无法创建按钮")
                            return

                        orig_w, orig_h = self.coord_image_size  # 600, 800
                        display_w, display_h = self.actual_pixmap_size

                        # 计算缩放比例
                        scale = display_w / orig_w

                        # 获取Label的内容区域
                        contents_rect = self.contentsRect()
                        label_w = contents_rect.width()
                        label_h = contents_rect.height()

                        # 计算居中偏移
                        center_offset_x = (label_w - display_w) / 2.0
                        center_offset_y = (label_h - display_h) / 2.0

                        # print(f"原图尺寸: {orig_w}x{orig_h}")
                        # print(f"显示尺寸: {display_w}x{display_h}")
                        # print(f"缩放比例: {scale:.3f}")
                        # print(f"居中偏移: ({center_offset_x:.1f}, {center_offset_y:.1f})")

                        # 根据当前骨架数据动态创建所有关节点按钮
                        total_landmarks = len(self.raw_landmarks_pixels)
                        key_joints = list(range(total_landmarks))

                        offset_x, offset_y = self.skeleton_offset

                        # 只为关键关节点创建按钮
                        for idx, (px, py) in enumerate(self.raw_landmarks_pixels):
                            # 跳过非关键点
                            if idx not in key_joints:
                                continue

                            adj_px = px + offset_x
                            adj_py = py + offset_y

                            # 计算按钮在Label中的位置
                            button_x = center_offset_x + adj_px * scale
                            button_y = center_offset_y + adj_py * scale

                            # 创建按钮
                            button = QtWidgets.QPushButton(str(idx), self)
                            button.setFixedSize(24, 24)  # 按钮大小

                            # 设置按钮位置（中心对齐到关节点）
                            button.move(int(button_x - 12), int(button_y - 12))

                            # 设置样式
                            button.setStyleSheet("""
                                QPushButton {
                                    background-color: rgba(0, 200, 0, 180);
                                    color: white;
                                    border: 2px solid rgba(0, 0, 0, 200);
                                    border-radius: 12px;
                                    font-size: 10px;
                                    font-weight: bold;
                                }
                                QPushButton:hover {
                                    background-color: rgba(0, 255, 0, 220);
                                }
                                QPushButton:pressed {
                                    background-color: rgba(255, 255, 0, 220);
                                }
                            """)

                            # 连接点击事件
                            button.clicked.connect(lambda checked, joint_idx=idx: self.on_joint_button_clicked(joint_idx))

                            # 显示按钮
                            button.show()

                            # 保存按钮引用（使用字典存储）
                            self.joint_buttons[idx] = button

                        # print(f"✓ 已创建 {len(self.joint_buttons)} 个关节点按钮")  # 注释掉启动日志

                    except Exception as e:
                        print(f"❌ 创建关节点按钮失败: {e}")
                        import traceback
                        traceback.print_exc()

                def on_joint_button_clicked(self, joint_idx):
                    """处理关节点按钮点击"""
                    try:
                        # print(f"点击了关节点 {joint_idx}")

                        # 检查是否已选择（如果是，则取消选择）
                        if joint_idx in self.selected_points:
                            self.selected_points.remove(joint_idx)
                            # print(f"取消选择关节点 {joint_idx}")
                        else:
                            # 角度测量固定选择3个点
                            if len(self.selected_points) >= 3:
                                # print(f"已达到最大选择数量(3个)，移除第一个选择")
                                self.selected_points.pop(0)

                            self.selected_points.append(joint_idx)
                            # print(f"选择关节点 {joint_idx}，当前选择: {self.selected_points}")

                        # 更新按钮样式（高亮选中的按钮）
                        self.update_button_styles()

                        # 更新角度显示
                        if hasattr(self, 'update_angle_display') and self.update_angle_display:
                            self.update_angle_display()

                        # 【修改】发送信号通知视频线程高亮显示：用户选择的点 + 动作配置的标注点
                        # 合并两个列表并去重
                        combined_points = list(set(self.selected_points + self.annotated_points))
                        self.highlighted_points_changed.emit(combined_points)
                        print(f"👆[选点] 用户:{self.selected_points} + 动作:{self.annotated_points} = 显示:{combined_points}")

                        if len(self.selected_points) == 3 and hasattr(self, 'main_window') and self.main_window:
                            self.main_window.apply_selected_joint_points_from_panel(list(self.selected_points))

                        # 注释掉自动暂停视频功能，避免窗口晃动
                        # if hasattr(self, 'main_window') and self.main_window:
                        #     self.main_window.pause_video_for_selection()

                    except Exception as e:
                        print(f"处理按钮点击失败: {e}")
                        import traceback
                        traceback.print_exc()

                def update_button_styles(self):
                    """更新按钮样式（高亮选中的按钮和已标注的按钮）"""
                    try:
                        for idx, button in self.joint_buttons.items():
                            if idx in self.selected_points:
                                # 选中状态：黄色高亮（最高优先级）
                                button.setStyleSheet("""
                                    QPushButton {
                                        background-color: rgba(255, 255, 0, 220);
                                        color: black;
                                        border: 3px solid rgba(255, 0, 0, 255);
                                        border-radius: 12px;
                                        font-size: 10px;
                                        font-weight: bold;
                                    }
                                    QPushButton:hover {
                                        background-color: rgba(255, 200, 0, 255);
                                    }
                                """)
                            elif idx in self.annotated_points:
                                # 已标注状态：橙色高亮
                                button.setStyleSheet("""
                                    QPushButton {
                                        background-color: rgba(255, 140, 0, 200);
                                        color: white;
                                        border: 2px solid rgba(255, 100, 0, 255);
                                        border-radius: 12px;
                                        font-size: 10px;
                                        font-weight: bold;
                                    }
                                    QPushButton:hover {
                                        background-color: rgba(255, 165, 0, 240);
                                    }
                                    QPushButton:pressed {
                                        background-color: rgba(255, 255, 0, 220);
                                    }
                                """)
                            else:
                                # 未选中状态：绿色
                                button.setStyleSheet("""
                                    QPushButton {
                                        background-color: rgba(0, 200, 0, 180);
                                        color: white;
                                        border: 2px solid rgba(0, 0, 0, 200);
                                        border-radius: 12px;
                                        font-size: 10px;
                                        font-weight: bold;
                                    }
                                    QPushButton:hover {
                                        background-color: rgba(0, 255, 0, 220);
                                    }
                                    QPushButton:pressed {
                                        background-color: rgba(255, 255, 0, 220);
                                    }
                                """)
                    except Exception as e:
                        print(f"更新按钮样式失败: {e}")

                def update_joint_button_positions(self):
                    """更新关节点按钮位置（窗口大小改变时调用）"""
                    try:
                        if not self.joint_buttons or not self.coord_image_size:
                            return

                        # 获取当前pixmap
                        current_pixmap = self.pixmap()
                        if not current_pixmap:
                            return

                        # 更新实际显示尺寸
                        self.actual_pixmap_size = (current_pixmap.width(), current_pixmap.height())

                        orig_w, orig_h = self.coord_image_size
                        display_w, display_h = self.actual_pixmap_size

                        # 计算缩放比例
                        scale = display_w / orig_w

                        # 获取Label的内容区域
                        contents_rect = self.contentsRect()
                        label_w = contents_rect.width()
                        label_h = contents_rect.height()

                        # 计算居中偏移
                        center_offset_x = (label_w - display_w) / 2.0
                        center_offset_y = (label_h - display_h) / 2.0

                        offset_x, offset_y = self.skeleton_offset

                        # 更新每个按钮的位置
                        for idx, button in self.joint_buttons.items():
                            if idx < len(self.raw_landmarks_pixels):
                                px, py = self.raw_landmarks_pixels[idx]
                                adj_px = px + offset_x
                                adj_py = py + offset_y

                                # 计算按钮在Label中的新位置
                                button_x = center_offset_x + adj_px * scale
                                button_y = center_offset_y + adj_py * scale

                                # 更新按钮位置（中心对齐到关节点）
                                button.move(int(button_x - 12), int(button_y - 12))

                    except Exception as e:
                        print(f"更新按钮位置失败: {e}")

                def set_annotated_points(self, point_indices):
                    """设置已标注的关节点索引列表（来自动作配置）

                    参数:
                        point_indices: 关节点索引列表，如 [11, 13, 15] (对应 LEFT_SHOULDER, LEFT_ELBOW, LEFT_WRIST)
                    """
                    try:
                        self.annotated_points = list(point_indices) if point_indices else []
                        # 更新按钮样式以显示高亮
                        if hasattr(self, 'joint_buttons'):
                            self.update_button_styles()
                    except Exception as e:
                        pass

                def resizeEvent(self, event):
                    """处理窗口大小改变事件"""
                    try:
                        super(ClickableLabel, self).resizeEvent(event)

                        # 如果已经生成了静态骨架，重新定位按钮
                        if self.static_skeleton_generated and self.joint_buttons:
                            # 使用延迟调用，确保布局完成后再更新按钮位置
                            QtCore.QTimer.singleShot(10, self.update_joint_button_positions)
                    except Exception as e:
                        print(f"处理窗口大小改变失败: {e}")

            # 创建可点击的标签实例
            self.main_skeleton_widget = ClickableLabel()
            self.main_skeleton_widget.main_window = self  # 保存主窗口引用
            # 设置合适的尺寸，让骨架能充分显示
            self.main_skeleton_widget.setMinimumWidth(560)
            self.main_skeleton_widget.setMaximumWidth(760)
            # 增加高度以充分显示骨架
            self.main_skeleton_widget.setMinimumHeight(620)
            self.main_skeleton_widget.setMaximumHeight(760)
            # 设置尺寸策略为Expanding，充分利用空间
            self.main_skeleton_widget.setSizePolicy(
                QtWidgets.QSizePolicy.Expanding,
                QtWidgets.QSizePolicy.Expanding
            )
            self.main_skeleton_widget.setText("骨架显示区域\n(等待视频流...)")
            self.main_skeleton_widget.setStyleSheet("""
                QLabel {
                    border: 2px solid #ddd;
                    border-radius: 5px;
                    background-color: #f9f9f9;
                    text-align: center;
                    color: #666;
                }
            """)
            # print("骨架组件已创建，使用正常样式")

            # 添加更新图像的方法
            def update_simple_display(landmarks, image):
                """带骨架绘制的图像显示更新"""
                try:
                    if image is not None:
                        import cv2
                        from PyQt5 import QtGui, QtCore
                        import mediapipe as mp

                        # 复制图像用于绘制
                        display_image = image.copy()

                        # 如果有landmark数据，绘制骨架
                        if landmarks is not None:
                            try:
                                # 使用MediaPipe绘制骨架
                                mp_drawing = mp.solutions.drawing_utils
                                mp_pose = mp.solutions.pose

                                mp_drawing.draw_landmarks(
                                    display_image,
                                    landmarks,
                                    mp_pose.POSE_CONNECTIONS,
                                    mp_drawing.DrawingSpec(color=(0, 255, 0), thickness=2, circle_radius=2),
                                    mp_drawing.DrawingSpec(color=(0, 0, 255), thickness=2, circle_radius=2)
                                )
                            except Exception as draw_error:
                                print(f"骨架绘制失败: {draw_error}")

                        # 转换为Qt图像
                        rgb_image = cv2.cvtColor(display_image, cv2.COLOR_BGR2RGB)
                        h, w, ch = rgb_image.shape

                        if h > 0 and w > 0:
                            bytes_per_line = ch * w
                            qt_image = QtGui.QImage(rgb_image.data, w, h, bytes_per_line, QtGui.QImage.Format_RGB888)

                            if not qt_image.isNull():
                                pixmap = QtGui.QPixmap.fromImage(qt_image)
                                if not pixmap.isNull():
                                    # 缩放以适应标签的内容区域大小
                                    contents_rect = self.main_skeleton_widget.contentsRect()
                                    contents_size = contents_rect.size()
                                    if contents_size.width() > 0 and contents_size.height() > 0:
                                        scaled_pixmap = pixmap.scaled(
                                            contents_size,
                                            QtCore.Qt.KeepAspectRatio,
                                            QtCore.Qt.SmoothTransformation
                                        )
                                        self.main_skeleton_widget.setPixmap(scaled_pixmap)
                except Exception as e:
                    print(f"更新骨架显示失败: {e}")

            # update_frame方法已经在类中定义了

            # 创建滚动区域包裹所有控件
            scroll_area = QtWidgets.QScrollArea()
            scroll_area.setWidgetResizable(True)
            scroll_area.setHorizontalScrollBarPolicy(QtCore.Qt.ScrollBarAlwaysOff)
            scroll_area.setMinimumWidth(580)
            scroll_area.setMaximumWidth(800)
            # 设置滚动区域的样式，隐藏边框
            scroll_area.setStyleSheet("QScrollArea { border: none; }")
            
            # 创建滚动内容容器
            skeleton_container = QtWidgets.QWidget()
            skeleton_layout = QtWidgets.QVBoxLayout(skeleton_container)
            skeleton_layout.setSpacing(3)  # 减小间距
            skeleton_layout.setContentsMargins(2, 2, 2, 2)

            self.angle_item_tabs = QtWidgets.QTabBar()
            self.angle_item_tabs.setExpanding(False)
            self.angle_item_tabs.setMovable(False)
            self.angle_item_tabs.setContextMenuPolicy(QtCore.Qt.CustomContextMenu)
            self.angle_item_tabs.currentChanged.connect(self.on_angle_item_tab_changed)
            self.angle_item_tabs.customContextMenuRequested.connect(self.on_angle_item_tab_context_menu)
            skeleton_layout.addWidget(self.angle_item_tabs, stretch=0)
            self.refresh_angle_item_tabs()

            # 添加骨架显示标签，给予更大的拉伸因子
            skeleton_layout.addWidget(self.main_skeleton_widget, stretch=5)

            # 添加角度显示区域（紧凑版）
            angle_display = QtWidgets.QLabel("角度测量：请选择3个关节点")
            angle_display.setStyleSheet("""
                QLabel {
                    border: 1px solid #ccc;
                    border-radius: 4px;
                    background-color: #f8f8f8;
                    padding: 8px 10px;
                    font-size: 18px;
                    font-weight: 600;
                    color: #202124;
                }
            """)
            angle_display.setWordWrap(True)
            angle_display.setMinimumHeight(48)
            skeleton_layout.addWidget(angle_display, stretch=0)

            # 创建按钮组容器（横向排列部分按钮）
            button_row1 = QtWidgets.QHBoxLayout()
            
            # 清除按钮
            clear_button = QtWidgets.QPushButton("清除选点")
            clear_button.setMaximumHeight(32)
            clear_button.clicked.connect(self.main_skeleton_widget.clear_selection)
            button_row1.addWidget(clear_button)
            
            skeleton_layout.addLayout(button_row1)

            # 角度波线图按钮
            angle_wave_group = QtWidgets.QGroupBox("角度波线图")
            angle_wave_group.setStyleSheet("""
                QGroupBox {
                    font-weight: bold;
                    border: 2px solid #2196F3;
                    border-radius: 6px;
                    margin-top: 10px;
                    padding: 10px;
                    font-size: 16px;
                }
                QGroupBox::title {
                    subcontrol-origin: margin;
                    padding: 0 8px;
                    color: #2196F3;
                }
            """)
            angle_wave_layout = QtWidgets.QVBoxLayout(angle_wave_group)
            angle_wave_layout.setContentsMargins(8, 16, 8, 10)
            self.angle_values = []
            angle_wave_button = QtWidgets.QPushButton("打开角度波线图")
            angle_wave_button.setMinimumHeight(46)
            angle_wave_button.setCursor(QtGui.QCursor(QtCore.Qt.PointingHandCursor))
            angle_wave_button.setStyleSheet("""
                QPushButton {
                    background-color: #1976D2;
                    color: white;
                    border: none;
                    border-radius: 6px;
                    padding: 10px;
                    font-size: 16px;
                    font-weight: bold;
                }
                QPushButton:hover {
                    background-color: #1565C0;
                }
                QPushButton:pressed {
                    background-color: #0D47A1;
                }
            """)
            angle_wave_button.clicked.connect(self.open_angle_wave_dialog)
            angle_wave_layout.addWidget(angle_wave_button)

            angle_form = QtWidgets.QGridLayout()
            angle_form.setHorizontalSpacing(8)
            angle_form.setVerticalSpacing(6)
            angle_fields = [
                ('max_angle', '最大角度', '#d32f2f'),
                ('min_angle', '最小角度', '#1976d2'),
                ('ideal_max_angle', '理想最大角度', '#f57c00'),
                ('ideal_min_angle', '理想最小角度', '#2e7d32'),
            ]
            for row, (field, label_text, color) in enumerate(angle_fields):
                label = QtWidgets.QLabel(label_text)
                label.setStyleSheet(f"color: {color}; font-weight: bold;")
                spinbox = QtWidgets.QDoubleSpinBox()
                spinbox.setRange(0, 360)
                spinbox.setDecimals(1)
                spinbox.setSingleStep(1.0)
                spinbox.setSuffix("°")
                spinbox.setAlignment(QtCore.Qt.AlignCenter)
                spinbox.setObjectName(f"spb_{field}")
                setattr(self, f"spb_{field}", spinbox)
                setattr(self, f"label_{field}", label)
                angle_form.addWidget(label, row, 0)
                angle_form.addWidget(spinbox, row, 1)

            self.label_correction_threshold_mode = QtWidgets.QLabel("判断方式")
            self.combo_correction_threshold_mode = QtWidgets.QComboBox()
            self.combo_correction_threshold_mode.addItem("检查最大角度不足", "max")
            self.combo_correction_threshold_mode.addItem("检查最小角度不足", "min")
            self.combo_correction_threshold_mode.currentIndexChanged.connect(self.update_correction_target_style)
            angle_form.addWidget(self.label_correction_threshold_mode, 2, 0)
            angle_form.addWidget(self.combo_correction_threshold_mode, 2, 1)

            self.label_target_angle = QtWidgets.QLabel("目标角度")
            self.label_target_angle.setStyleSheet("color: #d32f2f; font-weight: bold;")
            self.spb_target_angle = QtWidgets.QDoubleSpinBox()
            self.spb_target_angle.setRange(0, 360)
            self.spb_target_angle.setDecimals(1)
            self.spb_target_angle.setSingleStep(1.0)
            self.spb_target_angle.setSuffix("°")
            self.spb_target_angle.setAlignment(QtCore.Qt.AlignCenter)
            self.spb_target_angle.setObjectName("spb_target_angle")
            angle_form.addWidget(self.label_target_angle, 3, 0)
            angle_form.addWidget(self.spb_target_angle, 3, 1)

            self.label_fail_count_threshold = QtWidgets.QLabel("连续不达标次数")
            self.spb_fail_count_threshold = QtWidgets.QSpinBox()
            self.spb_fail_count_threshold.setRange(1, 20)
            self.spb_fail_count_threshold.setValue(1)
            self.spb_fail_count_threshold.setAlignment(QtCore.Qt.AlignCenter)
            angle_form.addWidget(self.label_fail_count_threshold, 4, 0)
            angle_form.addWidget(self.spb_fail_count_threshold, 4, 1)

            self.label_success_count_threshold = QtWidgets.QLabel("连续达标次数")
            self.spb_success_count_threshold = QtWidgets.QSpinBox()
            self.spb_success_count_threshold.setRange(1, 20)
            self.spb_success_count_threshold.setValue(2)
            self.spb_success_count_threshold.setAlignment(QtCore.Qt.AlignCenter)
            angle_form.addWidget(self.label_success_count_threshold, 5, 0)
            angle_form.addWidget(self.spb_success_count_threshold, 5, 1)

            self.label_correction_name = QtWidgets.QLabel("条件名称")
            self.edit_correction_name = QtWidgets.QLineEdit()
            angle_form.addWidget(self.label_correction_name, 6, 0)
            angle_form.addWidget(self.edit_correction_name, 6, 1)

            self.label_correction_prompt = QtWidgets.QLabel("不达标提示语")
            self.edit_correction_prompt = QtWidgets.QTextEdit()
            self.edit_correction_prompt.setMinimumHeight(72)
            self.edit_correction_prompt.setPlaceholderText("连续不达标达到次数后播报")
            angle_form.addWidget(self.label_correction_prompt, 7, 0)
            angle_form.addWidget(self.edit_correction_prompt, 7, 1)

            self.label_recovery_prompt = QtWidgets.QLabel("恢复达标提示语")
            self.edit_recovery_prompt = QtWidgets.QTextEdit()
            self.edit_recovery_prompt.setMinimumHeight(72)
            self.edit_recovery_prompt.setPlaceholderText("提示后连续达标达到次数时播报")
            angle_form.addWidget(self.label_recovery_prompt, 8, 0)
            angle_form.addWidget(self.edit_recovery_prompt, 8, 1)
            angle_wave_layout.addLayout(angle_form)

            save_replay_button = QtWidgets.QPushButton("保存并重播")
            save_replay_button.setMinimumHeight(36)
            save_replay_button.setCursor(QtGui.QCursor(QtCore.Qt.PointingHandCursor))
            save_replay_button.clicked.connect(lambda: self.save_main_angle_editor_settings(replay=True))
            save_replay_button.setStyleSheet("""
                QPushButton {
                    background-color: #455A64;
                    color: white;
                    border: none;
                    border-radius: 5px;
                    padding: 8px;
                    font-size: 14px;
                    font-weight: bold;
                }
                QPushButton:hover { background-color: #37474F; }
            """)
            angle_wave_layout.addWidget(save_replay_button)
            self.load_main_angle_editor_settings()

            self.list_correction_rules = None
            self.refresh_correction_rules_list()
            self.update_angle_editor_mode()
            skeleton_layout.addWidget(angle_wave_group)
            
            # 将容器设置到滚动区域
            scroll_area.setWidget(skeleton_container)
            self.keypoint_panel_scroll_area = scroll_area
            write_log("人体关键点设置滚动内容已绑定")

            # 将角度显示标签保存到骨架组件中，方便更新
            self.main_skeleton_widget.angle_display = angle_display

            # 更新角度显示的方法
            def update_angle_display():
                # 获取当前测量结果
                measurement_result = self.main_skeleton_widget.calculate_measurement_from_landmarks()
                
                if measurement_result:
                    mode_name = measurement_result.get('mode', '未知模式')
                    description = measurement_result.get('description', '')
                    angle_display.setText(f"【{mode_name}】\n{description}")
                else:
                    count = len(self.main_skeleton_widget.selected_points)
                    if count > 0:
                        angle_display.setText(f"已选择 {count} 个关节点\n请固定选择3个点")
                    elif getattr(self, 'active_angle_item_type', 'main') == 'correction':
                        angle_display.setText("子角度测量：请选择3个关节点")
                    else:
                        angle_display.setText("角度测量：请选择3个关节点")



            # 更新鼠标点击事件，添加角度显示更新
            original_mouse_press = self.main_skeleton_widget.mousePressEvent
            def enhanced_mouse_press(event):
                original_mouse_press(event)
                update_angle_display()

            self.main_skeleton_widget.mousePressEvent = enhanced_mouse_press
            self.main_skeleton_widget.update_angle_display = update_angle_display
            clear_button.clicked.connect(update_angle_display)

            self.create_keypoint_panel_from_scroll_area()
            write_log("人体关键点设置内容创建完成")
            return

            # 专门寻找水平布局并插入到左侧
            layout_added = False

            # print("正在寻找合适的水平布局...")

            # 首先尝试找到horizontalLayout_5（这应该是主水平布局）
            if hasattr(self, 'horizontalLayout_5') and self.horizontalLayout_5:
                # print(f"找到horizontalLayout_5，当前有 {self.horizontalLayout_5.count()} 个子项")

                # 插入滚动区域到最左侧位置
                self.horizontalLayout_5.insertWidget(0, scroll_area)
                # print("骨架组件（滚动区域）已插入到horizontalLayout_5的最左侧")

                # 设置拉伸因子
                self.horizontalLayout_5.setStretchFactor(scroll_area, 2)
                layout_added = True

            # 如果没有horizontalLayout_5，寻找其他水平布局
            else:
                # 遍历所有属性，寻找QHBoxLayout
                for attr_name in dir(self):
                    attr = getattr(self, attr_name, None)
                    if attr and hasattr(attr, 'count') and hasattr(attr, 'insertWidget'):
                        # 尝试插入并检查是否是水平布局
                        try:
                            # print(f"找到可能的布局: {attr_name}")
                            attr.insertWidget(0, scroll_area)
                            # print(f"骨架组件（滚动区域）已插入到 {attr_name} 的最左侧")
                            layout_added = True
                            break
                        except Exception as e:
                            # print(f"无法插入到 {attr_name}: {e}")
                            continue

            # 如果仍然没有找到合适的布局，强制重新组织tab_2的布局
            if not layout_added and hasattr(self, 'tab_2'):
                # print("强制重新组织tab_2的布局为左右结构")
                from PyQt5 import QtWidgets

                # 获取tab_2的当前布局
                current_layout = self.tab_2.layout()
                if current_layout:
                    # 获取所有现有控件
                    existing_widgets = []
                    while current_layout.count():
                        item = current_layout.takeAt(0)
                        if item.widget():
                            existing_widgets.append(item.widget())

                    # 创建新的水平布局
                    new_h_layout = QtWidgets.QHBoxLayout()

                    # 添加滚动区域到左侧
                    new_h_layout.addWidget(scroll_area, stretch=1)

                    # 将原有控件添加到右侧容器
                    if existing_widgets:
                        right_container = QtWidgets.QWidget()
                        right_layout = QtWidgets.QVBoxLayout(right_container)
                        for widget in existing_widgets:
                            right_layout.addWidget(widget)
                        new_h_layout.addWidget(right_container, stretch=3)

                    # 设置新布局
                    self.tab_2.setLayout(new_h_layout)
                    # print("已创建新的左右布局结构（包含滚动区域）")
                    layout_added = True

            if not layout_added:
                # print("警告：无法找到任何合适的布局")
                # 作为最后的手段，直接添加到tab_2
                if hasattr(self, 'tab_2'):
                    self.tab_2.layout().addWidget(scroll_area)
                    # print("骨架组件（滚动区域）已直接添加到tab_2")
            # else:
                # print("骨架组件（滚动区域）已成功添加到页面左侧")

            try:
                self.create_keypoint_panel_from_scroll_area()
            except Exception as dock_exc:
                write_exception("创建悬浮关键点面板失败", dock_exc)
                print(f"创建悬浮关键点面板失败，保留页面内显示: {dock_exc}")

        except Exception as e:
            write_exception("添加简化版骨架组件失败", e)
            print(f"添加简化版骨架组件失败: {e}")
            import traceback
            traceback.print_exc()

    def add_skeleton_widget_to_existing_layout(self):
        """添加骨架组件到现有布局的左侧"""
        try:
            from PyQt5 import QtWidgets
            from realtime_skeleton_widget import RealtimeSkeletonWidget

            print("正在添加骨架组件到页面左侧...")

            # 创建骨架组件
            self.main_skeleton_widget = RealtimeSkeletonWidget(self)
            self.main_skeleton_widget.selection_state_changed.connect(self.on_main_angle_selection_changed)
            self.main_skeleton_widget.apply_requested.connect(self.on_main_angle_apply_requested)
            self.main_skeleton_widget.angle_analysis_applied.connect(self.on_main_angle_analysis_applied)

            # 设置骨架组件的大小策略，让它占据合适的左侧空间
            self.main_skeleton_widget.setMinimumWidth(320)
            self.main_skeleton_widget.setMaximumWidth(420)

            # 查找tab_2的主布局（应该是horizontalLayout_5）
            if hasattr(self, 'tab_2') and self.tab_2.layout():
                tab_layout = self.tab_2.layout()

                # 如果tab_2有horizontalLayout_5，我们需要在水平布局中插入骨架组件
                if hasattr(self, 'horizontalLayout_5') and self.horizontalLayout_5:
                    print("找到水平布局，将在左侧插入骨架组件")

                    # 将骨架组件插入到水平布局的最左侧
                    self.horizontalLayout_5.insertWidget(0, self.main_skeleton_widget)
                    print("骨架组件已插入到水平布局左侧")
                else:
                    print("未找到horizontalLayout_5，尝试其他方法")
                    # 如果没有horizontalLayout_5，创建一个新的水平布局
                    new_h_layout = QtWidgets.QHBoxLayout()

                    # 获取当前tab_2中的所有控件
                    existing_widgets = []
                    while tab_layout.count():
                        item = tab_layout.takeAt(0)
                        if item.widget():
                            existing_widgets.append(item.widget())

                    # 添加骨架组件到左侧
                    new_h_layout.addWidget(self.main_skeleton_widget)

                    # 将原有控件添加到一个容器中，然后放到右侧
                    if existing_widgets:
                        right_container = QtWidgets.QWidget()
                        right_layout = QtWidgets.QVBoxLayout(right_container)
                        for widget in existing_widgets:
                            right_layout.addWidget(widget)
                        new_h_layout.addWidget(right_container)

                    # 将新布局设置到tab_2
                    tab_layout.addLayout(new_h_layout)
                    print("骨架组件已添加到新创建的水平布局左侧")
            else:
                print("无法找到tab_2或其布局")

        except Exception as e:
            print(f"添加骨架组件失败: {e}")
            import traceback
            traceback.print_exc()

    def reorganize_main_tab_layout(self):
        """重新组织实时识别与评价页面布局，在左侧添加自动分析功能"""
        try:
            from PyQt5 import QtWidgets

            print("开始重组实时识别与评价页面布局...")

            # 找到实时识别与评价页面（tab）
            if not hasattr(self, 'tab_2'):
                print("未找到实时识别与评价页面")
                return

            # 获取tab_2的布局
            tab_2_layout = self.tab_2.layout()
            if not tab_2_layout:
                print("tab_2没有布局")
                return

            # 创建新的水平布局作为主布局
            main_container = QtWidgets.QWidget()
            main_layout = QtWidgets.QHBoxLayout(main_container)
            main_layout.setSpacing(10)
            main_layout.setContentsMargins(5, 5, 5, 5)

            # 创建左侧容器（原有的左侧内容 + 新的骨架组件）
            left_container = QtWidgets.QWidget()
            left_layout = QtWidgets.QVBoxLayout(left_container)
            left_layout.setSpacing(10)

            # 创建右侧容器（原有的右侧内容）
            right_container = QtWidgets.QWidget()
            right_layout = QtWidgets.QVBoxLayout(right_container)
            right_layout.setSpacing(10)

            # 将原有布局中的控件移动到新的左右容器
            # 假设tab_2中有一个horizontalLayout_5包含左右两部分
            if hasattr(self, 'horizontalLayout_5') and self.horizontalLayout_5:
                # 获取horizontalLayout_5中的控件
                h_layout = self.horizontalLayout_5
                items_to_move = []

                for i in range(h_layout.count()):
                    item = h_layout.itemAt(i)
                    if item.widget():
                        items_to_move.append(item.widget())

                # 假设第一个控件是左侧，第二个是右侧
                if len(items_to_move) >= 2:
                    left_widget = items_to_move[0]
                    right_widget = items_to_move[1]

                    # 将左侧控件的所有子控件移动到新的左侧容器
                    if left_widget.layout():
                        while left_widget.layout().count():
                            child_item = left_widget.layout().takeAt(0)
                            if child_item.widget():
                                left_layout.addWidget(child_item.widget())

                    # 将右侧控件的所有子控件移动到新的右侧容器
                    if right_widget.layout():
                        while right_widget.layout().count():
                            child_item = right_widget.layout().takeAt(0)
                            if child_item.widget():
                                right_layout.addWidget(child_item.widget())

            # 在左侧容器底部添加骨架分析组件
            # 创建分隔线
            line = QtWidgets.QFrame()
            line.setFrameShape(QtWidgets.QFrame.HLine)
            line.setFrameShadow(QtWidgets.QFrame.Sunken)
            left_layout.addWidget(line)

            # 创建骨架分析组
            skeleton_analysis_group = QtWidgets.QGroupBox("骨架实时映射与角度分析")
            skeleton_analysis_group.setMinimumHeight(300)
            skeleton_layout = QtWidgets.QVBoxLayout(skeleton_analysis_group)

            # 添加实时骨架预览组件
            from realtime_skeleton_widget import RealtimeSkeletonWidget
            self.main_skeleton_widget = RealtimeSkeletonWidget(self)
            self.main_skeleton_widget.selection_state_changed.connect(self.on_main_angle_selection_changed)
            self.main_skeleton_widget.apply_requested.connect(self.on_main_angle_apply_requested)
            self.main_skeleton_widget.angle_analysis_applied.connect(self.on_main_angle_analysis_applied)
            self.main_skeleton_widget.setSizePolicy(QtWidgets.QSizePolicy.Expanding, QtWidgets.QSizePolicy.Expanding)

            skeleton_layout.addWidget(self.main_skeleton_widget)
            left_layout.addWidget(skeleton_analysis_group)

            # 添加左右容器到主布局
            main_layout.addWidget(left_container, stretch=2)  # 左侧占更多空间
            main_layout.addWidget(right_container, stretch=1)

            # 清除tab_2的旧布局并设置新布局
            while tab_2_layout.count():
                item = tab_2_layout.takeAt(0)
                if item.widget():
                    item.widget().setParent(None)

            tab_2_layout.addWidget(main_container)

            print("实时识别与评价页面布局重组完成")

        except Exception as e:
            print(f"重组界面布局失败: {e}")
            import traceback
            traceback.print_exc()

    def on_main_angle_selection_changed(self, joint_names, angle, ready):
        """主页面骨架选点状态变化"""
        try:
            if ready and joint_names:
                # print(f"主页面选择关节点: {joint_names}, 角度: {angle}")
                self.current_selected_joint_points = joint_names
                self.current_measured_angle = angle

                # 更新当前动作的角度设置
                current_action = getattr(self, 'current_sports', None)
                if current_action and hasattr(self, 'angle_settings_manager'):
                    # 可以实时更新角度范围
                    pass
        except Exception as e:
            print(f"主页面选点状态变化处理失败: {e}")

    def on_main_angle_apply_requested(self, joint_names, angle):
        """主页面申请应用角度设置"""
        try:
            current_action = getattr(self, 'current_sports', None)
            if not current_action:
                self.showMessage("请先开始动作识别")
                return

            # 应用到当前动作的角度设置
            if hasattr(self, 'angle_settings_manager'):
                settings = self.angle_settings_manager.get_action_settings(current_action)
                if settings:
                    # 基于当前测量角度建议角度范围
                    suggested_min = max(10, angle - 20)
                    suggested_max = min(170, angle + 20)

                    settings['min_angle'] = suggested_min
                    settings['max_angle'] = suggested_max
                    settings['ideal_min_angle'] = settings.get('ideal_min_angle', suggested_min)
                    settings['ideal_max_angle'] = settings.get('ideal_max_angle', suggested_max)
                    settings['joint_points'] = joint_names
                    self.angle_settings_manager.save_settings()

                    # 更新UI显示
                    self.load_action_angle_settings(current_action)

                    self.showMessage(f"已应用角度设置到 '{current_action}': {joint_names}, 基准角度: {angle:.1f}°")
                    # print(f"主页面应用角度设置: 动作={current_action}, 关节点={joint_names}, 角度={angle:.1f}°")
        except Exception as e:
            print(f"主页面应用角度设置失败: {e}")

    def on_main_angle_analysis_applied(self, max_angle, min_angle, cycles):
        """主页面角度分析结果应用"""
        try:
            current_action = getattr(self, 'current_sports', None)
            if not current_action:
                self.showMessage("请先开始动作识别")
                return

            # 应用分析结果
            if hasattr(self, 'angle_settings_manager'):
                settings = self.angle_settings_manager.get_action_settings(current_action)
                if settings:
                    settings['max_angle'] = max_angle
                    settings['min_angle'] = min_angle
                    settings['ideal_max_angle'] = settings.get('ideal_max_angle', max_angle)
                    settings['ideal_min_angle'] = settings.get('ideal_min_angle', min_angle)
                    self.angle_settings_manager.save_settings()

                    # 更新UI显示
                    self.load_action_angle_settings(current_action)

                    self.showMessage(f"已应用分析结果到 '{current_action}': 最大{max_angle:.1f}°, 最小{min_angle:.1f}° ({cycles}个循环)")
                    # print(f"主页面角度分析结果应用: 动作={current_action}, 最大={max_angle:.1f}°, 最小={min_angle:.1f}°, 循环={cycles}")
        except Exception as e:
            print(f"主页面角度分析结果应用失败: {e}")

    def toggle_video_pause(self):
        """切换视频暂停/播放状态"""
        try:
            is_paused = False

            # 切换主视频线程状态
            if hasattr(self, 'video_thread') and self.video_thread:
                is_paused = self.video_thread.toggle_pause()

            # 切换校验模式视频线程状态
            if hasattr(self, 'validation_thread') and self.validation_thread:
                is_paused = self.validation_thread.toggle_pause()

            # 更新按钮文本和状态
            if hasattr(self, 'pause_play_button'):
                if is_paused:
                    self.pause_play_button.setText("▶ 继续播放")
                    self.pause_play_button.setChecked(True)
                else:
                    self.pause_play_button.setText("⏸ 暂停视频")
                    self.pause_play_button.setChecked(False)

            # 记录日志
            status = "已暂停" if is_paused else "已继续播放"
            if hasattr(self, 'plainTextEdit'):
                self.plainTextEdit.appendPlainText(f"⏯ {status}")
            # print(f"视频控制: {status}")

        except Exception as e:
            print(f"切换视频状态失败: {e}")

    def pause_video_for_selection(self):
        """选点时自动暂停视频"""
        try:
            # 暂停主视频线程
            if hasattr(self, 'video_thread') and self.video_thread:
                self.video_thread.pause()

            # 暂停校验模式视频线程
            if hasattr(self, 'validation_thread') and self.validation_thread:
                self.validation_thread.pause()

            # 更新按钮状态
            if hasattr(self, 'pause_play_button'):
                self.pause_play_button.setText("▶ 继续播放")
                self.pause_play_button.setChecked(True)

        except Exception as e:
            print(f"自动暂停视频失败: {e}")

    def showMessage(self, message):
        """显示消息"""
        try:
            from PyQt5.QtWidgets import QMessageBox
            QMessageBox.information(self, "提示", message)
        except Exception as e:
            print(f'显示消息失败: {e}')

    def keyPressEvent(self, event):
        """处理键盘事件"""
        try:
            from PyQt5.QtCore import Qt
            from PyQt5.QtWidgets import QComboBox, QLineEdit, QTextEdit, QPlainTextEdit, QPushButton

            # 检查是否按下空格键
            if event.key() == Qt.Key_Space:
                # 获取当前焦点控件
                focused_widget = self.focusWidget()

                # 如果焦点在可编辑控件或按钮上,不拦截空格键,让它们正常处理
                # 注意：这里我们要特别处理,只在视频播放时才拦截空格键
                if focused_widget and isinstance(focused_widget, (QComboBox, QLineEdit, QTextEdit, QPlainTextEdit, QPushButton)):
                    # 如果没有正在运行的视频,让控件正常处理空格键
                    has_running_video = (hasattr(self, 'video_thread') and self.video_thread) or \
                                       (hasattr(self, 'validation_thread') and self.validation_thread)

                    if not has_running_video:
                        super().keyPressEvent(event)
                        return

                    # 如果有视频在运行,拦截空格键用于暂停/播放,并移除焦点
                    focused_widget.clearFocus()

                # 阻止事件继续传播
                event.accept()

                # 如果有正在运行的视频线程,切换暂停状态
                if hasattr(self, 'video_thread') and self.video_thread:
                    is_paused = self.video_thread.toggle_pause()
                    status = "已暂停" if is_paused else "已继续播放"
                    if hasattr(self, 'plainTextEdit'):
                        self.plainTextEdit.appendPlainText(f"⏯ {status}")
                    # print(f"空格键: {status}")

                # 校验模式的视频线程
                if hasattr(self, 'validation_thread') and self.validation_thread:
                    is_paused = self.validation_thread.toggle_pause()
                    status = "已暂停" if is_paused else "已继续播放"
                    if hasattr(self, 'plainTextEdit_validation_log'):
                        self.plainTextEdit_validation_log.appendPlainText(f"⏯ {status}")
                    # print(f"校验视频空格键: {status}")
            else:
                # 其他键盘事件交给父类处理
                super().keyPressEvent(event)
        except Exception as e:
            print(f"键盘事件处理失败: {e}")
            super().keyPressEvent(event)
    
    def on_threshold_scale_changed(self, value):
        """处理阈值缩放因子滑块变化"""
        try:
            # 转换为0.5-1.0范围
            scale_factor = value / 100.0
            
            # 获取当前原始阈值
            max_threshold = self.spb_maxAngle.value()
            min_threshold = self.spb_minAngle.value()
            
            # 计算缩放后的阈值范围
            threshold_center = (max_threshold + min_threshold) / 2
            threshold_range = max_threshold - min_threshold
            scaled_range = threshold_range * scale_factor
            
            new_max = threshold_center + scaled_range / 2
            new_min = threshold_center - scaled_range / 2
            
            # 更新标签显示：缩放比例 + 实际阈值范围
            range_text = f"{scale_factor:.2f} [{new_min:.0f}° - {new_max:.0f}°]"
            self.threshold_value_label.setText(range_text)
            
            # 更新video_thread的阈值缩放因子
            if hasattr(self, 'video_thread') and self.video_thread:
                self.video_thread.set_threshold_scale_factor(scale_factor)
                # print(f"已更新阈值缩放因子: {scale_factor:.2f}, 实际范围: {new_min:.0f}° - {new_max:.0f}°")
                
            # 更新validation_thread的阈值缩放因子（如果存在）
            if hasattr(self, 'validation_thread') and self.validation_thread:
                self.validation_thread.set_threshold_scale_factor(scale_factor)
                
            # 显示提示信息
            if hasattr(self, 'plainTextEdit'):
                hint = f"范围已缩小至 {new_min:.0f}°-{new_max:.0f}°，计数更灵敏" if scale_factor < 1.0 else f"使用原始范围 {min_threshold}°-{max_threshold}°"
                self.plainTextEdit.appendPlainText(f"✓ 阈值缩放: {scale_factor:.2f} ({hint})")
                
        except Exception as e:
            print(f"更新阈值缩放因子失败: {e}")
    
    def on_confidence_changed(self, value):
        """处理置信度滑块变化"""
        try:
            # 转换为0.1-1.0范围
            confidence = value / 100.0
            self.confidence_value_label.setText(f"{confidence:.2f}")
            
            # 更新video_thread的置信度
            if hasattr(self, 'video_thread') and self.video_thread:
                self.video_thread.set_min_detection_confidence(confidence)
                self.video_thread.set_min_tracking_confidence(confidence)
                # print(f"已更新识别置信度: {confidence:.2f}")
                
            # 更新validation_thread的置信度（如果存在）
            if hasattr(self, 'validation_thread') and self.validation_thread:
                self.validation_thread.set_min_detection_confidence(confidence)
                self.validation_thread.set_min_tracking_confidence(confidence)
                
            # 显示提示信息
            if hasattr(self, 'plainTextEdit'):
                self.plainTextEdit.appendPlainText(f"✓ 识别置信度已调整为: {confidence:.2f}")
                
        except Exception as e:
            print(f"更新置信度失败: {e}")
    
if __name__ == "__main__":
    import sys
    app = QtWidgets.QApplication(sys.argv)
    window = myWindow()
    window.showMaximized()  # 启动时直接最大化
    sys.exit(app.exec_())
