import cv2
import mediapipe as mp
import numpy as np
import os

# 初始化 Mediapipe 人体姿势模型
mp_pose = mp.solutions.pose
pose = mp_pose.Pose()

def extract_joint_coordinates(video_path):
    # 打开视频文件
    cap = cv2.VideoCapture(video_path)
    if not cap.isOpened():
        print(f"无法打开视频文件: {video_path}")
        return

    # 获取视频的总帧数
    total_frames = int(cap.get(cv2.CAP_PROP_FRAME_COUNT))

    # 创建与视频同名的文件夹
    video_name = os.path.splitext(os.path.basename(video_path))[0]
    output_folder = os.path.join(os.path.dirname(video_path), video_name)
    os.makedirs(output_folder, exist_ok=True)

    frame_count = 0
    while cap.isOpened():
        ret, frame = cap.read()
        if not ret:
            break

        # 打印正在处理的帧信息
        print(f'正在处理第{frame_count}帧，一共有{total_frames}帧')

        # 将图像转换为 RGB 格式
        rgb_frame = cv2.cvtColor(frame, cv2.COLOR_BGR2RGB)

        # 进行姿势检测
        results = pose.process(rgb_frame)

        if results.pose_landmarks:
            # 提取关节点的三维坐标
            landmarks = []
            for landmark in results.pose_landmarks.landmark:
                landmarks.append([landmark.x, landmark.y, landmark.z])
            landmarks = np.array(landmarks)

            # 保存关节点坐标到 npy 文件
            output_file = os.path.join(output_folder, f"{frame_count}.npy")
            np.save(output_file, landmarks)

        frame_count += 1

    # 释放资源
    cap.release()
    pose.close()

if __name__ == "__main__":
    video_path = "./VIDEO/yinti.MP4"  # 请替换为实际的视频文件路径
    extract_joint_coordinates(video_path)    
