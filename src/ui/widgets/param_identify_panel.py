"""
电机参数识别面板 - GoDrive 简化版
显示电机电气参数，测量功能在高级版本中可用
"""

import logging
from PyQt6.QtWidgets import (
    QWidget, QVBoxLayout, QHBoxLayout, QGroupBox,
    QPushButton, QLabel, QGridLayout,
    QTableWidget, QTableWidgetItem, QHeaderView
)
from PyQt6.QtCore import Qt, pyqtSignal
from PyQt6.QtGui import QFont

logger = logging.getLogger('ParamIdentifyPanel')


class ParamIdentifyPanel(QWidget):
    """电机参数识别面板 - 显示从电机读取的电气参数"""

    refresh_requested = pyqtSignal()  # 请求刷新参数

    def __init__(self, parent=None):
        super().__init__(parent)
        self._setup_ui()
        self._reset_display()

    def _setup_ui(self):
        """初始化UI"""
        layout = QVBoxLayout(self)

        # 标题
        title = QLabel("🔧 电机参数识别")
        title.setFont(QFont("Microsoft YaHei", 14, QFont.Weight.Bold))
        title.setAlignment(Qt.AlignmentFlag.AlignCenter)
        layout.addWidget(title)

        # 说明标签
        note = QLabel("💡 提示：点击刷新按钮从电机获取电气参数")
        note.setStyleSheet("color: #666; font-size: 12px;")
        note.setWordWrap(True)
        layout.addWidget(note)

        # 按钮区域
        btn_layout = QHBoxLayout()

        self.btn_refresh = QPushButton("🔄 刷新参数")
        self.btn_refresh.setStyleSheet(
            "background-color: #4CAF50; color: white; padding: 10px; font-size: 14px;"
        )
        self.btn_refresh.clicked.connect(self.refresh_requested.emit)
        btn_layout.addWidget(self.btn_refresh)
        btn_layout.addStretch()

        layout.addLayout(btn_layout)

        # 参数显示组
        result_group = QGroupBox("电机电气参数")
        result_layout = QVBoxLayout()

        self.result_table = QTableWidget(13, 2)
        self.result_table.setHorizontalHeaderLabels(["参数", "数值"])
        self.result_table.horizontalHeader().setSectionResizeMode(QHeaderView.ResizeMode.Stretch)
        self.result_table.setEditTriggers(QTableWidget.EditTrigger.NoEditTriggers)

        # 设置参数列表
        params = [
            ("相电阻 (Ω)", "--"),
            ("D轴电感 (H)", "--"),
            ("Q轴电感 (H)", "--"),
            ("极对数", "--"),
            ("编码器分辨率", "--"),
            ("编码器方向", "--"),
            ("编码器零位偏移 (rad)", "--"),
            ("磁链 (Wb)", "--"),
            ("反电动势常数", "--"),
            ("转矩常数 (N·m/A)", "--"),
            ("转子惯量 (kg·m²)", "--"),
            ("额定电流 (A)", "--"),
            ("额定电压 (V)", "--")
        ]
        for i, (name, value) in enumerate(params):
            self.result_table.setItem(i, 0, QTableWidgetItem(name))
            self.result_table.setItem(i, 1, QTableWidgetItem(value))

        result_layout.addWidget(self.result_table)
        result_group.setLayout(result_layout)
        layout.addWidget(result_group, stretch=1)

        # 参数说明组
        desc_group = QGroupBox("参数说明")
        desc_layout = QVBoxLayout()

        desc_text = QLabel(
            "• 相电阻: 电机相线间电阻\n"
            "• D/Q轴电感: 直轴/交轴电感\n"
            "• 极对数: 电机磁极对数\n"
            "• 磁链: 永磁体磁链\n"
            "• 反电动势常数: 速度-电压转换系数\n"
            "• 转矩常数: 电流-转矩转换系数"
        )
        desc_text.setStyleSheet("color: #666; font-size: 11px;")
        desc_layout.addWidget(desc_text)
        desc_group.setLayout(desc_layout)
        layout.addWidget(desc_group)

        layout.addStretch()

    def _reset_display(self):
        """重置显示"""
        values = ["--"] * 13
        for i, value in enumerate(values):
            self.result_table.setItem(i, 1, QTableWidgetItem(value))

    def update_params(self, params):
        """更新电机参数显示"""
        if params is None:
            self._reset_display()
            return

        # 更新表格
        values = [
            f"{params.phase_resistance:.4f}" if params.phase_resistance > 0 else "--",
            f"{params.inductance_d:.6f}" if params.inductance_d > 0 else "--",
            f"{params.inductance_q:.6f}" if params.inductance_q > 0 else "--",
            str(params.pole_pair) if params.pole_pair > 0 else "--",
            str(params.encoder_resolution) if params.encoder_resolution > 0 else "--",
            "正向" if params.encoder_direction > 0 else "反向" if params.encoder_direction < 0 else "--",
            f"{params.encoder_offset:.4f}" if params.encoder_offset != 0 else "--",
            f"{params.flux_linkage:.6f}" if params.flux_linkage > 0 else "--",
            f"{params.back_emf_constant:.4f}" if params.back_emf_constant > 0 else "--",
            f"{params.torque_constant:.4f}" if params.torque_constant > 0 else "--",
            f"{params.rotor_inertia:.6f}" if params.rotor_inertia > 0 else "--",
            f"{params.rated_current:.2f}" if params.rated_current > 0 else "--",
            f"{params.rated_voltage:.2f}" if params.rated_voltage > 0 else "--"
        ]

        for i, value in enumerate(values):
            self.result_table.setItem(i, 1, QTableWidgetItem(value))
