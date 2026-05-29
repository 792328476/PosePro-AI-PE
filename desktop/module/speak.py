try:
    import pyttsx3
except ImportError:
    pyttsx3 = None
from PyQt5.QtCore import QThread


# 初始化tts引擎
if pyttsx3 is not None:
    engine = pyttsx3.init()
    engine.setProperty('voice', 'zh_CN')
else:
    engine = None


class SpeakThread(QThread):
    def __init__(self, text):
        super().__init__()
        self.text = text

    def run(self):
        if engine is None:
            return
        engine.say(self.text)
        engine.runAndWait()



