# -*- coding: utf-8 -*-
"""
临时禁用角度日志记录
运行此脚本可以立即禁用角度日志记录功能
"""

import sys
import os

# 添加当前目录到路径
sys.path.append(os.path.dirname(os.path.abspath(__file__)))

def disable_logging():
    """禁用角度日志记录"""
    try:
        from angle_comparison_logger import angle_logger
        angle_logger.enable_logging(False)
        print("✓ 角度日志记录已禁用")
        print("软件现在应该运行更流畅了")
        print("如需重新启用日志，请按 Ctrl+L 在软件中开启")
    except Exception as e:
        print(f"禁用日志失败: {e}")

if __name__ == "__main__":
    disable_logging()