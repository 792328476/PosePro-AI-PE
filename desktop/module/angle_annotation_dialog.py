"""Angle annotation preview widget with skeleton rendering and selection."""
from pathlib import Path
from typing import Dict, List, Optional, Tuple

import cv2
import mediapipe as mp
import numpy as np
from PyQt5 import QtCore, QtGui, QtWidgets


class SkeletonPreviewThread(QtCore.QThread):
    """Background thread that renders pose skeleton frames."""

    frame_ready = QtCore.pyqtSignal(QtGui.QImage, object)
    slider_updated = QtCore.pyqtSignal(int)
    duration_known = QtCore.pyqtSignal(int)
    playback_state_changed = QtCore.pyqtSignal(str)
    error_signal = QtCore.pyqtSignal(str)

    def __init__(self, parent: Optional[QtCore.QObject] = None) -> None:
        super().__init__(parent)
        self.video_path: Optional[str] = None
        self.cap: Optional[cv2.VideoCapture] = None
        self.total_frames: int = 0
        self.fps: float = 30.0
        self.current_frame: int = 0
        self.playback_speed: float = 1.0
        self.is_running: bool = False
        self.is_paused: bool = False
        self.seek_request: Optional[int] = None
        self.step_request: Optional[int] = None

        self.mp_pose = mp.solutions.pose
        self.pose = self.mp_pose.Pose()
        self.mp_drawing = mp.solutions.drawing_utils

    def load_video(self, path: str) -> bool:
        if self.cap:
            self.cap.release()
            self.cap = None

        self.video_path = path
        self.cap = cv2.VideoCapture(path)
        if not self.cap.isOpened():
            self.error_signal.emit(f"无法打开视频: {path}")
            return False

        self.total_frames = int(self.cap.get(cv2.CAP_PROP_FRAME_COUNT) or 0)
        self.fps = float(self.cap.get(cv2.CAP_PROP_FPS) or 30.0)
        self.current_frame = 0
        self.seek_request = 0
        self.duration_known.emit(self.total_frames)
        return True

    def run(self) -> None:
        if not self.cap:
            return

        self.is_running = True
        self.is_paused = False
        self.playback_state_changed.emit("playing")

        while self.is_running:
            if self.seek_request is not None and self.cap:
                frame_idx = max(0, min(self.seek_request, self.total_frames - 1))
                self.cap.set(cv2.CAP_PROP_POS_FRAMES, frame_idx)
                self.seek_request = None

            if self.step_request is not None and self.cap:
                target = max(0, min(self.total_frames - 1, self.current_frame + self.step_request))
                self.cap.set(cv2.CAP_PROP_POS_FRAMES, target)
                ret, frame = self.cap.read()
                if ret:
                    self.current_frame = target
                    skeleton_image, landmarks = self._render_skeleton(frame)
                    self.frame_ready.emit(skeleton_image, landmarks)
                    slider_position = 0
                    if self.total_frames > 1:
                        slider_position = int((self.current_frame / (self.total_frames - 1)) * 100)
                    self.slider_updated.emit(slider_position)
                self.step_request = None
                self.pause()
                continue

            if self.is_paused or not self.cap:
                self.msleep(30)
                continue

            ret, frame = self.cap.read()
            if not ret:
                break

            pos_after = int(self.cap.get(cv2.CAP_PROP_POS_FRAMES))
            self.current_frame = max(0, pos_after - 1)
            skeleton_image, landmarks = self._render_skeleton(frame)
            self.frame_ready.emit(skeleton_image, landmarks)

            slider_position = 0
            if self.total_frames > 1:
                slider_position = int((self.current_frame / (self.total_frames - 1)) * 100)
            self.slider_updated.emit(slider_position)

            delay_ms = int(max(1, (1000 / max(1.0, self.fps)) / max(0.25, self.playback_speed)))
            self.msleep(delay_ms)

        self.playback_state_changed.emit("stopped")
        if self.cap:
            self.cap.release()
            self.cap = None
        self.is_running = False

    def _render_skeleton(self, frame: np.ndarray) -> Tuple[QtGui.QImage, List[Dict[str, float]]]:
        image_rgb = cv2.cvtColor(frame, cv2.COLOR_BGR2RGB)
        results = self.pose.process(image_rgb)

        blank = np.full_like(image_rgb, 255)
        landmarks_info: List[Dict[str, float]] = []
        height, width, channel = blank.shape

        if results.pose_landmarks:
            self.mp_drawing.draw_landmarks(
                blank,
                results.pose_landmarks,
                self.mp_pose.POSE_CONNECTIONS,
                self.mp_drawing.DrawingSpec(color=(0, 0, 0), thickness=2, circle_radius=3),
                self.mp_drawing.DrawingSpec(color=(0, 0, 0), thickness=2, circle_radius=2),
            )

            for idx, landmark in enumerate(results.pose_landmarks.landmark):
                name = self.mp_pose.PoseLandmark(idx).name if idx < len(self.mp_pose.PoseLandmark) else f"LANDMARK_{idx}"
                px = int(np.clip(landmark.x * width, 0, width - 1))
                py = int(np.clip(landmark.y * height, 0, height - 1))
                landmarks_info.append(
                    {
                        "index": idx,
                        "name": name,
                        "x_norm": float(landmark.x),
                        "y_norm": float(landmark.y),
                        "pixel_x": px,
                        "pixel_y": py,
                        "visibility": float(landmark.visibility),
                    }
                )

        bytes_per_line = channel * width
        q_image = QtGui.QImage(blank.data, width, height, bytes_per_line, QtGui.QImage.Format_RGB888)
        return q_image.copy(), landmarks_info

    def pause(self) -> None:
        self.is_paused = True
        self.playback_state_changed.emit("paused")

    def resume(self) -> None:
        self.is_paused = False
        self.playback_state_changed.emit("playing")

    def toggle_pause(self) -> None:
        if self.is_paused:
            self.resume()
        else:
            self.pause()

    def stop(self) -> None:
        self.is_running = False
        self.is_paused = True

    def set_playback_speed(self, speed: float) -> None:
        self.playback_speed = max(0.25, min(speed, 4.0))

    def request_seek(self, slider_value: int) -> None:
        if not self.cap or self.total_frames <= 0:
            return
        frame_idx = int((slider_value / 100) * self.total_frames)
        self.seek_request = frame_idx

    def request_step(self, delta: int) -> None:
        if not self.cap or delta == 0 or self.total_frames <= 0:
            return
        current = max(0, min(self.total_frames - 1, self.current_frame))
        target = current + delta
        target = max(0, min(self.total_frames - 1, target))
        if target == current:
            return
        self.step_request = target - current
        if self.is_running:
            self.pause()


