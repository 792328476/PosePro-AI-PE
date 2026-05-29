# -*- coding: utf-8 -*-
"""
角度日志功能测试脚本
"""
import sys
import os

# 添加当前目录到路径
sys.path.append(os.path.dirname(os.path.abspath(__file__)))

from angle_comparison_logger import angle_logger

def test_angle_logging():
    """测试角度日志记录功能"""
    print("=== 测试角度日志功能 ===")

    # 清空现有日志
    angle_logger.clear_logs()

    # 模拟正式预览页面的角度数据
    print("\n1. 模拟正式预览页面角度数据...")
    angle_logger.log_angle(
        source="正式预览",
        action="深蹲",
        angle=125.5,
        frame_count=1,
        additional_info={"页面": "正式预览", "当前动作": "深蹲", "角度显示控件": "lineEdit_currentAngle"}
    )

    angle_logger.log_angle(
        source="正式预览",
        action="深蹲",
        angle=89.2,
        frame_count=2,
        additional_info={"页面": "正式预览", "当前动作": "深蹲", "角度显示控件": "lineEdit_currentAngle"}
    )

    # 模拟角度识别页面的角度数据
    print("2. 模拟角度识别页面角度数据...")
    angle_logger.log_angle(
        source="角度识别",
        action="深蹲",
        angle=95.8,
        frame_count=1,
        additional_info={"页面": "角度识别", "评估页面选择动作": "深蹲", "角度显示控件": "lineEdit_current_angle_display"}
    )

    angle_logger.log_angle(
        source="角度识别",
        action="深蹲",
        angle=92.1,
        frame_count=2,
        additional_info={"页面": "角度识别", "评估页面选择动作": "深蹲", "角度显示控件": "lineEdit_current_angle_display"}
    )

    # 显示日志摘要
    print("\n3. 日志摘要:")
    summary = angle_logger.get_log_summary()
    print(summary)

    # 检查日志文件
    print("\n4. 检查日志文件:")
    if os.path.exists("angle_comparison_log.txt"):
        print("✓ 文本日志文件已创建: angle_comparison_log.txt")
        with open("angle_comparison_log.txt", "r", encoding="utf-8") as f:
            print("文本日志内容:")
            print(f.read())
    else:
        print("✗ 文本日���文件未找到")

    if os.path.exists("angle_comparison_log.json"):
        print("✓ JSON日志文件已创建: angle_comparison_log.json")
        with open("angle_comparison_log.json", "r", encoding="utf-8") as f:
            import json
            data = json.load(f)
            print(f"JSON日志包含 {len(data)} 条记录")
    else:
        print("✗ JSON日志文件未找到")

    print("\n=== 测试完成 ===")
    print("您现在可以:")
    print("1. 启动软件并播放视频，系统会自动记录角度数据")
    print("2. 在软件中按 Ctrl+L 查看日志摘要")
    print("3. 查看生成的日志文件: angle_comparison_log.txt 和 angle_comparison_log.json")

if __name__ == "__main__":
    test_angle_logging()