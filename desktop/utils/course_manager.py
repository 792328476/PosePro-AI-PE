"""
课程管理器 - 用于创建、编辑和导出健身课程
支持动作录制、课程排序、安卓端优化导出
"""

import json
import os
import numpy as np
from datetime import datetime
from typing import List, Dict, Any, Optional
from pathlib import Path


class CourseManager:
    """课程管理器类"""
    
    def __init__(self, config_file: str = "courses_config.json"):
        self.config_file = config_file
        self.courses: List[Dict[str, Any]] = []
        self.load_courses()
    
    def load_courses(self):
        """从配置文件加载课程列表"""
        try:
            if os.path.exists(self.config_file):
                with open(self.config_file, 'r', encoding='utf-8') as f:
                    data = json.load(f)
                    self.courses = data.get('courses', [])
                print(f"已加载 {len(self.courses)} 个课程")
        except Exception as e:
            print(f"加载课程配置失败: {e}")
            self.courses = []
    
    def save_courses(self):
        """保存课程列表到配置文件"""
        try:
            data = {
                'courses': self.courses,
                'last_modified': datetime.now().isoformat()
            }
            with open(self.config_file, 'w', encoding='utf-8') as f:
                json.dump(data, f, ensure_ascii=False, indent=2)
            print(f"已保存 {len(self.courses)} 个课程")
        except Exception as e:
            print(f"保存课程配置失败: {e}")
    
    def create_course(self, name: str, description: str = "") -> Dict[str, Any]:
        """创建新课程"""
        course = {
            'id': self._generate_course_id(),
            'name': name,
            'description': description,
            'actions': [],  # 动作列表
            'created_at': datetime.now().isoformat(),
            'modified_at': datetime.now().isoformat()
        }
        self.courses.append(course)
        self.save_courses()
        return course
    
    def _generate_course_id(self) -> str:
        """生成唯一的课程ID"""
        timestamp = datetime.now().strftime("%Y%m%d%H%M%S")
        return f"course_{timestamp}_{len(self.courses)}"
    
    def delete_course(self, course_id: str) -> bool:
        """删除课程"""
        original_count = len(self.courses)
        self.courses = [c for c in self.courses if c['id'] != course_id]
        if len(self.courses) < original_count:
            self.save_courses()
            return True
        return False
    
    def add_action_to_course(self, course_id: str, action: Dict[str, Any]) -> bool:
        """向课程添加动作"""
        for course in self.courses:
            if course['id'] == course_id:
                course['actions'].append(action)
                course['modified_at'] = datetime.now().isoformat()
                self.save_courses()
                return True
        return False
    
    def remove_action_from_course(self, course_id: str, action_index: int) -> bool:
        """从课程中删除动作"""
        for course in self.courses:
            if course['id'] == course_id:
                if 0 <= action_index < len(course['actions']):
                    course['actions'].pop(action_index)
                    course['modified_at'] = datetime.now().isoformat()
                    self.save_courses()
                    return True
        return False
    
    def reorder_actions(self, course_id: str, new_order: List[int]) -> bool:
        """重新排序课程中的动作"""
        for course in self.courses:
            if course['id'] == course_id:
                actions = course['actions']
                if len(new_order) == len(actions):
                    reordered = [actions[i] for i in new_order if 0 <= i < len(actions)]
                    course['actions'] = reordered
                    course['modified_at'] = datetime.now().isoformat()
                    self.save_courses()
                    return True
        return False
    
    def get_course(self, course_id: str) -> Optional[Dict[str, Any]]:
        """获取指定课程"""
        for course in self.courses:
            if course['id'] == course_id:
                return course
        return None
    
    def get_all_courses(self) -> List[Dict[str, Any]]:
        """获取所有课程"""
        return self.courses


