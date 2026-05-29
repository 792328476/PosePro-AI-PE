
import mediapipe as mp
import cv2
import numpy as np
import json
import torch
import time
from typing import Any, Dict, List, Optional, Tuple
import os
import sys
from PyQt5 import QtGui, QtCore
from PyQt5.QtCore import QThread, pyqtSignal, QMutex
sys.path.append('.')
from debug_logger import logger
from models.lstm_model import create_lstm_model
from module.angle_measurement import ANGLE_MODE_NAME, build_angle_measurement
from module.portable_log import write_exception, write_log

# 默认动作映射
DEFAULT_ACTION_MAPPING: Dict[int, str] = {
    0: '俯卧撑',
    1: '仰卧起坐',
    2: '引体向上',
    3: '深蹲',
}


def _load_action_mapping(action_mapping_file: str) -> Dict[int, str]:
    mapping_path = action_mapping_file
    try:
        if mapping_path and os.path.exists(mapping_path):
            with open(mapping_path, 'r', encoding='utf-8') as f:
                config = json.load(f)
            mapping = config.get('action_mapping', [])
            mapping.sort(key=lambda x: x.get('index', 0))
            action_names = {}
            for item in mapping:
                try:
                    index = int(item['index'])
                    chinese_name = item['chinese_name']
                except (KeyError, TypeError, ValueError):
                    continue
                action_names[index] = chinese_name
            if action_names:
                return action_names
    except Exception as exc:
        logger.log_error(f'璇诲彇鍔ㄤ綔鏄犲皠鏂囦欢澶辫触: {mapping_path}', exc)
    return dict(DEFAULT_ACTION_MAPPING)


def load_action_names(action_mapping_file: str = 'action_mapping.json') -> Dict[int, str]:
    return _load_action_mapping(action_mapping_file)


def load_action_names_from_file(action_mapping_file: str) -> Dict[int, str]:
    return _load_action_mapping(action_mapping_file)


def set_action_names(action_mapping: Dict[int, str]) -> None:
    global names
    names = dict(sorted(action_mapping.items()))


def get_active_action_names() -> Dict[int, str]:
    return dict(names)


names = load_action_names()

DEFAULT_PTH_MODEL_PATH = 'weights/lstm_model_weights.pth'
TORCH_MODEL_PATH: Optional[str] = None
# 寮哄埗浣跨敤 CPU 閬垮厤鏄惧崱鐜寮曡捣鐨勯棯閫€
TORCH_DEVICE = torch.device('cpu')

torch_model = None


def _infer_num_classes_from_state_dict(state_dict) -> Optional[int]:
    for key in ('fc.weight', 'fc.bias'):
        tensor = state_dict.get(key)
        if tensor is None:
            continue
        try:
            return int(tensor.size(0))
        except AttributeError:
            try:
                return int(len(tensor))
            except Exception:
                continue
    return None


def _load_pytorch_model(model_path: str):
    if not os.path.exists(model_path):
        logger.log_warning(f'PyTorch 妯″瀷涓嶅瓨鍦? {model_path}')
        return None
    try:
        state_dict = torch.load(model_path, map_location=TORCH_DEVICE, weights_only=True)
    except Exception as exc:
        logger.log_error('鍔犺浇 PyTorch 妯″瀷澶辫触', exc)
        return None
    num_classes = _infer_num_classes_from_state_dict(state_dict)
    if num_classes is None:
        num_classes = len(names) if names else 0
    try:
        model = create_lstm_model(num_classes=num_classes, device=TORCH_DEVICE)
        model.load_state_dict(state_dict)
        model.eval()
    except Exception as exc:
        logger.log_error('鏋勫缓 PyTorch 妯″瀷澶辫触', exc)
        return None
    return model


def update_pytorch_model(model_path: str) -> bool:
    global torch_model, TORCH_MODEL_PATH
    model = _load_pytorch_model(model_path)
    if model is None:
        return False
    torch_model = model
    TORCH_MODEL_PATH = model_path
    return True


def get_active_pytorch_model() -> Optional[str]:
    return TORCH_MODEL_PATH


def _initialize_default_pytorch_model():
    if os.path.exists(DEFAULT_PTH_MODEL_PATH):
        update_pytorch_model(DEFAULT_PTH_MODEL_PATH)


def predict_action_pytorch(landmarks, model, action_names=None):
    if model is None or landmarks is None:
        return None
    try:
        array = np.array(landmarks, dtype=np.float32)
        if array.shape != (ONNX_SEQUENCE_LENGTH, ONNX_INPUT_SIZE):
            array = array.reshape(ONNX_SEQUENCE_LENGTH, ONNX_INPUT_SIZE)
        tensor = torch.from_numpy(array).unsqueeze(0).to(TORCH_DEVICE)
        with torch.no_grad():
            logits = model(tensor)
            probs = torch.softmax(logits, dim=1).cpu().numpy()[0]
        predicted_index = int(np.argmax(probs))
        mapping = action_names or names
        action_name = mapping.get(predicted_index, '未知动作')
        return action_name
    except Exception as exc:
        logger.log_error('PyTorch 鍔ㄤ綔棰勬祴澶辫触', exc)
        return None


_initialize_default_pytorch_model()


# 鍒濆鍖?Mediapipe 浜轰綋濮垮娍妯″瀷
mp_pose = mp.solutions.pose
mp_drawing = mp.solutions.drawing_utils
# 绉婚櫎鍏ㄥ眬pose瀵硅薄锛岄伩鍏嶅绾跨▼鍐茬獊

# ONNX 鎺ㄧ悊浼氳瘽
try:
    import onnxruntime as ort  # type: ignore
except ImportError as exc:
    logger.log_error("onnxruntime 未安装，无法执行动作识别", exc)
    ort = None

ONNX_MODEL_PATH = 'artifacts/lstm_model.onnx'
ONNX_SEQUENCE_LENGTH = 33
ONNX_INPUT_SIZE = 3
ONNX_PROVIDERS = ['CPUExecutionProvider']

def _load_onnx_session(model_path: str):
    if ort is None:
        return None
    try:
        session = ort.InferenceSession(model_path, providers=ONNX_PROVIDERS)
        return session
    except Exception as exc:
        logger.log_error("ONNX 妯″瀷鍔犺浇澶辫触", exc)
        return None


def create_onnx_session(model_path: str):
    return _load_onnx_session(model_path)


def _run_onnx_inference(session, sequence):
    inputs = sequence.astype('float32')
    if inputs.shape != (ONNX_SEQUENCE_LENGTH, ONNX_INPUT_SIZE):
        inputs = inputs.reshape(ONNX_SEQUENCE_LENGTH, ONNX_INPUT_SIZE)
    inputs = inputs[np.newaxis, ...]
    outputs = session.run(None, {'pose_sequence': inputs})
    return outputs[0][0]


