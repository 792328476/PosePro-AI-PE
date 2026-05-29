#!/usr/bin/env python
# -*- coding: utf-8 -*-
"""
验证训练和识别映射的一致性
"""

import json
import os

def load_action_mapping():
    """加载动作映射配置"""
    ACTION_MAPPING_FILE = 'action_mapping.json'

    try:
        if os.path.exists(ACTION_MAPPING_FILE):
            with open(ACTION_MAPPING_FILE, 'r', encoding='utf-8') as f:
                config = json.load(f)
                mapping = config.get('action_mapping', [])
                # 按索引排序
                mapping.sort(key=lambda x: x['index'])
                return mapping
    except Exception as e:
        print(f"读取映射文件失败: {e}")

    return []

def verify_mapping():
    """验证映射一致性"""
    print("=== 动作映射验证 ===")

    mapping = load_action_mapping()

    if not mapping:
        print("❌ 无法加载动作映射！")
        return False

    print("✅ 动作映射配置:")
    training_order = []
    recognition_mapping = {}

    for item in mapping:
        index = item['index']
        chinese_name = item['chinese_name']
        folder_name = item['folder_name']

        training_order.append(folder_name)
        recognition_mapping[index] = chinese_name

        print(f"  索引{index}: {chinese_name} -> {folder_name}")

    print(f"\n✅ 训练顺序: {training_order}")
    print(f"✅ 识别映射: {recognition_mapping}")

    # 验证文件夹是否存在
    print(f"\n=== 文件夹验证 ===")
    data_dir = './utils/video'
    all_exists = True

    for folder_name in training_order:
        folder_path = os.path.join(data_dir, folder_name)
        if os.path.exists(folder_path) and os.path.isdir(folder_path):
            # 统计样本数量
            npy_files = [f for f in os.listdir(folder_path) if f.endswith('.npy')]
            print(f"  ✅ {folder_name} ({len(npy_files)} 个样本)")
        else:
            print(f"  ❌ {folder_name} (文件夹不存在)")
            all_exists = False

    if all_exists:
        print("\n🎉 所有验证通过！训练和识别将使用完全一致的映射。")
        return True
    else:
        print("\n⚠️  存在缺失的文件夹，请检查数据标注。")
        return False

if __name__ == "__main__":
    verify_mapping()