"""
极对数调试面板 - GoDrive 简化版
用于显示极对数信息（完整调试功能在 Studio 中）
"""

from PyQt6.QtWidgets import (
    QWidget, QVBoxLayout, QHBoxLayout, QGroupBox,
    QLabel, QPushButton, QGridLayout, QTextEdit
)
from PyQt6.QtCore import Qt, pyqtSignal
from PyQt6.QtGui import QFont


class PPDebugPanel(QWidget):
    """极对数调试面板 - 显示极对数信息"""

    refresh_requested = pyqtSignal()  # 请求刷新数据

    def __init__(self, parent=None):
        super().__init__(parent)
        self._setup_ui()
        self._reset_display()

    def _setup_ui(self):
        """设置UI"""
        layout = QVBoxLayout(self)

        # 标题
        title = QLabel("🧲 极对数调试")
        title.setFont(QFont("Microsoft YaHei", 14, QFont.Weight.Bold))
        title.setAlignment(Qt.AlignmentFlag.AlignCenter)
        layout.addWidget(title)

        # 说明
        note = QLabel("💡 提示：极对数用于计算电气角度和机械角度的转换关系")
        note.setStyleSheet("color: #666; font-size: 12px;")
        note.setWordWrap(True)
        layout.addWidget(note)

        # 极对数显示组
        info_group = QGroupBox("极对数信息")
        info_layout = QGridLayout()

        info_layout.addWidget(QLabel("当前极对数:"), 0, 0)
        self.lbl_pole_pair = QLabel("--")
        self.lbl_pole_pair.setFont(QFont("Microsoft YaHei", 16, QFont.Weight.Bold))
        self.lbl_pole_pair.setStyleSheet("color: #2196F3;")
        info_layout.addWidget(self.lbl_pole_pair, 0, 1)

        info_layout.addWidget(QLabel("电气角度/机械角度:"), 1, 0)
        self.lbl_ratio = QLabel("--")
        info_layout.addWidget(self.lbl_ratio, 1, 1)

        info_layout.addWidget(QLabel("机械角度/电气角度:"), 2, 0)
        self.lbl_ratio_inv = QLabel("--")
        info_layout.addWidget(self.lbl_ratio_inv, 2, 1)

        info_group.setLayout(info_layout)
        layout.addWidget(info_group)

        # 按钮
        btn_layout = QHBoxLayout()
        self.btn_refresh = QPushButton("🔄 刷新数据")
        self.btn_refresh.setStyleSheet(
            "background-color: #4CAF50; color: white; padding: 10px; font-size: 14px;"
        )
        self.btn_refresh.clicked.connect(self.refresh_requested.emit)
        btn_layout.addWidget(self.btn_refresh)
        btn_layout.addStretch()
        layout.addLayout(btn_layout)

        # 计算说明
        calc_group = QGroupBox("计算公式")
        calc_layout = QVBoxLayout()

        calc_text = QLabel(
            "电气角度 = 机械角度 × 极对数\n"
            "机械角度 = 电气角度 / 极对数\n\n"
            "示例（14极对数）:\n"
            "• 电机转1圈(360°机械) = 14 × 360° = 5040° 电气角度\n"
            "• 1rad 机械 = 14 rad 电气"
        )
        calc_text.setStyleSheet("color: #666; font-family: Consolas, monospace;")
        calc_layout.addWidget(calc_text)
        calc_group.setLayout(calc_layout)
        layout.addWidget(calc_group)

        # 说明文本
        help_text = QLabel(
            "使用说明:\n"
            "1. 极对数由校准过程自动识别并存储\n"
            "2. 如需修改极对数，请重新执行零位校准\n"
            "3. 完整的极对数调试功能请在 Studio 中使用"
        )
        help_text.setStyleSheet("color: #666; font-size: 11px;")
        layout.addWidget(help_text)

        layout.addStretch()

    def _reset_display(self):
        """重置显示"""
        self.lbl_pole_pair.setText("--")
        self.lbl_ratio.setText("--")
        self.lbl_ratio_inv.setText("--")

    def update_pole_pair(self, pole_pair: int):
        """更新极对数显示"""
        if pole_pair <= 0:
            self._reset_display()
            return

        self.lbl_pole_pair.setText(str(pole_pair))
        self.lbl_ratio.setText(f"1:{pole_pair}")
        self.lbl_ratio_inv.setText(f"1/{pole_pair:.4f}")
