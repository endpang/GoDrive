"""
零位校准展示面板 - 显示电机校准过程和结果
"""

from PyQt6.QtWidgets import (
    QWidget, QVBoxLayout, QHBoxLayout, QGroupBox,
    QLabel, QPushButton, QProgressBar, QTextEdit,
    QGridLayout, QMessageBox
)
from PyQt6.QtCore import Qt, pyqtSignal
from PyQt6.QtGui import QFont


class CalibrationPanel(QWidget):
    """零位校准展示面板"""

    # 信号
    calibrate_requested = pyqtSignal()  # 请求重新校准
    refresh_requested = pyqtSignal()    # 请求刷新数据

    def __init__(self, parent=None):
        super().__init__(parent)
        self._setup_ui()
        self._reset_display()

    def _setup_ui(self):
        """初始化UI"""
        layout = QVBoxLayout(self)

        # 标题
        title = QLabel("⚡ 电气零位校准")
        title.setFont(QFont("Microsoft YaHei", 14, QFont.Weight.Bold))
        title.setAlignment(Qt.AlignmentFlag.AlignCenter)
        layout.addWidget(title)

        # 校准状态组
        status_group = QGroupBox("校准状态")
        status_layout = QGridLayout()

        # 校准状态
        status_layout.addWidget(QLabel("状态:"), 0, 0)
        self.lbl_status = QLabel("未校准")
        self.lbl_status.setStyleSheet("color: red; font-weight: bold;")
        status_layout.addWidget(self.lbl_status, 0, 1)

        # 是否已校准
        status_layout.addWidget(QLabel("校准标志:"), 0, 2)
        self.lbl_calibrated = QLabel("❌")
        status_layout.addWidget(self.lbl_calibrated, 0, 3)

        # 零位偏移
        status_layout.addWidget(QLabel("零位偏移:"), 1, 0)
        self.lbl_offset = QLabel("-- rad")
        self.lbl_offset.setStyleSheet("color: #2196F3; font-weight: bold; font-size: 16px;")
        status_layout.addWidget(self.lbl_offset, 1, 1)

        status_layout.addWidget(QLabel("("), 1, 2)
        self.lbl_offset_deg = QLabel("--°")
        self.lbl_offset_deg.setStyleSheet("color: #666;")
        status_layout.addWidget(self.lbl_offset_deg, 1, 3)

        # 编码器方向
        status_layout.addWidget(QLabel("编码器方向:"), 2, 0)
        self.lbl_direction = QLabel("--")
        status_layout.addWidget(self.lbl_direction, 2, 1)

        # 极对数
        status_layout.addWidget(QLabel("极对数:"), 2, 2)
        self.lbl_pole_pair = QLabel("--")
        status_layout.addWidget(self.lbl_pole_pair, 2, 3)

        status_group.setLayout(status_layout)
        layout.addWidget(status_group)

        # 详细数据组
        detail_group = QGroupBox("校准详细数据")
        detail_layout = QGridLayout()

        # 起始角度
        detail_layout.addWidget(QLabel("起始编码器值:"), 0, 0)
        self.lbl_start_angle = QLabel("--")
        detail_layout.addWidget(self.lbl_start_angle, 0, 1)

        # 结束角度
        detail_layout.addWidget(QLabel("结束编码器值:"), 0, 2)
        self.lbl_end_angle = QLabel("--")
        detail_layout.addWidget(self.lbl_end_angle, 0, 3)

        # 角度差
        detail_layout.addWidget(QLabel("角度差值:"), 1, 0)
        self.lbl_angle_diff = QLabel("--")
        detail_layout.addWidget(self.lbl_angle_diff, 1, 1)

        # 机械角度变化
        detail_layout.addWidget(QLabel("机械角度变化:"), 1, 2)
        self.lbl_mechanical_angle = QLabel("--")
        detail_layout.addWidget(self.lbl_mechanical_angle, 1, 3)

        detail_group.setLayout(detail_layout)
        layout.addWidget(detail_group)

        # 可视化说明
        visual_group = QGroupBox("校准过程说明")
        visual_layout = QVBoxLayout()

        self.text_description = QTextEdit()
        self.text_description.setReadOnly(True)
        self.text_description.setMaximumHeight(100)
        self.text_description.setText(
            "校准过程:\n"
            "1. D轴注入电流锁定转子 (电角度0°)\n"
            "2. 缓慢旋转磁场 (电角度 0° → 180°)\n"
            "3. 记录编码器变化，计算偏移量和方向\n"
            "4. 机械角度转动约 12.8° (180°/14极对)"
        )
        visual_layout.addWidget(self.text_description)

        visual_group.setLayout(visual_layout)
        layout.addWidget(visual_group)

        # 按钮区域
        btn_layout = QHBoxLayout()

        self.btn_refresh = QPushButton("🔄 刷新校准数据")
        self.btn_refresh.setStyleSheet(
            "background-color: #4CAF50; color: white; padding: 10px; font-size: 14px;"
        )
        btn_layout.addWidget(self.btn_refresh)

        self.btn_recalibrate = QPushButton("🔧 重新校准")
        self.btn_recalibrate.setStyleSheet(
            "background-color: #FF9800; color: white; padding: 10px; font-size: 14px;"
        )
        self.btn_recalibrate.setToolTip("注意：重新校准需要重新上电")
        btn_layout.addWidget(self.btn_recalibrate)

        layout.addLayout(btn_layout)

        # 说明标签
        note = QLabel("💡 提示：校准数据在每次上电时自动获取。如需重新校准，请重新上电。")
        note.setStyleSheet("color: #666; font-size: 12px;")
        note.setWordWrap(True)
        layout.addWidget(note)

        layout.addStretch()

        # 连接信号
        self.btn_refresh.clicked.connect(self.refresh_requested.emit)
        self.btn_recalibrate.clicked.connect(self._on_recalibrate)

    def _reset_display(self):
        """重置显示"""
        self.lbl_status.setText("未获取数据")
        self.lbl_status.setStyleSheet("color: gray;")
        self.lbl_calibrated.setText("❓")
        self.lbl_offset.setText("-- rad")
        self.lbl_offset_deg.setText("(--°)")
        self.lbl_direction.setText("--")
        self.lbl_pole_pair.setText("--")
        self.lbl_start_angle.setText("--")
        self.lbl_end_angle.setText("--")
        self.lbl_angle_diff.setText("--")
        self.lbl_mechanical_angle.setText("--")

    def update_calibration(self, calib_data):
        """更新校准数据显示"""
        if calib_data is None:
            self._reset_display()
            return

        # 校准状态
        if calib_data.is_calibrated:
            self.lbl_status.setText("✅ 已校准")
            self.lbl_status.setStyleSheet("color: green; font-weight: bold;")
            self.lbl_calibrated.setText("✅")
        else:
            self.lbl_status.setText("⚠️ 未校准")
            self.lbl_status.setStyleSheet("color: orange; font-weight: bold;")
            self.lbl_calibrated.setText("❌")

        # 零位偏移
        offset_deg = calib_data.offset_elangle * 180 / 3.14159
        self.lbl_offset.setText(f"{calib_data.offset_elangle:.4f} rad")
        self.lbl_offset_deg.setText(f"({offset_deg:.2f}°)")

        # 编码器方向
        if calib_data.reversing == 0:
            self.lbl_direction.setText("正向 ✅")
            self.lbl_direction.setStyleSheet("color: green;")
        else:
            self.lbl_direction.setText("反向 ⚠️")
            self.lbl_direction.setStyleSheet("color: orange;")

        # 极对数
        self.lbl_pole_pair.setText(str(calib_data.pole_pair))

        # 详细数据
        self.lbl_start_angle.setText(str(calib_data.start_angle))
        self.lbl_end_angle.setText(str(calib_data.end_angle))
        self.lbl_angle_diff.setText(str(calib_data.angle_diff))

        # 机械角度变化
        if calib_data.pole_pair > 0:
            mech_angle = 180.0 / calib_data.pole_pair
            self.lbl_mechanical_angle.setText(f"{mech_angle:.2f}°")
        else:
            self.lbl_mechanical_angle.setText("--")

    def _on_recalibrate(self):
        """重新校准按钮点击"""
        reply = QMessageBox.question(
            self,
            "重新校准确认",
            "重新校准需要重新上电电机驱动器。\n\n"
            "请确认：\n"
            "1. 电机已断电\n"
            "2. 负载已卸下或处于安全位置\n"
            "3. 重新上电后将自动执行校准\n\n"
            "是否继续？",
            QMessageBox.StandardButton.Yes | QMessageBox.StandardButton.No
        )

        if reply == QMessageBox.StandardButton.Yes:
            self.calibrate_requested.emit()
