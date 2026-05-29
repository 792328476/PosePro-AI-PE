"""
视频角度分析器 - 播放视频并自动分析角度变化
"""

import cv2
import numpy as np
import mediapipe as mp
from typing import List, Dict, Tuple, Optional, Callable
import threading
import time
from PyQt5.QtCore import QThread, pyqtSignal, QObject
from .angle_analyzer import AngleAnalyzer


class VideoAngleAnalyzerThread(QThread):
    """视频角度分析线程"""

    # 信号定义
    frame_ready = pyqtSignal(np.ndarray, float)  # 当前帧, 时间戳
    angle_detected = pyqtSignal(float)  # 检测到的角度
    realtime_angles = pyqtSignal(dict)  # 实时角度计算结果
    analysis_completed = pyqtSignal(dict)  # 分析完成结果
    progress_update = pyqtSignal(int, int)  # 当前进度, 总帧数
    playback_finished = pyqtSignal()  # 播放完成
    error_occurred = pyqtSignal(str)  # 错误信息

    def __init__(self, video_path: str, joint_points: List[str]):
        super().__init__()
        self.video_path = video_path
        self.joint_points = joint_points
        self.angle_analyzer = AngleAnalyzer()
        self.is_playing = False
        self.should_stop = False
        self.current_frame = 0
        self.total_frames = 0

        # MediaPipe初始化
        self.mp_pose = mp.solutions.pose
        self.pose = self.mp_pose.Pose(
            static_image_mode=False,
            model_complexity=1,
            enable_segmentation=False,
            min_detection_confidence=0.5,
            min_tracking_confidence=0.5
        )
        self.mp_drawing = mp.solutions.drawing_utils

    def run(self):
        """运行视频分析"""
        try:
            cap = cv2.VideoCapture(self.video_path)
            if not cap.isOpened():
                self.error_occurred.emit(f"无法打开视频文件: {self.video_path}")
                return

            self.total_frames = int(cap.get(cv2.CAP_PROP_FRAME_COUNT))
            fps = cap.get(cv2.CAP_PROP_FPS)

            while cap.isOpened() and not self.should_stop:
                ret, frame = cap.read()
                if not ret:
                    break

                self.current_frame += 1
                timestamp = self.current_frame / fps

                # 转换颜色空间
                rgb_frame = cv2.cvtColor(frame, cv2.COLOR_BGR2RGB)
                results = self.pose.process(rgb_frame)

                # 计算角度
                angle = self._calculate_angle(results, rgb_frame.shape)

                if angle is not None:
                    self.angle_analyzer.add_angle_measurement(angle, timestamp)
                    self.angle_detected.emit(angle)

                    # 每10帧或每0.5秒进行一次实时角度分析
                    if self.current_frame % 10 == 0 or (self.current_frame % int(fps/2) == 0):
                        realtime_result = self.angle_analyzer.analyze_angle_cycles()
                        if 'error' not in realtime_result:
                            self.realtime_angles.emit(realtime_result)

                # 发送帧数据用于显示
                if results.pose_landmarks:
                    # 绘制骨架
                    annotated_frame = rgb_frame.copy()
                    self.mp_drawing.draw_landmarks(
                        annotated_frame, results.pose_landmarks, self.mp_pose.POSE_CONNECTIONS)
                    self.frame_ready.emit(annotated_frame, timestamp)
                else:
                    self.frame_ready.emit(rgb_frame, timestamp)

                # 更新进度
                self.progress_update.emit(self.current_frame, self.total_frames)

                # 控制播放速度
                time.sleep(1.0 / fps)

            cap.release()

            if not self.should_stop:
                # 分析完成
                analysis_result = self.angle_analyzer.analyze_angle_cycles()
                self.analysis_completed.emit(analysis_result)
                self.playback_finished.emit()

        except Exception as e:
            self.error_occurred.emit(f"视频分析过程中发生错误: {str(e)}")

    def _calculate_angle(self, results, image_shape) -> Optional[float]:
        """计算指定关节点的角度"""
        if not results.pose_landmarks:
            return None

        try:
            landmarks = results.pose_landmarks.landmark

            # MediaPipe关节点索引映射
            landmark_indices = {
                'LEFT_SHOULDER': 11,
                'LEFT_ELBOW': 12,
                'LEFT_WRIST': 13,
                'RIGHT_SHOULDER': 12,
                'RIGHT_ELBOW': 13,
                'RIGHT_WRIST': 14,
                'LEFT_HIP': 23,
                'RIGHT_HIP': 24,
                'LEFT_KNEE': 25,
                'RIGHT_KNEE': 26,
                'LEFT_ANKLE': 27,
                'RIGHT_ANKLE': 28
            }

            if len(self.joint_points) != 3:
                return None

            # 获取三个关节点的坐标
            points = []
            for joint_name in self.joint_points:
                if joint_name in landmark_indices:
                    idx = landmark_indices[joint_name]
                    landmark = landmarks[idx]
                    # 转换为像素坐标
                    x = landmark.x * image_shape[1]
                    y = landmark.y * image_shape[0]
                    points.append((x, y))
                else:
                    return None

            if len(points) != 3:
                return None

            # 计算角度
            angle = self._calculate_three_point_angle(points[0], points[1], points[2])
            return angle

        except Exception:
            return None

    def _calculate_three_point_angle(self, p1: Tuple[float, float],
                                   p2: Tuple[float, float],
                                   p3: Tuple[float, float]) -> float:
        """计算三点之间的角度"""
        # 向量 p1->p2 和 p3->p2
        v1 = np.array([p1[0] - p2[0], p1[1] - p2[1]])
        v2 = np.array([p3[0] - p2[0], p3[1] - p2[1]])

        # 计算角度
        dot_product = np.dot(v1, v2)
        norm1 = np.linalg.norm(v1)
        norm2 = np.linalg.norm(v2)

        if norm1 == 0 or norm2 == 0:
            return 0

        cos_angle = dot_product / (norm1 * norm2)
        cos_angle = np.clip(cos_angle, -1, 1)  # 防止数值错误

        angle_rad = np.arccos(cos_angle)
        angle_deg = np.degrees(angle_rad)

        return angle_deg

    def stop(self):
        """停止分析"""
        self.should_stop = True

    def pause(self):
        """暂停播放"""
        self.is_playing = False

    def resume(self):
        """恢复播放"""
        self.is_playing = True

    def set_joint_points(self, joint_points: List[str]):
        """设置要分析的关节点"""
        self.joint_points = joint_points

    def get_analysis_result(self) -> Optional[Dict]:
        """获取当前分析结果"""
        if len(self.angle_analyzer.angle_data) > 0:
            return self.angle_analyzer.analyze_angle_cycles()
        return None

    def generate_plot(self, save_path: str = None):
        """生成角度分析图表"""
        return self.angle_analyzer.generate_angle_plot(save_path)

    def export_analysis(self, filename: str):
        """导出分析结果"""
        return self.angle_analyzer.export_analysis(filename)


