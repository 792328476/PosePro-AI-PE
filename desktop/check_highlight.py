# -*- coding: utf-8 -*-
"""
诊断关节点高亮问题 - 简化版
"""
import json
import os
import sys

# 设置UTF-8输出
if sys.platform == 'win32':
    import codecs
    sys.stdout = codecs.getwriter('utf-8')(sys.stdout.buffer, 'strict')

from utils.skeleton_loader import get_landmark_indices_from_names

print("=" * 60)
print("关节点高亮功能诊断工具")
print("=" * 60)

# 1. 检查配置文件
print("\n[检查1] angle_settings.json 文件:")
if os.path.exists('angle_settings.json'):
    print("  [OK] 文件存在")
    try:
        with open('angle_settings.json', 'r', encoding='utf-8') as f:
            settings = json.load(f)
        print(f"  [OK] 文件格式正确，包含 {len(settings)} 个动作配置")

        # 检查每个动作的配置
        print("\n[检查2] 动作配置详情:")
        for action_name, config in settings.items():
            joint_points = config.get('joint_points', [])
            if joint_points:
                indices = get_landmark_indices_from_names(joint_points)
                status = "[OK]" if indices else "[ERROR]"
                print(f"\n  {status} 动作: {action_name}")
                print(f"     配置的关节点: {joint_points}")
                print(f"     转换后的索引: {indices}")

                if not indices:
                    print(f"     [警告] 没有有效的关节点索引")
            else:
                print(f"\n  [WARN] 动作: {action_name}")
                print(f"     [警告] 没有配置 joint_points 字段")

    except json.JSONDecodeError as e:
        print(f"  [ERROR] 文件格式错误: {e}")
    except Exception as e:
        print(f"  [ERROR] 读取文件失败: {e}")
else:
    print("  [ERROR] 文件不存在")

# 3. 检查关键代码是否存在
print("\n[检查3] 检查关键代码是否存在:")
checks = [
    ("main.py", "def _highlight_annotated_joints", "高亮函数"),
    ("main.py", "set_annotated_points", "静态骨架高亮方法"),
    ("module/video_thread.py", "set_highlighted_points", "视频线程高亮方法"),
    ("utils/skeleton_loader.py", "get_landmark_indices_from_names", "名称映射函数"),
]

for filename, keyword, description in checks:
    if os.path.exists(filename):
        with open(filename, 'r', encoding='utf-8') as f:
            content = f.read()
            if keyword in content:
                print(f"  [OK] {filename}: {description} 存在")
            else:
                print(f"  [ERROR] {filename}: {description} 不存在")
    else:
        print(f"  [ERROR] {filename}: 文件不存在")

# 4. 提供使用建议
print("\n[使用建议]")
print("  1. 先选择导出包文件夹（包含 angle_settings.json）")
print("  2. 在下拉框中选择一个动作（如\"俯卧撑\"）")
print("  3. 打开本地视频或启动摄像头")
print("  4. 在视频画面中观察高亮的关节点")
print("\n[预期效果]")
print("  - 实时视频中：黄色大圆圈 + 红色小圆圈")
print("  - 关节点旁边显示索引编号")
print("  - 控制台输出高亮日志")

print("\n" + "=" * 60)
print("诊断完成！")
print("=" * 60)

# 5. 测试一个具体的例子
print("\n[示例测试] 俯卧撑动作的关节点转换:")
test_joints = ["LEFT_SHOULDER", "LEFT_ELBOW", "LEFT_WRIST"]
test_indices = get_landmark_indices_from_names(test_joints)
print(f"  输入: {test_joints}")
print(f"  输出: {test_indices}")
print(f"  预期: [11, 13, 15]")
if test_indices == [11, 13, 15]:
    print(f"  结果: [OK] 正确")
else:
    print(f"  结果: [ERROR] 错误")
