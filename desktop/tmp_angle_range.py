import cv2
import mediapipe as mp
import numpy as np
from pathlib import Path

video_path = Path(r'mediapipe_ltsm/utils/video/kaihetiao.mp4')
if not video_path.exists():
    print('video not found', video_path)
    raise SystemExit

mp_pose = mp.solutions.pose
pose = mp_pose.Pose()

joint_names = ['RIGHT_ELBOW', 'RIGHT_SHOULDER', 'RIGHT_KNEE']
landmark_indices = [mp_pose.PoseLandmark[name].value for name in joint_names]

def calc_angle(a, b, c):
    a = np.array(a)
    b = np.array(b)
    c = np.array(c)
    radians = np.arctan2(c[1] - b[1], c[0] - b[0]) - np.arctan2(a[1] - b[1], a[0] - b[0])
    angle = abs(radians * 180.0 / np.pi)
    if angle > 180.0:
        angle = 360 - angle
    return angle

cap = cv2.VideoCapture(str(video_path))
angles = []
frame_count = 0
while True:
    ret, frame = cap.read()
    if not ret:
        break
    frame_count += 1
    image_rgb = cv2.cvtColor(frame, cv2.COLOR_BGR2RGB)
    result = pose.process(image_rgb)
    if not result.pose_landmarks:
        continue
    lm = result.pose_landmarks.landmark
    try:
        points = [(lm[idx].x, lm[idx].y) for idx in landmark_indices]
    except IndexError:
        continue
    angles.append(calc_angle(*points))
cap.release()

if angles:
    print('frames:', frame_count, 'valid:', len(angles))
    print('min angle:', min(angles))
    print('max angle:', max(angles))
else:
    print('no angles computed')
