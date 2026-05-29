
from PyQt5.QtWidgets import  QDialog, QLineEdit, QHBoxLayout

from PyQt5.QtWidgets import QPushButton, QVBoxLayout

from PyQt5.QtCore import pyqtSlot


class RtspDialog(QDialog):
    def __init__(self, parent=None):
        super().__init__(parent)
        self.setWindowTitle("设置 RTSP")
        self.initUI()

    def initUI(self):
        layout = QVBoxLayout()

        self.lineEdit = QLineEdit(self)
        layout.addWidget(self.lineEdit)

        btn_layout = QHBoxLayout()
        btn_default = QPushButton("默认 RTSP", self)
        btn_default.clicked.connect(self.on_default_clicked)
        btn_custom = QPushButton("自定义 RTSP", self)
        btn_custom.clicked.connect(self.on_custom_clicked)
        btn_layout.addWidget(btn_default)
        btn_layout.addWidget(btn_custom)
        layout.addLayout(btn_layout)
        self.setLayout(layout)

    @pyqtSlot()
    def on_default_clicked(self):
        self.rtsp_value = "rtsp://admin:CYMXSQ@192.168.101.16:554/h264/ch1/main/av_stream"  # 这里应该是父窗口的rtsp值
        self.accept()

    @pyqtSlot()
    def on_custom_clicked(self):
        text = self.lineEdit.text()
        if not text:
            # 报错处理
            print("错误：RTSP URL 不能为空！")
        else:
            self.rtsp_value = text
            self.accept()