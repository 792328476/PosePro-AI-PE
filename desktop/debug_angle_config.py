# -*- coding: utf-8 -*-
"""
角度配置诊断脚本
用于诊断角度识别问题的根本原因
"""

import sys
import os
import json

# 添加当前目录到路径
sys.path.append(os.path.dirname(os.path.abspath(__file__)))

def diagnose_angle_issue():
    """诊断角度配置问题"""
    print("=== 角度配置诊断 ===\n")

    # 1. 检查配置文件
    print("1. 检查角度设置配置文件:")
    try:
        with open("angle_settings.json", "r", encoding="utf-8") as f:
            settings = json.load(f)

        if "热身小跑" in settings:
            running_config = settings["热身小跑"]
            print(f"   热身小跑配置:")
            print(f"   - 最大角度: {running_config.get('max_angle', 'N/A')}")
            print(f"   - 最小角度: {running_config.get('min_angle', 'N/A')}")
            print(f"   - 关节点: {running_config.get('joint_points', 'N/A')}")
        else:
            print("   ❌ 未找到热身小跑配置")

        print()
    except Exception as e:
        print(f"   ❌ 读取配置文件失败: {e}")
        return

    # 2. 检查angle_settings_manager
    print("2. 检查角度设置管理器:")
    try:
        from utils.angle_settings_manager import AngleSettingsManager
        manager = AngleSettingsManager()
        manager.reload()

        running_settings = manager.get_action_settings("热身小跑")
        print(f"   管理器中的热身小跑配置:")
        print(f"   - 最大角度: {running_settings.get('max_angle', 'N/A')}")
        print(f"   - 最小角度: {running_settings.get('min_angle', 'N/A')}")
        print(f"   - 关节点: {running_settings.get('joint_points', 'N/A')}")
        print()
    except Exception as e:
        print(f"   ❌ 初始化管理器失败: {e}")
        return

    # 3. 模拟获取关节点
    print("3. 测试关节点获取逻辑:")
    try:
        # 这里我们不能真实获取landmark，但可以检查fallback逻辑
        print("   Fallback动作列表:")
        fallback_actions = ['俯卧撑', '仰卧起坐', '引体向上', '深蹲']
        print(f"   - {fallback_actions}")
        print(f"   - 热身小跑不在fallback列表中，应该使用配置文件")
        print()
    except Exception as e:
        print(f"   ❌ 测试失败: {e}")

    # 4. 分析调试日志
    print("4. 分析调试日志:")
    try:
        if os.path.exists("debug_log.txt"):
            with open("debug_log.txt", "r", encoding="utf-8") as f:
                lines = f.readlines()

            angles = []
            for line in lines:
                if "Desktop原始角度:" in line:
                    try:
                        angle_str = line.split("原始角度: ")[1].split(",")[0]
                        angle = float(angle_str)
                        angles.append(angle)
                    except:
                        continue

            if angles:
                print(f"   发现的角度数据: {len(angles)} 条")
                print(f"   角度范围: {min(angles):.2f}° ~ {max(angles):.2f}°")
                print(f"   平均角度: {sum(angles)/len(angles):.2f}°")

                # 分析角度特征
                if max(angles) > 150:
                    print("   ⚠️  角度范围提示: 可能是腿部角度（SHOULDER-HIP-KNEE）")
                    print("   ⚠️  手臂角度通常不会达到150°+")
                elif 80 <= max(angles) <= 120:
                    print("   ✓ 角度范围提示: 可能是手臂角度（SHOULDER-ELBOW-WRIST）")
            else:
                print("   ❌ 未找到角度数据")
        else:
            print("   ❌ 未找到调试日志文件")
        print()
    except Exception as e:
        print(f"   ❌ 分析调试日志失败: {e}")

    # 5. 给出诊断结论
    print("=== 诊断结论 ===")
    print("如果发现以下问题，说明配置不一致:")
    print("1. 配置文件中的关节点与实际角度范围不匹配")
    print("2. 管理器加载的配置与配置文件不一致")
    print("3. 实际使用的关节点不是配置文件中指定的关节点")
    print()
    print("建议的修复方案:")
    print("1. 确认热身小跑应该使用哪个关节点组合")
    print("2. 更新配置文件中的joint_points")
    print("3. 重新测试角度识别效果")

if __name__ == "__main__":
    diagnose_angle_issue()