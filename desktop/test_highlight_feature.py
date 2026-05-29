"""
测试关节点高亮功能
"""
import json
from utils.skeleton_loader import get_landmark_indices_from_names, POSE_LANDMARK_NAMES

print("=" * 50)
print("测试关节点高亮功能")
print("=" * 50)

# 1. 测试关节点名称映射
print("\n【测试1】关节点名称到索引的映射:")
print(f"总共有 {len(POSE_LANDMARK_NAMES)} 个关节点")
print("\n示例映射:")
for name, idx in list(POSE_LANDMARK_NAMES.items())[:5]:
    print(f"  {name:20s} -> {idx}")

# 2. 测试动作配置中的关节点转换
print("\n【测试2】读取动作配置并转换关节点:")
try:
    with open('angle_settings.json', 'r', encoding='utf-8') as f:
        angle_settings = json.load(f)

    for action_name, settings in list(angle_settings.items())[:5]:
        joint_points = settings.get('joint_points', [])
        if joint_points:
            indices = get_landmark_indices_from_names(joint_points)
            print(f"\n  动作: {action_name}")
            print(f"    配置的关节点: {joint_points}")
            print(f"    转换后的索引: {indices}")
except Exception as e:
    print(f"  错误: {e}")

# 3. 测试边界情况
print("\n【测试3】测试边界情况:")
test_cases = [
    ([], "空列表"),
    (["NOSE"], "单个关节点"),
    (["LEFT_SHOULDER", "LEFT_ELBOW", "LEFT_WRIST"], "三个关节点"),
    (["INVALID_JOINT"], "无效的关节点名称"),
    (["left_shoulder", "LEFT_ELBOW"], "混合大小写"),
]

for joint_names, description in test_cases:
    indices = get_landmark_indices_from_names(joint_names)
    print(f"  {description:20s}: {joint_names} -> {indices}")

print("\n" + "=" * 50)
print("测试完成！")
print("=" * 50)
