import json
import os
from typing import Dict, Any, Optional, List

class AngleSettingsManager:
    """角度评估设置管理器"""

    def __init__(self, config_file: str = "angle_settings.json"):
        self.config_file = config_file
        self.default_settings = {
            "俯卧撑": {
                "max_angle": 160,
                "min_angle": 60,
                "ideal_max_angle": 160,
                "ideal_min_angle": 60,
                "angle_weight": 1.0,
                "stability_weight": 0.5,
                "joint_points": ["LEFT_SHOULDER", "LEFT_ELBOW", "LEFT_WRIST"],
                "correction_rules": []
            },
            "仰卧起坐": {
                "max_angle": 130,
                "min_angle": 60,
                "ideal_max_angle": 130,
                "ideal_min_angle": 60,
                "angle_weight": 1.0,
                "stability_weight": 0.5,
                "joint_points": ["RIGHT_SHOULDER", "RIGHT_HIP", "RIGHT_KNEE"],
                "correction_rules": []
            },
            "引体向上": {
                "max_angle": 160,
                "min_angle": 70,
                "ideal_max_angle": 160,
                "ideal_min_angle": 70,
                "angle_weight": 1.0,
                "stability_weight": 0.5,
                "joint_points": ["RIGHT_SHOULDER", "RIGHT_ELBOW", "RIGHT_WRIST"],
                "correction_rules": []
            },
            "深蹲": {
                "max_angle": 160,
                "min_angle": 140,
                "ideal_max_angle": 160,
                "ideal_min_angle": 140,
                "angle_weight": 1.0,
                "stability_weight": 0.5,
                "joint_points": ["RIGHT_SHOULDER", "RIGHT_HIP", "RIGHT_KNEE"],
                "correction_rules": []
            },
            "开合跳": {
                "max_angle": 152,
                "min_angle": 22,
                "ideal_max_angle": 152,
                "ideal_min_angle": 22,
                "angle_weight": 1.0,
                "stability_weight": 0.5,
                "joint_points": ["RIGHT_ELBOW", "RIGHT_SHOULDER", "RIGHT_KNEE"],
                "correction_rules": []
            }
        }
        self.settings = self.load_settings()

    def reload(self) -> None:
        """重新从配置文件读取角度设置"""
        self.settings = self.load_settings()

    def load_settings(self) -> Dict[str, Any]:
        """加载角度设置"""
        try:
            if os.path.exists(self.config_file):
                with open(self.config_file, 'r', encoding='utf-8') as f:
                    loaded_settings = json.load(f)
                    # 合并默认设置，确保新动作有默认值
                    for action, default_config in self.default_settings.items():
                        if action not in loaded_settings:
                            loaded_settings[action] = default_config.copy()
                        else:
                            # 确保所有必需的键都存在
                            for key, value in default_config.items():
                                if key not in loaded_settings[action]:
                                    loaded_settings[action][key] = value
                            if "ideal_max_angle" not in loaded_settings[action]:
                                loaded_settings[action]["ideal_max_angle"] = loaded_settings[action].get("max_angle", default_config["max_angle"])
                            if "ideal_min_angle" not in loaded_settings[action]:
                                loaded_settings[action]["ideal_min_angle"] = loaded_settings[action].get("min_angle", default_config["min_angle"])
                            if "joint_points" not in loaded_settings[action]:
                                loaded_settings[action]["joint_points"] = list(default_config["joint_points"])
                            else:
                                joint_points = loaded_settings[action].get("joint_points")
                                if not isinstance(joint_points, list):
                                    loaded_settings[action]["joint_points"] = list(default_config["joint_points"])
                                elif len(joint_points) not in (0, 3):
                                    loaded_settings[action]["joint_points"] = list(default_config["joint_points"])
                    for action, action_settings in loaded_settings.items():
                        if isinstance(action_settings, dict):
                            if not isinstance(action_settings.get("correction_rules"), list):
                                action_settings["correction_rules"] = []
                            else:
                                for rule in action_settings["correction_rules"]:
                                    if not isinstance(rule, dict):
                                        continue
                                    mode = rule.get("threshold_mode")
                                    if mode not in ("max", "min"):
                                        mode = "max"
                                        rule["threshold_mode"] = mode
                                    if rule.get("target_angle") is None:
                                        fallback = rule.get("min_angle") if mode == "min" else rule.get("max_angle")
                                        if fallback is None:
                                            fallback = 0 if mode == "min" else 180
                                        rule["target_angle"] = fallback
                                    try:
                                        rule["fail_count_threshold"] = max(1, int(rule.get("fail_count_threshold", 1) or 1))
                                    except (TypeError, ValueError):
                                        rule["fail_count_threshold"] = 1
                                    try:
                                        rule["success_count_threshold"] = max(1, int(rule.get("success_count_threshold", 2) or 2))
                                    except (TypeError, ValueError):
                                        rule["success_count_threshold"] = 2
                                    if "recovery_prompt" not in rule:
                                        rule["recovery_prompt"] = ""
                    return loaded_settings
            else:
                # 如果文件不存在，使用默认设置并保存
                self.save_settings(self.default_settings)
                return self.default_settings.copy()
        except Exception as e:
            print(f"加载角度设置失败: {e}")
            return self.default_settings.copy()

    def save_settings(self, settings: Optional[Dict[str, Any]] = None):
        """保存角度设置"""
        try:
            settings_to_save = settings or self.settings
            with open(self.config_file, 'w', encoding='utf-8') as f:
                json.dump(settings_to_save, f, ensure_ascii=False, indent=2)
            print(f"角度设置已保存到: {self.config_file}")
        except Exception as e:
            print(f"保存角度设置失败: {e}")

    def get_score_items(self, action_name: str) -> List[Dict[str, Any]]:
        """返回指定动作的评分配置列表"""
        settings = self.get_action_settings(action_name)
        items = settings.get("score_items", []) if isinstance(settings, dict) else []
        result: List[Dict[str, Any]] = []
        for item in items:
            if isinstance(item, dict):
                result.append(dict(item))
        return result

    def get_action_settings(self, action_name: str) -> Dict[str, Any]:
        """获取指定动作的设置"""
        return self.settings.get(action_name, self.default_settings.get(action_name, {}))

    def update_action_settings(self, action_name: str, settings: Dict[str, Any]):
        """更新指定动作的设置"""
        if action_name not in self.settings:
            self.settings[action_name] = {}
        self.settings[action_name].update(settings)

    def delete_action_settings(self, action_name: str):
        """删除指定动作的设置"""
        if action_name in self.settings:
            del self.settings[action_name]

    def get_all_actions(self) -> list:
        """获取所有动作名称列表"""
        return list(self.settings.keys())

    def reset_action_to_default(self, action_name: str):
        """重置指定动作为默认设置"""
        if action_name in self.default_settings:
            self.settings[action_name] = self.default_settings[action_name].copy()

    def reset_all_to_default(self):
        """重置所有设置为默认值"""
        self.settings = self.default_settings.copy()

    def calculate_score(self, action_name: str, max_angle: float, min_angle: float,
                       target_max: float = None, target_min: float = None, extra_items: Optional[Dict[str, Any]] = None, **kwargs) -> Dict[str, Any]:
        """
        计算动作评分

        Args:
            action_name: 动作名称
            max_angle: 实际最大角度
            min_angle: 实际最小角度
            target_max: 目标最大角度（可选，默认使用设置中的值）
            target_min: 目标最小角度（可选，默认使用设置中的值）

        Returns:
            包含评分和详细信息的字典
        """
        action_settings = self.get_action_settings(action_name)

        target_max = target_max or action_settings.get("ideal_max_angle") or action_settings.get("max_angle", 160)
        target_min = target_min or action_settings.get("ideal_min_angle") or action_settings.get("min_angle", 60)
        angle_weight = action_settings.get("angle_weight", 1.0)
        stability_weight = action_settings.get("stability_weight", 0.5)

        # 计算角度偏差
        max_deviation = max(0, max_angle - target_max)
        min_deviation = max(0, target_min - min_angle)

        # 计算基础分数 (100分制)
        angle_deduction = (max_deviation + min_deviation) * angle_weight
        base_score = max(0, 100 - angle_deduction)

        # 计算稳定性分数 (基于角度偏差的稳定性)
        stability_score = max(0, 100 - abs(max_deviation - min_deviation) * stability_weight)

        # 综合得分
        final_score = int((base_score * 0.7 + stability_score * 0.3))

        result = {
            "score": final_score,
            "base_score": int(base_score),
            "stability_score": int(stability_score),
            "max_deviation": max_deviation,
            "min_deviation": min_deviation,
            "target_max": target_max,
            "target_min": target_min,
            "feedback": self._generate_feedback(max_deviation, min_deviation, final_score)
        }

        if extra_items is None and "extra_items" in kwargs:
            extra_items = kwargs.get("extra_items")

        measurement_map: Dict[str, Any] = {}
        if isinstance(extra_items, dict):
            measurement_map = extra_items
        elif isinstance(extra_items, list):
            for item in extra_items:
                if isinstance(item, dict):
                    key = item.get("name") or item.get("id") or item.get("key")
                    if key:
                        measurement_map[key] = item

        score_item_details: List[Dict[str, Any]] = []
        total_weight = 0.0
        weighted_sum = 0.0
        configured_items = action_settings.get("score_items")
        if isinstance(configured_items, list):
            for idx, item_cfg in enumerate(configured_items):
                if not isinstance(item_cfg, dict):
                    continue
                weight = float(item_cfg.get("weight", 1.0) or 0.0)
                if weight <= 0:
                    continue
                name = item_cfg.get("name") or f"评分项{idx + 1}"
                lookup_keys = [
                    item_cfg.get("name"),
                    item_cfg.get("id"),
                    item_cfg.get("key"),
                    f"item_{idx}"
                ]
                measurement = None
                for key in lookup_keys:
                    if key and key in measurement_map:
                        measurement = measurement_map[key]
                        break
                if measurement is None:
                    continue
                measured_max = measurement.get("max_angle")
                measured_min = measurement.get("min_angle")
                if measured_max is None or measured_min is None:
                    continue

                item_target_max = item_cfg.get("max_angle", target_max)
                item_target_min = item_cfg.get("min_angle", target_min)

                item_max_dev = max(0, measured_max - item_target_max) if item_target_max is not None else 0
                item_min_dev = max(0, item_target_min - measured_min) if item_target_min is not None else 0

                item_angle_weight = float(item_cfg.get("angle_weight", angle_weight))
                item_stability_weight = float(item_cfg.get("stability_weight", stability_weight))

                item_angle_deduction = (item_max_dev + item_min_dev) * item_angle_weight
                item_base_score = max(0, 100 - item_angle_deduction)
                item_stability_score = max(0, 100 - abs(item_max_dev - item_min_dev) * item_stability_weight)
                item_final_score = max(0, min(100, item_base_score * 0.7 + item_stability_score * 0.3))

                score_item_details.append({
                    "name": name,
                    "weight": weight,
                    "score": round(item_final_score, 2),
                    "base_score": round(item_base_score, 2),
                    "stability_score": round(item_stability_score, 2),
                    "target_max": item_target_max,
                    "target_min": item_target_min,
                    "measured_max": measured_max,
                    "measured_min": measured_min,
                    "max_deviation": item_max_dev,
                    "min_deviation": item_min_dev
                })

                weighted_sum += weight * item_final_score
                total_weight += weight

        if score_item_details:
            result["score_items"] = score_item_details
            if total_weight > 0:
                result["score_items_weighted_score"] = round(weighted_sum / total_weight, 2)

        return result

    def _generate_feedback(self, max_deviation: float, min_deviation: float, score: int) -> str:
        """生成反馈建议"""
        feedback_parts = []

        if max_deviation > 10:
            feedback_parts.append(f"最大角度超出{max_deviation:.0f}度")
        elif max_deviation > 0:
            feedback_parts.append(f"最大角度略超出{max_deviation:.0f}度")

        if min_deviation > 10:
            feedback_parts.append(f"最小角度不足{min_deviation:.0f}度")
        elif min_deviation > 0:
            feedback_parts.append(f"最小角度略不足{min_deviation:.0f}度")

        if not feedback_parts:
            if score >= 90:
                return "动作标准，请继续保持！"
            elif score >= 80:
                return "动作良好，略需调整。"
            else:
                return "动作需要改进。"
        else:
            return "，".join(feedback_parts) + f"，当前评分{score}分。"

    def export_settings(self, export_path: str):
        """导出设置到指定路径"""
        try:
            with open(export_path, 'w', encoding='utf-8') as f:
                json.dump(self.settings, f, ensure_ascii=False, indent=2)
            print(f"设置已导出到: {export_path}")
        except Exception as e:
            print(f"导出设置失败: {e}")

    def import_settings(self, import_path: str):
        """从指定路径导入设置"""
        try:
            with open(import_path, 'r', encoding='utf-8') as f:
                imported_settings = json.load(f)
                # 验证导入的设置
                for action, settings in imported_settings.items():
                    if isinstance(settings, dict):
                        self.settings[action] = settings
            print(f"设置已从 {import_path} 导入")
        except Exception as e:
            print(f"导入设置失败: {e}")