class VideoAngleAnalyzerWidget:
    """视频角度分析组件"""

    def __init__(self, parent=None):
        self.parent = parent
        self.analyzer_thread = None
        self.current_video_path = None
        self.current_joint_points = []
        self.analysis_result = None
        self.current_realtime_result = None  # 存储实时分析结果

    def setup_ui(self, parent_widget):
        """设置UI界面"""
        from PyQt5.QtWidgets import QVBoxLayout, QHBoxLayout, QPushButton, QLabel, QProgressBar
        from PyQt5.QtMultimediaWidgets import QVideoWidget
        from PyQt5.QtCore import Qt

        layout = QVBoxLayout(parent_widget)

        # 视频显示区域
        self.video_label = QLabel("请选择视频文件")
        self.video_label.setAlignment(Qt.AlignCenter)
        self.video_label.setMinimumSize(640, 480)
        self.video_label.setStyleSheet("border: 2px solid #ccc; background-color: #f0f0f0;")
        layout.addWidget(self.video_label)

        # 控制按钮
        controls_layout = QHBoxLayout()

        self.btn_select_video = QPushButton("选择视频")
        self.btn_select_video.clicked.connect(self.select_video)
        controls_layout.addWidget(self.btn_select_video)

        self.btn_start_analysis = QPushButton("开始分析")
        self.btn_start_analysis.clicked.connect(self.start_analysis)
        self.btn_start_analysis.setEnabled(False)
        controls_layout.addWidget(self.btn_start_analysis)

        self.btn_stop_analysis = QPushButton("停止分析")
        self.btn_stop_analysis.clicked.connect(self.stop_analysis)
        self.btn_stop_analysis.setEnabled(False)
        controls_layout.addWidget(self.btn_stop_analysis)

        self.btn_export_result = QPushButton("导出结果")
        self.btn_export_result.clicked.connect(self.export_result)
        self.btn_export_result.setEnabled(False)
        controls_layout.addWidget(self.btn_export_result)

        layout.addLayout(controls_layout)

        # 进度条
        self.progress_bar = QProgressBar()
        self.progress_bar.setVisible(False)
        layout.addWidget(self.progress_bar)

        # 状态显示
        self.status_label = QLabel("就绪")
        layout.addWidget(self.status_label)

        # 实时角度分析结果
        self.realtime_group = QGroupBox("实时角度分析")
        realtime_layout = QVBoxLayout(self.realtime_group)

        self.cycles_label = QLabel("检测到循环: 0")
        realtime_layout.addWidget(self.cycles_label)

        self.max_angle_label = QLabel("当前最大角度: --°")
        self.max_angle_label.setStyleSheet("font-size: 14px; font-weight: bold; color: #d32f2f;")
        realtime_layout.addWidget(self.max_angle_label)

        self.min_angle_label = QLabel("当前最小角度: --°")
        self.min_angle_label.setStyleSheet("font-size: 14px; font-weight: bold; color: #388e3c;")
        realtime_layout.addWidget(self.min_angle_label)

        self.apply_btn = QPushButton("应用到当前动作")
        self.apply_btn.setEnabled(False)
        self.apply_btn.setStyleSheet("font-size: 14px; font-weight: bold; background-color: #2196f3; color: white;")
        self.apply_btn.clicked.connect(self.apply_angles_to_current_action)
        realtime_layout.addWidget(self.apply_btn)

        layout.addWidget(self.realtime_group)

        # 当前角度显示
        self.angle_label = QLabel("当前角度: --°")
        self.angle_label.setStyleSheet("font-size: 16px; font-weight: bold; color: #0066cc;")
        layout.addWidget(self.angle_label)

    def select_video(self):
        """选择视频文件"""
        from PyQt5.QtWidgets import QFileDialog

        file_path, _ = QFileDialog.getOpenFileName(
            self.parent,
            "选择视频文件",
            "",
            "视频文件 (*.mp4 *.avi *.mov *.mkv);;所有文件 (*)"
        )

        if file_path:
            self.current_video_path = file_path
            self.video_label.setText(f"已选择: {file_path.split('/')[-1]}")
            self.btn_start_analysis.setEnabled(True)
            self.status_label.setText("视频已选择，可以开始分析")

    def start_analysis(self):
        """开始角度分析"""
        if not self.current_video_path:
            return

        if not self.current_joint_points:
            self.parent.showMessage("请先选择要分析的关节点")
            return

        self.analyzer_thread = VideoAngleAnalyzerThread(
            self.current_video_path,
            self.current_joint_points
        )

        # 连接信号
        self.analyzer_thread.frame_ready.connect(self.on_frame_ready)
        self.analyzer_thread.angle_detected.connect(self.on_angle_detected)
        self.analyzer_thread.realtime_angles.connect(self.on_realtime_angles)
        self.analyzer_thread.analysis_completed.connect(self.on_analysis_completed)
        self.analyzer_thread.playback_finished.connect(self.on_playback_finished)
        self.analyzer_thread.error_occurred.connect(self.on_error_occurred)
        self.analyzer_thread.progress_update.connect(self.on_progress_update)

        # 开始分析
        self.analyzer_thread.start()

        # 更新UI状态
        self.btn_start_analysis.setEnabled(False)
        self.btn_stop_analysis.setEnabled(True)
        self.progress_bar.setVisible(True)
        self.progress_bar.setValue(0)
        self.status_label.setText("正在分析视频...")

    def stop_analysis(self):
        """停止分析"""
        if self.analyzer_thread:
            self.analyzer_thread.stop()
            self.analyzer_thread.wait()

        self.reset_ui_state()
        self.status_label.setText("分析已停止")

    def on_frame_ready(self, frame, timestamp):
        """处理视频帧"""
        # 转换为QImage并显示
        from PyQt5.QtGui import QImage, QPixmap
        from PyQt5.QtCore import Qt

        height, width, channel = frame.shape
        bytes_per_line = 3 * width
        q_image = QImage(frame.data, width, height, bytes_per_line, QImage.Format_RGB888)

        # 缩放图像以适应显示区域
        pixmap = QPixmap.fromImage(q_image)
        scaled_pixmap = pixmap.scaled(
            self.video_label.size(),
            Qt.KeepAspectRatio,
            Qt.SmoothTransformation
        )

        self.video_label.setPixmap(scaled_pixmap)

    def on_angle_detected(self, angle):
        """处理检测到的角度"""
        self.angle_label.setText(f"当前角度: {angle:.1f}°")

    def on_realtime_angles(self, result):
        """处理实时角度分析结果"""
        if 'error' not in result:
            cycles = result.get('cycles_detected', 0)
            max_angle = result.get('recommended_max', 0)
            min_angle = result.get('recommended_min', 0)

            self.cycles_label.setText(f"检测到循环: {cycles}")
            self.max_angle_label.setText(f"当前最大角度: {max_angle:.1f}°")
            self.min_angle_label.setText(f"当前最小角度: {min_angle:.1f}°")

            # 当检测到3个或更多循环时启用"应用到当前动作"按钮
            if cycles >= 3:
                self.apply_btn.setEnabled(True)
                self.status_label.setText(f"已检测到 {cycles} 个循环，可以应用角度设置")

            # 存储最新的实时结果
            self.current_realtime_result = result

    def on_analysis_completed(self, result):
        """处理分析完成"""
        self.analysis_result = result
        self.btn_export_result.setEnabled(True)

        if 'error' in result:
            self.status_label.setText(f"分析失败: {result['error']}")
        else:
            self.status_label.setText(
                f"分析完成! 检测到 {result['cycles_detected']} 个循环"
            )
            self.show_analysis_result(result)

    def on_playback_finished(self):
        """处理播放完成"""
        self.reset_ui_state()
        self.status_label.setText("视频播放完成，分析结果已生成")

    def on_error_occurred(self, error_msg):
        """处理错误"""
        self.reset_ui_state()
        self.status_label.setText(f"错误: {error_msg}")
        self.parent.showMessage(f"分析过程中发生错误: {error_msg}")

    def on_progress_update(self, current, total):
        """更新进度"""
        progress = int((current / total) * 100) if total > 0 else 0
        self.progress_bar.setValue(progress)

    def reset_ui_state(self):
        """重置UI状态"""
        self.btn_start_analysis.setEnabled(True)
        self.btn_stop_analysis.setEnabled(False)
        self.progress_bar.setVisible(False)

    def show_analysis_result(self, result):
        """显示分析结果"""
        from PyQt5.QtWidgets import QMessageBox

        if 'error' in result:
            QMessageBox.warning(self.parent, "分析失败", result['error'])
            return

        message = f"""
        角度分析结果：

        检测到循环次数: {result['cycles_detected']}
        推荐最大角度: {result['recommended_max']}°
        推荐最小角度: {result['recommended_min']}°
        向上触发角度: {result['trigger_up']}°
        向下触发角度: {result['trigger_down']}°

        数据质量评分: {result['data_quality']['quality_score']}/100

        是否应用这些角度设置？
        """

        reply = QMessageBox.question(
            self.parent,
            "分析完成",
            message,
            QMessageBox.Yes | QMessageBox.No,
            QMessageBox.Yes
        )

        if reply == QMessageBox.Yes:
            self.apply_angle_settings(result)

    def apply_angle_settings(self, result):
        """应用分析得到的角度设置"""
        # 这个方法需要与主界面集成，更新角度设置
        if hasattr(self.parent, 'apply_analyzed_angles'):
            self.parent.apply_analyzed_angles(result)

    def export_result(self):
        """导出分析结果"""
        if not self.analysis_result or self.analyzer_thread:
            return

        from PyQt5.QtWidgets import QFileDialog
        import json

        file_path, _ = QFileDialog.getSaveFileName(
            self.parent,
            "保存分析结果",
            "angle_analysis_result.json",
            "JSON文件 (*.json);;所有文件 (*)"
        )

        if file_path:
            try:
                with open(file_path, 'w', encoding='utf-8') as f:
                    json.dump(self.analysis_result, f, ensure_ascii=False, indent=2)

                # 同时生成图表
                plot_path = file_path.replace('.json', '_plot.png')
                self.analyzer_thread.generate_plot(plot_path)

                self.parent.showMessage(f"分析结果已导出到: {file_path}")
            except Exception as e:
                self.parent.showMessage(f"导出失败: {str(e)}")

    def apply_angles_to_current_action(self):
        """应用实时分析的角度到当前动作"""
        if not hasattr(self, 'current_realtime_result') or 'error' in self.current_realtime_result:
            self.parent.showMessage("暂无可用的角度数据")
            return

        result = self.current_realtime_result
        max_angle = result.get('recommended_max', 0)
        min_angle = result.get('recommended_min', 0)
        cycles = result.get('cycles_detected', 0)

        # 获取当前选择的动作名称
        current_action = None
        if hasattr(self.parent, 'comboBox_action_select'):
            current_action = self.parent.comboBox_action_select.currentText()

        if not current_action:
            self.parent.showMessage("请先选择一个动作")
            return

        # 应用角度设置
        if hasattr(self.parent, 'angle_settings_manager'):
            self.parent.angle_settings_manager.update_action_settings(current_action, {
                'max_angle': max_angle,
                'min_angle': min_angle,
                'joint_points': self.current_joint_points
            })
            self.parent.angle_settings_manager.save_settings()

            # 更新UI显示
            if hasattr(self.parent, 'load_action_angle_settings'):
                self.parent.load_action_angle_settings(current_action)

            self.parent.showMessage(f"已应用角度设置到 '{current_action}': 最大{max_angle:.1f}°, 最小{min_angle:.1f}°")

            # 更新状态显示
            self.status_label.setText(f"角度设置已应用到 '{current_action}'")

        else:
            self.parent.showMessage("角度设置管理器未初始化")

    def set_joint_points(self, joint_points: List[str]):
        """设置要分析的关节点"""
        self.current_joint_points = joint_points