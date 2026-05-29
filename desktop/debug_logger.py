#!/usr/bin/env python
# -*- coding: utf-8 -*-
"""
调试日志记录器
记录所有关键操作和潜在问题，用于排查程序崩溃原因
"""

import os
import sys
import traceback
import datetime
import platform
import torch
import cv2
import numpy as np
import json
from pathlib import Path

class DebugLogger:
    def __init__(self, log_file="debug_log.txt", enable_console=False):
        self.log_file = log_file
        self.enable_console = enable_console  # 控制是否输出到控制台
        self.clear_log()
        self.log_system_info()

    def clear_log(self):
        """清空日志文件"""
        try:
            with open(self.log_file, 'w', encoding='utf-8') as f:
                f.write("")
        except:
            pass

    def log(self, message, level="INFO"):
        """写入日志"""
        timestamp = datetime.datetime.now().strftime("%Y-%m-%d %H:%M:%S.%f")[:-3]
        log_entry = f"[{timestamp}] [{level}] {message}\n"

        try:
            with open(self.log_file, 'a', encoding='utf-8') as f:
                f.write(log_entry)
            # 仅在启用控制台输出时才print，避免影响性能
            if self.enable_console:
                print(f"LOG: {message}")
        except Exception as e:
            if self.enable_console:
                print(f"日志写入失败: {e}")

    def log_error(self, message, exception=None):
        """记录错误"""
        self.log(f"ERROR: {message}", "ERROR")
        if exception:
            self.log(f"Exception: {str(exception)}", "ERROR")
            self.log(f"Traceback: {traceback.format_exc()}", "ERROR")

    def log_warning(self, message):
        """记录警告"""
        self.log(f"WARNING: {message}", "WARN")

    def log_system_info(self):
        """记录系统信息"""
        self.log("="*50)
        self.log("开始新的调试会话")
        self.log("="*50)

        # 系统信息
        self.log(f"系统: {platform.system()} {platform.release()}")
        self.log(f"Python版本: {sys.version}")
        self.log(f"工作目录: {os.getcwd()}")

        # 依赖库版本
        try:
            self.log(f"PyTorch版本: {torch.__version__}")
            self.log(f"CUDA可用: {torch.cuda.is_available()}")
            if torch.cuda.is_available():
                self.log(f"CUDA版本: {torch.version.cuda}")
                self.log(f"GPU数量: {torch.cuda.device_count()}")
                self.log(f"当前GPU: {torch.cuda.current_device()}")
        except Exception as e:
            self.log_error("获取PyTorch信息失败", e)

        try:
            self.log(f"OpenCV版本: {cv2.__version__}")
        except Exception as e:
            self.log_error("获取OpenCV信息失败", e)

        try:
            self.log(f"NumPy版本: {np.__version__}")
        except Exception as e:
            self.log_error("获取NumPy信息失败", e)

    def log_file_info(self, file_path, description=""):
        """记录文件信息"""
        try:
            if os.path.exists(file_path):
                stat = os.stat(file_path)
                size_mb = stat.st_size / (1024 * 1024)
                mtime = datetime.datetime.fromtimestamp(stat.st_mtime)
                self.log(f"文件存在 {description}: {file_path}")
                self.log(f"  大小: {size_mb:.2f} MB")
                self.log(f"  修改时间: {mtime}")
            else:
                self.log_warning(f"文件不存在 {description}: {file_path}")
        except Exception as e:
            self.log_error(f"检查文件失败 {description}: {file_path}", e)

    def log_memory_info(self):
        """记录内存信息"""
        try:
            import psutil
            process = psutil.Process()
            memory_info = process.memory_info()
            self.log(f"内存使用: {memory_info.rss / 1024 / 1024:.2f} MB")
            self.log(f"虚拟内存: {memory_info.vms / 1024 / 1024:.2f} MB")
        except Exception as e:
            self.log_error("获取内存信息失败", e)

    def log_model_info(self, model, description=""):
        """记录模型信息"""
        try:
            if model is not None:
                param_count = sum(p.numel() for p in model.parameters())
                self.log(f"模型 {description}:")
                self.log(f"  参数数量: {param_count}")
                self.log(f"  模型结构: {type(model).__name__}")
                self.log(f"  设备: {next(model.parameters()).device}")
            else:
                self.log_warning(f"模型为None {description}")
        except Exception as e:
            self.log_error(f"获取模型信息失败 {description}", e)

    def log_data_info(self, data, description=""):
        """记录数据信息"""
        try:
            if isinstance(data, torch.Tensor):
                self.log(f"张量 {description}:")
                self.log(f"  形状: {data.shape}")
                self.log(f"  数据类型: {data.dtype}")
                self.log(f"  设备: {data.device}")
                self.log(f"  内存占用: {data.numel() * data.element_size() / 1024:.2f} KB")
            elif isinstance(data, np.ndarray):
                self.log(f"数组 {description}:")
                self.log(f"  形状: {data.shape}")
                self.log(f"  数据类型: {data.dtype}")
                self.log(f"  内存占用: {data.nbytes / 1024:.2f} KB")
            else:
                self.log(f"数据 {description}: 类型={type(data)}, 值={data}")
        except Exception as e:
            self.log_error(f"记录数据信息失败 {description}", e)

    def log_action_mapping(self, mapping_file="action_mapping.json"):
        """记录动作映射信息"""
        try:
            if os.path.exists(mapping_file):
                with open(mapping_file, 'r', encoding='utf-8') as f:
                    config = json.load(f)
                    mapping = config.get('action_mapping', [])

                self.log("动作映射配置:")
                for item in mapping:
                    self.log(f"  索引{item['index']}: {item['chinese_name']} -> {item['folder_name']}")

                # 检查对应的文件夹
                self.log("训练数据文件夹检查:")
                data_dir = './utils/video'
                for item in mapping:
                    folder_path = os.path.join(data_dir, item['folder_name'])
                    if os.path.exists(folder_path):
                        npy_files = [f for f in os.listdir(folder_path) if f.endswith('.npy')]
                        self.log(f"  ✓ {item['folder_name']}: {len(npy_files)} 个样本")
                    else:
                        self.log_warning(f"  ✗ {item['folder_name']}: 文件夹不存在")
            else:
                self.log_warning(f"动作映射文件不存在: {mapping_file}")
        except Exception as e:
            self.log_error("记录动作映射失败", e)

    def log_environment_check(self):
        """环境检查"""
        self.log("开始环境检查...")

        # 检查关键文件
        files_to_check = [
            ("动作映射文件", "action_mapping.json"),
            ("训练权重文件", "utils/lstm_model_weights.pth"),
            ("备用权重文件", "weights/lstm_model_weights.pth"),
            ("训练数据目录", "utils/video"),
            ("UI文件", "ui/ui_main.py"),
            ("训练模块", "utils/train_module.py"),
            ("识别模块", "module/video_thread.py")
        ]

        for desc, path in files_to_check:
            self.log_file_info(path, desc)

        # 记录动作映射
        self.log_action_mapping()

        # 记录内存状态
        self.log_memory_info()

        self.log("环境检查完成")

# 创建全局日志实例，默认禁用控制台输出以提升性能
logger = DebugLogger(enable_console=False)

def log_function_call(func_name, *args, **kwargs):
    """装饰器：记录函数调用"""
    def decorator(func):
        def wrapper(*args, **kwargs):
            logger.log(f"调用函数: {func_name}")
            try:
                result = func(*args, **kwargs)
                logger.log(f"函数 {func_name} 执行成功")
                return result
            except Exception as e:
                logger.log_error(f"函数 {func_name} 执行失败", e)
                raise
        return wrapper
    return decorator

if __name__ == "__main__":
    # 测试日志系统
    logger.log_environment_check()
    logger.log("日志系统测试完成")