def predict_action(frame, session, action_names=None):
    if session is None:
        return '未知动作'
    try:
        rgb_frame = cv2.cvtColor(frame, cv2.COLOR_BGR2RGB)
        results = pose.process(rgb_frame)
        if not results.pose_landmarks:
            logger.log_warning('未检测到姿态关键点')
            return '未知动作'
        landmarks = [[lm.x, lm.y, lm.z] for lm in results.pose_landmarks.landmark]
        logits = _run_onnx_inference(session, np.array(landmarks))
        probs = np.exp(logits - np.max(logits))
        probs_sum = probs.sum()
        if probs_sum > 0:
            probs /= probs_sum
        predicted_index = int(np.argmax(logits))
        mapping = action_names or names
        action_name = mapping.get(predicted_index, '未知动作')
        return action_name
    except Exception as exc:
        logger.log_error('动作预测失败', exc)
        return '未知动作'





onnx_session = _load_onnx_session(ONNX_MODEL_PATH)

def update_onnx_model(model_path: str) -> bool:
    global ONNX_MODEL_PATH, onnx_session
    ONNX_MODEL_PATH = model_path
    onnx_session = _load_onnx_session(model_path)
    return onnx_session is not None

def get_active_onnx_model() -> str:
    return ONNX_MODEL_PATH

