# -*- coding: utf-8 -*-
"""Widget event filters extracted from main.py."""

from PyQt5 import QtCore

class WidgetResizeFilter(QtCore.QObject):
    """控件调整大小的事件过滤器"""

    def __init__(self, widget, display_name):
        super().__init__(widget)
        self.widget = widget
        self.display_name = display_name
        self.resizing = False
        self.resize_edge = None
        self.start_pos = None
        self.start_geometry = None
        self.edge_margin = 20  # 边缘检测范围（像素），增加到20让用户更容易拖动

    def eventFilter(self, obj, event):
        """事件过滤器"""
        if obj != self.widget:
            return False

        event_type = event.type()

        if event_type == QtCore.QEvent.MouseButtonPress:
            # 改用左键，按住Ctrl键或直接在边缘拖动
            if event.button() == QtCore.Qt.LeftButton:
                pos = event.pos()
                edge = self.get_resize_edge(pos)
                if edge:  # 只有在边缘才响应
                    # print(f"[{self.display_name}] 检测到左键按下在边缘")
                    result = self.handle_mouse_press(event)
                    # if result:
                    #     print(f"[{self.display_name}] 开始调整大小")
                    return result

        elif event_type == QtCore.QEvent.MouseMove:
            if self.resizing:
                return self.handle_mouse_move(event)
            else:
                # 更新鼠标样式
                self.update_cursor(event.pos())
                return False

        elif event_type == QtCore.QEvent.MouseButtonRelease:
            if event.button() == QtCore.Qt.LeftButton and self.resizing:
                # print(f"[{self.display_name}] 释放左键")
                return self.handle_mouse_release(event)

        return False

    def handle_mouse_press(self, event):
        """处理鼠标按下"""
        pos = event.pos()
        edge = self.get_resize_edge(pos)

        # print(f"[{self.display_name}] 鼠标位置: {pos.x()}, {pos.y()}")
        # print(f"[{self.display_name}] 控件尺寸: {self.widget.width()}x{self.widget.height()}")
        # print(f"[{self.display_name}] 检测到边缘: {edge}")

        if edge:
            self.resizing = True
            self.resize_edge = edge
            self.start_pos = event.globalPos()
            self.start_geometry = self.widget.geometry()
            # print(f"[{self.display_name}] ✓ 进入调整模式，边缘={edge}")
            return True

        # print(f"[{self.display_name}] ✗ 未在边缘，无法调整")
        return False

    def handle_mouse_move(self, event):
        """处理鼠标移动"""
        if not self.resizing or not self.start_pos:
            return False

        delta = event.globalPos() - self.start_pos
        new_geometry = QtCore.QRect(self.start_geometry)

        # 根据拖动的边缘调整尺寸
        if 'right' in self.resize_edge:
            new_width = max(100, self.start_geometry.width() + delta.x())
            new_geometry.setWidth(new_width)

        if 'bottom' in self.resize_edge:
            new_height = max(100, self.start_geometry.height() + delta.y())
            new_geometry.setHeight(new_height)

        if 'left' in self.resize_edge:
            new_x = self.start_geometry.x() + delta.x()
            new_width = max(100, self.start_geometry.width() - delta.x())
            new_geometry.setX(new_x)
            new_geometry.setWidth(new_width)

        if 'top' in self.resize_edge:
            new_y = self.start_geometry.y() + delta.y()
            new_height = max(100, self.start_geometry.height() - delta.y())
            new_geometry.setY(new_y)
            new_geometry.setHeight(new_height)

        # 应用新尺寸
        self.widget.setMinimumSize(new_geometry.width(), new_geometry.height())
        self.widget.setMaximumSize(new_geometry.width(), new_geometry.height())

        return True

    def handle_mouse_release(self, event):
        """处理鼠标释放"""
        if self.resizing:
            self.resizing = False
            self.resize_edge = None
            self.start_pos = None
            self.start_geometry = None
            self.widget.setCursor(QtCore.Qt.ArrowCursor)
            # print(f"✓ {self.display_name} 调整完成: {self.widget.width()}x{self.widget.height()}")
            return True
        return False

    def get_resize_edge(self, pos):
        """获取鼠标位置对应的边缘"""
        rect = self.widget.rect()
        margin = self.edge_margin

        edges = []

        if pos.x() <= margin:
            edges.append('left')
        elif pos.x() >= rect.width() - margin:
            edges.append('right')

        if pos.y() <= margin:
            edges.append('top')
        elif pos.y() >= rect.height() - margin:
            edges.append('bottom')

        return '_'.join(edges) if edges else None

    def update_cursor(self, pos):
        """更新鼠标样式"""
        edge = self.get_resize_edge(pos)

        if not edge:
            self.widget.setCursor(QtCore.Qt.ArrowCursor)
        elif edge in ['left', 'right']:
            self.widget.setCursor(QtCore.Qt.SizeHorCursor)
        elif edge in ['top', 'bottom']:
            self.widget.setCursor(QtCore.Qt.SizeVerCursor)
        elif edge in ['left_top', 'right_bottom']:
            self.widget.setCursor(QtCore.Qt.SizeFDiagCursor)
        elif edge in ['right_top', 'left_bottom']:
            self.widget.setCursor(QtCore.Qt.SizeBDiagCursor)
