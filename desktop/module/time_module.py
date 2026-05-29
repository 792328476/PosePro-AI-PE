# time_check_module.py
import sys
import sqlite3
import pandas as pd
from PyQt5.QtCore import QDateTime
from PyQt5.QtWidgets import QMessageBox


def time_window(MAC):
    sql_str = "select DateTime from time1 limit 1 offset 0"
    connect = sqlite3.connect("./mac_pw/acount_time.db")
    deadline = connect.execute(sql_str)
    deadline = pd.DataFrame(deadline)
    deadline = deadline.iloc[0, 0]
    deadline = QDateTime.fromString(deadline, "yyyy-MM-dd hh:mm:ss")
    currentDateTime = QDateTime.currentDateTime()

    if currentDateTime <= deadline:
        print("允许登陆时间范围内")
        MAC.show()
    else:
        QMessageBox.warning(None, '警告', '软件已超过有效使用期限，请与开发者联系！')