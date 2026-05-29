import os
from pathlib import Path
import numpy as np
import torch
from torch.utils.data import Dataset, DataLoader
import shutil
import torch.nn as nn
import torch.optim as optim
import time

from models.lstm_model import LSTMModel
from tools.export_to_onnx import export_to_onnx


# 自定义数据集类
class ActionDataset(Dataset):
    def __init__(self, data_dir, transform=None):
        self.data_dir = data_dir
        self.file_list = []
        self.labels = []
        action_labels = {}
        label = 0

        # 遍历文件夹，获取文件路径和对应的标签
        # 使用内嵌的统一动作映射（避免导入问题）

        def load_training_order():
            """内嵌的动作映射加载函数"""
            import json
            ACTION_MAPPING_FILE = 'action_mapping.json'

            try:
                if os.path.exists(ACTION_MAPPING_FILE):
                    with open(ACTION_MAPPING_FILE, 'r', encoding='utf-8') as f:
                        config = json.load(f)
                        mapping = config.get('action_mapping', [])
                        # 按索引排序
                        mapping.sort(key=lambda x: x['index'])
                        return [item['folder_name'] for item in mapping]
            except Exception as e:
                print(f"读取动作映射文件失败: {e}")

            # 默认顺序
            return ['fuwochen', 'yangwoqizuo', 'yintixiangshang', 'shendunsquat', 'kaihetiao']

        # 获取统一的训练顺序
        actions = load_training_order()

        # 验证文件夹是否存在，只保留存在的文件夹
        valid_actions = []
        for folder_name in actions:
            folder_path = os.path.join(data_dir, folder_name)
            if os.path.exists(folder_path) and os.path.isdir(folder_path):
                valid_actions.append(folder_name)
                print(f"✓ 训练文件夹: {folder_name}")
            else:
                print(f"✗ 文件夹不存在，跳过: {folder_name}")

        actions = valid_actions
        print(f"=== 最终训练顺序: {actions} ===")

        if not actions:
            print("错误：没有找到任何有效的训练文件夹！")
            return

        for action in actions:
            action_path = os.path.join(data_dir, action)
            if os.path.isdir(action_path):
                action_labels[action] = label
                label += 1
                for file in os.listdir(action_path):
                    file_path = os.path.join(action_path, file)
                    if file.endswith('.npy'):
                        self.file_list.append(file_path)
                        self.labels.append(action_labels[action])

        self.transform = transform

    def __len__(self):
        return len(self.file_list)

    def __getitem__(self, idx):
        file_path = self.file_list[idx]
        try:
            data = np.load(file_path)

            # 数据验证
            if data.shape != (33, 3):
                raise ValueError(f"数据形状不正确: {data.shape}, 期望: (33, 3), 文件: {file_path}")

            # 检查是否有NaN或无穷大值
            if np.isnan(data).any() or np.isinf(data).any():
                raise ValueError(f"数据包含NaN或无穷大值, 文件: {file_path}")

            label = self.labels[idx]
            data = torch.tensor(data, dtype=torch.float32)
            label = torch.tensor(label, dtype=torch.long)

            if self.transform:
                data = self.transform(data)

            return data, label

        except Exception as e:
            print(f"加载数据文件失败: {file_path}, 错误: {str(e)}")
            # 返回一个默认的空数据
            data = torch.zeros((33, 3), dtype=torch.float32)
            label = torch.tensor(0, dtype=torch.long)
            return data, label

# 定义 LSTM 模型
    def forward(self, x):
        h0 = torch.zeros(self.num_layers, x.size(0), self.hidden_size).to(x.device)
        c0 = torch.zeros(self.num_layers, x.size(0), self.hidden_size).to(x.device)

        out, _ = self.lstm(x, (h0, c0))

        out = self.fc(out[:, -1, :])
        return out

