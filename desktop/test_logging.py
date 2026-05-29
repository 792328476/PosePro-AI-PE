#!/usr/bin/env python
# -*- coding: utf-8 -*-
"""
测试日志系统
运行此脚本可以测试调试日志是否正常工作
"""

import os
import sys

def test_logging():
    print("开始测试日志系统...")

    try:
        # 导入日志系统
        from debug_logger import logger
        print("✓ 日志系统导入成功")

        # 测试基本日志记录
        logger.log("测试消息")
        logger.log_warning("测试警告")
        logger.log_error("测试错误", Exception("这是一个测试异常"))

        # 测试环境检查
        logger.log_environment_check()

        print("✓ 日志系统测试完成")
        print(f"✓ 日志文件已生成: {logger.log_file}")

        # 显示日志文件内容
        if os.path.exists(logger.log_file):
            print("\n=== 日志文件内容预览 ===")
            with open(logger.log_file, 'r', encoding='utf-8') as f:
                lines = f.readlines()
                for i, line in enumerate(lines[-10:], 1):  # 显示最后10行
                    print(f"{i}: {line.strip()}")

    except Exception as e:
        print(f"✗ 日志系统测试失败: {e}")
        import traceback
        traceback.print_exc()

if __name__ == "__main__":
    test_logging()