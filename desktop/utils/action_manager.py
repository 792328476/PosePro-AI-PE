"""
动作映射管理模块
统一管理所有动作的索引、中文名和文件夹名映射关系
确保训练、识别、数据标注等所有环节使用相同的映射
"""

import json
import os

ACTION_MAPPING_FILE = 'action_mapping.json'

def load_action_mapping():
    """加载动作映射配置"""
    try:
        if os.path.exists(ACTION_MAPPING_FILE):
            with open(ACTION_MAPPING_FILE, 'r', encoding='utf-8') as f:
                config = json.load(f)
                return config.get('action_mapping', [])
    except Exception as e:
        print(f"加载动作映射失败: {e}")

    # 如果加载失败，返回默认配置
    return [
        {"index": 0, "chinese_name": "俯卧撑", "folder_name": "fuwochen"},
        {"index": 1, "chinese_name": "仰卧起坐", "folder_name": "yangwoqizuo"},
        {"index": 2, "chinese_name": "引体向上", "folder_name": "yintixiangshang"},
        {"index": 3, "chinese_name": "深蹲", "folder_name": "shendunsquat"},
        {"index": 4, "chinese_name": "开合跳", "folder_name": "kaihetiao"}
    ]

def save_action_mapping(action_mapping):
    """保存动作映射配置"""
    try:
        config = {
            "action_mapping": action_mapping,
            "version": "1.0",
            "last_updated": "2025-01-19"
        }
        with open(ACTION_MAPPING_FILE, 'w', encoding='utf-8') as f:
            json.dump(config, f, ensure_ascii=False, indent=2)
        return True
    except Exception as e:
        print(f"保存动作映射失败: {e}")
        return False

def get_training_order():
    """获取训练时使用的文件夹顺序"""
    mapping = load_action_mapping()
    # 按索引排序，确保顺序正确
    mapping.sort(key=lambda x: x['index'])
    return [item['folder_name'] for item in mapping]

def get_recognition_mapping():
    """获取识别时使用的索引到中文名映射"""
    mapping = load_action_mapping()
    # 按索引排序
    mapping.sort(key=lambda x: x['index'])
    return {item['index']: item['chinese_name'] for item in mapping}

def get_folder_to_chinese_mapping():
    """获取文件夹名到中文名的映射"""
    mapping = load_action_mapping()
    return {item['folder_name']: item['chinese_name'] for item in mapping}

def get_chinese_to_folder_mapping():
    """获取中文名到文件夹名的映射"""
    mapping = load_action_mapping()
    return {item['chinese_name']: item['folder_name'] for item in mapping}

def add_new_action(chinese_name, folder_name=None):
    """添加新动作"""
    mapping = load_action_mapping()

    # 如果没有指定文件夹名，自动生成
    if folder_name is None:
        folder_name = chinese_to_pinyin(chinese_name)

    # 检查是否已存在
    for item in mapping:
        if item['chinese_name'] == chinese_name:
            print(f"动作 '{chinese_name}' 已存在")
            return False
        if item['folder_name'] == folder_name:
            print(f"文件夹名 '{folder_name}' 已被使用")
            return False

    # 获取新索引
    max_index = max([item['index'] for item in mapping]) if mapping else -1
    new_index = max_index + 1

    # 添加新动作
    new_action = {
        "index": new_index,
        "chinese_name": chinese_name,
        "folder_name": folder_name
    }
    mapping.append(new_action)

    # 保存
    if save_action_mapping(mapping):
        print(f"成功添加动作: {chinese_name} -> {folder_name} (索引{new_index})")
        return True
    return False

def remove_action(chinese_name):
    """删除动作"""
    mapping = load_action_mapping()

    # 找到要删除的动作
    for i, item in enumerate(mapping):
        if item['chinese_name'] == chinese_name:
            removed_item = mapping.pop(i)

            # 重新整理索引（后面的索引都减1）
            for j in range(i, len(mapping)):
                mapping[j]['index'] = j

            # 保存
            if save_action_mapping(mapping):
                print(f"成功删除动作: {chinese_name}")
                return True
            return False

    print(f"动作 '{chinese_name}' 不存在")
    return False

def chinese_to_pinyin(chinese_text):
    """中文转拼音（简化版）"""
    pinyin_map = {
        '俯卧撑': 'fuwochen',
        '仰卧起坐': 'yangwoqizuo',
        '引体向上': 'yintixiangshang',
        '深蹲': 'shendunsquat',
        '开合跳': 'kaihetiao',
        '平板支撑': 'pingbanzhicheng',
        '波比跳': 'bobotiao',
        '卷腹': 'juanfu',
        '高抬腿': 'gaotaitui',
        '登山跑': 'dengshanpao'
    }

    if chinese_text in pinyin_map:
        return pinyin_map[chinese_text]

    # 简单转换逻辑
    result = ""
    for char in chinese_text:
        if '\u4e00' <= char <= '\u9fff':  # 中文字符
            result += "action"
        elif char.isalnum():
            result += char.lower()

    if not result or result == "action":
        import hashlib
        result = "action_" + hashlib.md5(chinese_text.encode('utf-8')).hexdigest()[:8]

    return result

def print_action_mapping():
    """打印当前动作映射"""
    mapping = load_action_mapping()
    mapping.sort(key=lambda x: x['index'])

    print("当前动作映射:")
    for item in mapping:
        print(f"  索引{item['index']}: {item['chinese_name']} -> {item['folder_name']}")

if __name__ == "__main__":
    # 测试功能
    print_action_mapping()