def train_lstm_model(data_dir, batch_size=32, hidden_size=64, num_layers=2,
                     learning_rate=0.001, num_epochs=10, output_callback=None):
    """训练LSTM模型"""

    def log(message):
        if output_callback:
            output_callback(message)
        else:
            print(message)

    try:
        log("开始初始化训练数据...")

        # 首先扫描训练目录，显示发现的动作类别
        log("正在扫描训练数据目录...")
        if not os.path.exists(data_dir):
            log(f"错误：训练数据目录不存在: {data_dir}")
            return

        # 按字母顺序获取所有动作文件夹
        action_folders = sorted([name for name in os.listdir(data_dir)
                                if os.path.isdir(os.path.join(data_dir, name))])

        if not action_folders:
            log("错误：未找到任何动作文件夹，请先进行数据标注")
            return

        log(f"发现 {len(action_folders)} 个动作类别:")
        for i, folder in enumerate(action_folders):
            folder_path = os.path.join(data_dir, folder)
            npy_files = [f for f in os.listdir(folder_path) if f.endswith('.npy')]
            log(f"  索引{i}: {folder} ({len(npy_files)} 个样本)")

        log("动作类别扫描完成，开始加载数据...")

        # 数据加载
        dataset = ActionDataset(data_dir)
        if len(dataset) == 0:
            log("错误：未找到训练数据，请先进行数据标注")
            return

        log("创建数据加载器...")
        dataloader = DataLoader(dataset, batch_size=batch_size, shuffle=True)

    except Exception as e:
        log(f"数据加载失败: {str(e)}")
        log(f"错误类型: {type(e).__name__}")
        import traceback
        log(f"详细错误信息: {traceback.format_exc()}")
        return

    try:
        # 模型参数
        input_size = 3  # 每个时间步的输入大小，因为每个关节点有 x, y, z 三个坐标
        num_classes = len(set(dataset.labels))

        log(f"数据集大小: {len(dataset)}")
        log(f"类别数量: {num_classes}")
        log(f"批次大小: {batch_size}")

        # 检查数据维度一致性
        log("检查数据格式...")
        sample_data, sample_label = dataset[0]
        log(f"样本数据形状: {sample_data.shape}")
        log(f"样本标签: {sample_label}")

        log("初始化模型...")
        # 初始化模型、损失函数和优化器
        model = LSTMModel(input_size, hidden_size, num_layers, num_classes)
        criterion = nn.CrossEntropyLoss()
        optimizer = optim.Adam(model.parameters(), lr=learning_rate)
        total_batches = len(dataloader)
        progress_interval = max(1, total_batches // 10)

        log("开始训练模型...")
        # 训练模型
        for epoch in range(num_epochs):
            try:
                epoch_start = time.time()
                running_loss = 0.0
                for i, (data, labels) in enumerate(dataloader):
                    optimizer.zero_grad()

                    outputs = model(data)
                    loss = criterion(outputs, labels)
                    loss.backward()
                    optimizer.step()

                    running_loss += loss.item()
                    batch_no = i + 1
                    if batch_no == 1 or batch_no % progress_interval == 0 or batch_no == total_batches:
                        avg_loss = running_loss / batch_no
                        percent = batch_no / total_batches * 100 if total_batches else 100
                        log(
                            f"Training progress: epoch {epoch + 1}/{num_epochs}, "
                            f"batch {batch_no}/{total_batches} ({percent:.1f}%), "
                            f"avg_loss={avg_loss:.4f}"
                        )

                epoch_loss = running_loss / len(dataloader)
                log(f'训练轮次 {epoch + 1}/{num_epochs}, 损失: {epoch_loss:.4f}')

            except Exception as e:
                log(f"训练第{epoch + 1}轮出错: {str(e)}")
                log(f"错误类型: {type(e).__name__}")
                import traceback
                log(f"详细错误信息: {traceback.format_exc()}")
                return

    except Exception as e:
        log(f"模型初始化失败: {str(e)}")
        log(f"错误类型: {type(e).__name__}")
        import traceback
        log(f"详细错误信息: {traceback.format_exc()}")
        return

    try:
        log("开始评估模型...")
        # 评估模型
        model.eval()
        correct = 0
        total = 0
        with torch.no_grad():
            for data, labels in dataloader:
                outputs = model(data)
                _, predicted = torch.max(outputs.data, 1)
                total += labels.size(0)
                correct += (predicted == labels).sum().item()

        accuracy = 100 * correct / total
        log(f'模型准确率: {accuracy:.2f}%')

        log("保存模型权重...")
        # 保存训练后的权重文件
        weights_dir = Path('weights')
        weights_dir.mkdir(parents=True, exist_ok=True)
        weight_file_path = weights_dir / 'lstm_model_weights.pth'
        torch.save(model.state_dict(), weight_file_path)
        log(f'模型权重已保存到: {weight_file_path}')

        legacy_path = Path('utils') / 'lstm_model_weights.pth'
        try:
            legacy_path.parent.mkdir(parents=True, exist_ok=True)
            shutil.copy2(weight_file_path, legacy_path)
            log(f"已同步备份到: {legacy_path}")
        except Exception as exc:
            log(f"备份权重到 utils 目录失败: {exc}")

        try:
            artifacts_dir = Path('artifacts')
            artifacts_dir.mkdir(parents=True, exist_ok=True)
            export_to_onnx(
                weights_path=weight_file_path,
                output_path=artifacts_dir / 'lstm_model.onnx',
                input_size=input_size,
                hidden_size=hidden_size,
                num_layers=num_layers,
                num_classes=num_classes,
                seq_length=sample_data.shape[0],
                verify=False,
                action_mapping_path=Path('action_mapping.json'),
            )
            log(f"ONNX 模型已导出到: {artifacts_dir / 'lstm_model.onnx'}")
        except Exception as exc:
            log(f"导出 ONNX 失败: {exc}")

        log("训练完成!")

    except Exception as e:
        log(f"模型评估或保存失败: {str(e)}")
        log(f"错误类型: {type(e).__name__}")
        import traceback
        log(f"详细错误信息: {traceback.format_exc()}")
