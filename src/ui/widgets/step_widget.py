"""
StepWidget - 单步状态组件

显示单个诊断步骤的状态（等待/进行中/成功/失败）
支持状态切换动画和排查按钮
"""

from enum import Enum
from PyQt6.QtWidgets import (
    QFrame, QHBoxLayout, QVBoxLayout, QLabel, QPushButton, QSizePolicy
)
from PyQt6.QtCore import Qt, pyqtSignal, QPropertyAnimation, QEasingCurve
from PyQt6.QtGui import QColor


class StepStatus(Enum):
    """步骤状态枚举"""
    PENDING = "pending"    # 等待 ⏳
    RUNNING = "running"    # 进行中 🔄
    SUCCESS = "success"    # 成功 ✅
    FAILED = "failed"      # 失败 ❌


class StepWidget(QFrame):
    """
    单步状态组件

    显示步骤编号、标题、描述和状态图标
    失败时显示"排查"按钮
    """

    # 信号
    action_clicked = pyqtSignal()  # 排查按钮点击

    # 状态图标
    STATUS_ICONS = {
        StepStatus.PENDING: "⏳",
        StepStatus.RUNNING: "🔄",
        StepStatus.SUCCESS: "✅",
        StepStatus.FAILED: "❌"
    }

    # 状态颜色（边框和背景）
    STATUS_COLORS = {
        StepStatus.PENDING: ("#9e9e9e", "#f5f5f5"),   # 灰色边框，浅灰背景
        StepStatus.RUNNING: ("#2196f3", "#e3f2fd"),   # 蓝色边框，浅蓝背景
        StepStatus.SUCCESS: ("#4caf50", "#e8f5e9"),   # 绿色边框，浅绿背景
        StepStatus.FAILED:  ("#f44336", "#ffebee")    # 红色边框，浅红背景
    }

    def __init__(self, step_number: int, title: str = "", description: str = "", parent=None):
        """
        初始化步骤组件

        Args:
            step_number: 步骤编号（1-6）
            title: 步骤标题
            description: 步骤描述
            parent: 父控件
        """
        super().__init__(parent)

        self._step_number = step_number
        self._title = title
        self._description = description
        self._status = StepStatus.PENDING
        self._detail = ""

        self._setup_ui()
        self._apply_status_style()

    def _setup_ui(self):
        """初始化UI布局"""
        # 主布局 - 水平排列
        self.main_layout = QHBoxLayout(self)
        self.main_layout.setContentsMargins(15, 10, 15, 10)
        self.main_layout.setSpacing(15)

        # 左侧：步骤编号（圆形）
        self.number_label = QLabel(str(self._step_number))
        self.number_label.setAlignment(Qt.AlignmentFlag.AlignCenter)
        self.number_label.setFixedSize(36, 36)
        self.number_label.setStyleSheet("""
            QLabel {
                background-color: #757575;
                color: white;
                border-radius: 18px;
                font-weight: bold;
                font-size: 14px;
            }
        """)
        self.main_layout.addWidget(self.number_label)

        # 中间：标题和描述（垂直布局）
        self.text_layout = QVBoxLayout()
        self.text_layout.setSpacing(4)

        self.title_label = QLabel(self._title)
        self.title_label.setStyleSheet("""
            QLabel {
                font-weight: bold;
                font-size: 14px;
                color: #212121;
            }
        """)
        self.text_layout.addWidget(self.title_label)

        self.desc_label = QLabel(self._description)
        self.desc_label.setStyleSheet("""
            QLabel {
                font-size: 12px;
                color: #757575;
            }
        """)
        self.text_layout.addWidget(self.desc_label)

        # 详情标签（动态显示状态详情）
        self.detail_label = QLabel("")
        self.detail_label.setStyleSheet("""
            QLabel {
                font-size: 11px;
                color: #9e9e9e;
                font-style: italic;
            }
        """)
        self.detail_label.hide()
        self.text_layout.addWidget(self.detail_label)

        self.main_layout.addLayout(self.text_layout, stretch=1)

        # 右侧：状态图标和排查按钮
        self.right_layout = QVBoxLayout()
        self.right_layout.setAlignment(Qt.AlignmentFlag.AlignCenter)

        # 状态图标
        self.icon_label = QLabel(self.STATUS_ICONS[StepStatus.PENDING])
        self.icon_label.setStyleSheet("font-size: 24px;")
        self.icon_label.setAlignment(Qt.AlignmentFlag.AlignCenter)
        self.right_layout.addWidget(self.icon_label)

        # 排查按钮（默认隐藏）
        self.action_button = QPushButton("排查")
        self.action_button.setFixedSize(60, 28)
        self.action_button.setStyleSheet("""
            QPushButton {
                background-color: #f44336;
                color: white;
                border: none;
                border-radius: 4px;
                font-size: 12px;
                font-weight: bold;
            }
            QPushButton:hover {
                background-color: #d32f2f;
            }
            QPushButton:pressed {
                background-color: #b71c1c;
            }
        """)
        self.action_button.hide()
        self.action_button.clicked.connect(self.action_clicked.emit)
        self.right_layout.addWidget(self.action_button)

        self.main_layout.addLayout(self.right_layout)

        # 设置基础样式
        self.setStyleSheet("""
            StepWidget {
                border: 2px solid #e0e0e0;
                border-radius: 8px;
                background-color: #fafafa;
            }
        """)

        # 设置最小高度
        self.setMinimumHeight(70)
        self.setMaximumHeight(100)

        # 设置尺寸策略
        self.setSizePolicy(QSizePolicy.Policy.Expanding, QSizePolicy.Policy.Fixed)

    def _apply_status_style(self):
        """应用当前状态的样式"""
        border_color, bg_color = self.STATUS_COLORS[self._status]

        # 更新边框和背景色
        self.setStyleSheet(f"""
            StepWidget {{
                border: 2px solid {border_color};
                border-radius: 8px;
                background-color: {bg_color};
            }}
        """)

        # 更新编号圆圈颜色
        number_bg = {
            StepStatus.PENDING: "#9e9e9e",
            StepStatus.RUNNING: "#2196f3",
            StepStatus.SUCCESS: "#4caf50",
            StepStatus.FAILED: "#f44336"
        }[self._status]

        self.number_label.setStyleSheet(f"""
            QLabel {{
                background-color: {number_bg};
                color: white;
                border-radius: 18px;
                font-weight: bold;
                font-size: 14px;
            }}
        """)

        # 更新图标
        self.icon_label.setText(self.STATUS_ICONS[self._status])

        # 运行动画（可选）
        if self._status == StepStatus.RUNNING:
            self._start_running_animation()
        else:
            self._stop_running_animation()

        # 显示/隐藏排查按钮
        if self._status == StepStatus.FAILED:
            self.action_button.show()
            self.icon_label.hide()
        else:
            self.action_button.hide()
            self.icon_label.show()

    def _start_running_animation(self):
        """开始运行中的旋转动画"""
        # 创建透明度动画效果
        self._animation = QPropertyAnimation(self.icon_label, b"styleSheet")
        self._animation.setDuration(1000)
        self._animation.setStartValue("font-size: 24px; opacity: 1.0;")
        self._animation.setEndValue("font-size: 24px; opacity: 0.5;")
        self._animation.setEasingCurve(QEasingCurve.Type.InOutQuad)
        self._animation.setLoopCount(-1)  # 无限循环
        self._animation.start()

    def _stop_running_animation(self):
        """停止运行动画"""
        if hasattr(self, '_animation') and self._animation:
            self._animation.stop()

    # ==================== 公共接口 ====================

    def set_status(self, status: StepStatus, detail: str = ""):
        """
        设置步骤状态

        Args:
            status: 新状态
            detail: 状态详情（可选，如错误信息）
        """
        if status != self._status or detail != self._detail:
            self._status = status
            self._detail = detail

            # 更新详情标签
            if detail:
                self.detail_label.setText(detail)
                self.detail_label.show()
            else:
                self.detail_label.hide()

            # 应用新样式
            self._apply_status_style()

    def set_title(self, title: str):
        """
        设置步骤标题

        Args:
            title: 标题文本
        """
        self._title = title
        self.title_label.setText(title)

    def set_description(self, desc: str):
        """
        设置步骤描述

        Args:
            desc: 描述文本
        """
        self._description = desc
        self.desc_label.setText(desc)

    def get_status(self) -> StepStatus:
        """获取当前状态"""
        return self._status

    def reset(self):
        """重置为初始状态（PENDING）"""
        self.set_status(StepStatus.PENDING)
        self._detail = ""
        self.detail_label.hide()


# ==================== 测试代码 ====================

if __name__ == "__main__":
    import sys
    from PyQt6.QtWidgets import QApplication, QVBoxLayout, QWidget

    app = QApplication(sys.argv)

    # 测试窗口
    window = QWidget()
    window.setWindowTitle("StepWidget 测试")
    window.setMinimumSize(600, 400)

    layout = QVBoxLayout(window)
    layout.setSpacing(10)

    # 创建不同状态的 StepWidget
    steps = [
        (1, "通讯检测", "验证串口连接", StepStatus.PENDING),
        (2, "零位校准", "检查编码器校准", StepStatus.RUNNING),
        (3, "参数获取", "读取电机参数", StepStatus.SUCCESS),
        (4, "开环测试", "强制矢量转动测试", StepStatus.FAILED),
    ]

    widgets = []
    for num, title, desc, status in steps:
        widget = StepWidget(num, title, desc)
        widget.set_status(status, "测试详情" if status == StepStatus.FAILED else "")
        widget.action_clicked.connect(lambda n=num: print(f"步骤 {n} 排查按钮点击"))
        layout.addWidget(widget)
        widgets.append(widget)

    window.show()
    sys.exit(app.exec())