class VideoThread(QThread):
    count = pyqtSignal(int)
    state = pyqtSignal(str)
    angle = pyqtSignal(int)
    current_name = pyqtSignal(str)
    #璇勪环
    score_list = pyqtSignal(list)
    # 鏂板锛氳搴﹁瘎浼扮粨鏋滀俊鍙?
    evaluation_result = pyqtSignal(dict)
    correction_feedback = pyqtSignal(dict)
    skeleton_data = pyqtSignal(object, object)  # landmarks, image
    # 瑙嗛甯т氦缁欎富绾跨▼鏄剧ず锛岄伩鍏嶅湪宸ヤ綔绾跨▼鐩存帴鎿嶄綔Qt鎺т欢瀵艰嚧鍘熺敓闂€€
    frame_ready = pyqtSignal(object)
    #
    update_detection_confidence = pyqtSignal(float)  # 缃俊搴?
    update_tracking_confidence = pyqtSignal(float)  # 缃俊搴?
    update_slider = pyqtSignal(int)  # 鏂板淇″彿锛岀敤浜庢洿鏂版粦鍧椾綅缃?
    # MediaPipe鍏抽敭鐐瑰乏鍙抽暅鍍忔槧灏勮〃锛堢敤浜庨潤鎬侀鏋跺拰瑙嗛鐨勫乏鍙冲搴旓級
    LANDMARK_MIRROR_MAP = {
        # 宸﹀彸鐪肩潧
        1: 4, 2: 5, 3: 6, 4: 1, 5: 2, 6: 3,
        # 宸﹀彸鑰虫湹
        7: 8, 8: 7,
        # 宸﹀彸鍢磋
        9: 10, 10: 9,
        # 宸﹀彸鑲╄唨
        11: 12, 12: 11,
        # 宸﹀彸鑲橀儴
        13: 14, 14: 13,
        # 宸﹀彸鎵嬭厱
        15: 16, 16: 15,
        # 宸﹀彸鎵嬫寚
        17: 18, 18: 17, 19: 20, 20: 19, 21: 22, 22: 21,
        # 宸﹀彸楂嬮儴
        23: 24, 24: 23,
        # 宸﹀彸鑶濈洊
        25: 26, 26: 25,
        # 宸﹀彸鑴氳笣
        27: 28, 28: 27,
        # 宸﹀彸鑴氳窡
        29: 30, 30: 29,
        # 宸﹀彸鑴氬皷
        31: 32, 32: 31,
        # 榧诲瓙锛?锛変笉鏄犲皠
        0: 0
    }
    
    def __init__(
        self,
        path,
        label,
        max_angle,
        min_angle,
        current_sports,
        angle_settings_manager=None,
        onnx_session_override=None,
        action_names=None,
        model_disabled: bool = False,
        manual_action: Optional[str] = None,
    ):
        # 甯х巼鎺у埗鐩稿叧鍙橀噺
        self.target_fps = 30.0  # 鐩爣甯х巼
        self.frame_delay = 1.0 / self.target_fps  # 姣忓抚寤惰繜鏃堕棿锛堢锛?
        self.last_frame_time = 0.0  # 涓婁竴甯х殑澶勭悊鏃堕棿
        self.use_frame_rate_control = False  # 榛樿鍏抽棴甯х巼鎺у埗锛岃瑙嗛鎸夊師濮嬮€熷害鎾斁

        # 銆愭柊澧炪€戦珮浜叧閿偣鍒楄〃锛堝瓨鍌ㄨ楂樹寒鏄剧ず鐨勫叧閿偣绱㈠紩锛?
        self.highlighted_points = []
        self.highlight_mutex = QMutex()

        # 銆愭柊澧炪€戦槇鍊肩缉鏀惧洜瀛愶紙榛樿1.0涓嶇缉鏀撅級
        self.threshold_scale_factor = 1.0
        self.threshold_scale_mutex = QMutex()

        # 銆愭柊澧炪€戝叧閿偣骞虫粦婊ゆ尝鍣紙闄嶅櫔锛?
        self.landmark_smoothing_enabled = True  # 鏄惁鍚敤骞虫粦
        self.smoothing_alpha = 0.1  # 骞虫粦绯绘暟锛?-1锛岃秺灏忚秺骞虫粦锛岃繘涓€姝ラ檷浣庡埌0.1锛?
        self.smoothed_landmarks = None  # 淇濆瓨涓婁竴甯у钩婊戝悗鐨勫叧閿偣

        # 銆愭柊澧炪€戞祴閲忓€煎钩婊戯紙浜岀骇骞虫粦锛岄槻姝㈣鏁版姈鍔級
        self.measurement_smoothing_enabled = True
        self.measurement_alpha = 0.15  # 娴嬮噺鍊煎钩婊戠郴鏁帮紙闄嶄綆鍒?.15锛?
        self.smoothed_measurement = None  # 淇濆瓨涓婁竴甯х殑骞虫粦娴嬮噺鍊?

        super().__init__()
        self.angle_settings_manager = angle_settings_manager
        self.onnx_session = onnx_session_override if onnx_session_override is not None else onnx_session
        self.action_names = action_names or names
        self.model_disabled = bool(model_disabled)
        if manual_action and not current_sports:
            current_sports = manual_action
        self.manual_action = manual_action or current_sports
        self.torch_model = torch_model if onnx_session_override is None else None
        self.path = path
        write_log(
            f"VideoThread 初始化: path={path}, action={current_sports}, "
            f"manual_action={self.manual_action}, model_disabled={self.model_disabled}, "
            f"min={min_angle}, max={max_angle}"
        )

        try:
            self.cap = cv2.VideoCapture(path)
            if not self.cap.isOpened():
                logger.log_error(f"鏃犳硶鎵撳紑瑙嗛: {path}")
                write_log(f"VideoCapture 打开失败: {path}", "ERROR")
            else:
                write_log(f"VideoCapture 打开成功: {path}")
        except Exception as e:
            logger.log_error("鍒涘缓VideoCapture澶辫触", e)
            write_exception("创建 VideoCapture 失败", e)

        self.is_running = False
        self.max_angle = max_angle
        self.min_angle = min_angle
        self.angle_tolerance = 0.0
        self.counter = 0
        self.stage = None
        self.label = label
        self.min_detection_confidence = 0.5
        self.min_tracking_confidence = 0.5
        self.current_sports = current_sports
        self.missing_joint_warning_actions = set()
        self.correction_feedback_cooldown = 4.0
        self.last_correction_feedback = {}
        self.correction_cycle_values = {}
        self.correction_rule_states = {}
        self.active_correction_lock = None
        if self.current_sports:
            self.apply_action_settings(self.current_sports)

        #妫€鏌ユ槸涓嶆槸鏈湴瑙嗛锛屽鏋滄槸锛屽垯鏇存柊婊戝潡
        self.check_local_video()

        # 杩炴帴淇″彿鍒版柟娉?
        self.update_detection_confidence.connect(self.set_min_detection_confidence)
        self.update_tracking_confidence.connect(self.set_min_tracking_confidence)

        #
        self.mutex=QMutex()

        # 鎾斁鏆傚仠鎺у埗
        self.is_paused = False
        self.pause_mutex = QMutex()

    def check_local_video(self):
        if self.path == 0:
            pass
        else:
            if self.path.endswith('.mp4') or self.path.endswith('.avi') or self.path.endswith('.MP4') or self.path.endswith('.AVI'):
                self.total_frames = int(self.cap.get(cv2.CAP_PROP_FRAME_COUNT))  # 鑾峰彇鏈湴瑙嗛鎬诲抚鏁?
    def _create_pose_instance(self):
        return self.mp_pose.Pose(
            min_detection_confidence=self.min_detection_confidence,
            min_tracking_confidence=self.min_tracking_confidence,
            model_complexity=1,
            enable_segmentation=False,
        )

    def _recreate_pose_after_failure(self, exc):
        try:
            if hasattr(self, 'pose') and self.pose:
                self.pose.close()
        except Exception:
            pass
        self.pose = self._create_pose_instance()
        self.smoothed_landmarks = None
        self.smoothed_measurement = None
        logger.log_warning(f'MediaPipe Pose宸查噸寤猴紝缁х画澶勭悊瑙嗛: {exc}')

    def run(self):
        write_log(f"VideoThread.run 进入: path={self.path}, action={self.current_sports}")
        try:
            min_angle_list = []
            max_angle_list = []
            self.is_running = True

            self.mp_drawing = mp.solutions.drawing_utils
            self.mp_pose = mp.solutions.pose

            self.pose = self._create_pose_instance()

        except Exception as init_exc:
            logger.log_error('VideoThread初始化失败', init_exc)
            write_exception("VideoThread run 初始化失败", init_exc)
            self.is_running = False
            return

        frame_count = 0

        # 鑾峰彇瑙嗛鐨勫師濮嬪抚鐜?
        video_fps = self.cap.get(cv2.CAP_PROP_FPS)
        if video_fps <= 0:
            video_fps = 30.0  # 榛樿甯х巼

        # 鏍规嵁瑙嗛鍘熷甯х巼鍐冲畾鏄惁鍚敤甯х巼鎺у埗
        if video_fps > 60:  # 濡傛灉瑙嗛甯х巼杩囬珮锛屽惎鐢ㄦ帶鍒?
            self.use_frame_rate_control = True
            self.target_fps = min(30.0, video_fps)  # 闄愬埗鍒?0FPS
            self.frame_delay = 1.0 / self.target_fps

        while self.is_running:
            # 妫€鏌ユ殏鍋滅姸鎬?
            self.pause_mutex.lock()
            paused = self.is_paused
            self.pause_mutex.unlock()

            if paused:
                # 鏆傚仠鏃朵紤鐪犵煭鏃堕棿,閬垮厤CPU鍗犵敤杩囬珮
                time.sleep(0.05)
                continue

            # 甯х巼鎺у埗锛氫粎鍦ㄥ惎鐢ㄦ椂杩涜鎺у埗
            if self.use_frame_rate_control:
                current_time = time.time()
                if self.last_frame_time > 0:
                    elapsed = current_time - self.last_frame_time
                    if elapsed < self.frame_delay:
                        # 濡傛灉澶勭悊鏃堕棿灏戜簬鐩爣甯ч棿闅旓紝绛夊緟鍓╀綑鏃堕棿
                        sleep_time = self.frame_delay - elapsed
                        time.sleep(max(0, sleep_time))  # 纭繚sleep_time涓嶄负璐?

            frame_start_time = time.time()

            try:
                ret, frame = self.cap.read()
                if not ret:
                    logger.log("视频读取结束或失败")
                    break

                frame_count += 1


                if (
                    self.path != 0
                    and (self.path.lower().endswith('.mp4') or self.path.lower().endswith('.avi'))
                    and self.total_frames
                ):
                    current_frame = int(self.cap.get(cv2.CAP_PROP_POS_FRAMES))
                    slider_position = int((current_frame / self.total_frames) * 100)
                    self.update_slider.emit(slider_position)

                # 妫€鏌rame鏈夋晥鎬?
                if frame is None or frame.size == 0:
                    logger.log_warning("鏃犳晥鐨勮棰戝抚")
                    continue

                image = cv2.cvtColor(frame, cv2.COLOR_BGR2RGB)
                image.flags.writeable = False

                # MediaPipe濮挎€佹娴?
                try:
                    results = self.pose.process(image)
                except Exception as pose_exc:
                    logger.log_error(f'MediaPipe姿态检测失败，第{frame_count}帧', pose_exc)
                    try:
                        self._recreate_pose_after_failure(pose_exc)
                    except Exception as recreate_exc:
                        logger.log_error('MediaPipe Pose閲嶅缓澶辫触', recreate_exc)
                    continue

                image.flags.writeable = True
                image = cv2.cvtColor(image, cv2.COLOR_RGB2BGR)

                # 瀹夊叏鍦板彂閫侀鏋舵暟鎹?- 浣跨敤绾疨ython鏁版嵁缁撴瀯閬垮厤璺ㄧ嚎绋婥++瀵硅薄璁块棶
                if results and results.pose_landmarks:
                    try:
                        # 灏哅ediaPipe瀵硅薄杞崲涓虹函Python鏁版嵁缁撴瀯
                        landmark_data = []
                        for lm in results.pose_landmarks.landmark:
                            landmark_data.append({
                                'x': float(lm.x),
                                'y': float(lm.y),
                                'z': float(lm.z),
                                'visibility': float(lm.visibility) if hasattr(lm, 'visibility') else 1.0
                            })
                        # 澶嶅埗涓€浠藉浘鍍忕敤浜庨鏋舵樉绀?閬垮厤涓荤嚎绋嬪拰瀛愮嚎绋嬪悓鏃惰闂悓涓€鍥惧儚
                        skeleton_image = image.copy()
                        # 鍙戦€佺函Python鏁版嵁缁撴瀯鍜屽浘鍍忓壇鏈?瀹夊叏鍦拌法绾跨▼浼犻€?
                        self.skeleton_data.emit(landmark_data, skeleton_image)
                    except Exception as emit_error:
                        # 濡傛灉鍙戦€佸け璐ワ紝鍙褰曡鍛婏紝涓嶄腑鏂▼搴?
                        if frame_count % 100 == 1:  # 鍑忓皯鏃ュ織杈撳嚭
                            logger.log_warning(f'鍙戦€侀鏋舵暟鎹け璐? {emit_error}')
                        # 缁х画澶勭悊涓嬩竴甯э紝涓嶄腑鏂▼搴?


            except Exception as exc:
                logger.log_error(f'视频处理循环异常，第{frame_count}帧', exc)
                break

            try:
                landmarks = (
                    results.pose_landmarks.landmark
                    if results and results.pose_landmarks
                    else None
                )

                # 銆愭柊澧炪€戝簲鐢ㄥ钩婊戞护娉紝闄嶄綆鍏抽敭鐐规姈鍔ㄥ櫔澹?
                if landmarks:
                    landmarks = self.smooth_landmarks(landmarks)

                landmark_array = None
                if landmarks:
                    landmark_array = [[lm.x, lm.y, lm.z] for lm in landmarks]

                self.mutex.lock()
                disabled_mode = self.model_disabled
                manual_action = self.manual_action
                self.mutex.unlock()

                if disabled_mode and manual_action:
                    if manual_action != self.current_sports:
                        self.current_sports = manual_action
                        # 鍒囨崲鍔ㄤ綔鏃舵竻绌哄钩婊戠紦瀛?
                        self.smoothed_landmarks = None
                        self.smoothed_measurement = None
                        try:
                            self.apply_action_settings(manual_action)
                        except Exception:
                            pass
                        self.current_name.emit(manual_action)
                else:
                    self.missing_joint_warning_actions.clear()

                active_action = manual_action if disabled_mode else self.current_sports

                if landmarks and active_action:
                    # 动作识别结果应独立于角度计数配置显示。
                    self.current_name.emit(active_action)
                    self.collect_correction_rule_values(landmarks, active_action)
                    joint_points = self._get_joint_points(landmarks, active_action)

                    # 銆愪慨澶嶃€戝嵆浣挎病鏈夊叧鑺傜偣閰嶇疆锛屼篃瑕佹樉绀鸿棰戦鏋讹紝鍙槸璺宠繃瑙掑害娴嬮噺
                    if joint_points:
                        self.current_name.emit(active_action)

                        # 浣跨敤澶氭ā寮忔祴閲?
                        measurement_result = self.calculate_measurement(joint_points, landmarks)
                        if measurement_result is None:
                            continue

                        measured_value, mode_name = measurement_result
                        count_value = measured_value

                        # 对测量值做平滑，减少抖动
                        if self.measurement_smoothing_enabled:
                            if self.smoothed_measurement is None:
                                self.smoothed_measurement = measured_value
                            else:
                                # 鎸囨暟骞虫粦
                                alpha = self.measurement_alpha
                                self.smoothed_measurement = alpha * measured_value + (1 - alpha) * self.smoothed_measurement
                            measured_value = self.smoothed_measurement

                        # 鍙戦€佹祴閲忓€硷紙浣滀负瑙掑害淇″彿锛屽悜鍚庡吋瀹癸級
                        self.angle.emit(int(measured_value))

                        # 鍦ㄥ浘鍍忎笂鏄剧ず娴嬮噺鍊煎拰妯″紡鍚嶇О
                        display_point = joint_points[1] if len(joint_points) >= 2 else joint_points[0]

                        # 鏍规嵁妯″紡鏄剧ず涓嶅悓鐨勫崟浣嶅拰鏍囩
                        display_text = f"角度: {int(measured_value)}°"

                        cv2.putText(
                            image,
                            display_text,
                            tuple(np.multiply(display_point, [640, 480]).astype(int)),
                            cv2.FONT_HERSHEY_SIMPLEX,
                            0.5,
                            (255, 255, 255),
                            2,
                            cv2.LINE_AA,
                        )

                        # 鏍规嵁娴嬮噺妯″紡璋冩暣闃堝€艰В閲?
                        # 瀵逛簬楂樺害妯″紡锛?鐐广€?鐐癸級锛岄槇鍊煎簲璇ユ槸鐧惧垎姣旓紙0-100锛?
                        # 瀵逛簬瑙掑害妯″紡锛?鐐广€?鐐癸級锛岄槇鍊煎簲璇ユ槸瑙掑害锛?-180锛?
                        max_threshold = float(self.max_angle)
                        min_threshold = float(self.min_angle)

                        # 銆愭柊澧炪€戝簲鐢ㄩ槇鍊肩缉鏀惧洜瀛?
                        self.threshold_scale_mutex.lock()
                        scale_factor = self.threshold_scale_factor
                        self.threshold_scale_mutex.unlock()

                        if scale_factor < 1.0:
                            # 璁＄畻鍘熷闃堝€艰寖鍥?
                            threshold_range = max_threshold - min_threshold

                            # 鎸夋瘮渚嬬缉灏忚寖鍥达細scale_factor瓒婂皬锛岃寖鍥磋秺灏?
                            # 渚嬪锛歴cale=0.9鏃讹紝鑼冨洿缂╁皬10%锛泂cale=0.5鏃讹紝鑼冨洿缂╁皬50%
                            new_range = threshold_range * scale_factor

                            # 璁＄畻鑼冨洿涓績鐐?
                            threshold_center = (max_threshold + min_threshold) / 2.0

                            # 浠ヤ腑蹇冪偣涓哄熀鍑嗭紝鎸夋柊鑼冨洿閲嶆柊璁＄畻涓婁笅闄?
                            max_threshold = threshold_center + new_range / 2.0
                            min_threshold = threshold_center - new_range / 2.0

                        # 鏅鸿兘鐧惧垎姣旂畻娉曪細鑷姩浼樺寲楂樺害妯″紡鍜屾按骞宠窛绂绘ā寮忛槇鍊硷紝璁╁姩浣滄洿瀹规槗璇嗗埆
                        angle = count_value
                        tol = float(getattr(self, 'angle_tolerance', 0.0) or 0.0)
                        if tol > 0.0:
                            max_threshold = max(0.0, max_threshold - tol)
                            min_threshold = max(0.0, min_threshold + tol)
                            if max_threshold <= min_threshold:
                                max_threshold = float(self.max_angle)
                                min_threshold = float(self.min_angle)

                        down_threshold = min_threshold
                        try:
                            settings = (
                                self.angle_settings_manager.get_action_settings(active_action)
                                if self.angle_settings_manager and active_action
                                else {}
                            )
                            configured_tolerance = (
                                settings.get('count_tolerance')
                                or settings.get('down_tolerance')
                                or settings.get('min_angle_tolerance')
                            )
                            if configured_tolerance is not None:
                                down_tolerance = float(configured_tolerance)
                            else:
                                down_tolerance = min(35.0, max(20.0, (max_threshold - min_threshold) * 0.35))
                            down_threshold = min(max_threshold - 5.0, min_threshold + down_tolerance)
                        except Exception:
                            down_threshold = min_threshold

                        if angle >= max_threshold:
                            if self.stage != '向上':
                                self.stage = '向上'
                            self.state.emit(str(self.stage) if self.stage else '')
                            max_angle_list.append(angle)
                        if angle <= down_threshold and self.stage == '向上':
                            self.stage = '向下'
                            self.counter += 1
                            # Emit plain strings across the worker/UI thread boundary.
                            self.state.emit(str(self.stage) if self.stage else '')
                            self.count.emit(self.counter)
                            self.evaluate_correction_rules(active_action)
                            # print(self.counter)  # 娉ㄩ噴鎺夐绻佺殑璁℃暟鏃ュ織锛岄伩鍏嶅崱椤?
                            min_angle_list.append(angle)
                            current_max_angle = (
                                max(max_angle_list) if max_angle_list else angle
                            )
                            current_min_angle = (
                                min(min_angle_list) if min_angle_list else angle
                            )
                            ideal_max_angle = self.max_angle
                            ideal_min_angle = self.min_angle
                            try:
                                score_settings = (
                                    self.angle_settings_manager.get_action_settings(active_action)
                                    if self.angle_settings_manager and active_action
                                    else {}
                                )
                                ideal_max_angle = float(score_settings.get('ideal_max_angle', self.max_angle))
                                ideal_min_angle = float(score_settings.get('ideal_min_angle', self.min_angle))
                            except Exception:
                                ideal_max_angle = self.max_angle
                                ideal_min_angle = self.min_angle
                            min_diff = max(0.0, ideal_min_angle - current_min_angle)
                            max_diff = max(0.0, current_max_angle - ideal_max_angle)
                            score = max(0, min(100, int(100 - min_diff - max_diff)))
                            min_text = (
                                f"最低角度偏低 {int(min_diff)} 度"
                                if min_diff > 0
                                else "最低角度达标"
                            )
                            max_text = (
                                f"最高角度偏高 {int(max_diff)} 度"
                                if max_diff > 0
                                else "最高角度达标"
                            )
                            advice = f"{min_text}，{max_text}，当前分数 {score}"
                            # print(advice)  # 娉ㄩ噴鎺夐绻佺殑寤鸿鏃ュ織锛岄伩鍏嶅崱椤?

                            # 娣诲姞璁℃暟瀹屾垚鐨勮缁嗘棩蹇楋紙涓庢墜鏈虹鏍煎紡淇濇寔涓€鑷达級
                            # logger.log(f"Desktop瀹屾垚涓€娆?{self.current_sports} 璁℃暟锛岃搴? {angle:.2f}, 鏈€澶ц搴? {current_max_angle:.2f}, 寰楀垎: {score:.1f}")  # 娉ㄩ噴鎺夐绻佺殑璁℃暟鏃ュ織

                            min_angle_list = []
                            max_angle_list = []
                            self.score_list.emit(
                                [self.counter, self.current_sports, advice, score]
                            )

                            evaluation_data = {
                                'count': self.counter,
                                'action_name': self.current_sports,
                                'max_angle': current_max_angle,
                                'min_angle': current_min_angle,
                                'score': score,
                                'target_max': ideal_max_angle,
                                'target_min': ideal_min_angle,
                            }
                            self.evaluation_result.emit(evaluation_data)
                    else:
                        self.state.emit('未配置角度点')
                        logger.log_warning(f"动作 '{self.current_sports}' 没有3个关节点配置，仅显示骨架")
                else:
                    if disabled_mode:
                        continue
                    action_name = None
                    if landmark_array is not None and self.torch_model is not None:
                        action_name = predict_action_pytorch(landmark_array, self.torch_model, self.action_names)
                    if action_name is None and self.onnx_session:
                        action_name = predict_action(frame, self.onnx_session, self.action_names)
                    if action_name:
                        # logger.log(f'鑷姩璇嗗埆鍔ㄤ綔: {action_name}')  # 娉ㄩ噴鎺夐绻佺殑璇嗗埆鏃ュ織
                        self.current_sports = action_name
                        self.apply_action_settings(action_name)
                        self.current_name.emit(action_name)
                    continue

            except Exception as exc:
                logger.log_error('瑙嗛绾跨▼澶勭悊澶辫触', exc)
                write_exception("VideoThread 视频线程处理失败", exc)
                continue

            if results and results.pose_landmarks:
                try:
                    # 鍏堢粯鍒舵櫘閫氶鏋?
                    self.mp_drawing.draw_landmarks(
                        image,
                        results.pose_landmarks,
                        self.mp_pose.POSE_CONNECTIONS,
                        self.mp_drawing.DrawingSpec(color=(245, 117, 66), thickness=2, circle_radius=2),
                        self.mp_drawing.DrawingSpec(color=(245, 66, 230), thickness=2, circle_radius=2),
                    )

                    # 銆愭柊澧炪€戝湪閫変腑鐨勫叧閿偣涓婄粯鍒堕珮浜渾鍦堬紙浣跨敤闀滃儚鏄犲皠锛?
                    self.highlight_mutex.lock()
                    highlighted = list(self.highlighted_points)
                    self.highlight_mutex.unlock()

                    if highlighted:
                        h, w, _ = image.shape
                        for point_idx in highlighted:
                            # 浣跨敤闀滃儚鏄犲皠锛氶潤鎬侀鏋剁殑鍙充晶 -> 瑙嗛涓殑宸︿晶锛堝弽涔嬩害鐒讹級
                            mapped_idx = self.LANDMARK_MIRROR_MAP.get(point_idx, point_idx)
                            
                            if mapped_idx < len(results.pose_landmarks.landmark):
                                landmark = results.pose_landmarks.landmark[mapped_idx]
                                # 杞崲涓哄儚绱犲潗鏍?
                                cx, cy = int(landmark.x * w), int(landmark.y * h)
                                # 缁樺埗榛勮壊澶у渾鍦堬紙澶栧湀锛?
                                cv2.circle(image, (cx, cy), 15, (0, 255, 255), 3)
                                # 缁樺埗绾㈣壊灏忓渾鍦堬紙鍐呭湀锛?
                                cv2.circle(image, (cx, cy), 8, (0, 0, 255), -1)
                                # 缁樺埗鍏抽敭鐐圭储寮曠紪鍙凤紙鏄剧ず鍘熷绱㈠紩锛?
                                cv2.putText(
                                    image,
                                    str(point_idx),
                                    (cx + 20, cy - 10),
                                    cv2.FONT_HERSHEY_SIMPLEX,
                                    0.6,
                                    (0, 255, 255),
                                    2,
                                    cv2.LINE_AA
                                )
                        # logger.log(f"宸查珮浜樉绀哄叧閿偣锛堝師濮嬬储寮曪級: {highlighted}锛屾槧灏勫悗: {[self.LANDMARK_MIRROR_MAP.get(i, i) for i in highlighted]}")  # 娉ㄩ噴鎺夐绻佹棩蹇?

                except Exception as drawing_exc:
                    logger.log_error('缁樺埗濮挎€佸叧閿偣澶辫触', drawing_exc)

            try:
                self.frame_ready.emit(image.copy())
            except Exception as display_exc:
                logger.log_error('鍙戦€佽棰戝抚澶辫触', display_exc)

            # 浠呭湪鍚敤甯х巼鎺у埗鏃舵洿鏂版椂闂存埑
            if self.use_frame_rate_control:
                self.last_frame_time = frame_start_time

        # 閲婃斁MediaPipe璧勬簮
        if hasattr(self, 'pose') and self.pose:
            try:
                self.pose.close()
                self.pose = None
            except Exception as exc:
                logger.log_error('閲婃斁MediaPipe璧勬簮澶辫触', exc)

        # 閲婃斁瑙嗛璧勬簮
        if hasattr(self, 'cap') and self.cap:
            try:
                self.cap.release()
                self.cap = None
            except Exception as exc:
                logger.log_error('閲婃斁瑙嗛璧勬簮澶辫触', exc)

    def apply_action_settings(self, action_name):
        if not self.angle_settings_manager or not action_name:
            return
        try:
            settings = self.angle_settings_manager.get_action_settings(action_name)
        except Exception as exc:
            logger.log_error(f'鑾峰彇鍔ㄤ綔璁剧疆澶辫触: {action_name}', exc)
            return
        max_angle = settings.get('max_angle') if isinstance(settings, dict) else None
        if isinstance(max_angle, (int, float)):
            self.max_angle = max_angle
        min_angle = settings.get('min_angle') if isinstance(settings, dict) else None
        if isinstance(min_angle, (int, float)):
            self.min_angle = min_angle
        tolerance = settings.get('angle_tolerance') if isinstance(settings, dict) else None
        if isinstance(tolerance, (int, float)):
            self.angle_tolerance = tolerance
        joint_points = settings.get('joint_points') if isinstance(settings, dict) else None
        if joint_points:
            self.missing_joint_warning_actions.discard(action_name)


    def _get_joint_points(self, landmarks, action_name):
        if self.angle_settings_manager and action_name:
            points = self._get_configured_joint_points(landmarks, action_name)
            if points:
                return points
            try:
                settings = self.angle_settings_manager.get_action_settings(action_name)
                if isinstance(settings, dict) and 'joint_points' in settings:
                    return None
            except Exception as exc:
                logger.log_error(f"读取动作关节点配置失败: {action_name}", exc)
        # 保留3点角度的默认关节回退
        fallback = {
            '俯卧撑': self.get_needed_pose_point1,
            '仰卧起坐': self.get_needed_pose_point2,
            '引体向上': self.get_needed_pose_point3,
            '深蹲': self.get_needed_pose_point4,
        }
        func = fallback.get(action_name)
        if func:
            try:
                start_point, middle_point, stop_point = func(landmarks)
                return [start_point, middle_point, stop_point]
            except Exception:
                pass
        return None

    def calculate_measurement(self, points, landmarks=None):
        """只支持三点角度测量。"""
        result = build_angle_measurement(points)
        if result is None:
            return None
        return (result["value"], ANGLE_MODE_NAME)

    def collect_correction_rule_values(self, landmarks, action_name):
        if not self.angle_settings_manager or not action_name:
            return
        try:
            settings = self.angle_settings_manager.get_action_settings(action_name) or {}
            rules = settings.get('correction_rules', [])
        except Exception as exc:
            logger.log_error(f"读取子角度纠错条件失败: {action_name}", exc)
            return
        if not isinstance(rules, list):
            return
        now = time.time()
        for idx, rule in enumerate(rules):
            if not isinstance(rule, dict) or rule.get('enabled') is False:
                continue
            joint_names = rule.get('joint_points')
            if not isinstance(joint_names, list) or len(joint_names) != 3:
                continue
            points = []
            for joint_name in joint_names:
                point = self._get_landmark_xy(landmarks, joint_name)
                if point is None:
                    points = []
                    break
                points.append(point)
            if len(points) != 3:
                continue
            measurement = self.calculate_measurement(points, landmarks)
            if measurement is None:
                continue
            value, _ = measurement
            key = f"{action_name}:{idx}"
            values = self.correction_cycle_values.setdefault(key, [])
            values.append(float(value))
            if len(values) > 1000:
                self.correction_cycle_values[key] = values[-1000:]

    def evaluate_correction_rules(self, action_name):
        if not self.angle_settings_manager or not action_name:
            return
        try:
            settings = self.angle_settings_manager.get_action_settings(action_name) or {}
            rules = settings.get('correction_rules', [])
        except Exception as exc:
            logger.log_error(f"读取子角度纠错条件失败: {action_name}", exc)
            return
        if not isinstance(rules, list):
            return
        for idx, rule in enumerate(rules):
            if not isinstance(rule, dict) or rule.get('enabled') is False:
                continue
            if self.active_correction_lock is not None and self.active_correction_lock != (action_name, idx):
                continue
            key = f"{action_name}:{idx}"
            values = self.correction_cycle_values.pop(key, [])
            if not values:
                continue
            threshold_mode = rule.get('threshold_mode', 'max')
            if threshold_mode not in ('max', 'min'):
                threshold_mode = 'max'
            try:
                target_angle = rule.get('target_angle')
                if target_angle is None:
                    target_angle = rule.get('min_angle') if threshold_mode == 'min' else rule.get('max_angle')
                target_angle = float(target_angle)
            except (TypeError, ValueError):
                continue
            actual_angle = max(values) if threshold_mode == 'max' else min(values)
            failed = actual_angle < target_angle if threshold_mode == 'max' else actual_angle > target_angle
            state_key = f"{action_name}:{idx}"
            state = self.correction_rule_states.setdefault(state_key, {
                'fail_count': 0,
                'success_count': 0,
                'prompted': False,
            })
            fail_threshold = max(1, int(rule.get('fail_count_threshold', 1) or 1))
            success_threshold = max(1, int(rule.get('success_count_threshold', 2) or 2))
            if failed:
                state['fail_count'] = int(state.get('fail_count', 0)) + 1
                state['success_count'] = 0
                if not state.get('prompted') and state['fail_count'] >= fail_threshold:
                    prompt = str(rule.get('voice_prompt') or '').strip()
                    if not prompt:
                        continue
                    state['prompted'] = True
                    self.active_correction_lock = (action_name, idx)
                    self.correction_feedback.emit({
                        'action_name': action_name,
                        'rule_index': idx,
                        'rule_name': rule.get('name', f'子角度{idx + 1}'),
                        'angle': float(actual_angle),
                        'target_angle': target_angle,
                        'threshold_mode': threshold_mode,
                        'voice_prompt': prompt,
                        'feedback_type': 'fail',
                        'fail_count': state['fail_count'],
                        'fail_count_threshold': fail_threshold,
                    })
                    break
            else:
                state['fail_count'] = 0
                if state.get('prompted') and self.active_correction_lock == (action_name, idx):
                    state['success_count'] = int(state.get('success_count', 0)) + 1
                    if state['success_count'] >= success_threshold:
                        recovery_prompt = str(rule.get('recovery_prompt') or '').strip()
                        if recovery_prompt:
                            self.correction_feedback.emit({
                                'action_name': action_name,
                                'rule_index': idx,
                                'rule_name': rule.get('name', f'子角度{idx + 1}'),
                                'angle': float(actual_angle),
                                'target_angle': target_angle,
                                'threshold_mode': threshold_mode,
                                'voice_prompt': recovery_prompt,
                                'feedback_type': 'recovery',
                                'success_count': state['success_count'],
                                'success_count_threshold': success_threshold,
                            })
                        state['prompted'] = False
                        state['success_count'] = 0
                        self.active_correction_lock = None
                        break
                else:
                    state['success_count'] = 0


    def _get_configured_joint_points(self, landmarks, action_name):
        if not self.angle_settings_manager or not action_name:
            return None
        try:
            settings = self.angle_settings_manager.get_action_settings(action_name)
        except Exception as exc:
            logger.log_error(f"鑾峰彇鍔ㄤ綔璁剧疆澶辫触: {action_name}", exc)
            return None
        joint_names = settings.get('joint_points')
        # 角度计数固定需要3个关节点
        if not isinstance(joint_names, list) or len(joint_names) != 3:
            return None
        points = []
        for joint_name in joint_names:
            point = self._get_landmark_xy(landmarks, joint_name)
            if point is None:
                return None
            points.append(point)
        return points

    def _get_landmark_xy(self, landmarks, landmark_name):
        if not landmark_name:
            return None
        try:
            landmark_enum = self.mp_pose.PoseLandmark[landmark_name]
        except KeyError:
            return None
        index = landmark_enum.value
        if index >= len(landmarks):
            return None
        landmark = landmarks[index]
        return [landmark.x, landmark.y]

    def _log_missing_joint_warning(self, action_name):
        if not action_name or action_name in self.missing_joint_warning_actions:
            return
        logger.log_warning(f"未找到 {action_name} 的3个关节点配置，跳过当前帧")
        self.missing_joint_warning_actions.add(action_name)