class ActionRecorder:
    """动作录制器 - 从视频提取关键点序列"""
    
    def __init__(self, output_dir: str = "recorded_actions"):
        self.output_dir = output_dir
        os.makedirs(output_dir, exist_ok=True)
    
    def record_action_from_npy(self, video_name: str, action_name: str,
                               action_folder: str, source_video_path: str = None) -> Optional[Dict[str, Any]]:
        """
        从已提取的NPY文件录制动作关键点序列（推荐方法）

        参数:
            video_name: 视频文件名（不含扩展名）
            action_name: 动作名称
            action_folder: NPY文件所在的动作文件夹名（如 fuwochen, yangwoqizuo）
            source_video_path: 原始教练���频的完整路径（可选）

        返回:
            动作数据字典，包含关键点序列和元数据
        """

        try:
            # 构建NPY文件目录路径
            npy_dir = os.path.join('./utils/video', action_folder)
            
            if not os.path.exists(npy_dir):
                print(f"NPY目录不存在: {npy_dir}")
                return None
            
            # 查找该视频对应的所有NPY文件（格式：视频名_帧号.npy）
            npy_files = []
            for filename in sorted(os.listdir(npy_dir)):
                if filename.startswith(video_name + '_') and filename.endswith('.npy'):
                    npy_files.append(os.path.join(npy_dir, filename))
            
            if not npy_files:
                print(f"未找到视频 '{video_name}' 的NPY文件")
                return None
            
            print(f"开始从NPY文件录制动作: {action_name}")
            print(f"找到 {len(npy_files)} 个NPY文件")
            
            # 加载所有NPY文件的关键点数据
            keypoints_sequence = []
            for npy_file in npy_files:
                try:
                    landmarks = np.load(npy_file)  # 加载33x3的关键点数组
                    # 将33x3数组展平为99个值（33点×3坐标）
                    landmarks_flat = landmarks.flatten().tolist()
                    keypoints_sequence.append(landmarks_flat)
                except Exception as e:
                    print(f"加载NPY文件失败: {npy_file}, 错误: {e}")
                    continue
            
            if not keypoints_sequence:
                print("未成功加载任何NPY文件")
                return None
            
            # 假设30fps（如果没有视频信息）
            fps = 30.0
            
            # 生成动作ID
            action_id = f"{action_name}_{datetime.now().strftime('%Y%m%d%H%M%S')}"
            
            # 保存关键点数据为JSON（轻量化格式）
            json_path = os.path.join(self.output_dir, f"{action_id}.json")

            # 同时保存为NPY格式（供Python快速加载和3D预览）
            npy_path = os.path.join(self.output_dir, f"{action_id}.npy")
            np.save(npy_path, np.array(keypoints_sequence))

            action_data = {
                'id': action_id,
                'name': action_name,
                'fps': fps,
                'total_frames': len(keypoints_sequence),
                'duration_seconds': len(keypoints_sequence) / fps,
                'keypoints_sequence': keypoints_sequence,  # 33点×3坐标×N帧
                'recorded_at': datetime.now().isoformat(),
                'source_npy_folder': action_folder,
                'source_video_name': video_name,
                'npy_data_path': os.path.abspath(npy_path),  # 添加NPY文件路径用于3D预览
                'source_video_path': source_video_path if source_video_path else ''  # 原始教练视频路径
            }

            with open(json_path, 'w', encoding='utf-8') as f:
                json.dump(action_data, f)
            
            # 计算文件大小
            json_size_kb = os.path.getsize(json_path) / 1024
            npy_size_kb = os.path.getsize(npy_path) / 1024
            
            print(f"✓ 动作录制完成（从NPY）:")
            print(f"  - 关键点帧数: {len(keypoints_sequence)}")
            print(f"  - 时长: {action_data['duration_seconds']:.2f}秒")
            print(f"  - JSON大小: {json_size_kb:.2f}KB")
            print(f"  - NPY大小: {npy_size_kb:.2f}KB")
            
            return action_data
            
        except Exception as e:
            print(f"从NPY录制动作失败: {e}")
            import traceback
            traceback.print_exc()
            return None
    
    def record_action_from_video(self, video_path: str, action_name: str,
                                 max_frames: int = 300) -> Optional[Dict[str, Any]]:
        """
        从视频录制动作关键点序列（备用方法，推荐使用record_action_from_npy）
        
        参数:
            video_path: 视频文件路径
            action_name: 动作名称
            max_frames: 最大帧数（默认300帧≈10秒@30fps）
        
        返回:
            动作数据字典，包含关键点序列和元数据
        """
        try:
            import cv2
            import mediapipe as mp
            
            mp_pose = mp.solutions.pose
            pose_detector = mp_pose.Pose(
                static_image_mode=False,
                model_complexity=1,
                min_detection_confidence=0.5,
                min_tracking_confidence=0.5
            )
            
            cap = cv2.VideoCapture(video_path)
            if not cap.isOpened():
                print(f"无法打开视频: {video_path}")
                return None
            
            fps = cap.get(cv2.CAP_PROP_FPS)
            total_frames = int(cap.get(cv2.CAP_PROP_FRAME_COUNT))
            
            # 关键点序列（每帧33个关键点×3坐标）
            keypoints_sequence = []
            frame_count = 0
            
            print(f"开始录制动作: {action_name}")
            print(f"视频信息: {total_frames}帧, {fps}fps")
            
            while cap.isOpened() and frame_count < max_frames:
                ret, frame = cap.read()
                if not ret:
                    break
                
                # 转换为RGB
                rgb_frame = cv2.cvtColor(frame, cv2.COLOR_BGR2RGB)
                
                # MediaPipe检测
                results = pose_detector.process(rgb_frame)
                
                if results.pose_landmarks:
                    # 提取关键点坐标（33个点×3坐标=99个值）
                    landmarks = []
                    for landmark in results.pose_landmarks.landmark:
                        landmarks.extend([landmark.x, landmark.y, landmark.z])
                    keypoints_sequence.append(landmarks)
                    frame_count += 1
                    
                    # 每10帧显示进度
                    if frame_count % 10 == 0:
                        print(f"  已录制: {frame_count}帧")
            
            cap.release()
            pose_detector.close()
            
            if not keypoints_sequence:
                print("未检测到任何有效的姿态数据")
                return None
            
            # 生成动作ID
            action_id = f"{action_name}_{datetime.now().strftime('%Y%m%d%H%M%S')}"
            
            # 保存关键点数据为JSON（轻量化格式）
            json_path = os.path.join(self.output_dir, f"{action_id}.json")
            action_data = {
                'id': action_id,
                'name': action_name,
                'fps': fps,
                'total_frames': len(keypoints_sequence),
                'duration_seconds': len(keypoints_sequence) / fps,
                'keypoints_sequence': keypoints_sequence,  # 33点×3坐标×N帧
                'recorded_at': datetime.now().isoformat(),
                'source_video': os.path.basename(video_path)
            }
            
            with open(json_path, 'w', encoding='utf-8') as f:
                json.dump(action_data, f)
            
            # 同时保存为NPY格式（供Python快速加载）
            npy_path = os.path.join(self.output_dir, f"{action_id}.npy")
            np.save(npy_path, np.array(keypoints_sequence))
            
            # 计算文件大小
            json_size_kb = os.path.getsize(json_path) / 1024
            npy_size_kb = os.path.getsize(npy_path) / 1024
            
            print(f"✓ 动作录制完成:")
            print(f"  - 关键点帧数: {len(keypoints_sequence)}")
            print(f"  - 时长: {action_data['duration_seconds']:.2f}秒")
            print(f"  - JSON大小: {json_size_kb:.2f}KB")
            print(f"  - NPY大小: {npy_size_kb:.2f}KB")
            
            return action_data
            
        except Exception as e:
            print(f"录制动作失败: {e}")
            import traceback
            traceback.print_exc()
            return None
    
    def load_action(self, action_id: str) -> Optional[Dict[str, Any]]:
        """加载已录制的动作数据"""
        json_path = os.path.join(self.output_dir, f"{action_id}.json")
        if os.path.exists(json_path):
            with open(json_path, 'r', encoding='utf-8') as f:
                return json.load(f)
        return None


