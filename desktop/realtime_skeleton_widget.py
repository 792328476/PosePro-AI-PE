# -*- coding: utf-8 -*-
"""
实时骨架显示组件
显示实时视频流的骨架，支持点选关节点进行角度分析
"""

from PyQt5 import QtCore, QtGui, QtWidgets
from typing import List, Optional, Tuple
import cv2
import mediapipe as mp
import numpy as np
import math


class RealtimeSkeletonWidget(QtWidgets.QWidget):
    """实时骨架显示和分析组件"""

    # 信号定义
    selection_state_changed = QtCore.pyqtSignal(list, float, bool)  # joint_names, angle, ready
    apply_requested = QtCore.pyqtSignal(list, float)  # joint_names, angle
    angle_analysis_applied = QtCore.pyqtSignal(float, float, int)  # max_angle, min_angle, cycles

    def __init__(self, parent=None):
        super().__init__(parent)
        self.setup_ui()

        # 骨架相关 - 移除独立的Pose实例，避免冲突
        # self.mp_pose = mp.solutions.pose
        # self.pose = self.mp_pose.Pose(min_detection_confidence=0.5, min_tracking_confidence=0.5)
        self.mp_drawing = mp.solutions.drawing_utils
        self.mp_pose = mp.solutions.pose  # 仅用于获取常量

        # 当前状态
        self.current_image = None
        self.current_landmarks = None
        self.selected_points = []  # 选中的关节点
        self.all_angles = []  # 记录所有角度
        self.analysis_enabled = False

        # 点选状态
        self.selection_locked = False
        self.current_action = None

    def setup_ui(self):
        """设置UI界面"""
        from PyQt5 import QtWidgets

        # 主布局
        main_layout = QtWidgets.QVBoxLayout(self)
        main_layout.setContentsMargins(5, 5, 5, 5)
        main_layout.setSpacing(8)

        # 控制按钮区域
        control_layout = QtWidgets.QHBoxLayout()

        self.btn_start_analysis = QtWidgets.QPushButton("开始角度分析")
        self.btn_start_analysis.clicked.connect(self.toggle_analysis)
        self.btn_start_analysis.setStyleSheet("""
            QPushButton {
                background-color: #4CAF50;
                color: white;
                border: none;
                padding: 8px 16px;
                border-radius: 4px;
                font-weight: bold;
            }
            QPushButton:hover {
                background-color: #45a049;
            }
        """)
        self.btn_start_analysis.setVisible(False)

        self.btn_clear_selection = QtWidgets.QPushButton("清除选点")
        self.btn_clear_selection.clicked.connect(self.clear_selection)

        control_layout.addWidget(self.btn_clear_selection)
        control_layout.addStretch()

        # 角度分析结果显示区域
        analysis_layout = QtWidgets.QHBoxLayout()

        # 最小角度
        min_layout = QtWidgets.QVBoxLayout()
        min_layout.addWidget(QtWidgets.QLabel("最小角度"))
        self.min_angle_label = QtWidgets.QLabel("--°")
        self.min_angle_label.setStyleSheet("font-size: 16px; font-weight: bold; color: #4CAF50;")
        min_layout.addWidget(self.min_angle_label)
        analysis_layout.addLayout(min_layout)

        # 最大角度
        max_layout = QtWidgets.QVBoxLayout()
        max_layout.addWidget(QtWidgets.QLabel("最大角度"))
        self.max_angle_label = QtWidgets.QLabel("--°")
        self.max_angle_label.setStyleSheet("font-size: 16px; font-weight: bold; color: #f44336;")
        max_layout.addWidget(self.max_angle_label)
        analysis_layout.addLayout(max_layout)

        # 当前角度
        current_layout = QtWidgets.QVBoxLayout()
        current_layout.addWidget(QtWidgets.QLabel("当前角度"))
        self.current_angle_label = QtWidgets.QLabel("--°")
        self.current_angle_label.setStyleSheet("font-size: 16px; font-weight: bold; color: #ff9800;")
        current_layout.addWidget(self.current_angle_label)
        analysis_layout.addLayout(current_layout)

        # 应用按钮
        self.btn_apply_analysis = QtWidgets.QPushButton("应用到当前动作")
        self.btn_apply_analysis.clicked.connect(self.apply_analysis)
        self.btn_apply_analysis.setEnabled(False)

        analysis_layout.addWidget(self.btn_apply_analysis)
        analysis_layout.addStretch()

        # 状态标签
        self.status_label = QtWidgets.QLabel("状态: 等待视频流...")
        self.status_label.setStyleSheet("color: #666; font-size: 12px;")

        # 选点显示
        self.selected_list = QtWidgets.QListWidget()
        self.selected_list.setMaximumHeight(80)
        self.selected_list.setEnabled(False)  # 禁用编辑

        # 添加所有组件到主布局
        main_layout.addLayout(control_layout)
        main_layout.addLayout(analysis_layout)
        main_layout.addWidget(self.status_label)
        main_layout.addWidget(QtWidgets.QLabel("已选关节点:"))
        main_layout.addWidget(self.selected_list)

        # 预览标签
        self.preview_label = QtWidgets.QLabel()
        self.preview_label.setMinimumSize(320, 240)
        self.preview_label.setAlignment(QtCore.Qt.AlignCenter)
        self.preview_label.setStyleSheet("""
            QLabel {
                border: 2px solid #ddd;
                border-radius: 5px;
                background-color: #f9f9f9;
            }
        """)
        self.preview_label.setText("等待视频流...")
        main_layout.addWidget(self.preview_label, stretch=1)

    def update_frame(self, image, landmarks):
        """更新显示的帧和骨架 - 简化版本避免崩溃"""
        try:
            # 验证输入参数
            if image is None or landmarks is None:
                if landmarks is None:
                    self.preview_label.setText("未检测到人体")
                return

            # 检查图像有效性
            if not hasattr(image, 'shape') or image.size == 0:
                return

            self.current_image = image.copy()
            self.current_landmarks = landmarks

            # 简单显示原始图像，暂不进行骨架绘制以避免崩溃
            try:
                # 转换为Qt图像
                rgb_image = cv2.cvtColor(image, cv2.COLOR_BGR2RGB)
                h, w, ch = rgb_image.shape

                if h <= 0 or w <= 0 or ch <= 0:
                    return

                bytes_per_line = ch * w
                qt_image = QtGui.QImage(rgb_image.data, w, h, bytes_per_line, QtGui.QImage.Format_RGB888)

                if qt_image.isNull():
                    return

                pixmap = QtGui.QPixmap.fromImage(qt_image)
                if pixmap.isNull():
                    return

                # 缩放以适应标签
                label_size = self.preview_label.size()
                if label_size.width() > 0 and label_size.height() > 0:
                    scaled_pixmap = pixmap.scaled(label_size,
                                                 QtCore.Qt.KeepAspectRatio,
                                                 QtCore.Qt.SmoothTransformation)
                    self.preview_label.setPixmap(scaled_pixmap)

            except Exception as img_error:
                print(f"图像显示失败: {img_error}")
                self.preview_label.clear()

            # 更新状态
            if not self.selection_locked:
                self.status_label.setText("状态: 视频流正常")

        except Exception as e:
            print(f"更新骨架显示失败: {e}")

    def mousePressEvent(self, event):
        """处理鼠标点击事件，用于选择关节点"""
        if self.current_landmarks is None or self.selection_locked:
            return

        try:
            # 获取点击位置相对于预览标签的坐标
            if not self.preview_label.pixmap():
                return

            # 计算点击位置在原图中的坐标
            label_size = self.preview_label.size()
            pixmap_size = self.preview_label.pixmap().size()

            if pixmap_size.width() == 0 or pixmap_size.height() == 0:
                return

            # 计算缩放比例
            scale_x = self.current_image.shape[1] / pixmap_size.width()
            scale_y = self.current_image.shape[0] / pixmap_size.height()

            # 获取预览标签在窗口中的位置
            label_pos = self.preview_label.mapTo(self, QtCore.QPoint(0, 0))

            # 计算点击位置在原图中的坐标
            click_x = int((event.x() - label_pos.x()) * scale_x)
            click_y = int((event.y() - label_pos.y()) * scale_y)

            # 找到最近的关节点
            min_dist = float('inf')
            closest_landmark_idx = None

            for i, landmark in enumerate(self.current_landmarks.landmark):
                h, w, _ = self.current_image.shape
                landmark_x = int(landmark.x * w)
                landmark_y = int(landmark.y * h)

                dist = math.sqrt((click_x - landmark_x)**2 + (click_y - landmark_y)**2)

                # 设置点击阈值（30像素内）
                if dist < 30 and dist < min_dist:
                    min_dist = dist
                    closest_landmark_idx = i

            # 如果找到最近的关节点，添加到选择列表
            if closest_landmark_idx is not None and len(self.selected_points) < 3:
                if closest_landmark_idx not in self.selected_points:
                    self.selected_points.append(closest_landmark_idx)
                    self.update_selection_display()

                    # 如果选择了3个点，计算角度
                    if len(self.selected_points) == 3:
                        angle = self.calculate_angle_from_landmarks(self.current_landmarks, self.selected_points)
                        if angle is not None:
                            joint_names = self.get_joint_names(self.selected_points)
                            self.selection_state_changed.emit(joint_names, angle, True)

                            # 自动锁住选择
                            self.selection_locked = True
                            self.status_label.setText("状态: 已选择3个关节点，可应用设置或清除重选")

        except Exception as e:
            print(f"处理鼠标点击失败: {e}")

    def calculate_angle_from_landmarks(self, landmarks, landmark_indices):
        """从landmark计算角度"""
        try:
            if len(landmark_indices) != 3:
                return None

            points = []
            for idx in landmark_indices:
                landmark = landmarks.landmark[idx]
                points.append([landmark.x, landmark.y])

            # 使用归一化坐标计算角度（与video_thread保持一致）
            a = np.array(points[0])
            b = np.array(points[1])
            c = np.array(points[2])

            # 验证坐标有效性
            if self._is_invalid_point(a) or self._is_invalid_point(b) or self._is_invalid_point(c):
                return None

            # 验证距离
            dist_ab = np.linalg.norm(a - b)
            dist_bc = np.linalg.norm(b - c)
            if dist_ab < 0.01 or dist_bc < 0.01:
                return None

            # 计算角度
            radians = np.arctan2(c[1] - b[1], c[0] - b[0]) - np.arctan2(a[1] - b[1], a[0] - b[0])
            angle = abs(radians * 180.0 / math.pi)
            if angle > 180.0:
                angle = 360 - angle

            return angle

        except Exception as e:
            print(f"计算角度失败: {e}")
            return None

    def _is_invalid_point(self, point):
        """检查坐标点是否无效"""
        if point is None or len(point) < 2:
            return True
        return abs(point[0]) < 0.001 and abs(point[1]) < 0.001

    def get_joint_names(self, landmark_indices):
        """获取关节点名称"""
        joint_names = []
        for idx in landmark_indices:
            try:
                landmark_name = self.mp_pose.PoseLandmark(idx).name
                joint_names.append(landmark_name)
            except:
                joint_names.append(f"Joint_{idx}")
        return joint_names

    def update_selection_display(self):
        """更新选点显示"""
        self.selected_list.clear()
        joint_names = self.get_joint_names(self.selected_points)
        for i, name in enumerate(joint_names):
            if i == 0:
                self.selected_list.addItem(f"起点: {name}")
            elif i == 1:
                self.selected_list.addItem(f"中点: {name}")
            elif i == 2:
                self.selected_list.addItem(f"终点: {name}")

    def clear_selection(self):
        """清除选点"""
        self.selected_points.clear()
        self.selection_locked = False
        self.selected_list.clear()
        self.current_angle_label.setText("--°")
        self.status_label.setText("状态: 已清除选点，重新选择")
        self.selection_state_changed.emit([], 0, False)

    def toggle_analysis(self):
        """切换角度分析状态"""
        if self.analysis_enabled:
            self.analysis_enabled = False
            self.btn_start_analysis.setText("开始角度分析")
            self.status_label.setText("状态: 角度分析已停止")
        else:
            self.analysis_enabled = True
            self.all_angles.clear()
            self.btn_start_analysis.setText("停止角度分析")
            self.status_label.setText("状态: 正在进行角度分析...")

    def update_analysis(self):
        """更新角度分析结果"""
        if len(self.all_angles) < 10:  # 至少需要10个角度点
            return

        try:
            # 简单的角度范围计算
            min_angle = min(self.all_angles[-100:])  # 最近100个角度的最小值
            max_angle = max(self.all_angles[-100:])  # 最近100个角度的最大值

            self.min_angle_label.setText(f"{min_angle:.1f}°")
            self.max_angle_label.setText(f"{max_angle:.1f}°")

            # 启用应用按钮
            self.btn_apply_analysis.setEnabled(True)

        except Exception as e:
            print(f"更新分析结果失败: {e}")

    def apply_analysis(self):
        """应用分析结果到当前动作"""
        try:
            min_angle = float(self.min_angle_label.text().replace('°', ''))
            max_angle = float(self.max_angle_label.text().replace('°', ''))

            # 估算循环次数（基于角度变化）
            cycles = len(self.all_angles) // 60  # 假设60帧一个循环

            self.angle_analysis_applied.emit(max_angle, min_angle, cycles)
            self.status_label.setText(f"状态: 已应用分析结果 ({cycles}个循环)")

        except Exception as e:
            print(f"应用分析结果失败: {e}")

    def cleanup(self):
        """清理资源"""
        # 移除了独立的Pose实例，无需清理
        pass
