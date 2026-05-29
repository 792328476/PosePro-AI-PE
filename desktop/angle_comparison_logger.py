# -*- coding: utf-8 -*-
"""
角度对比日志记录器
用于记录正式预览页面和角度识别页面的角度数据，方便对比分析问题
"""
import os
import json
import threading
from datetime import datetime
from typing import Optional, Dict, Any


class AngleComparisonLogger:
    def __init__(self):
        self.log_file = "angle_comparison_log.txt"
        self.json_log_file = "angle_comparison_log.json"
        self.session_start = datetime.now()
        self.enabled = True  # 日志开关
        self.batch_size = 50  # 批量写入大小
        self.text_buffer = []
        self.json_buffer = []
        self.buffer_lock = threading.Lock()
        self.last_write_time = datetime.now()
        self.write_interval = 5  # 自动写入间隔（秒）

        # 启动后台写入线程
        self.write_thread = threading.Thread(target=self._background_writer, daemon=True)
        self.write_thread.start()

    def enable_logging(self, enabled: bool = True):
        """启用或禁用日志记录"""
        with self.buffer_lock:
            self.enabled = enabled
            if not enabled:
                # 如果禁用，立即写入缓冲区
                self._flush_buffers()

    def log_angle(self,
                  source: str,  # "正式预览" 或 "角度识别"
                  action: str,
                  angle: float,
                  frame_count: Optional[int] = None,
                  additional_info: Optional[Dict[str, Any]] = None):
        """
        记录角度数据（优化版本，使用缓冲区）

        Args:
            source: 数据来源页面
            action: 当前动作名称
            angle: 角度值
            frame_count: 帧计数
            additional_info: 额外信息
        """
        if not self.enabled:
            return

        timestamp = datetime.now().strftime("%Y-%m-%d %H:%M:%S.%f")[:-3]

        # 文本日志格式
        log_entry = f"[{timestamp}] {source} | 动作: {action} | 角度: {angle:.2f}°"
        if frame_count is not None:
            log_entry += f" | 帧数: {frame_count}"
        if additional_info:
            # 只记录关键信息，减少日志大小
            key_info = {k: v for k, v in additional_info.items()
                       if k in ["页面", "当前动作", "评估页面选择动作"]}
            for key, value in key_info.items():
                log_entry += f" | {key}: {value}"
        log_entry += "\n"

        # JSON日志格式（精简版）
        json_entry = {
            "timestamp": timestamp,
            "source": source,
            "action": action,
            "angle": round(angle, 2),
            "frame_count": frame_count
        }
        if additional_info:
            # 只记录关键信息
            key_info = {k: v for k, v in additional_info.items()
                       if k in ["页面", "当前动作", "评估页面选择动作"]}
            json_entry.update(key_info)

        # 添加到缓冲区
        with self.buffer_lock:
            self.text_buffer.append(log_entry)
            self.json_buffer.append(json_entry)

            # 如果缓冲区满了，立即写入
            if len(self.text_buffer) >= self.batch_size:
                self._flush_buffers()

    def _background_writer(self):
        """后台线程，定期写入缓冲区"""
        while True:
            try:
                current_time = datetime.now()
                time_diff = (current_time - self.last_write_time).total_seconds()

                with self.buffer_lock:
                    if self.text_buffer and time_diff >= self.write_interval:
                        self._flush_buffers()
                        self.last_write_time = current_time

                threading.Event().wait(1)  # 每秒检查一次
            except Exception as e:
                print(f"后台写入线程错误: {e}")

    def _flush_buffers(self):
        """将缓冲区写入文件"""
        if not self.text_buffer:
            return

        try:
            # 写入文本日志
            with open(self.log_file, "a", encoding="utf-8") as f:
                f.writelines(self.text_buffer)

            # 写入JSON日志
            existing_logs = []
            if os.path.exists(self.json_log_file):
                try:
                    with open(self.json_log_file, "r", encoding="utf-8") as f:
                        existing_logs = json.load(f)
                except:
                    existing_logs = []

            existing_logs.extend(self.json_buffer)

            with open(self.json_log_file, "w", encoding="utf-8") as f:
                json.dump(existing_logs, f, ensure_ascii=False, indent=2)

            # 清空缓冲区
            self.text_buffer.clear()
            self.json_buffer.clear()

        except Exception as e:
            print(f"写入日志文件失败: {e}")

    def force_flush(self):
        """强制立即写入所有缓冲区数据"""
        with self.buffer_lock:
            self._flush_buffers()

    def clear_logs(self):
        """清空日志文件"""
        if os.path.exists(self.log_file):
            os.remove(self.log_file)
        if os.path.exists(self.json_log_file):
            os.remove(self.json_log_file)
        self.session_start = datetime.now()
        print("角度对比日志已清空")

    def get_log_summary(self):
        """获取日志摘要"""
        if not os.path.exists(self.json_log_file):
            return "暂无日志数据"

        try:
            with open(self.json_log_file, "r", encoding="utf-8") as f:
                logs = json.load(f)

            if not logs:
                return "暂无日志数据"

            # 统计各来源的角度数据
            preview_angles = [log["angle"] for log in logs if log["source"] == "正式预览"]
            recognition_angles = [log["angle"] for log in logs if log["source"] == "角度识别"]

            summary = f"=== 角度对比日志摘要 ===\n"
            summary += f"日志记录时间: {logs[0]['timestamp']} 至 {logs[-1]['timestamp']}\n"
            summary += f"总记录数: {len(logs)}\n"
            summary += f"正式预览页面: {len(preview_angles)} 条记录\n"
            summary += f"角度识别页面: {len(recognition_angles)} 条记录\n\n"

            if preview_angles:
                summary += f"正式预览页面角度范围: {min(preview_angles):.2f}° ~ {max(preview_angles):.2f}°\n"
                summary += f"正式预览页面平均角度: {sum(preview_angles)/len(preview_angles):.2f}°\n"

            if recognition_angles:
                summary += f"角度识别页面角度范围: {min(recognition_angles):.2f}° ~ {max(recognition_angles):.2f}°\n"
                summary += f"角度识别页面平均角度: {sum(recognition_angles)/len(recognition_angles):.2f}°\n"

            return summary

        except Exception as e:
            return f"读取日志摘要失败: {e}"


# 全局日志实例
angle_logger = AngleComparisonLogger()