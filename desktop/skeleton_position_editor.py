"""
骨骼点位置编辑器
用于手动调整33个骨骼关键点的位置
"""

import sys
import json
from PyQt5.QtWidgets import (QApplication, QMainWindow, QWidget, QVBoxLayout,
                             QHBoxLayout, QPushButton, QLabel, QFileDialog,
                             QTextEdit, QGroupBox, QScrollArea)
from PyQt5.QtCore import Qt, QPoint
from PyQt5.QtGui import QPixmap, QPainter, QColor, QPen, QFont

class DraggableButton(QPushButton):
    """可拖动的按钮"""
    def __init__(self, text, parent=None):
        super().__init__(text, parent)
        self.setFixedSize(18, 18)  # 缩小按钮尺寸
        self.dragging = False
        self.offset = QPoint()

        # 设置样式
        self.setStyleSheet("""
            QPushButton {
                background-color: rgba(255, 200, 0, 200);
                color: black;
                border: 1px solid black;
                border-radius: 9px;
                font-size: 9px;
                font-weight: bold;
                padding: 0px;
            }
            QPushButton:hover {
                background-color: rgba(255, 100, 0, 220);
                border: 2px solid red;
            }
        """)

    def mousePressEvent(self, event):
        if event.button() == Qt.LeftButton:
            self.dragging = True
            self.offset = event.pos()
            self.raise_()  # 置于最顶层

    def mouseMoveEvent(self, event):
        if self.dragging:
            # 计算新位置
            new_pos = self.mapToParent(event.pos() - self.offset)
            # 限制在父控件范围内
            parent_rect = self.parent().rect()
            x = max(0, min(new_pos.x(), parent_rect.width() - self.width()))
            y = max(0, min(new_pos.y(), parent_rect.height() - self.height()))
            self.move(x, y)

    def mouseReleaseEvent(self, event):
        if event.button() == Qt.LeftButton:
            self.dragging = False


class ImageLabel(QLabel):
    """显示图片的标签"""
    def __init__(self, parent=None):
        super().__init__(parent)
        self.setMinimumSize(1000, 800)  # 增大图片显示区域
        self.setScaledContents(False)
        self.setStyleSheet("background-color: #f0f0f0; border: 2px solid #999;")
        self.setText("点击'载入图片'加载参考图")
        self.setAlignment(Qt.AlignCenter)

        # 保存原始图片和缩放后的图片
        self.original_pixmap = None
        self.scaled_pixmap = None

    def setPixmap(self, pixmap):
        """设置图片并自动缩放"""
        self.original_pixmap = pixmap
        self.update_scaled_pixmap()

    def update_scaled_pixmap(self):
        """更新缩放后的图片"""
        if self.original_pixmap:
            self.scaled_pixmap = self.original_pixmap.scaled(
                self.size(),
                Qt.KeepAspectRatio,
                Qt.SmoothTransformation
            )
            super().setPixmap(self.scaled_pixmap)

    def resizeEvent(self, event):
        """窗口大小改变时重新缩放图片"""
        super().resizeEvent(event)
        self.update_scaled_pixmap()