class ClickableLabel(QtWidgets.QLabel):
    """QLabel that emits a signal on left-click."""

    clicked = QtCore.pyqtSignal(QtCore.QPoint)

    def mousePressEvent(self, event: QtGui.QMouseEvent) -> None:  # type: ignore[override]
        if event.button() == QtCore.Qt.LeftButton:
            self.clicked.emit(event.pos())
        super().mousePressEvent(event)


class AngleAnnotationWidget(QtWidgets.QWidget):
    """Widget that renders skeleton preview with playback controls and selection."""

    selection_state_changed = QtCore.pyqtSignal(list, float, bool)
    apply_requested = QtCore.pyqtSignal(list, float)
    score_item_requested = QtCore.pyqtSignal(dict)
    angle_analysis_applied = QtCore.pyqtSignal(float, float, int)  # max_angle, min_angle, cycles

    COLORS = [QtGui.QColor(220, 20, 60), QtGui.QColor(65, 105, 225), QtGui.QColor(34, 139, 34)]

    def __init__(self, parent: Optional[QtWidgets.QWidget] = None) -> None:
        super().__init__(parent)

        self.preview_label = ClickableLabel(alignment=QtCore.Qt.AlignCenter)
        self.preview_label.setMinimumSize(QtCore.QSize(480, 270))
        self.preview_label.setStyleSheet("background-color: #FFFFFF; border: 1px solid #CCCCCC;")

        self.open_button = QtWidgets.QPushButton("打开视频")
        self.play_button = QtWidgets.QPushButton("播放")
        self.pause_button = QtWidgets.QPushButton("暂停")
        self.speed_label = QtWidgets.QLabel("速度: 1.00x")
        self.speed_slider = QtWidgets.QSlider(QtCore.Qt.Horizontal)
        self.speed_slider.setRange(25, 400)
        self.speed_slider.setValue(100)

        self.progress_slider = QtWidgets.QSlider(QtCore.Qt.Horizontal)
        self.progress_slider.setRange(0, 100)
        self.progress_slider.setValue(0)

        control_layout = QtWidgets.QHBoxLayout()
        control_layout.addWidget(self.open_button)
        control_layout.addWidget(self.play_button)
        control_layout.addWidget(self.pause_button)
        control_layout.addWidget(self.speed_label)
        control_layout.addWidget(self.speed_slider)

        # Selection panel
        self.selection_group = QtWidgets.QGroupBox("选点与角度")
        selection_layout = QtWidgets.QVBoxLayout(self.selection_group)
        self.instructions_label = QtWidgets.QLabel("步骤：按顺序选择起点 → 拐点 → 终点")
        self.instructions_label.setWordWrap(True)
        self.selected_list = QtWidgets.QListWidget()
        self.selected_list.setFixedHeight(110)
        self.selected_list.setSelectionMode(QtWidgets.QAbstractItemView.NoSelection)
        self.angle_value_label = QtWidgets.QLabel("当前角度：--")
        font = self.angle_value_label.font()
        font.setPointSize(font.pointSize() + 2)
        font.setBold(True)
        self.angle_value_label.setFont(font)
        self.status_label = QtWidgets.QLabel("点击骨架关键点开始标注")
        self.status_label.setWordWrap(True)

        button_row_actions = QtWidgets.QHBoxLayout()
        self.btn_add_score_item = QtWidgets.QPushButton("添加为评分项")
        self.btn_apply_selection = QtWidgets.QPushButton("应用到当前动作")
        self.btn_apply_selection.setEnabled(False)
        self.btn_clear_selection = QtWidgets.QPushButton("清除选点")
        button_row_actions.addWidget(self.btn_add_score_item)
        button_row_actions.addWidget(self.btn_apply_selection)
        button_row_actions.addWidget(self.btn_clear_selection)

        selection_layout.addWidget(self.instructions_label)
        selection_layout.addWidget(self.selected_list)
        selection_layout.addWidget(self.angle_value_label)
        selection_layout.addWidget(self.status_label)
        selection_layout.addLayout(button_row_actions)
        selection_layout.addStretch(1)

        content_layout = QtWidgets.QHBoxLayout()
        content_layout.addWidget(self.preview_label, stretch=3)
        content_layout.addWidget(self.selection_group, stretch=1)

        layout = QtWidgets.QVBoxLayout(self)
        layout.addLayout(content_layout)
        layout.addWidget(self.progress_slider)
        layout.addLayout(control_layout)

        # 添加实时角度分析结果显示区域
        self.angle_analysis_group = QtWidgets.QGroupBox("实时角度分析")
        analysis_layout = QtWidgets.QVBoxLayout(self.angle_analysis_group)

        # 分析结果状态显示
        self.analysis_status_label = QtWidgets.QLabel("状态: 未开始分析")
        self.analysis_status_label.setStyleSheet("color: #666; font-size: 12px;")
        analysis_layout.addWidget(self.analysis_status_label)

        # 循环次数显示
        cycles_layout = QtWidgets.QHBoxLayout()
        cycles_layout.addWidget(QtWidgets.QLabel("检测循环:"))
        self.cycles_count_label = QtWidgets.QLabel("0")
        self.cycles_count_label.setStyleSheet("font-size: 16px; font-weight: bold; color: #2196f3;")
        cycles_layout.addWidget(self.cycles_count_label)
        cycles_layout.addStretch()
        analysis_layout.addLayout(cycles_layout)

        # 角度范围显示
        angles_layout = QtWidgets.QHBoxLayout()

        min_angle_layout = QtWidgets.QVBoxLayout()
        min_angle_layout.addWidget(QtWidgets.QLabel("最小角度"))
        self.min_angle_label = QtWidgets.QLabel("--°")
        self.min_angle_label.setStyleSheet("font-size: 18px; font-weight: bold; color: #4caf50;")
        min_angle_layout.addWidget(self.min_angle_label)
        angles_layout.addLayout(min_angle_layout)

        max_angle_layout = QtWidgets.QVBoxLayout()
        max_angle_layout.addWidget(QtWidgets.QLabel("最大角度"))
        self.max_angle_label = QtWidgets.QLabel("--°")
        self.max_angle_label.setStyleSheet("font-size: 18px; font-weight: bold; color: #f44336;")
        max_angle_layout.addWidget(self.max_angle_label)
        angles_layout.addLayout(max_angle_layout)

        analysis_layout.addLayout(angles_layout)

        # 当前实时角度显示
        current_angle_layout = QtWidgets.QHBoxLayout()
        current_angle_layout.addWidget(QtWidgets.QLabel("当前角度:"))
        self.current_angle_label = QtWidgets.QLabel("--°")
        self.current_angle_label.setStyleSheet("font-size: 20px; font-weight: bold; color: #ff9800;")
        current_angle_layout.addWidget(self.current_angle_label)
        current_angle_layout.addStretch()
        analysis_layout.addLayout(current_angle_layout)

        # 应用按钮
        self.btn_apply_analysis = QtWidgets.QPushButton("应用分析结果到当前动作")
        self.btn_apply_analysis.setEnabled(False)
        self.btn_apply_analysis.setStyleSheet("""
            QPushButton {
                background-color: #4caf50;
                color: white;
                border: none;
                padding: 8px 16px;
                font-size: 14px;
                font-weight: bold;
                border-radius: 4px;
            }
            QPushButton:hover {
                background-color: #45a049;
            }
            QPushButton:disabled {
                background-color: #cccccc;
                color: #666666;
            }
        """)
        analysis_layout.addWidget(self.btn_apply_analysis)

        layout.addWidget(self.angle_analysis_group)

        self.thread = SkeletonPreviewThread(self)
        self._connect_signals()

        self.shortcut_step_prev = QtWidgets.QShortcut(QtGui.QKeySequence(QtCore.Qt.Key_Left), self)
        self.shortcut_step_next = QtWidgets.QShortcut(QtGui.QKeySequence(QtCore.Qt.Key_Right), self)
        self.shortcut_step_prev.activated.connect(lambda: self.step_frame(-1))
        self.shortcut_step_next.activated.connect(lambda: self.step_frame(1))


        # Runtime state
        self.current_skeleton_image: Optional[QtGui.QImage] = None
        self.current_landmarks: List[Dict[str, float]] = []
        self.selected_points: List[Dict[str, float]] = []
        self.pending_joint_names: List[str] = []
        self.pending_status_message: Optional[str] = None
        self.selection_locked = False

        # 角度分析状态
        self.angle_analyzer = None
        self.current_analysis_result = None
        self.analysis_enabled = False

        # 简单角度记录 - 每帧测量
        self.all_angles = []  # 记录所有测量的角度

        # 原有复杂算法的状态变量（保留以免出错）
        self.angle_history = []
        self.max_history_length = 5
        self.current_smoothed_angle = None

    # ------------------------------------------------------------------
    def _connect_signals(self) -> None:
        self.open_button.clicked.connect(self.open_video)
        self.play_button.clicked.connect(self.start_playback)
        self.pause_button.clicked.connect(self.thread.toggle_pause)
        self.speed_slider.valueChanged.connect(self.update_speed)
        self.progress_slider.sliderReleased.connect(self.seek_video)
        self.preview_label.clicked.connect(self.handle_preview_click)
        self.btn_clear_selection.clicked.connect(self.clear_selection)
        self.btn_apply_selection.clicked.connect(self._emit_apply_request)

        self.thread.frame_ready.connect(self.update_frame)
        self.thread.slider_updated.connect(self.progress_slider.setValue)
        self.thread.playback_state_changed.connect(self.update_playback_state)
        self.thread.error_signal.connect(self.show_error)
        self.btn_add_score_item.clicked.connect(self._emit_add_score_item)
        self.btn_apply_analysis.clicked.connect(self.apply_analysis_result)

    # --- UI slots -----------------------------------------------------
    def open_video(self) -> None:
        file_path, _ = QtWidgets.QFileDialog.getOpenFileName(self, "选择视频", str(Path.cwd()), "Video Files (*.mp4 *.avi)")
        if file_path:
            self.load_video(file_path)

    def load_video(self, path: str) -> None:
        if self.thread.isRunning():
            self.thread.stop()
            self.thread.wait()
        if self.thread.load_video(path):
            self.start_playback()

    def step_frame(self, delta: int) -> None:
        if delta == 0:
            return
        if not self.thread.video_path:
            return
        if getattr(self.thread, 'step_request', None) is not None:
            return
        if not self.thread.isRunning():
            self.start_playback()
            self.thread.pause()
        elif not self.thread.is_paused:
            self.thread.pause()
        self.thread.request_step(delta)

    def start_playback(self) -> None:
        if not self.thread.video_path:
            return
        self.selection_locked = False
        if self.thread.isRunning():
            self.thread.resume()
        else:
            self.thread.start()
        if self.selected_points:
            self.status_label.setText('播放中，请寻找到达最大/最小角度的帧再复制')

    def update_frame(self, image: QtGui.QImage, landmarks: object) -> None:
        self.current_skeleton_image = image
        self.current_landmarks = list(landmarks or [])

        auto_applied = False
        if self.pending_joint_names:
            auto_applied = self._apply_pending_selection(emit_signal=False)

        selection_changed = self._sync_selected_points_with_landmarks()

        if self.selection_locked and not self.thread.is_paused:
            self.thread.pause()
            self.status_label.setText('已暂停，可复制角度或继续选择')
            self.selection_locked = False

        if selection_changed:
            self.update_selection_ui()
            self._emit_selection_state()

        self.refresh_preview()

    def update_speed(self, value: int) -> None:
        speed = value / 100.0
        self.speed_label.setText(f"速度: {speed:.2f}x")
        self.thread.set_playback_speed(speed)

    def seek_video(self) -> None:
        self.thread.request_seek(self.progress_slider.value())

    def update_playback_state(self, state: str) -> None:
        if state == "paused":
            self.play_button.setText("继续")
        elif state == "playing":
            self.play_button.setText("播放")
        else:
            self.play_button.setText("播放")

    def show_error(self, message: str) -> None:
        QtWidgets.QMessageBox.critical(self, "错误", message)



    def set_preselected_joints(self, joint_names: List[str], message: Optional[str] = None) -> None:
        """Highlight preconfigured joints when loading an action."""
        if not joint_names:
            self.pending_joint_names = []
            self.pending_status_message = None
            self.clear_selection(silent=True)
            if message:
                self.status_label.setText(message)
            return

        self.pending_joint_names = list(joint_names)
        self.selection_locked = False
        if message:
            self.pending_status_message = message
        else:
            joints_text = ' -> '.join(joint_names)
            self.pending_status_message = f'当前动作已配置关节: {joints_text}'

        if not self._apply_pending_selection(emit_signal=False):
            self.status_label.setText('等待视频帧以显示预设选点')

    def _apply_pending_selection(self, emit_signal: bool = True) -> bool:
        if not self.pending_joint_names or not self.current_landmarks:
            return False

        landmark_map = {item['name']: item for item in self.current_landmarks}
        selected: List[Dict[str, float]] = []
        for name in self.pending_joint_names:
            info = landmark_map.get(name)
            if info is None:
                return False
            selected.append(info)

        self.selected_points = [dict(item) for item in selected]
        self.pending_joint_names = []
        self.update_selection_ui()
        self.refresh_preview()
        if emit_signal:
            self._emit_selection_state()
        if self.pending_status_message:
            self.status_label.setText(self.pending_status_message)
            self.pending_status_message = None
        return True

    def _sync_selected_points_with_landmarks(self) -> bool:
        if not self.selected_points or not self.current_landmarks:
            return False

        landmark_map = {item['index']: item for item in self.current_landmarks}
        updated: List[Dict[str, float]] = []
        changed = False

        for point in self.selected_points:
            latest = landmark_map.get(point['index'])
            if latest is None:
                updated.append(point)
                continue
            if (
                latest['pixel_x'] != point['pixel_x']
                or latest['pixel_y'] != point['pixel_y']
                or latest.get('x_norm') != point.get('x_norm')
                or latest.get('y_norm') != point.get('y_norm')
            ):
                changed = True
            updated.append(dict(latest))

        if updated:
            self.selected_points = updated

        return changed

    # --- Selection ----------------------------------------------------
    def handle_preview_click(self, pos: QtCore.QPoint) -> None:
        if self.current_skeleton_image is None or not self.current_landmarks:
            self.status_label.setText("当前帧未检测到人体关键点")
            return

        pixmap = self.preview_label.pixmap()
        if not pixmap:
            return

        disp_w = pixmap.width()
        disp_h = pixmap.height()
        lab_w = self.preview_label.width()
        lab_h = self.preview_label.height()
        offset_x = (lab_w - disp_w) / 2
        offset_y = (lab_h - disp_h) / 2

        if not (offset_x <= pos.x() <= offset_x + disp_w and offset_y <= pos.y() <= offset_y + disp_h):
            return

        orig_w = self.current_skeleton_image.width()
        orig_h = self.current_skeleton_image.height()
        scale_x = orig_w / disp_w
        scale_y = orig_h / disp_h
        orig_x = (pos.x() - offset_x) * scale_x
        orig_y = (pos.y() - offset_y) * scale_y

        nearest = self._find_nearest_landmark(orig_x, orig_y)
        if nearest is None:
            self.status_label.setText("未选中关键点，请点击更靠近关节点的位置")
            return

        if any(item["index"] == nearest["index"] for item in self.selected_points):
            self.status_label.setText("该关键点已选择")
            return

        if len(self.selected_points) >= 3:
            self.status_label.setText("已选择 3 个关键点，请先清除再选")
            return

        if self.thread.isRunning() and not self.thread.is_paused:
            self.thread.pause()

        if len(self.selected_points) + 1 >= 3:
            self.selection_locked = True

        self.pending_joint_names = []
        self.pending_status_message = None
        self.selected_points.append(nearest)
        self.status_label.setText("已选择关键点，继续选择直至三个")
        self.update_selection_ui()
        self.refresh_preview()
        self._emit_selection_state()

    def _find_nearest_landmark(self, x: float, y: float) -> Optional[Dict[str, float]]:
        if not self.current_landmarks:
            return None

        orig_w = self.current_skeleton_image.width() if self.current_skeleton_image else 1
        threshold = max(20.0, 0.03 * orig_w)
        best = None
        best_dist = float("inf")
        for landmark in self.current_landmarks:
            px = landmark["pixel_x"]
            py = landmark["pixel_y"]
            dist = np.hypot(px - x, py - y)
            if dist < best_dist and dist <= threshold:
                best = landmark
                best_dist = dist
        return best

    def clear_selection(self, silent: bool = False) -> None:
        self.selected_points.clear()
        self.pending_joint_names = []
        self.pending_status_message = None
        self.selection_locked = False
        self.last_preview_angle = None

        # 重置角度计算相关状态
        if hasattr(self, 'all_angles'):
            self.all_angles.clear()  # 清空所有角度记录
        if hasattr(self, 'angle_history'):
            self.angle_history.clear()
        self.current_smoothed_angle = None
        self.frame_counter = 0
        self.last_angle = None

        if not silent:
            self.status_label.setText('选点已清空，请重新选择')
        self.update_selection_ui()
        self.refresh_preview()
        if not silent:
            self._emit_selection_state()


    def update_selection_ui(self) -> None:
        self.selected_list.clear()
        for idx, landmark in enumerate(self.selected_points, start=1):
            name = self._format_landmark_name(landmark["name"])
            item_text = f"{idx}. {name} ({landmark['pixel_x']}, {landmark['pixel_y']})"
            self.selected_list.addItem(item_text)

        if len(self.selected_points) == 3:
            angle = self._compute_selected_angle()
            if angle is not None:
                self.angle_value_label.setText(f"当前角度：{angle:.1f}°")
                self.status_label.setText("角度计算完成，可应用或保存为评分项")
            else:
                self.angle_value_label.setText("当前角度：--")
        else:
            self.angle_value_label.setText("当前角度：--")

        ready = len(self.selected_points) == 3 and self._compute_selected_angle() is not None
        self.btn_apply_selection.setEnabled(ready)

    def _compute_selected_angle(self) -> Optional[float]:
        if len(self.selected_points) != 3:
            return None
        p1 = np.array([self.selected_points[0]["pixel_x"], self.selected_points[0]["pixel_y"]], dtype=np.float32)
        p2 = np.array([self.selected_points[1]["pixel_x"], self.selected_points[1]["pixel_y"]], dtype=np.float32)
        p3 = np.array([self.selected_points[2]["pixel_x"], self.selected_points[2]["pixel_y"]], dtype=np.float32)

        v1 = p1 - p2
        v2 = p3 - p2
        norm_v1 = np.linalg.norm(v1)
        norm_v2 = np.linalg.norm(v2)
        if norm_v1 == 0 or norm_v2 == 0:
            return None
        cos_angle = np.clip(np.dot(v1, v2) / (norm_v1 * norm_v2), -1.0, 1.0)
        angle = float(np.degrees(np.arccos(cos_angle)))
        return angle

    def _format_landmark_name(self, name: str) -> str:
        return name.replace("_", " ").title()

    def _emit_selection_state(self) -> None:
        angle = self._compute_selected_angle() if len(self.selected_points) == 3 else None
        ready = angle is not None and len(self.selected_points) == 3
        names = [item["name"] for item in self.selected_points] if ready else []
        self.selection_state_changed.emit(names, angle or 0.0, ready)

    
    def _emit_add_score_item(self) -> None:
        angle = self._compute_selected_angle()
        if angle is None or len(self.selected_points) != 3:
            self.status_label.setText('请选择三个关键点后再添加评分项')
            return
        data = {
            'joint_points': [item['name'] for item in self.selected_points],
            'angle': angle,
        }
        self.score_item_requested.emit(data)

    def _emit_apply_request(self) -> None:
        angle = self._compute_selected_angle()
        if angle is None or len(self.selected_points) != 3:
            return
        names = [item["name"] for item in self.selected_points]
        self.apply_requested.emit(names, angle)

    # --- Rendering helpers -------------------------------------------
    def refresh_preview(self) -> None:
        if self.current_skeleton_image is None:
            self.preview_label.clear()
            return

        image = QtGui.QImage(self.current_skeleton_image)
        if self.selected_points:
            painter = QtGui.QPainter(image)
            painter.setRenderHint(QtGui.QPainter.Antialiasing)
            for idx, landmark in enumerate(self.selected_points):
                color = self.COLORS[idx % len(self.COLORS)]
                center = QtCore.QPoint(landmark["pixel_x"], landmark["pixel_y"])
                painter.setPen(QtGui.QPen(color, 3))
                painter.setBrush(QtGui.QBrush(color))
                painter.drawEllipse(center, 8, 8)
                painter.setPen(QtGui.QPen(QtCore.Qt.black, 1))
                painter.setBrush(QtCore.Qt.NoBrush)
                painter.drawText(center + QtCore.QPoint(10, -10), str(idx + 1))

            if len(self.selected_points) == 3:
                painter.setPen(QtGui.QPen(QtGui.QColor(0, 128, 255), 2))
                path = QtGui.QPainterPath()
                path.moveTo(QtCore.QPointF(self.selected_points[0]["pixel_x"], self.selected_points[0]["pixel_y"]))
                path.lineTo(QtCore.QPointF(self.selected_points[1]["pixel_x"], self.selected_points[1]["pixel_y"]))
                path.lineTo(QtCore.QPointF(self.selected_points[2]["pixel_x"], self.selected_points[2]["pixel_y"]))
                painter.drawPath(path)

                # 安全地计算当前角度并更新分析
                try:
                    # 验证选点数据的有效性
                    if (len(self.selected_points) >= 3 and
                        all("pixel_x" in point and "pixel_y" in point for point in self.selected_points[:3])):

                        angle = self._calculate_three_point_angle(
                            (self.selected_points[0]["pixel_x"], self.selected_points[0]["pixel_y"]),
                            (self.selected_points[1]["pixel_x"], self.selected_points[1]["pixel_y"]),
                            (self.selected_points[2]["pixel_x"], self.selected_points[2]["pixel_y"])
                        )

                        # 启动角度分析（如果还没有启动）
                        if not self.analysis_enabled and angle > 0:
                            self.start_angle_analysis()

                        # 更新角度分析
                        if angle > 0:
                            self.update_angle_analysis(angle)
                    else:
                        print("选点数据无效，跳过角度计算")

                except Exception as angle_error:
                    print(f"角度计算过程出错: {angle_error}")
                    import traceback
                    traceback.print_exc()

                
            painter.end()

        pixmap = QtGui.QPixmap.fromImage(image)
        scaled = pixmap.scaled(self.preview_label.size(), QtCore.Qt.KeepAspectRatio, QtCore.Qt.SmoothTransformation)
        self.preview_label.setPixmap(scaled)

    # --- Cleanup ------------------------------------------------------
    def cleanup(self) -> None:
        if self.thread.isRunning():
            self.thread.stop()
            self.thread.wait()
        self.selected_points.clear()
        self.current_landmarks = []

    def resizeEvent(self, event: QtGui.QResizeEvent) -> None:  # type: ignore[override]
        super().resizeEvent(event)
        self.refresh_preview()

    def _calculate_three_point_angle(self, p1, p2, p3):
        """计算三点之间的角度 - 适应测试系统的归一化坐标算法"""
        import math
        import numpy as np

        try:
            # 检查点的有效性
            if not p1 or not p2 or not p3:
                return 0
            if len(p1) < 2 or len(p2) < 2 or len(p3) < 2:
                return 0

            # 检查坐标值是否为数值
            if any(coord is None or not isinstance(coord, (int, float)) for coord in [p1[0], p1[1], p2[0], p2[1], p3[0], p3[1]]):
                return 0

            # 获取预览图像的尺寸
            if hasattr(self, 'preview_label') and self.preview_label.width() > 0 and self.preview_label.height() > 0:
                image_width = self.preview_label.width()
                image_height = self.preview_label.height()
            else:
                # 使用默认尺寸
                image_width = 640
                image_height = 480

            # 防止除零错误
            if image_width <= 0 or image_height <= 0:
                return 0

            # 将像素坐标转换为归一化坐标（模拟测试系统的坐标系统）
            a = np.array([p1[0] / image_width, p1[1] / image_height])
            b = np.array([p2[0] / image_width, p2[1] / image_height])
            c = np.array([p3[0] / image_width, p3[1] / image_height])

            # 验证坐标有效性（归一化坐标标准）
            if self._is_invalid_point(a) or self._is_invalid_point(b) or self._is_invalid_point(c):
                return 0

            # 验证三点是否过于接近（避免除零错误）- 使用归一化坐标阈值
            dist_ab = np.linalg.norm(a - b)
            dist_bc = np.linalg.norm(b - c)
            if dist_ab < 0.01 or dist_bc < 0.01:
                return 0

            # 使用与测试系统完全相同的角度计算公式
            radians = np.arctan2(c[1] - b[1], c[0] - b[0]) - np.arctan2(a[1] - b[1], a[0] - b[0])
            angle = np.abs(radians * 180.0 / math.pi)
            if angle > 180.0:
                angle = 360 - angle

            # 确保角度在合理范围内
            if angle < 0 or angle > 180:
                return 0

            # 简单算法：每帧都测量，记录所有角度（限制数量避免内存溢出）
            if len(self.all_angles) < 10000:  # 限制最大记录数量
                self.all_angles.append(angle)

            # 返回当前角度（不进行平滑处理）
            return angle

        except Exception as e:
            print(f"计算角度时出错: {e}")
            return 0

    def _is_invalid_point(self, point):
        """检查坐标点是否无效 - 使用归一化坐标标准（适应测试系统）"""
        if point is None or len(point) < 2:
            return True
        # 检查是否为零坐标或接近零（归一化坐标系下）
        return abs(point[0]) < 0.001 and abs(point[1]) < 0.001

    # --- 角度分析方法 -----------------------------------------------------
    def start_angle_analysis(self):
        """开始角度分析 - 简单算法"""
        try:
            # 确保all_angles列表存在
            if not hasattr(self, 'all_angles'):
                self.all_angles = []
            else:
                self.all_angles.clear()  # 清空之前的角度记录

            self.analysis_enabled = True
            self.current_analysis_result = None
            self.frame_counter = 0
            self.last_angle = None

            # 安全地重置显示
            try:
                if hasattr(self, 'cycles_count_label'):
                    self.cycles_count_label.setText("0")
                if hasattr(self, 'min_angle_label'):
                    self.min_angle_label.setText("--°")
                if hasattr(self, 'max_angle_label'):
                    self.max_angle_label.setText("--°")
                if hasattr(self, 'current_angle_label'):
                    self.current_angle_label.setText("--°")
                if hasattr(self, 'btn_apply_analysis'):
                    self.btn_apply_analysis.setEnabled(False)
                if hasattr(self, 'analysis_status_label'):
                    self.analysis_status_label.setText("状态: 等待角度数据...")
            except Exception as display_error:
                print(f"更新显示时出错: {display_error}")

            print("简单角度分析已启动")
        except Exception as e:
            print(f"启动角度分析失败: {e}")
            import traceback
            traceback.print_exc()

    def calculate_simple_angle_range(self):
        """计算简单的角度范围 - 分别计算最大角度平均值和最小角度平均值"""
        if not self.all_angles or len(self.all_angles) == 0:
            return None

        try:
            # 过滤掉无效角度值
            valid_angles = [angle for angle in self.all_angles if angle is not None and 0 < angle <= 180]

            if len(valid_angles) < 10:  # 至少需要10个有效角度点才能检测动作
                return None

            # 检测动作的峰值和谷值
            peaks, valleys = self._detect_action_peaks_and_valleys(valid_angles)

            if len(peaks) == 0 or len(valleys) == 0:
                print("警告：未能检测到足够的动作峰值和谷值")
                return None

            # 计算最大角度的平均值（所有峰值的平均）
            max_angles_avg = sum(peaks) / len(peaks)

            # 计算最小角度的平均值（所有谷值的平均）
            min_angles_avg = sum(valleys) / len(valleys)

            # 计算角度范围
            angle_range = (max_angles_avg - min_angles_avg) / 2

            # 如果角度范围太小，使用最小角度范围
            if angle_range < 5:
                angle_range = 5

            # 应用10%容差：最小向上扩展10%，最大向下扩展10%
            tolerance = angle_range * 0.1

            # 基于平均值计算推荐的最小和最大角度
            recommended_min = min_angles_avg + tolerance  # 最小向上扩展
            recommended_max = max_angles_avg - tolerance  # 最大向下扩展

            # 确保在合理范围内
            recommended_min = max(10, min(170, recommended_min))
            recommended_max = max(10, min(170, recommended_max))

            # 确保最小角度不大于最大角度
            if recommended_min >= recommended_max:
                # 如果出现这种情况，强制设置一个合理的差异
                recommended_min = min_angles_avg
                recommended_max = max_angles_avg
                if max_angles_avg - min_angles_avg > 0:
                    recommended_min += 1.0
                    recommended_max -= 1.0

            return {
                'min_angle': round(recommended_min, 1),
                'max_angle': round(recommended_max, 1),
                'raw_min': round(min_angles_avg, 1),
                'raw_max': round(max_angles_avg, 1),
                'peaks_count': len(peaks),
                'valleys_count': len(valleys),
                'angle_range': round(angle_range, 1),
                'total_measurements': len(self.all_angles)
            }
        except Exception as e:
            print(f"计算角度范围时出错: {e}")
            return None

    def _detect_action_peaks_and_valleys(self, angles):
        """检测动作的峰值和谷值"""
        try:
            import numpy as np
            from scipy.signal import find_peaks

            if not angles or len(angles) == 0:
                return [], []

            angles_array = np.array(angles)

            # 检测峰值（最大值）- 使用较低的阈值提高灵敏度
            peaks, _ = find_peaks(angles_array, distance=5, height=np.percentile(angles_array, 60))
            peak_values = [angles_array[i] for i in peaks]

            # 检测谷值（最小值）
            valleys, _ = find_peaks(-angles_array, distance=5, height=-np.percentile(angles_array, 40))
            valley_values = [angles_array[i] for i in valleys]

            # 如果检测到的峰值或谷值太少，使用简化方法
            if len(peak_values) < 2:
                # 使用前20%最大的值作为峰值
                sorted_angles = sorted(angles, reverse=True)
                peak_count = max(2, len(sorted_angles) // 5)
                peak_values = sorted_angles[:peak_count]

            if len(valley_values) < 2:
                # 使用前20%最小的值作为谷值
                sorted_angles = sorted(angles)
                valley_count = max(2, len(sorted_angles) // 5)
                valley_values = sorted_angles[:valley_count]

            print(f"检测到{len(peak_values)}个峰值和{len(valley_values)}个谷值")
            print(f"峰值范围: {min(peak_values):.1f}°-{max(peak_values):.1f}°")
            print(f"谷值范围: {min(valley_values):.1f}°-{max(valley_values):.1f}°")

            return peak_values, valley_values

        except Exception as e:
            print(f"检测峰值谷值时出错: {e}")
            # 简单方法：取前25%和后25%
            sorted_angles = sorted(angles)
            n = len(sorted_angles)
            quarter = n // 4
            valley_values = sorted_angles[:quarter+1]
            peak_values = sorted_angles[-(quarter+1):]
            return peak_values, valley_values

    def _filter_outlier_angles(self, angles: list) -> list:
        """使用IQR方法过滤异常角度值"""
        if len(angles) < 4:
            return angles

        try:
            import numpy as np

            angles_sorted = sorted(angles)

            # 计算四分位数
            q1 = np.percentile(angles_sorted, 25)
            q3 = np.percentile(angles_sorted, 75)
            iqr = q3 - q1

            # 异常值边界（使用1.5倍IQR规则）
            lower_bound = q1 - 1.5 * iqr
            upper_bound = q3 + 1.5 * iqr

            # 过滤异常值
            filtered_angles = [angle for angle in angles if lower_bound <= angle <= upper_bound]

            # 如果过滤后数据太少，放宽条件
            if len(filtered_angles) < len(angles) * 0.5:  # 如果过滤掉超过50%的数据
                # 使用更宽松的边界（2.5倍IQR）
                lower_bound = q1 - 2.5 * iqr
                upper_bound = q3 + 2.5 * iqr
                filtered_angles = [angle for angle in angles if lower_bound <= angle <= upper_bound]

            # 如果还是太少，使用百分位数方法
            if len(filtered_angles) < len(angles) * 0.5:
                # 去掉最极端的5%和10%的值
                lower_percentile = np.percentile(angles_sorted, 5)
                upper_percentile = np.percentile(angles_sorted, 90)
                filtered_angles = [angle for angle in angles if lower_percentile <= angle <= upper_percentile]

            print(f"角度过滤：原始{len(angles)}个，过滤后{len(filtered_angles)}个，排除{len(angles)-len(filtered_angles)}个异常值")

            return filtered_angles if filtered_angles else angles

        except Exception as e:
            print(f"过滤异常角度时出错: {e}")
            return angles

    def update_angle_analysis(self, angle_value: float):
        """更新角度分析结果 - 简单算法"""
        if not self.analysis_enabled:
            return

        try:
            # 检查角度值是否有效
            if angle_value is None or not isinstance(angle_value, (int, float)) or angle_value < 0:
                return

            # 更新当前角度显示
            if hasattr(self, 'current_angle_label'):
                self.current_angle_label.setText(f"{angle_value:.1f}°")

            # 每5帧进行一次实时计算
            if hasattr(self, 'all_angles') and len(self.all_angles) % 5 == 0 and len(self.all_angles) > 0:
                result = self.calculate_simple_angle_range()
                if result:
                    self.current_analysis_result = result
                    self.update_simple_analysis_display(result)

        except Exception as e:
            print(f"更新角度分析失败: {e}")

    def update_simple_analysis_display(self, result):
        """更新简单分析结果显示"""
        try:
            min_angle = result.get('min_angle', 0)
            max_angle = result.get('max_angle', 0)
            raw_min = result.get('raw_min', 0)  # 峰值平均
            raw_max = result.get('raw_max', 0)  # 谷值平均
            peaks_count = result.get('peaks_count', 0)
            valleys_count = result.get('valleys_count', 0)
            total_measurements = result.get('total_measurements', 0)

            # 更新检测到的动作次数（峰值和谷值的较小值）
            action_cycles = min(peaks_count, valleys_count)
            self.cycles_count_label.setText(str(action_cycles))

            # 更新角度范围显示
            self.max_angle_label.setText(f"{max_angle:.1f}°")
            self.min_angle_label.setText(f"{min_angle:.1f}°")

            # 更新状态，显示峰值谷值信息
            status_text = f"状态: 测量{total_measurements}次 | 检测{peaks_count}个峰值 {valleys_count}个谷值"
            status_text += f" | 峰值平均: {raw_max:.1f}° 谷值平均: {raw_min:.1f}°"

            self.analysis_status_label.setText(status_text)

            # 当有足够动作数据时启用应用按钮
            if action_cycles >= 2:  # 至少2个完整动作
                self.btn_apply_analysis.setEnabled(True)

        except Exception as e:
            print(f"更新分析显示失败: {e}")

    def update_analysis_display(self, result):
        """更新分析结果显示"""
        try:
            cycles = result.get('cycles_detected', 0)
            max_angle = result.get('recommended_max', 0)
            min_angle = result.get('recommended_min', 0)
            trigger_up = result.get('trigger_up', 0)
            trigger_down = result.get('trigger_down', 0)

            # 更新循环次数
            self.cycles_count_label.setText(str(cycles))

            # 更新角度范围显示，增加触发区间信息
            self.max_angle_label.setText(f"{max_angle:.1f}°")
            self.min_angle_label.setText(f"{min_angle:.1f}°")

            # 更新状态，包含触发区间信息
            if trigger_up and trigger_down:
                status_text = f"状态: {cycles}个循环 | 触发区间: {trigger_up:.1f}°-{trigger_down:.1f}°"
            else:
                status_text = f"状态: 已检测 {cycles} 个循环"

            self.analysis_status_label.setText(status_text)

            # 当检测到2个或更多循环时启用应用按钮（降低要求）
            if cycles >= 2:
                self.btn_apply_analysis.setEnabled(True)
                self.analysis_status_label.setText(f"{status_text} | 可应用")

            print(f"角度分析更新: {cycles}个循环, 推荐:{min_angle:.1f}°-{max_angle:.1f}°, 触发:{trigger_up:.1f}°-{trigger_down:.1f}°")

        except Exception as e:
            print(f"更新分析显示失败: {e}")

    def apply_analysis_result(self):
        """应用分析结果 - 简单算法"""
        if not self.current_analysis_result:
            return

        try:
            result = self.current_analysis_result
            max_angle = result.get('max_angle', 0)  # 使用新的键名
            min_angle = result.get('min_angle', 0)  # 使用新的键名
            total_measurements = result.get('total_measurements', 0)  # 使用测量次数

            # 发送信号，让主窗口更新角度设置
            self.angle_analysis_applied.emit(max_angle, min_angle, total_measurements)

            # 显示成功消息
            self.analysis_status_label.setText(f"状态: 已应用结果 (最大{max_angle:.1f}°, 最小{min_angle:.1f}°)")

            print(f"已应用简单角度分析结果: 最大{max_angle:.1f}°, 最小{min_angle:.1f}° (基于{total_measurements}次测量)")

        except Exception as e:
            print(f"应用分析结果失败: {e}")

    def closeEvent(self, event: QtGui.QCloseEvent) -> None:  # type: ignore[override]
        self.cleanup()
        super().closeEvent(event)


class AngleAnnotationDialog(QtWidgets.QDialog):
    """Dialog wrapper so工具可独立使用。"""

    def __init__(self, parent: Optional[QtWidgets.QWidget] = None) -> None:
        super().__init__(parent)
        self.setWindowTitle("角度标注预览")
        self.resize(960, 720)

        layout = QtWidgets.QVBoxLayout(self)
        self.widget = AngleAnnotationWidget(self)
        layout.addWidget(self.widget)

    def load_video(self, path: str) -> None:
        self.widget.load_video(path)

    def closeEvent(self, event: QtGui.QCloseEvent) -> None:  # type: ignore[override]
        self.widget.cleanup()
        super().closeEvent(event)