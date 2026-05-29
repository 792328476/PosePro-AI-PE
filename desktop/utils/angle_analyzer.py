"""
角度分析器 - 自动计算动作角度阈值
用于分析视频中的角度变化，自动生成最优的最小/最大角度设置
"""

import numpy as np
from typing import List, Dict, Tuple, Optional
import json
from collections import defaultdict
import matplotlib.pyplot as plt


class AngleAnalyzer:
    """角度数据分析和阈值计算器"""

    def __init__(self):
        self.angle_data = []  # 存储角度序列数据
        self.timestamps = []  # 存储时间戳

    def add_angle_measurement(self, angle: float, timestamp: float = None):
        """添加一个角度测量值"""
        self.angle_data.append(angle)
        if timestamp is None:
            timestamp = len(self.angle_data) / 30.0  # 假设30fps
        self.timestamps.append(timestamp)

    def analyze_angle_cycles(self) -> Dict:
        """分析角度循环变化"""
        if len(self.angle_data) < 10:
            return {"error": "数据不足，至少需要10个角度数据点"}

        angles = np.array(self.angle_data)

        # 找到所有的局部最大值和最小值
        peaks, valleys = self._find_peaks_and_valleys(angles)

        if len(peaks) < 2 or len(valleys) < 2:
            return {"error": "无法检测到足够的动作循环"}

        # 分析每个循环的角度范围
        cycles = self._extract_cycles(angles, peaks, valleys)

        # 计算统计信息
        max_angles = [cycle['max'] for cycle in cycles]
        min_angles = [cycle['min'] for cycle in cycles]

        # 使用稳健统计方法计算最优阈值
        recommended_max = self._calculate_robust_threshold(max_angles, 'max')
        recommended_min = self._calculate_robust_threshold(min_angles, 'min')

        # 计算触发角度（用于计数）
        trigger_angles = self._calculate_trigger_angles(cycles)

        return {
            "cycles_detected": len(cycles),
            "raw_max_angles": max_angles,
            "raw_min_angles": min_angles,
            "recommended_max": recommended_max,
            "recommended_min": recommended_min,
            "trigger_up": trigger_angles['up'],
            "trigger_down": trigger_angles['down'],
            "cycle_analysis": cycles,
            "data_quality": self._assess_data_quality(angles)
        }

    def _find_peaks_and_valleys(self, angles: np.ndarray) -> Tuple[List[int], List[int]]:
        """找出局部最大值和最小值"""
        from scipy.signal import find_peaks

        # 降低峰值检测阈值，提高灵敏度
        # 使用更低的百分位数，但保持合理的距离
        median_angle = np.median(angles)
        angle_range = np.max(angles) - np.min(angles)

        # 动态调整峰值检测阈值
        if angle_range > 30:  # 如果角度变化较大，使用更宽松的阈值
            peak_threshold = np.percentile(angles, 45)  # 从60%降到45%
            valley_threshold = np.percentile(angles, 55)  # 从40%升到55%
        else:  # 角度变化较小，使用更严格的阈值
            peak_threshold = np.percentile(angles, 55)
            valley_threshold = np.percentile(angles, 45)

        # 找峰值（最大值），减小最小距离要求以提高灵敏度
        peaks, _ = find_peaks(angles, distance=3, height=peak_threshold)

        # 找谷值（最小值）
        valleys, _ = find_peaks(-angles, distance=3, height=-valley_threshold)

        return peaks.tolist(), valleys.tolist()

    def _extract_cycles(self, angles: np.ndarray, peaks: List[int], valleys: List[int]) -> List[Dict]:
        """提取每个完整的角度循环，使用更灵活的检测方法"""
        cycles = []

        # 合并并排序所有的极值点
        extremes = sorted([(idx, 'peak') for idx in peaks] + [(idx, 'valley') for idx in valleys])

        if len(extremes) < 3:  # 降低最少点数要求
            return cycles

        # 方法1：寻找峰->谷->峰 或 谷->峰->谷 的完整循环
        for i in range(len(extremes) - 2):
            idx1, type1 = extremes[i]
            idx2, type2 = extremes[i + 1]
            idx3, type3 = extremes[i + 2]

            # 检查是否形成完整循环
            if type1 != type2 and type2 != type3:
                cycle_data = angles[idx1:idx3+1]
                angle_range = float(np.max(cycle_data) - np.min(cycle_data))

                # 只要角度变化超过10度就认为是有效循环
                if angle_range > 10:
                    cycles.append({
                        'start_idx': idx1,
                        'end_idx': idx3,
                        'max': float(np.max(cycle_data)),
                        'min': float(np.min(cycle_data)),
                        'range': angle_range,
                        'duration': (idx3 - idx1) / 30.0,  # 假设30fps
                        'type': type2  # 中间点的类型
                    })

        # 如果找到的循环太少，使用更宽松的方法
        if len(cycles) < 2 and len(peaks) >= 1 and len(valleys) >= 1:
            # 方法2：任意峰值和谷值配对
            for peak_idx in peaks:
                for valley_idx in valleys:
                    if abs(peak_idx - valley_idx) > 2:  # 至少间隔2帧
                        start_idx = min(peak_idx, valley_idx)
                        end_idx = max(peak_idx, valley_idx)
                        cycle_data = angles[start_idx:end_idx+1]
                        angle_range = float(np.max(cycle_data) - np.min(cycle_data))

                        if angle_range > 15:  # 稍微提高阈值
                            cycles.append({
                                'start_idx': start_idx,
                                'end_idx': end_idx,
                                'max': float(np.max(cycle_data)),
                                'min': float(np.min(cycle_data)),
                                'range': angle_range,
                                'duration': (end_idx - start_idx) / 30.0,
                                'type': 'mixed'
                            })

        # 去重：移除过于相似的重叠循环
        filtered_cycles = []
        for cycle in cycles:
            too_similar = False
            for existing in filtered_cycles:
                # 如果起始点相差小于5帧且角度范围相差小于5度，认为是重复
                if (abs(cycle['start_idx'] - existing['start_idx']) < 5 and
                    abs(cycle['range'] - existing['range']) < 5):
                    too_similar = True
                    break
            if not too_similar:
                filtered_cycles.append(cycle)

        return filtered_cycles

    def _calculate_robust_threshold(self, values: List[float], threshold_type: str) -> float:
        """使用更合理的统计方法计算阈值"""
        values = np.array(values)

        if threshold_type == 'max':
            # 对于最大值，使用60百分位数，确保落在触发区间内
            base_threshold = np.percentile(values, 60)
            # 添加一个小的正偏移，但不过度
            std_dev = np.std(values)
            recommended = base_threshold + std_dev * 0.3
        else:
            # 对于最小值，使用40百分位数，确保落在触发区间内
            base_threshold = np.percentile(values, 40)
            # 添加一个小的负偏移，但不过度
            std_dev = np.std(values)
            recommended = base_threshold - std_dev * 0.3

        # 确保在合理范围内
        recommended = max(10, min(170, recommended))

        return round(float(recommended), 1)

    def _calculate_trigger_angles(self, cycles: List[Dict]) -> Dict:
        """计算触发角度（用于动作计数），确保推荐角度在触发区间内"""
        if not cycles:
            return {"up": None, "down": None}

        # 收集所有最大值和最小值
        max_angles = [cycle['max'] for cycle in cycles]
        min_angles = [cycle['min'] for cycle in cycles]

        # 计算推荐的角度（用于设置触发点）
        recommended_max = self._calculate_robust_threshold(max_angles, 'max')
        recommended_min = self._calculate_robust_threshold(min_angles, 'min')

        # 计算触发角度，确保推荐角度在触发区间内
        # 向触发：推荐最小角度以下，给一定缓冲
        up_trigger = recommended_min - (recommended_max - recommended_min) * 0.2

        # 向下触发：推荐最大角度以上，给一定缓冲
        down_trigger = recommended_max + (recommended_max - recommended_min) * 0.2

        return {
            "up": round(float(up_trigger), 1),
            "down": round(float(down_trigger), 1)
        }

    def _assess_data_quality(self, angles: np.ndarray) -> Dict:
        """评估数据质量"""
        return {
            "total_frames": len(angles),
            "valid_frames": int(np.sum(angles > 0)),
            "angle_range": float(np.max(angles) - np.min(angles)),
            "std_deviation": float(np.std(angles)),
            "quality_score": self._calculate_quality_score(angles)
        }

    def _calculate_quality_score(self, angles: np.ndarray) -> float:
        """计算数据质量分数（0-100）"""
        if len(angles) == 0:
            return 0

        # 检查角度范围是否合理
        angle_range = np.max(angles) - np.min(angles)
        range_score = min(100, (angle_range / 90) * 100)  # 90度变化为满分

        # 检查数据稳定性
        valid_ratio = np.sum(angles > 0) / len(angles)
        stability_score = valid_ratio * 100

        # 综合评分
        return round((range_score + stability_score) / 2, 1)

    def generate_angle_plot(self, save_path: str = None):
        """生成角度变化图表"""
        if len(self.angle_data) == 0:
            return

        plt.figure(figsize=(12, 6))
        plt.plot(self.timestamps, self.angle_data, 'b-', alpha=0.7, label='角度变化')

        # 标记检测到的极值点
        analysis = self.analyze_angle_cycles()
        if 'error' not in analysis:
            angles = np.array(self.angle_data)
            peaks, valleys = self._find_peaks_and_valleys(angles)

            if peaks:
                peak_times = [self.timestamps[i] for i in peaks]
                peak_angles = [self.angle_data[i] for i in peaks]
                plt.plot(peak_times, peak_angles, 'ro', markersize=8, label='最大值')

            if valleys:
                valley_times = [self.timestamps[i] for i in valleys]
                valley_angles = [self.angle_data[i] for i in valleys]
                plt.plot(valley_times, valley_angles, 'go', markersize=8, label='最小值')

            # 绘制推荐阈值线
            if 'recommended_max' in analysis:
                plt.axhline(y=analysis['recommended_max'], color='r', linestyle='--',
                          alpha=0.7, label=f'推荐最大值: {analysis["recommended_max"]}°')
            if 'recommended_min' in analysis:
                plt.axhline(y=analysis['recommended_min'], color='g', linestyle='--',
                          alpha=0.7, label=f'推荐最小值: {analysis["recommended_min"]}°')

        plt.xlabel('时间 (秒)')
        plt.ylabel('角度 (度)')
        plt.title('动作角度变化分析')
        plt.legend()
        plt.grid(True, alpha=0.3)

        if save_path:
            plt.savefig(save_path, dpi=150, bbox_inches='tight')

        plt.show()

    def clear_data(self):
        """清空数据"""
        self.angle_data.clear()
        self.timestamps.clear()

    def export_analysis(self, filename: str):
        """导出分析结果"""
        analysis = self.analyze_angle_cycles()
        with open(filename, 'w', encoding='utf-8') as f:
            json.dump(analysis, f, ensure_ascii=False, indent=2)

        return analysis