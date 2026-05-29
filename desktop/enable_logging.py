# -*- coding: utf-8 -*-
"""
启用角度日志记录
"""

import sys
import os

# 添加当前目录到路径
sys.path.append(os.path.dirname(os.path.abspath(__file__)))

def enable_logging():
    """启用角度日志记录"""
    try:
        from angle_comparison_logger import angle_logger
        angle_logger.enable_logging(True)
        print("角度日志记录已启用")
        print("现在可以进行测试了")
        return True
    except Exception as e:
        print(f"启用日志失败: {e}")
        return False

if __name__ == "__main__":
    enable_logging()