class CourseExporter:
    """课程导出器 - 为Unity/安卓端优化打包"""
    
    # MediaPipe 33个关键点到Unity Humanoid骨骼的映射
    UNITY_BONE_MAPPING = {
        'Hips': 23,  # 或24（左右髋部中点）
        'Spine': 11,  # 或12（左右肩部中点）
        'Chest': 11,
        'Neck': 0,
        'Head': 0,
        'LeftShoulder': 11,
        'LeftUpperArm': 11,
        'LeftLowerArm': 13,
        'LeftHand': 15,
        'RightShoulder': 12,
        'RightUpperArm': 12,
        'RightLowerArm': 14,
        'RightHand': 16,
        'LeftUpperLeg': 23,
        'LeftLowerLeg': 25,
        'LeftFoot': 27,
        'RightUpperLeg': 24,
        'RightLowerLeg': 26,
        'RightFoot': 28
    }
    
    @staticmethod
    def export_training_plan(course: Dict[str, Any], output_dir: str = "course_plan_export",
                             include_model: bool = False, model_weights_path: str = None,
                             progress_callback=None) -> str:
        """Export an ordered mobile course plan with coach videos and training targets."""
        def log(message: str):
            print(message)
            if progress_callback:
                progress_callback(message)

        try:
            import shutil

            course_id = course['id']
            export_path = os.path.join(output_dir, f"{course_id}_plan")
            os.makedirs(export_path, exist_ok=True)
            os.makedirs(os.path.join(export_path, "coach_videos"), exist_ok=True)

            log(f"开始导出课程计划: {course.get('name', '')}")

            for src_name in ('angle_settings.json', 'action_mapping.json', 'sports_config.json'):
                if os.path.exists(src_name):
                    shutil.copy2(src_name, os.path.join(export_path, src_name))
                    log(f"  已复制 {src_name}")

            if include_model and model_weights_path and os.path.exists(model_weights_path):
                try:
                    from tools.export_mobile_package import export_mobile_package
                    temp_model_dir = Path(export_path) / 'temp_model'
                    export_mobile_package(
                        weights_path=Path(model_weights_path),
                        output_dir=temp_model_dir,
                        angle_settings_path=Path('angle_settings.json'),
                        action_mapping_path=Path('action_mapping.json'),
                    )
                    if (temp_model_dir / 'lstm_model.onnx').exists():
                        shutil.copy2(temp_model_dir / 'lstm_model.onnx', os.path.join(export_path, 'lstm_model.onnx'))
                    shutil.rmtree(temp_model_dir, ignore_errors=True)
                    log("  已导出 lstm_model.onnx")
                except Exception as exc:
                    log(f"  模型导出失败: {exc}")

            manifest = {
                'course_id': course['id'],
                'course_name': course.get('name', ''),
                'description': course.get('description', ''),
                'export_format': 'ordered_training_plan',
                'format_version': '3.0',
                'exported_at': datetime.now().isoformat(),
                'total_actions': len(course.get('actions', [])),
                'actions': [],
            }

            for idx, action in enumerate(course.get('actions', [])):
                action_id = action.get('id') or f"course_action_{idx}"
                source_video = action.get('coach_video_path', '')
                coach_video_file = None
                if source_video and os.path.exists(source_video):
                    ext = os.path.splitext(source_video)[1] or '.mp4'
                    coach_video_file = f"{idx + 1:02d}_{action_id}_coach{ext}"
                    shutil.copy2(source_video, os.path.join(export_path, "coach_videos", coach_video_file))

                manifest['actions'].append({
                    'order': idx + 1,
                    'id': action_id,
                    'action_name': action.get('action_name') or action.get('name'),
                    'name': action.get('name') or action.get('action_name'),
                    'target_count': int(action.get('target_count', 20) or 20),
                    'sets': int(action.get('sets', 1) or 1),
                    'rest_seconds': int(action.get('rest_seconds', 0) or 0),
                    'note': action.get('note', ''),
                    'intro_prompt': action.get('intro_prompt', ''),
                    'keypoint_prompt': action.get('keypoint_prompt', ''),
                    'safety_prompt': action.get('safety_prompt', ''),
                    'rest_prompt': action.get('rest_prompt', ''),
                    'finish_prompt': action.get('finish_prompt', ''),
                    'coach_video_file': f"coach_videos/{coach_video_file}" if coach_video_file else None,
                    'has_coach_video': coach_video_file is not None,
                })

            with open(os.path.join(export_path, "course_manifest.json"), 'w', encoding='utf-8') as f:
                json.dump(manifest, f, ensure_ascii=False, indent=2)

            readme = f"""# 移动端课程计划包

课程名称: {course.get('name', '')}
动作数量: {len(course.get('actions', []))}

移动端读取 course_manifest.json 后，按 actions 中的 order 顺序执行训练。
每个动作通过 action_name 关联 action_mapping.json 与 angle_settings.json。
coach_video_file 是学生跟练用的带教视频。
"""
            with open(os.path.join(export_path, "README.md"), 'w', encoding='utf-8') as f:
                f.write(readme)

            log(f"课程计划已导出到: {export_path}")
            return export_path
        except Exception as e:
            log(f"课程计划导出失败: {e}")
            import traceback
            traceback.print_exc()
            return ""

    @staticmethod
    def export_for_android(course: Dict[str, Any], output_dir: str = "android_export") -> str:
        """
        导出课程为Unity/安卓端优化格式
        
        包含:
        1. course_manifest.json - 课程清单（轻量级）
        2. actions/*.json - 每个动作的关键点数据（Unity兼容格式）
        3. unity_config.json - Unity集成配置（骨骼映射等）
        
        返回导出目录路径
        """
        try:
            # 创建导出目录
            course_id = course['id']
            export_path = os.path.join(output_dir, course_id)
            os.makedirs(export_path, exist_ok=True)
            os.makedirs(os.path.join(export_path, "actions"), exist_ok=True)
            
            # 创建Unity集成配置
            unity_config = {
                'format_version': '2.0',
                'target_platform': 'Unity',
                'coordinate_system': 'MediaPipe',
                'keypoint_count': 33,
                'keypoint_format': '[x, y, z] * 33 per frame',
                
                # MediaPipe 33个关键点列表
                'keypoint_names': [
                    'nose', 'left_eye_inner', 'left_eye', 'left_eye_outer',
                    'right_eye_inner', 'right_eye', 'right_eye_outer',
                    'left_ear', 'right_ear', 'mouth_left', 'mouth_right',
                    'left_shoulder', 'right_shoulder', 'left_elbow', 'right_elbow',
                    'left_wrist', 'right_wrist', 'left_pinky', 'right_pinky',
                    'left_index', 'right_index', 'left_thumb', 'right_thumb',
                    'left_hip', 'right_hip', 'left_knee', 'right_knee',
                    'left_ankle', 'right_ankle', 'left_heel', 'right_heel',
                    'left_foot_index', 'right_foot_index'
                ],
                
                # Unity Humanoid骨骼映射（建议）
                'unity_bone_mapping': CourseExporter.UNITY_BONE_MAPPING,
                
                # 坐标系说明
                'coordinate_notes': {
                    'x': '0.0-1.0, normalized screen space, left to right',
                    'y': '0.0-1.0, normalized screen space, top to bottom (需要在Unity中反转为bottom to top)',
                    'z': 'depth value relative to camera, smaller = closer'
                },
                
                # Unity集成建议
                'unity_integration_guide': {
                    'playback_mode': 'loop',  # 建议循环播放教练动作
                    'interpolation': 'linear',  # 建议使用线性插值
                    'coordinate_transform': {
                        'y_axis': 'invert',  # Y轴需要反转
                        'scale': 'multiply by screen size or avatar height'
                    },
                    'real_time_comparison': {
                        'student_avatar': 'driven by real-time MediaPipe',
                        'coach_avatar': 'driven by pre-recorded keypoints',
                        'sync_method': 'time-based or action-based'
                    }
                }
            }
            
            unity_config_file = os.path.join(export_path, "unity_config.json")
            with open(unity_config_file, 'w', encoding='utf-8') as f:
                json.dump(unity_config, f, ensure_ascii=False, indent=2)
            
            # 创建课程清单（不包含完整关键点数据，只有引用）
            manifest = {
                'course_id': course['id'],
                'course_name': course['name'],
                'description': course.get('description', ''),
                'total_actions': len(course['actions']),
                'actions': [],
                'exported_at': datetime.now().isoformat(),
                'format_version': '2.0',
                'unity_compatible': True
            }
            
            # 处理每个动作
            for idx, action in enumerate(course['actions']):
                action_id = action.get('id', f"action_{idx}")
                action_name = action.get('name', f"动作{idx+1}")
                
                # 简化的动作引用（用于清单）
                action_ref = {
                    'index': idx,
                    'id': action_id,
                    'name': action_name,
                    'duration': action.get('duration_seconds', 0),
                    'frames': action.get('total_frames', 0),
                    'data_file': f"actions/{action_id}.json"
                }
                manifest['actions'].append(action_ref)
                
                # 保存完整的动作数据（关键点序列）
                action_file = os.path.join(export_path, "actions", f"{action_id}.json")
                with open(action_file, 'w', encoding='utf-8') as f:
                    json.dump(action, f)
            
            # 保存课程清单
            manifest_file = os.path.join(export_path, "course_manifest.json")
            with open(manifest_file, 'w', encoding='utf-8') as f:
                json.dump(manifest, f, ensure_ascii=False, indent=2)
            
            # 计算总大小
            total_size = sum(
                os.path.getsize(os.path.join(dirpath, filename))
                for dirpath, dirnames, filenames in os.walk(export_path)
                for filename in filenames
            )
            
            print(f"✓ 课程已导出到: {export_path}")
            print(f"  - 动作数量: {len(course['actions'])}")
            print(f"  - 总大小: {total_size / 1024:.2f}KB")
            print(f"  - Unity配置: unity_config.json (包含骨骼映射)")
            print(f"  - 提示: 在Unity中使用Humanoid模型导入数据")
            
            return export_path
            
        except Exception as e:
            print(f"导出课程失败: {e}")
            import traceback
            traceback.print_exc()
    
    @staticmethod
    def export_with_prerendered_video(course: Dict[str, Any], output_dir: str = "video_export",
                                      video_size: tuple = (720, 1280), fps: int = 30,
                                      bg_color: tuple = (255, 255, 255)) -> str:
        """
        导出预渲染视频格式（节省手机性能）
        
        为每个动作生成骨架动画视频，手机端只需播放视频即可
        
        参数:
            course: 课程数据
            output_dir: 输出目录
            video_size: 视频尺寸 (宽, 高)
            fps: 帧率
            bg_color: 背景颜色 (B, G, R)
        
        返回:
            导出目录路径
        """
        try:
            import cv2
            import numpy as np
            
            # 创建导出目录
            course_id = course['id']
            export_path = os.path.join(output_dir, f"{course_id}_video")
            os.makedirs(export_path, exist_ok=True)
            os.makedirs(os.path.join(export_path, "videos"), exist_ok=True)
            
            # MediaPipe骨架连接关系
            POSE_CONNECTIONS = [
                # 躯干
                (11, 12), (11, 23), (12, 24), (23, 24),
                # 左臂
                (11, 13), (13, 15), (15, 17), (15, 19), (15, 21),
                # 右臂
                (12, 14), (14, 16), (16, 18), (16, 20), (16, 22),
                # 左腿
                (23, 25), (25, 27), (27, 29), (27, 31),
                # 右腿
                (24, 26), (26, 28), (28, 30), (28, 32),
                # 头部
                (0, 1), (1, 2), (2, 3), (3, 7),
                (0, 4), (4, 5), (5, 6), (6, 8),
                (9, 10)
            ]
            
            manifest = {
                'course_id': course['id'],
                'course_name': course['name'],
                'description': course.get('description', ''),
                'total_actions': len(course['actions']),
                'export_format': 'pre-rendered_video',
                'video_config': {
                    'size': video_size,
                    'fps': fps,
                    'format': 'mp4',
                    'codec': 'mp4v'
                },
                'actions': [],
                'exported_at': datetime.now().isoformat(),
                'format_version': '2.0'
            }
            
            total_size = 0
            
            for action in course['actions']:
                print(f"正在渲染动作视频: {action['name']}...")
                
                action_id = action['id']
                video_filename = f"{action_id}.mp4"
                video_path = os.path.join(export_path, "videos", video_filename)
                
                # 创建视频写入器
                fourcc = cv2.VideoWriter_fourcc(*'mp4v')
                out = cv2.VideoWriter(video_path, fourcc, fps, video_size)
                
                keypoints_sequence = action['keypoints_sequence']
                frame_count = len(keypoints_sequence)
                
                # 逐帧渲染骨架
                for frame_idx, frame_keypoints in enumerate(keypoints_sequence):
                    # 创建空白帧
                    frame = np.full((video_size[1], video_size[0], 3), bg_color, dtype=np.uint8)
                    
                    # 将归一化坐标转换为像素坐标
                    landmarks = []
                    for i in range(0, len(frame_keypoints), 3):
                        x = int(frame_keypoints[i] * video_size[0])
                        y = int(frame_keypoints[i+1] * video_size[1])
                        landmarks.append((x, y))
                    
                    # 绘制骨架连接线
                    for connection in POSE_CONNECTIONS:
                        start_idx, end_idx = connection
                        if start_idx < len(landmarks) and end_idx < len(landmarks):
                            start_point = landmarks[start_idx]
                            end_point = landmarks[end_idx]
                            cv2.line(frame, start_point, end_point, (0, 255, 0), 3)
                    
                    # 绘制关键点
                    for point in landmarks:
                        cv2.circle(frame, point, 5, (0, 0, 255), -1)
                    
                    # 添加帧信息
                    cv2.putText(frame, f"Frame: {frame_idx+1}/{frame_count}", 
                               (10, 30), cv2.FONT_HERSHEY_SIMPLEX, 0.7, (0, 0, 0), 2)
                    cv2.putText(frame, action['name'], 
                               (10, 60), cv2.FONT_HERSHEY_SIMPLEX, 0.7, (0, 0, 0), 2)
                    
                    out.write(frame)
                    
                    # 显示进度
                    if (frame_idx + 1) % 30 == 0:
                        print(f"  进度: {frame_idx+1}/{frame_count} 帧")
                
                out.release()
                
                # 获取视频文件大小
                video_file_size = os.path.getsize(video_path)
                total_size += video_file_size
                
                # 添加到清单
                manifest['actions'].append({
                    'id': action_id,
                    'name': action['name'],
                    'video_file': f"videos/{video_filename}",
                    'duration_seconds': frame_count / fps,
                    'total_frames': frame_count,
                    'file_size_mb': video_file_size / (1024 * 1024)
                })
                
                print(f"✓ 视频已生成: {video_filename} ({video_file_size / (1024 * 1024):.2f}MB)")
            
            # 保存清单
            manifest_file = os.path.join(export_path, "course_manifest.json")
            with open(manifest_file, 'w', encoding='utf-8') as f:
                json.dump(manifest, f, ensure_ascii=False, indent=2)
            
            # 创建使用说明
            readme_content = f"""# 课程视频包使用说明

## 课程信息
- 课程名称: {course['name']}
- 动作数量: {len(course['actions'])}
- 导出时间: {datetime.now().strftime('%Y-%m-%d %H:%M:%S')}
- 总大小: {total_size / (1024 * 1024):.2f}MB

## 文件结构
- course_manifest.json: 课程清单（包含所有动作信息）
- videos/*.mp4: 预渲染的教练动作视频

## 安卓端集成方式

### 优点
✓ 手机性能开销极低（只需播放视频）
✓ 无需实时渲染骨架
✓ 视频质量稳定
✓ 兼容性好（所有支持MP4的设备）

### 使用方法
1. 将整个文件夹复制到安卓端assets目录
2. 读取course_manifest.json获取动作列表
3. 根据动作ID播放对应的MP4视频
4. 学员人偶仍使用实时MediaPipe捕捉驱动

### 示例代码（Unity C#）
```csharp
// 加载课程清单
string manifestJson = File.ReadAllText("course_manifest.json");
CourseManifest manifest = JsonUtility.FromJson<CourseManifest>(manifestJson);

// 播放指定动作的教练视频
void PlayCoachAction(string actionId) {{
    var action = manifest.actions.Find(a => a.id == actionId);
    videoPlayer.url = Path.Combine(Application.streamingAssetsPath, action.video_file);
    videoPlayer.Play();
    videoPlayer.isLooping = true;  // 循环播放
}}
```

## 性能对比
- 关键点实时渲染: 需要CPU/GPU计算 + 绘制（每帧5-10ms）
- 预渲染视频播放: 硬件加速解码（每帧<1ms）

推荐在中低端手机上使用预渲染视频格式！
"""
            
            readme_file = os.path.join(export_path, "README.md")
            with open(readme_file, 'w', encoding='utf-8') as f:
                f.write(readme_content)
            
            print(f"\n✓ 课程视频包已导出到: {export_path}")
            print(f"  - 动作数量: {len(course['actions'])}")
            print(f"  - 总大小: {total_size / (1024 * 1024):.2f}MB")
            print(f"  - 格式: 预渲染MP4视频（节省手机性能）")
            print(f"  - 说明文档: README.md")
            
            return export_path
            
        except ImportError:
            raise ImportError("视频渲染需要OpenCV库，请安装: pip install opencv-python")
        except Exception as e:
            print(f"视频导出失败: {e}")
            import traceback
            traceback.print_exc()
            return ""
    
    @staticmethod
    def export_combined(course: Dict[str, Any], output_dir: str = "combined_export",
                       video_size: tuple = (720, 1280), fps: int = 30,
                       bg_color: tuple = (255, 255, 255),
                       include_model: bool = False,
                       model_weights_path: str = None,
                       skip_skeleton_video: bool = False,
                       progress_callback=None) -> str:
        """
        导出完整的移动端课程包（整合版��

        包含内容：
        1. 关键点JSON数据（轻量化）
        2. 教练原始视频
        3. 骨架渲染视频（可选）
        4. 角度配置文件
        5. 动作映射文件
        6. ONNX模型（可选）

        参数:
            course: 课程数据
            output_dir: 输出目录
            video_size: 骨架视频尺寸 (宽, 高)
            fps: 帧率
            bg_color: 背景颜色 (B, G, R)
            include_model: 是否包含ONNX模型
            model_weights_path: 模型权重文件路径

        返回:
            导出目录路径
        """
        def log(message: str):
            print(message)
            if progress_callback:
                progress_callback(message)

        try:
            import cv2
            import numpy as np
            
            # 创建导出目录
            course_id = course['id']
            export_path = os.path.join(output_dir, f"{course_id}_combined")
            os.makedirs(export_path, exist_ok=True)
            os.makedirs(os.path.join(export_path, "actions"), exist_ok=True)
            os.makedirs(os.path.join(export_path, "videos"), exist_ok=True)
            os.makedirs(os.path.join(export_path, "coach_videos"), exist_ok=True)  # 原始教练视频目录
            
            log(f"\n=== 开始导出课程（完整移动端包）===")
            log(f"课程名称: {course['name']}")
            log(f"动作数量: {len(course['actions'])}")

            # ========== 复制配置文件 ==========
            log(f"\n[1/6] 正在复制配置文件...")

            # 复制角度配置文件
            angle_settings_src = 'angle_settings.json'
            if os.path.exists(angle_settings_src):
                import shutil
                shutil.copy2(angle_settings_src, os.path.join(export_path, 'angle_settings.json'))
                log(f"  ✓ angle_settings.json")
            else:
                log(f"  ⚠ 未找到 angle_settings.json")

            # 复制动作映射文件
            action_mapping_src = 'action_mapping.json'
            if os.path.exists(action_mapping_src):
                shutil.copy2(action_mapping_src, os.path.join(export_path, 'action_mapping.json'))
                log(f"  ✓ action_mapping.json")
            else:
                log(f"  ⚠ 未找到 action_mapping.json")

            # 如果需要导出ONNX模型
            if include_model and model_weights_path and os.path.exists(model_weights_path):
                try:
                    from tools.export_mobile_package import export_mobile_package
                    from pathlib import Path

                    # 导出ONNX模型到临时目录
                    temp_model_dir = Path(export_path) / 'temp_model'
                    export_mobile_package(
                        weights_path=Path(model_weights_path),
                        output_dir=temp_model_dir,
                        angle_settings_path=Path(angle_settings_src),
                        action_mapping_path=Path(action_mapping_src),
                    )

                    # 复制ONNX模型
                    if (temp_model_dir / 'lstm_model.onnx').exists():
                        shutil.copy2(temp_model_dir / 'lstm_model.onnx', os.path.join(export_path, 'lstm_model.onnx'))
                        log(f"  ✓ lstm_model.onnx")

                    # 清理临时目录
                    shutil.rmtree(temp_model_dir)
                except Exception as e:
                    log(f"  ⚠ ONNX模型导出失败: {e}")
            elif include_model:
                log(f"  ��� 未提供模型权重，跳过ONNX导出")

            
            # MediaPipe骨架连接关系
            POSE_CONNECTIONS = [
                # 躯干
                (11, 12), (11, 23), (12, 24), (23, 24),
                # 左臂
                (11, 13), (13, 15), (15, 17), (15, 19), (15, 21),
                # 右臂
                (12, 14), (14, 16), (16, 18), (16, 20), (16, 22),
                # 左腿
                (23, 25), (25, 27), (27, 29), (27, 31),
                # 右腿
                (24, 26), (26, 28), (28, 30), (28, 32),
                # 头部
                (0, 1), (1, 2), (2, 3), (3, 7),
                (0, 4), (4, 5), (5, 6), (6, 8),
                (9, 10)
            ]
            
            # 创建Unity集成配置
            unity_config = {
                'format_version': '2.0',
                'target_platform': 'Unity',
                'coordinate_system': 'MediaPipe',
                'keypoint_count': 33,
                'keypoint_format': '[x, y, z] * 33 per frame',
                
                # MediaPipe 33个关键点列表
                'keypoint_names': [
                    'nose', 'left_eye_inner', 'left_eye', 'left_eye_outer',
                    'right_eye_inner', 'right_eye', 'right_eye_outer',
                    'left_ear', 'right_ear', 'mouth_left', 'mouth_right',
                    'left_shoulder', 'right_shoulder', 'left_elbow', 'right_elbow',
                    'left_wrist', 'right_wrist', 'left_pinky', 'right_pinky',
                    'left_index', 'right_index', 'left_thumb', 'right_thumb',
                    'left_hip', 'right_hip', 'left_knee', 'right_knee',
                    'left_ankle', 'right_ankle', 'left_heel', 'right_heel',
                    'left_foot_index', 'right_foot_index'
                ],
                
                # Unity Humanoid骨骼映射（建议）
                'unity_bone_mapping': CourseExporter.UNITY_BONE_MAPPING,
                
                # 坐标系说明
                'coordinate_notes': {
                    'x': '0.0-1.0, normalized screen space, left to right',
                    'y': '0.0-1.0, normalized screen space, top to bottom (需要在Unity中反转为bottom to top)',
                    'z': 'depth value relative to camera, smaller = closer'
                },
                
                # Unity集成建议
                'unity_integration_guide': {
                    'playback_mode': 'loop',
                    'interpolation': 'linear',
                    'coordinate_transform': {
                        'y_axis': 'invert',
                        'scale': 'multiply by screen size or avatar height'
                    },
                    'real_time_comparison': {
                        'student_avatar': 'driven by real-time MediaPipe',
                        'coach_avatar': 'driven by pre-recorded keypoints or video',
                        'sync_method': 'time-based or action-based'
                    }
                }
            }
            
            unity_config_file = os.path.join(export_path, "unity_config.json")
            with open(unity_config_file, 'w', encoding='utf-8') as f:
                json.dump(unity_config, f, ensure_ascii=False, indent=2)
            
            # 创建课程清单
            manifest = {
                'course_id': course['id'],
                'course_name': course['name'],
                'description': course.get('description', ''),
                'total_actions': len(course['actions']),
                'export_format': 'combined_json_and_video',
                'video_config': {
                    'size': video_size,
                    'fps': fps,
                    'format': 'mp4',
                    'codec': 'mp4v'
                },
                'actions': [],
                'exported_at': datetime.now().isoformat(),
                'format_version': '2.0',
                'unity_compatible': True
            }
            
            total_json_size = 0
            total_video_size = 0
            total_coach_video_size = 0  # 原始教练视频总大小

            # ========== 处理每个动作 ==========
            log(f"\n[2/6] 正在处理动作数据...")

            for idx, action in enumerate(course['actions']):
                action_id = action.get('id', f"action_{idx}")
                action_name = action.get('name', f"动作{idx+1}")
                
                log(f"\n[{idx+1}/{len(course['actions'])}] 正在处理: {action_name}")

                # 1. 保存轻量化的关键点JSON文件
                log(f"  [2.1/{len(course['actions'])}] 导出关键点数据...")
                action_file = os.path.join(export_path, "actions", f"{action_id}.json")

                # 轻量化处理：只保留必要字段
                lightweight_action = {
                    'id': action.get('id'),
                    'name': action.get('name'),
                    'fps': action.get('fps', 30.0),
                    'total_frames': action.get('total_frames'),
                    'duration_seconds': action.get('duration_seconds'),
                    'keypoints_sequence': action.get('keypoints_sequence'),  # 关键点序列
                }

                with open(action_file, 'w', encoding='utf-8') as f:
                    json.dump(lightweight_action, f)
                json_size = os.path.getsize(action_file)
                total_json_size += json_size
                log(f"    ✓ 关键点JSON: {json_size / 1024:.2f}KB")
                # 2. 渲染骨架视频文件（可选）
                video_filename = f"{action_id}.mp4"
                video_path = os.path.join(export_path, "videos", video_filename)

                keypoints_sequence = action['keypoints_sequence']
                frame_count = len(keypoints_sequence)

                if not skip_skeleton_video:
                    log(f"  [2.2/{len(course['actions'])}] 渲染骨架视频...")

                    # 创建视频写入器
                    fourcc = cv2.VideoWriter_fourcc(*'mp4v')
                    out = cv2.VideoWriter(video_path, fourcc, fps, video_size)

                    # 逐帧渲染骨架
                    for frame_idx, frame_keypoints in enumerate(keypoints_sequence):
                        # 创建空白帧
                        frame = np.full((video_size[1], video_size[0], 3), bg_color, dtype=np.uint8)

                        # 将归一化坐标转换为像素坐标
                        landmarks = []
                        for i in range(0, len(frame_keypoints), 3):
                            x = int(frame_keypoints[i] * video_size[0])
                            y = int(frame_keypoints[i+1] * video_size[1])
                            landmarks.append((x, y))

                        # 绘制骨架连接线
                        for connection in POSE_CONNECTIONS:
                            start_idx, end_idx = connection
                            if start_idx < len(landmarks) and end_idx < len(landmarks):
                                start_point = landmarks[start_idx]
                                end_point = landmarks[end_idx]
                                cv2.line(frame, start_point, end_point, (0, 255, 0), 3)

                        # 绘制关键点
                        for point in landmarks:
                            cv2.circle(frame, point, 5, (0, 0, 255), -1)

                        # 添加帧信息
                        cv2.putText(frame, f"Frame: {frame_idx+1}/{frame_count}",
                                   (10, 30), cv2.FONT_HERSHEY_SIMPLEX, 0.7, (0, 0, 0), 2)
                        cv2.putText(frame, action_name,
                                   (10, 60), cv2.FONT_HERSHEY_SIMPLEX, 0.7, (0, 0, 0), 2)

                        out.write(frame)

                    out.release()

                    # 获取骨架视频文件大小
                    video_file_size = os.path.getsize(video_path)
                    total_video_size += video_file_size
                    log(f"    ✓ 骨架视频: {video_file_size / (1024 * 1024):.2f}MB")
                else:
                    log(f"  [2.2/{len(course['actions'])}] 跳过骨架视频渲染（节省内存）")
                    video_file_size = 0

                # 3. 复制原始教练视频（如果存在）
                log(f"  [2.3/{len(course['actions'])}] 复制教练视频...")
                coach_video_filename = None
                coach_video_size = 0
                source_video_path = action.get('source_video_path', '')

                if source_video_path and os.path.exists(source_video_path):
                    try:
                        import shutil
                        # 获取视频扩展名，保持原始格式
                        video_ext = os.path.splitext(source_video_path)[1]
                        coach_video_filename = f"{action_id}_coach{video_ext}"
                        coach_video_path = os.path.join(export_path, "coach_videos", coach_video_filename)

                        # 获取源文件大小并提示进度
                        source_size = os.path.getsize(source_video_path)
                        log(f"    正在复制教练视频 ({source_size / (1024 * 1024):.2f}MB)...")

                        # 复制原始视频
                        shutil.copy2(source_video_path, coach_video_path)
                        coach_video_size = os.path.getsize(coach_video_path)
                        total_coach_video_size += coach_video_size
                        log(f"    ✓ 教练视频复制完成: {coach_video_size / (1024 * 1024):.2f}MB")
                    except Exception as e:
                        log(f"    ⚠ 复制教练视频失败: {e}")
                        coach_video_filename = None
                else:
                    log(f"    ⓘ 未关联教练视频")

                # 添加到清单
                action_manifest = {
                    'index': idx,
                    'id': action_id,
                    'name': action_name,
                    'duration_seconds': action.get('duration_seconds', frame_count / fps),
                    'total_frames': frame_count,
                    'json_file': f"actions/{action_id}.json",
                    'json_size_kb': json_size / 1024,
                    'skeleton_video_file': f"videos/{video_filename}",
                    'skeleton_video_size_mb': video_file_size / (1024 * 1024)
                }

                # 添加教练视频��息（如果存在）
                if coach_video_filename:
                    action_manifest['coach_video_file'] = f"coach_videos/{coach_video_filename}"
                    action_manifest['coach_video_size_mb'] = coach_video_size / (1024 * 1024)
                    action_manifest['has_coach_video'] = True
                else:
                    action_manifest['has_coach_video'] = False

                manifest['actions'].append(action_manifest)
            
            # 保存课程清单
            manifest_file = os.path.join(export_path, "course_manifest.json")
            with open(manifest_file, 'w', encoding='utf-8') as f:
                json.dump(manifest, f, ensure_ascii=False, indent=2)
            
            # 创建使用说明
            readme_content = f"""# 移动端课程包使用说明（完整版）

## 📦 包内容
本包是为移动端（Android/iOS）应用准备的完整课程数据包，包含以下内容：

### 核心数据文件
1. **course_manifest.json** - 课程清单（动作列表、文件索引）
2. **angle_settings.json** - 各动作的角度阈值配置
3. **action_mapping.json** - 动作类型映射表
4. **unity_config.json** - Unity集成配置（骨骼映射）
5. **lstm_model.onnx** - LSTM识别模型（可选，如果包含）

### 动作数据
6. **actions/*.json** - 关键点JSON数据（轻量化，仅必要字段）
7. **videos/*.mp4** - 骨架渲染视频（备用）
8. **coach_videos/*.mp4** - 教练真人示范视频（推荐使用）

## 📊 课程信息
- 课程名称: {course['name']}
- 动作数量: {len(course['actions'])}
- 导出时间: {datetime.now().strftime('%Y-%m-%d %H:%M:%S')}
- 关键点数据: {total_json_size / 1024:.2f}KB
- 骨架视频: {total_video_size / (1024 * 1024):.2f}MB
- 教练视频: {total_coach_video_size / (1024 * 1024):.2f}MB
- **总大小: {(total_json_size + total_video_size + total_coach_video_size) / (1024 * 1024):.2f}MB**

## 📁 文件结构
```
{os.path.basename(export_path)}/
├── course_manifest.json       # 课程清单
├── angle_settings.json         # 角度阈值配置
├── action_mapping.json         # 动作映射表
├── unity_config.json           # Unity配置
├── lstm_model.onnx            # LSTM模型（可选）
├── actions/                    # 关键点数据（轻量）
│   ├── action_xxx.json
│   └── ...
├── videos/                     # 骨架视频（备用）
│   ├── action_xxx.mp4
│   └── ...
├── coach_videos/              # 教练视频（推荐）⭐
│   ├── action_xxx_coach.mp4
│   └── ...
└── README.md
```

## 🚀 使用方案

### 推荐方案：教练视频 + 实时对比
```kotlin
// Android示例
fun playCoachAction(actionId: String) {{
    val manifest = loadCourseManifest()
    val action = manifest.actions.find {{ it.id == actionId }}

    if (action.hasCoachVideo) {{
        // 1. 播放教练真人视频
        videoPlayer.setDataSource("coach_videos/${{action.coachVideoFile}}")
        videoPlayer.start()

        // 2. 加载关键点数据用于实时对比
        val keypoints = loadActionKeypoints("actions/${{action.jsonFile}}")
        startRealtimeComparison(keypoints)
    }}
}}
```

### angle_settings.json 使用说明
此文件包含每个动作的角度阈值配置，用于动作识别和计数：
```json
{{
  "俯卧撑": {{
    "max_angle": 160,        // 手臂伸直最大角度
    "min_angle": 60,         // 手臂弯曲最小角度
    "joint_points": [        // 计算角度的关节点
      "LEFT_SHOULDER",
      "LEFT_ELBOW",
      "LEFT_WRIST"
    ]
  }}
}}
```

### action_mapping.json 使用说明
动作类型索引映射，用于LSTM模型识别：
```json
{{
  "action_mapping": [
    {{"index": 0, "chinese_name": "俯卧撑", "folder_name": "fuwochen"}},
    {{"index": 1, "chinese_name": "深蹲", "folder_name": "shendunsquat"}}
  ]
}}
```

## 📱 移动端集成步骤

### 1. 复制文件到应用
```bash
# Android
cp -r course_xxx_combined/* app/src/main/assets/courses/

# iOS
# 将文件夹拖入 Xcode 项目
```

### 2. 加载课程数据
```kotlin
// 加载课程清单
val manifest = assets.open("courses/course_manifest.json")
    .bufferedReader().use {{ it.readText() }}
val course = Json.decodeFromString<CourseManifest>(manifest)

// 加载角度配置
val angleSettings = assets.open("courses/angle_settings.json")
    .bufferedReader().use {{ it.readText() }}
```

### 3. 播放教练视频
```kotlin
val videoUri = Uri.parse("android.resource://${{packageName}}/courses/coach_videos/${{filename}}")
videoView.setVideoURI(videoUri)
videoView.start()
```

### 4. 实时动作对比
```kotlin
// 加载标准动作关键点
val actionData = loadActionKeypoints(action.jsonFile)

// MediaPipe 实时检测
val poseDetector = PoseDetector.createFromOptions(context, options)
poseDetector.process(inputImage)
    .addOnSuccessListener {{ results ->
        // 与标准动作比对
        val similarity = compareKeypoints(results, actionData)
        showFeedback(similarity)
    }}
```

## ⚙️ 配置文件详解

### course_manifest.json
记录所有动作的元数据：
- `has_coach_video`: 是否有教练视频
- `coach_video_file`: 教练视频路径
- `skeleton_video_file`: 骨架视频路径
- `json_file`: 关键点JSON路径
- `total_frames`: 总帧数
- `duration_seconds`: 时长

### 关键点JSON格式
```json
{{
  "id": "action_xxx",
  "name": "俯卧撑",
  "fps": 30.0,
  "total_frames": 611,
  "duration_seconds": 20.37,
  "keypoints_sequence": [
    [x1, y1, z1, x2, y2, z2, ..., x33, y33, z33],  // 第1帧33个关键点
    [x1, y1, z1, x2, y2, z2, ..., x33, y33, z33],  // 第2帧
    ...
  ]
}}
```

## 🎯 注意事项
1. 关键点坐标已归一化（0.0-1.0），使用时需乘以屏幕尺寸
2. Y轴坐标在Unity/OpenGL中需要反转
3. 优先使用教练视频，如`has_coach_video: false`则降级使用骨架视频
4. LSTM模型为可选项，纯角度计数模式不需要模型

## 💡 性能优化建议
- **低端设备**：使用教练视频，关闭实时渲染
- **中端设备**：教练视频 + 简单对比
- **高端设备**：教练视频 + 实时骨架叠加显示

## 🔧 技术支持
如有问题，请检查：
1. 文件路径是否正确（Android区分大小写）
2. angle_settings.json 中是否有对应动作的配置
3. 教练视频编码格式是否兼容（推荐H.264）
"""

            readme_file = os.path.join(export_path, "README.md")
            with open(readme_file, 'w', encoding='utf-8') as f:
                f.write(readme_content)

            # 输出总结
            log(f"\n{'='*70}")
            log(f"✅ 移动端课程包导出完成！")
            log(f"{'='*70}")
            log(f"导出路径: {export_path}")
            log(f"")
            log(f"📊 数据统计:")
            log(f"  • 动作数量: {len(course['actions'])}")
            log(f"  • 关键点数据: {total_json_size / 1024:.2f}KB")
            if not skip_skeleton_video:
                log(f"  \u2022 \u9aa8\u67b6\u89c6\u9891: {total_video_size / (1024 * 1024):.2f}MB")
            else:
                log("  \u24d8 \u9aa8\u67b6\u89c6\u9891: \u5df2\u8df3\u8fc7\u6e32\u67d3（\u4f7f\u7528\u6559\u7ec3\u89c6\u9891）")
            log(f"  • 教练视频: {total_coach_video_size / (1024 * 1024):.2f}MB")
            log(f"  • 总大小: {(total_json_size + total_video_size + total_coach_video_size) / (1024 * 1024):.2f}MB")
            log(f"")
            log(f"📁 包含文件:")
            log(f"  ✓ course_manifest.json (课程清单)")
            log(f"  ✓ angle_settings.json (角度配置)")
            log(f"  ✓ action_mapping.json (动作映射)")
            log(f"  ✓ unity_config.json (Unity配置)")
            if include_model and os.path.exists(os.path.join(export_path, 'lstm_model.onnx')):
                log(f"  ✓ lstm_model.onnx (LSTM模型)")
            log(f"  ✓ actions/*.json ({len(course['actions'])}个关键点文件)")
            if not skip_skeleton_video:
                log(f"  \u2713 videos/*.mp4 ({len(course['actions'])}\u4e2a\u9aa8\u67b6\u89c6\u9891)")
            else:
                log("  \u24d8 videos/*.mp4 (\u9aa8\u67b6\u89c6\u9891\u5df2\u8df3\u8fc7)")
            log(f"  ✓ README.md (使用说明)")
            log(f"{'='*70}")
            log(f"")
            log(f"💡 提示: 查看 README.md 了解如何在移动端使用此包")
            log(f"")

            return export_path
            
        except ImportError:
            raise ImportError("视频渲染需要OpenCV库，请安装: pip install opencv-python")
        except Exception as e:
            log(f"导出失败: {e}")
            import traceback
            traceback.print_exc()
            return ""