#1
    def get_needed_pose_point1(self,landmarks):
        shoulder = [landmarks[self.mp_pose.PoseLandmark.LEFT_SHOULDER.value].x,
                    landmarks[self.mp_pose.PoseLandmark.LEFT_SHOULDER.value].y]
        elbow = [landmarks[self.mp_pose.PoseLandmark.LEFT_ELBOW.value].x,
                 landmarks[self.mp_pose.PoseLandmark.LEFT_ELBOW.value].y]
        wrist = [landmarks[self.mp_pose.PoseLandmark.LEFT_WRIST.value].x,
                 landmarks[self.mp_pose.PoseLandmark.LEFT_WRIST.value].y]
        return shoulder,elbow,wrist
    #2
    def get_needed_pose_point2(self,landmarks):
        shoulder = [landmarks[self.mp_pose.PoseLandmark.RIGHT_SHOULDER.value].x,
                    landmarks[self.mp_pose.PoseLandmark.RIGHT_SHOULDER.value].y]
        hip = [landmarks[self.mp_pose.PoseLandmark.RIGHT_HIP.value].x,
                 landmarks[self.mp_pose.PoseLandmark.RIGHT_HIP.value].y]
        knee = [landmarks[self.mp_pose.PoseLandmark.RIGHT_KNEE.value].x,
                 landmarks[self.mp_pose.PoseLandmark.RIGHT_KNEE.value].y]
        return shoulder,hip,knee
    #3
    def get_needed_pose_point3(self,landmarks):
        shoulder = [landmarks[self.mp_pose.PoseLandmark.RIGHT_SHOULDER.value].x,
                    landmarks[self.mp_pose.PoseLandmark.RIGHT_SHOULDER.value].y]
        elbow = [landmarks[self.mp_pose.PoseLandmark.RIGHT_ELBOW.value].x,
                 landmarks[self.mp_pose.PoseLandmark.RIGHT_ELBOW.value].y]
        wrist = [landmarks[self.mp_pose.PoseLandmark.RIGHT_WRIST.value].x,
                 landmarks[self.mp_pose.PoseLandmark.RIGHT_WRIST.value].y]
        return shoulder,elbow,wrist
    #4
    def get_needed_pose_point4(self,landmarks):
        shoulder = [landmarks[self.mp_pose.PoseLandmark.RIGHT_SHOULDER.value].x,
                    landmarks[self.mp_pose.PoseLandmark.RIGHT_SHOULDER.value].y]
        hip = [landmarks[self.mp_pose.PoseLandmark.RIGHT_HIP.value].x,
                 landmarks[self.mp_pose.PoseLandmark.RIGHT_HIP.value].y]
        knee = [landmarks[self.mp_pose.PoseLandmark.RIGHT_KNEE.value].x,
                 landmarks[self.mp_pose.PoseLandmark.RIGHT_KNEE.value].y]
        return shoulder,hip,knee

    def set_minAngle(self, min_angle):
        self.min_angle = min_angle
    def set_maxAngle(self,max_angle):
        self.max_angle = max_angle

    def set_min_detection_confidence(self, value):
        self.min_detection_confidence = value
        if hasattr(self, 'mp_pose'):
            self.pose = self._create_pose_instance()

    def set_min_tracking_confidence(self, value):
        self.min_tracking_confidence = value
        if hasattr(self, 'mp_pose'):
            self.pose = self._create_pose_instance()

    def set_model_disabled(self, disabled: bool):
        self.mutex.lock()
        self.model_disabled = bool(disabled)
        manual_action = self.manual_action
        self.mutex.unlock()
        if self.model_disabled and manual_action:
            self.current_sports = manual_action
            try:
                self.apply_action_settings(manual_action)
            except Exception:
                pass
            self.current_name.emit(manual_action)

    def set_manual_action(self, action_name: Optional[str]):
        self.mutex.lock()
        self.manual_action = action_name
        disabled = self.model_disabled
        self.mutex.unlock()
        if disabled:
            if action_name:
                self.current_sports = action_name
                try:
                    self.apply_action_settings(action_name)
                except Exception:
                    pass
                self.current_name.emit(action_name)

    def show_image_in_label(self, frame, label):
        try:
            if frame is None or frame.size == 0:
                return

            # 妫€鏌rame鐨勬湁鏁堟€?
            if len(frame.shape) < 2 or frame.shape[0] == 0 or frame.shape[1] == 0:
                return

            # 鑾峰彇鏍囩鐨勫昂瀵?
            label_width = label.width()
            label_height = label.height()

            if label_width <= 0 or label_height <= 0:
                return

            # 璁＄畻缂╂斁姣斾緥浠ヤ繚鎸佸浘鍍忕殑瀹介珮姣?
            frame_height, frame_width = frame.shape[:2]

            if frame_width <= 0 or frame_height <= 0:
                return

            frame_ratio = frame_width / frame_height
            label_ratio = label_width / label_height

            if frame_ratio > label_ratio:
                # 濡傛灉鍥惧儚鐨勫楂樻瘮澶т簬鏍囩鐨勫楂樻瘮锛屽垯鏍规嵁鏍囩鐨勯珮搴︽潵璁＄畻鏂扮殑瀹藉害
                new_width = max(1, int(label_height * frame_ratio))
                new_height = max(1, label_height)
            else:
                # 鍚﹀垯锛屾牴鎹爣绛剧殑瀹藉害鏉ヨ绠楁柊鐨勯珮搴?
                new_width = max(1, label_width)
                new_height = max(1, int(label_width / frame_ratio))

            # 璋冩暣鍥惧儚澶у皬锛屾坊鍔犲畨鍏ㄦ鏌?
            if new_width > 0 and new_height > 0:
                frame = cv2.resize(frame, (new_width, new_height))
            else:
                return

            # 瑙嗛鑹插僵杞崲涓篟GB锛屽洜涓篛penCV榛樿浣跨敤BGR鏍煎紡
            frame = cv2.cvtColor(frame, cv2.COLOR_BGR2RGB)

            # 妫€鏌ヨ浆鎹㈠悗鐨刦rame鏈夋晥鎬?
            if frame is None or frame.size == 0:
                return

            # 灏唍umpy鏁扮粍杞崲涓篞Image锛屾坊鍔犲唴瀛樺畨鍏ㄦ鏌?
            height, width = frame.shape[:2]
            bytes_per_line = 3 * width  # RGB888鏍煎紡

            if frame.data is None or frame.nbytes == 0:
                return

            qImage = QtGui.QImage(frame.data, width, height, bytes_per_line, QtGui.QImage.Format_RGB888)

            if qImage.isNull():
                return

            # 鍦ㄦ爣绛句腑鏄剧ずQImage锛屼繚鎸侀暱瀹芥瘮渚?
            pixmap = QtGui.QPixmap.fromImage(qImage)
            if not pixmap.isNull():
                label.setPixmap(pixmap.scaled(label_width, label_height, QtCore.Qt.KeepAspectRatio))

        except Exception as exc:
            logger.log_error('显示图像时发生错误', exc)

    def smooth_landmarks(self, landmarks):
        """
        瀵瑰叧閿偣鍧愭爣杩涜鎸囨暟骞虫粦婊ゆ尝锛岄檷浣庢姈鍔ㄥ櫔澹?

        鍙傛暟:
            landmarks: MediaPipe妫€娴嬪埌鐨勫師濮嬪叧閿偣鍒楄〃

        杩斿洖:
            骞虫粦鍚庣殑鍏抽敭鐐瑰垪琛?
        """
        if not self.landmark_smoothing_enabled or landmarks is None:
            return landmarks

        # 鎻愬彇褰撳墠甯х殑鍧愭爣
        current_coords = [[lm.x, lm.y, lm.z] for lm in landmarks]

        # 濡傛灉鏄涓€甯э紝鐩存帴淇濆瓨
        if self.smoothed_landmarks is None:
            self.smoothed_landmarks = current_coords
            return landmarks

        # 鎸囨暟骞虫粦锛歴moothed = 伪 * current + (1-伪) * previous
        alpha = self.smoothing_alpha
        smoothed = []

        for i in range(len(current_coords)):
            smoothed_coord = [
                alpha * current_coords[i][0] + (1 - alpha) * self.smoothed_landmarks[i][0],  # x
                alpha * current_coords[i][1] + (1 - alpha) * self.smoothed_landmarks[i][1],  # y
                alpha * current_coords[i][2] + (1 - alpha) * self.smoothed_landmarks[i][2],  # z
            ]
            smoothed.append(smoothed_coord)

        # 淇濆瓨鏈抚骞虫粦缁撴灉
        self.smoothed_landmarks = smoothed

        # 鍒涘缓骞虫粦鍚庣殑landmark瀵硅薄锛堢敤浜庡悗缁绠楋級
        class SmoothedLandmark:
            def __init__(self, x, y, z, visibility=1.0):
                self.x = x
                self.y = y
                self.z = z
                self.visibility = visibility

        smoothed_landmarks = [
            SmoothedLandmark(coord[0], coord[1], coord[2], landmarks[i].visibility)
            for i, coord in enumerate(smoothed)
        ]

        return smoothed_landmarks

    def toggle_pause(self):
        """切换暂停/播放状态。"""
        self.pause_mutex.lock()
        self.is_paused = not self.is_paused
        paused = self.is_paused
        self.pause_mutex.unlock()
        return paused

    def pause(self):
        """暂停视频播放。"""
        self.pause_mutex.lock()
        self.is_paused = True
        self.pause_mutex.unlock()

    def resume(self):
        """恢复视频播放。"""
        self.pause_mutex.lock()
        self.is_paused = False
        self.pause_mutex.unlock()

    def set_highlighted_points(self, point_indices):
        """设置需要高亮显示的关键点索引。"""
        self.highlight_mutex.lock()
        self.highlighted_points = list(point_indices)
        self.highlight_mutex.unlock()

    def set_threshold_scale_factor(self, scale_factor):
        """璁剧疆闃堝€肩缉鏀惧洜瀛愶紙0.5-1.0锛?

        scale_factor=1.0: 涓嶇缉鏀撅紙榛樿锛?
        scale_factor=0.9: 缂╁皬10%鐨勯槇鍊艰寖鍥达紝璁╄鏁版洿鐏垫晱
        scale_factor=0.5: 缂╁皬50%鐨勯槇鍊艰寖鍥达紝璁℃暟鏈€鐏垫晱
        """
        self.threshold_scale_mutex.lock()
        self.threshold_scale_factor = float(max(0.5, min(1.0, scale_factor)))
        self.threshold_scale_mutex.unlock()
    
    def stop(self):
        self.is_running = False
        # 娓呯┖骞虫粦缂撳瓨
        self.smoothed_landmarks = None
        if self.isRunning() and QtCore.QThread.currentThread() != self:
            self.wait(5000)

