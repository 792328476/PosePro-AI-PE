from PyQt5.QtCore import QThread, pyqtSignal
from utils.train_module import train_lstm_model

class TrainThread(QThread):
    # 信号定义
    training_log = pyqtSignal(str)  # 训练日志信号
    training_finished = pyqtSignal()  # 训练完成信号
    training_error = pyqtSignal(str)  # 训练出错信号

    def __init__(self, training_params):
        super().__init__()
        self.training_params = training_params
        self.is_cancelled = False

    def run(self):
        """在后台线程中运行训练"""
        try:
            # 使用信号安全地发送日志到UI线程
            def log_callback(message):
                if not self.is_cancelled:
                    self.training_log.emit(message)

            self.training_log.emit("=== 开始LSTM模型训练 ===")
            self.training_log.emit(f"训练参数: batch_size={self.training_params['batch_size']}, hidden_size={self.training_params['hidden_size']}, num_layers={self.training_params['num_layers']}, learning_rate={self.training_params['learning_rate']}, num_epochs={self.training_params['num_epochs']}")

            # 调用原有的训练函数，完全保持功能不变
            train_lstm_model(
                data_dir='./utils/video',
                batch_size=self.training_params['batch_size'],
                hidden_size=self.training_params['hidden_size'],
                num_layers=self.training_params['num_layers'],
                learning_rate=self.training_params['learning_rate'],
                num_epochs=self.training_params['num_epochs'],
                output_callback=log_callback
            )

            if not self.is_cancelled:
                self.training_log.emit("=== 训练流程完成 ===")
                self.training_finished.emit()

        except Exception as e:
            if not self.is_cancelled:
                import traceback
                error_msg = f"训练线程异常: {str(e)}\n错误类型: {type(e).__name__}\n详细信息: {traceback.format_exc()}"
                self.training_log.emit(error_msg)
                self.training_error.emit(str(e))

    def cancel_training(self):
        """取消训练"""
        self.is_cancelled = True
        self.quit()
        self.wait()