class SkeletonPositionEditor(QMainWindow):
    """骨骼点位置编辑器主窗口"""

    # MediaPipe 33个关键点名称
    LANDMARK_NAMES = [
        "0-nose", "1-right_eye_inner", "2-right_eye", "3-right_eye_outer",
        "4-left_eye_inner", "5-left_eye", "6-left_eye_outer",
        "7-right_ear", "8-left_ear",
        "9-mouth_right", "10-mouth_left",
        "11-right_shoulder", "12-left_shoulder",
        "13-right_elbow", "14-left_elbow",
        "15-right_wrist", "16-left_wrist",
        "17-right_pinky", "18-left_pinky",
        "19-right_index", "20-left_index",
        "21-right_thumb", "22-left_thumb",
        "23-right_hip", "24-left_hip",
        "25-right_knee", "26-left_knee",
        "27-right_ankle", "28-left_ankle",
        "29-right_heel", "30-left_heel",
        "31-right_foot_index", "32-left_foot_index"
    ]

    def __init__(self):
        super().__init__()
        self.setWindowTitle("骨骼点位置编辑器")
        self.setGeometry(50, 50, 1600, 900)  # 增大窗口尺寸

        self.buttons = []  # 存储所有按钮
        self.image_label = None
        self.canvas_width = 1235  # 固定画布宽度
        self.canvas_height = 694  # 固定画布高度
        self.init_ui()

        # 自动加载当前配置
        self.auto_load_config()

    def init_ui(self):
        """初始化UI"""
        # 中心部件
        central_widget = QWidget()
        self.setCentralWidget(central_widget)

        # 主布局（水平）
        main_layout = QHBoxLayout(central_widget)

        # 左侧：图片显示区域
        left_widget = QWidget()
        left_layout = QVBoxLayout(left_widget)

        # 图片显示标签 - 设置固定大小
        self.image_label = ImageLabel()
        self.image_label.setFixedSize(self.canvas_width, self.canvas_height)
        self.image_label.setStyleSheet("background-color: #2a2a2a; border: 2px solid #00d4ff;")
        left_layout.addWidget(self.image_label)

        # 图片控制按钮
        image_btn_layout = QHBoxLayout()

        btn_load = QPushButton("📁 载入图片")
        btn_load.clicked.connect(self.load_image)
        btn_load.setStyleSheet("font-size: 14px; padding: 8px;")
        image_btn_layout.addWidget(btn_load)

        btn_reset = QPushButton("🔄 重置按钮位置")
        btn_reset.clicked.connect(self.reset_buttons)
        btn_reset.setStyleSheet("font-size: 14px; padding: 8px;")
        image_btn_layout.addWidget(btn_reset)

        left_layout.addLayout(image_btn_layout)

        main_layout.addWidget(left_widget, stretch=4)  # 增大图片区域比例

        # 右侧：控制面板
        right_widget = QWidget()
        right_widget.setMaximumWidth(400)  # 限制右侧面板宽度
        right_layout = QVBoxLayout(right_widget)

        # 说明文字
        info_label = QLabel("📍 骨骼点位置编辑器\n\n"
                           "1. 点击'载入图片'加载参考图\n"
                           "2. 拖动数字按钮到对应位置\n"
                           "3. 点击'导出坐标'保存结果")
        info_label.setStyleSheet("font-size: 13px; padding: 10px; background-color: #e3f2fd; border-radius: 5px;")
        info_label.setWordWrap(True)
        right_layout.addWidget(info_label)

        # 坐标预览
        coord_group = QGroupBox("坐标预览（像素坐标）")
        coord_layout = QVBoxLayout(coord_group)

        self.coord_text = QTextEdit()
        self.coord_text.setReadOnly(True)
        self.coord_text.setMaximumHeight(250)
        self.coord_text.setStyleSheet("font-family: monospace; font-size: 11px;")
        coord_layout.addWidget(self.coord_text)

        btn_refresh = QPushButton("🔍 刷新坐标")
        btn_refresh.clicked.connect(self.refresh_coordinates)
        coord_layout.addWidget(btn_refresh)

        right_layout.addWidget(coord_group)

        # 归一化坐标预览
        norm_group = QGroupBox("归一化坐标（0-1范围）")
        norm_layout = QVBoxLayout(norm_group)

        self.norm_text = QTextEdit()
        self.norm_text.setReadOnly(True)
        self.norm_text.setMaximumHeight(250)
        self.norm_text.setStyleSheet("font-family: monospace; font-size: 11px;")
        norm_layout.addWidget(self.norm_text)

        right_layout.addWidget(norm_group)

        # 导出按钮
        export_layout = QHBoxLayout()

        btn_export_json = QPushButton("💾 导出JSON")
        btn_export_json.clicked.connect(self.export_json)
        btn_export_json.setStyleSheet("font-size: 14px; padding: 10px; background-color: #4CAF50; color: white; font-weight: bold;")
        export_layout.addWidget(btn_export_json)

        btn_export_code = QPushButton("📋 复制Python代码")
        btn_export_code.clicked.connect(self.export_python_code)
        btn_export_code.setStyleSheet("font-size: 14px; padding: 10px; background-color: #2196F3; color: white; font-weight: bold;")
        export_layout.addWidget(btn_export_code)

        right_layout.addLayout(export_layout)

        right_layout.addStretch()

        main_layout.addWidget(right_widget, stretch=1)

    def load_image(self):
        """载入参考图片"""
        file_path, _ = QFileDialog.getOpenFileName(
            self,
            "选择参考图片",
            "",
            "图片文件 (*.png *.jpg *.jpeg *.bmp)"
        )

        if file_path:
            pixmap = QPixmap(file_path)
            if not pixmap.isNull():
                self.image_label.setPixmap(pixmap)

                # 创建或重置按钮
                if not self.buttons:
                    self.create_buttons()
                else:
                    self.reset_buttons()

                print(f"已加载图片: {file_path}")
                print(f"图片尺寸: {pixmap.width()} x {pixmap.height()}")

    def create_buttons(self):
        """创建33个可拖动的按钮"""
        # 清除现有按钮
        for btn in self.buttons:
            btn.deleteLater()
        self.buttons.clear()

        # 创建33个按钮
        for i in range(33):
            btn = DraggableButton(str(i), self.image_label)
            btn.setToolTip(self.LANDMARK_NAMES[i])
            self.buttons.append(btn)

        # 初始化按钮位置（网格排列）
        self.reset_buttons()

        print(f"已创建 {len(self.buttons)} 个可拖动按钮")

    def auto_load_config(self):
        """自动加载当前配置"""
        import sys
        import os

        # 先创建按钮
        if not self.buttons:
            for i in range(33):
                btn = DraggableButton(str(i), self.image_label)
                btn.setToolTip(self.LANDMARK_NAMES[i])
                self.buttons.append(btn)

        # 尝试加载JSON配置
        config_paths = [
            os.path.join(os.path.dirname(__file__), "..", "skeleton_positions.json"),
            os.path.join(os.path.dirname(__file__), "skeleton_positions.json"),
        ]

        loaded = False
        for config_path in config_paths:
            if os.path.exists(config_path):
                try:
                    with open(config_path, 'r', encoding='utf-8') as f:
                        data = json.load(f)

                    landmarks = data.get("landmarks", [])
                    if landmarks:
                        for landmark in landmarks:
                            idx = landmark.get("index")
                            if idx is not None and idx < len(self.buttons):
                                pixel_x = landmark.get("pixel_x", 0)
                                pixel_y = landmark.get("pixel_y", 0)
                                self.buttons[idx].move(pixel_x - 9, pixel_y - 9)  # 居中按钮
                                self.buttons[idx].show()

                        print(f"✓ 已从 {config_path} 加载配置")
                        loaded = True
                        break
                except Exception as e:
                    print(f"加载配置失败: {e}")

        if not loaded:
            # 使用fallback坐标
            print("使用默认坐标...")
            self.load_from_fallback()

        self.refresh_coordinates()

    def load_from_fallback(self):
        """从fallback坐标加载"""
        fallback = [
            {"x": 0.240, "y": 0.161}, {"x": 0.226, "y": 0.117}, {"x": 0.216, "y": 0.114},
            {"x": 0.203, "y": 0.117}, {"x": 0.256, "y": 0.118}, {"x": 0.266, "y": 0.117},
            {"x": 0.274, "y": 0.117}, {"x": 0.193, "y": 0.157}, {"x": 0.287, "y": 0.157},
            {"x": 0.225, "y": 0.196}, {"x": 0.256, "y": 0.196}, {"x": 0.169, "y": 0.282},
            {"x": 0.310, "y": 0.284}, {"x": 0.123, "y": 0.369}, {"x": 0.358, "y": 0.365},
            {"x": 0.074, "y": 0.330}, {"x": 0.406, "y": 0.329}, {"x": 0.037, "y": 0.329},
            {"x": 0.443, "y": 0.330}, {"x": 0.051, "y": 0.269}, {"x": 0.429, "y": 0.269},
            {"x": 0.076, "y": 0.285}, {"x": 0.404, "y": 0.287}, {"x": 0.192, "y": 0.514},
            {"x": 0.285, "y": 0.509}, {"x": 0.168, "y": 0.663}, {"x": 0.309, "y": 0.664},
            {"x": 0.192, "y": 0.830}, {"x": 0.287, "y": 0.833}, {"x": 0.205, "y": 0.873},
            {"x": 0.273, "y": 0.870}, {"x": 0.159, "y": 0.879}, {"x": 0.322, "y": 0.878}
        ]

        for i, point in enumerate(fallback):
            if i < len(self.buttons):
                pixel_x = int(point["x"] * self.canvas_width)
                pixel_y = int(point["y"] * self.canvas_height)
                self.buttons[i].move(pixel_x - 9, pixel_y - 9)
                self.buttons[i].show()

    def reset_buttons(self):
        """重置按钮位置到当前配置"""
        self.auto_load_config()

    def refresh_coordinates(self):
        """刷新坐标显示"""
        if not self.buttons:
            self.coord_text.setText("暂无按钮")
            self.norm_text.setText("")
            return

        # 使用固定画布尺寸
        img_width = self.canvas_width
        img_height = self.canvas_height

        # 收集像素坐标
        pixel_coords = []
        norm_coords = []

        for i, btn in enumerate(self.buttons):
            # 按钮中心位置
            btn_center_x = btn.x() + btn.width() // 2
            btn_center_y = btn.y() + btn.height() // 2

            # 限制在画布范围内
            img_x = max(0, min(btn_center_x, img_width))
            img_y = max(0, min(btn_center_y, img_height))

            pixel_coords.append((img_x, img_y))

            # 归一化坐标
            norm_x = img_x / img_width if img_width > 0 else 0
            norm_y = img_y / img_height if img_height > 0 else 0
            norm_coords.append((norm_x, norm_y))

        # 显示像素坐标
        pixel_text = f"画布尺寸: {img_width} x {img_height}\n\n"
        for i, (x, y) in enumerate(pixel_coords):
            name = self.LANDMARK_NAMES[i]
            pixel_text += f"{i:2d} {name:20s}: ({x:4d}, {y:4d})\n"
        self.coord_text.setText(pixel_text)

        # 显示归一化坐标
        norm_text = "# 归一化坐标 (x, y) 范围: 0.0 - 1.0\n\n"
        for i, (x, y) in enumerate(norm_coords):
            name = self.LANDMARK_NAMES[i]
            norm_text += f"{i:2d} {name:20s}: ({x:.3f}, {y:.3f})\n"
        self.norm_text.setText(norm_text)

        print("坐标已刷新")

    def export_json(self):
        """导出为JSON文件"""
        if not self.buttons:
            print("暂无按钮数据")
            return

        # 使用固定画布尺寸
        img_width = self.canvas_width
        img_height = self.canvas_height

        landmarks = []
        for i, btn in enumerate(self.buttons):
            btn_center_x = btn.x() + btn.width() // 2
            btn_center_y = btn.y() + btn.height() // 2

            img_x = max(0, min(btn_center_x, img_width))
            img_y = max(0, min(btn_center_y, img_height))

            norm_x = img_x / img_width if img_width > 0 else 0
            norm_y = img_y / img_height if img_height > 0 else 0

            landmarks.append({
                "index": i,
                "name": self.LANDMARK_NAMES[i],
                "pixel_x": img_x,
                "pixel_y": img_y,
                "normalized_x": round(norm_x, 3),
                "normalized_y": round(norm_y, 3)
            })

        data = {
            "image_width": img_width,
            "image_height": img_height,
            "landmarks": landmarks
        }

        # 保存文件
        file_path, _ = QFileDialog.getSaveFileName(
            self,
            "保存坐标文件",
            "../skeleton_positions.json",
            "JSON文件 (*.json)"
        )

        if file_path:
            with open(file_path, 'w', encoding='utf-8') as f:
                json.dump(data, f, ensure_ascii=False, indent=2)
            print(f"✓ 坐标已导出到: {file_path}")
            print(f"✓ 请重启主程序以应用新配置")

    def export_python_code(self):
        """导出为Python代码（复制到剪贴板）"""
        if not self.buttons or not self.image_label.scaled_pixmap:
            print("请先加载图片并放置按钮")
            return

        # 收集归一化坐标
        img_width = self.image_label.scaled_pixmap.width()
        img_height = self.image_label.scaled_pixmap.height()

        label_width = self.image_label.width()
        label_height = self.image_label.height()
        offset_x = (label_width - img_width) // 2
        offset_y = (label_height - img_height) // 2

        # 生成Python代码
        code = "default_landmarks = [\n"

        for i, btn in enumerate(self.buttons):
            btn_center_x = btn.x() + btn.width() // 2
            btn_center_y = btn.y() + btn.height() // 2

            img_x = max(0, min(btn_center_x - offset_x, img_width))
            img_y = max(0, min(btn_center_y - offset_y, img_height))

            norm_x = img_x / img_width if img_width > 0 else 0
            norm_y = img_y / img_height if img_height > 0 else 0

            name = self.LANDMARK_NAMES[i]
            code += f"    {{'x': {norm_x:.3f}, 'y': {norm_y:.3f}, 'z': 0.0}},  # {i}: {name}\n"

        code += "]\n"

        # 复制到剪贴板
        clipboard = QApplication.clipboard()
        clipboard.setText(code)

        print("Python代码已复制到剪贴板！")
        print("\n" + code)


def main():
    app = QApplication(sys.argv)
    editor = SkeletonPositionEditor()
    editor.show()
    sys.exit(app.exec_())


if __name__ == '__main__':
    main()
