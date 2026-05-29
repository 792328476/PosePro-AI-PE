# -*- coding: utf-8 -*-
"""
快速修复：完全禁用角度日志记录
解决软件卡顿问题
"""

import sys
import os

# 添加当前目录到路径
sys.path.append(os.path.dirname(os.path.abspath(__file__)))

def quick_disable_logging():
    """完全禁用角度日志记录"""
    try:
        # 修改日志记录器，禁用日志
        from angle_comparison_logger import angle_logger
        angle_logger.enable_logging(False)
        angle_logger.batch_size = 1000  # 增大批量大小
        angle_logger.write_interval = 60  # 增大写入间隔

        print("角度日志记录已完全禁用")
        print("现在软件应该不会卡顿了")
        print("如需重新启用日志，请:")
        print("1. 在软件中按 Ctrl+L")
        print("2. 勾选 '启用角度日志记录'")
        return True
    except Exception as e:
        print(f"禁用日志失败: {e}")
        return False

if __name__ == "__main__":
    if quick_disable_logging():
        print("\n修复完成！现在可以正常启动软件了。")
    else:
        print("\n修复失败，请手动处理。")