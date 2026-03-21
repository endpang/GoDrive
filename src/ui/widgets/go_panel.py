"""
GoPanel - Go 诊断面板

六步诊断流程的主控制面板：
1. 通讯检测 - 验证串口连接
2. 零位校准 - 检查编码器校准状态
3. 参数获取 - 读取电机电气参数
4. 开环测试 - 强制矢量转动测试
5. 闭环运动 - 位置模式定位测试
6. 功能测试 - 播放测试曲子
"""

from enum import Enum
from typing import Optional
from PyQt6.QtWidgets import (
    QWidget, QVBoxLayout, QHBoxLayout, QPushButton, QTextEdit,
    QProgressBar, QLabel, QFrame, QSizePolicy
)
from PyQt6.QtCore import Qt, pyqtSignal, QTimer

# 处理相对导入（模块导入时使用 .step_widget，直接运行时使用 step_widget）
try:
    from .step_widget import StepWidget, StepStatus
except ImportError:
    from step_widget import StepWidget, StepStatus


class DiagnosticState(Enum):
    """诊断流程状态"""
    IDLE = "idle"       # 空闲
    RUNNING = "running" # 运行中
    SUCCESS = "success" # 全部成功
    FAILED = "failed"   # 有步骤失败


# 六步定义
STEPS = [
    ("通讯检测", "验证串口连接和协议响应"),
    ("零位校准", "检查编码器校准状态"),
    ("参数获取", "读取电机电气参数"),
    ("开环测试", "强制矢量转动测试"),
    ("闭环运动", "位置模式定位测试"),
    ("功能测试", "播放测试曲子验证高频响应"),
]

# 每步对应的协议命令
# 格式: (命令名, 参数列表)
COMMANDS = {
    0: ("get_state", []),           # CMD_GET_STATE (0x20)
    1: ("get_calibration", []),     # CMD_GET_CALIBRATION (0x25)
    2: ("get_motor_params", []),    # CMD_GET_MOTOR_PARAMS (0x43)
    3: ("set_current", [0.5]),      # CMD_SET_CUR (0x12), 0.5A
    4: ("set_position", [6.28]),    # CMD_SET_POS (0x10), 1圈(2π rad)
    5: ("play_song", [0]),          # CMD_PLAY_SONG (0x26)
}


class GoPanel(QWidget):
    """
    Go 诊断主面板

    六步诊断流程的可视化控制界面
    """

    # 信号
    diagnostic_complete = pyqtSignal(bool)  # 完成信号，参数为是否成功
    step_progress = pyqtSignal(int, bool, str)  # (步骤索引, 是否成功, 详情)
    step_check_requested = pyqtSignal(int, str, list)  # (步骤索引, 命令名, 参数列表) - 请求执行命令

    def __init__(self, parent=None):
        super().__init__(parent)

        self._state = DiagnosticState.IDLE
        self._current_step = -1
        self._step_widgets: list[StepWidget] = []
        self._waiting_response = False  # 是否正在等待响应

        self._setup_ui()
        self._reset_all_steps()

    def _setup_ui(self):
        """初始化UI布局"""
        main_layout = QVBoxLayout(self)
        main_layout.setContentsMargins(20, 20, 20, 20)
        main_layout.setSpacing(15)

        # ========== 顶部：Go 按钮 ==========
        self.go_button = QPushButton("Go")
        self.go_button.setFixedSize(200, 200)
        self.go_button.setStyleSheet("""
            QPushButton {
                background-color: #4caf50;
                color: white;
                border: none;
                border-radius: 100px;
                font-size: 48px;
                font-weight: bold;
            }
            QPushButton:hover {
                background-color: #45a049;
            }
            QPushButton:pressed {
                background-color: #3d8b40;
            }
            QPushButton:disabled {
                background-color: #bdbdbd;
                color: #757575;
            }
        """)
        self.go_button.clicked.connect(self.start_diagnostic)

        # 按钮居中
        btn_layout = QHBoxLayout()
        btn_layout.addStretch()
        btn_layout.addWidget(self.go_button)
        btn_layout.addStretch()
        main_layout.addLayout(btn_layout)

        # ========== 中部：六步组件 ==========
        steps_frame = QFrame()
        steps_frame.setStyleSheet("""
            QFrame {
                border: 1px solid #e0e0e0;
                border-radius: 8px;
                background-color: #fafafa;
            }
        """)
        steps_layout = QVBoxLayout(steps_frame)
        steps_layout.setContentsMargins(15, 15, 15, 15)
        steps_layout.setSpacing(10)

        for i, (title, desc) in enumerate(STEPS):
            step_widget = StepWidget(i + 1, title, desc)
            step_widget.action_clicked.connect(
                lambda idx=i: self._on_troubleshoot(idx)
            )
            steps_layout.addWidget(step_widget)
            self._step_widgets.append(step_widget)

        main_layout.addWidget(steps_frame, stretch=1)

        # ========== 底部：日志和进度 ==========
        bottom_layout = QHBoxLayout()

        # 日志区域
        log_frame = QFrame()
        log_frame.setStyleSheet("""
            QFrame {
                border: 1px solid #e0e0e0;
                border-radius: 4px;
                background-color: white;
            }
        """)
        log_layout = QVBoxLayout(log_frame)
        log_layout.setContentsMargins(5, 5, 5, 5)

        self.log_text = QTextEdit()
        self.log_text.setReadOnly(True)
        self.log_text.setMaximumHeight(120)
        self.log_text.setPlaceholderText("诊断日志将显示在这里...")
        self.log_text.setStyleSheet("""
            QTextEdit {
                border: none;
                background-color: white;
                font-family: Consolas, Monaco, monospace;
                font-size: 11px;
            }
        """)
        log_layout.addWidget(self.log_text)

        bottom_layout.addWidget(log_frame, stretch=1)

        # 右侧：进度条
        progress_layout = QVBoxLayout()
        progress_layout.setAlignment(Qt.AlignmentFlag.AlignBottom)

        self.progress_label = QLabel("进度: 0/6")
        self.progress_label.setStyleSheet("font-weight: bold; font-size: 12px;")
        progress_layout.addWidget(self.progress_label)

        self.progress_bar = QProgressBar()
        self.progress_bar.setRange(0, 6)
        self.progress_bar.setValue(0)
        self.progress_bar.setTextVisible(False)
        self.progress_bar.setFixedWidth(150)
        self.progress_bar.setStyleSheet("""
            QProgressBar {
                border: 1px solid #e0e0e0;
                border-radius: 4px;
                background-color: #f5f5f5;
                height: 16px;
            }
            QProgressBar::chunk {
                background-color: #4caf50;
                border-radius: 3px;
            }
        """)
        progress_layout.addWidget(self.progress_bar)

        bottom_layout.addLayout(progress_layout)

        main_layout.addLayout(bottom_layout)

        # ========== 状态栏 ==========
        self.status_label = QLabel("就绪 - 点击 Go 开始诊断")
        self.status_label.setStyleSheet("color: #757575; font-size: 12px;")
        main_layout.addWidget(self.status_label)

        # 超时定时器
        self._timeout_timer = QTimer(self)
        self._timeout_timer.setSingleShot(True)
        self._timeout_timer.timeout.connect(self._on_step_timeout)

    # ==================== 公共接口 ====================

    def start_diagnostic(self):
        """开始六步诊断流程"""
        if self._state == DiagnosticState.RUNNING:
            return

        self._state = DiagnosticState.RUNNING
        self._current_step = 0

        # 重置所有步骤
        self._reset_all_steps()

        # 更新UI
        self.go_button.setEnabled(False)
        self.go_button.setText("运行中...")
        self.status_label.setText("诊断进行中...")
        self._update_progress()
        self._clear_log()

        self._log("=" * 40)
        self._log("开始六步诊断流程")
        self._log("=" * 40)

        # 开始第一步
        self.run_step(0)

    def run_step(self, step_index: int):
        """
        执行单步诊断（异步方式）

        Args:
            step_index: 步骤索引 (0-5)
        """
        if step_index < 0 or step_index >= len(STEPS):
            return

        self._current_step = step_index
        self._waiting_response = True

        # 更新当前步骤为 RUNNING
        self._step_widgets[step_index].set_status(StepStatus.RUNNING)

        # 获取命令
        command_name, args = COMMANDS.get(step_index, (None, []))
        if not command_name:
            self._on_step_failed(step_index, "未知命令")
            return

        self._log(f"[步骤 {step_index + 1}] {STEPS[step_index][0]} - 执行中...")

        # 启动超时定时器（5秒）
        self._timeout_timer.start(15000)

        # 发射信号请求外部执行命令
        self.step_check_requested.emit(step_index, command_name, args)

    def on_step_response(self, step_index: int, success: bool, detail: str = ""):
        """
        接收异步命令响应

        Args:
            step_index: 步骤索引
            success: 是否成功
            detail: 结果详情
        """
        if step_index != self._current_step:
            return

        if not self._waiting_response:
            return

        self._timeout_timer.stop()
        self._waiting_response = False

        if success:
            self._on_step_success(step_index, detail)
        else:
            self._on_step_failed(step_index, detail)

    def _on_step_success(self, step_index: int, detail: str = ""):
        """
        单步成功处理（内部）

        Args:
            step_index: 步骤索引
            detail: 成功详情
        """
        self._step_widgets[step_index].set_status(StepStatus.SUCCESS, detail)
        self._log(f"[步骤 {step_index + 1}] ✓ 成功: {detail}")

        self.step_progress.emit(step_index, True, detail)
        self._update_progress()

        # 进入下一步或完成
        if step_index < len(STEPS) - 1:
            self.run_step(step_index + 1)
        else:
            self._on_diagnostic_complete(True)

    def _on_step_failed(self, step_index: int, error: str = ""):
        """
        单步失败处理（内部）

        Args:
            step_index: 步骤索引
            error: 错误信息
        """
        self._waiting_response = False

        self._step_widgets[step_index].set_status(StepStatus.FAILED, error)
        self._log(f"[步骤 {step_index + 1}] ✗ 失败: {error}")

        self.step_progress.emit(step_index, False, error)
        self._update_progress()

        # 停止后续步骤
        self._on_diagnostic_complete(False)

    def reset(self):
        """重置面板状态"""
        self._state = DiagnosticState.IDLE
        self._current_step = -1
        self._waiting_response = False
        self._timeout_timer.stop()

        self.go_button.setEnabled(True)
        self.go_button.setText("Go")
        self.status_label.setText("就绪 - 点击 Go 开始诊断")

        self._reset_all_steps()
        self._update_progress()

    # ==================== 内部方法 ====================

    def _reset_all_steps(self):
        """重置所有步骤为 PENDING"""
        for widget in self._step_widgets:
            widget.reset()

    def _update_progress(self):
        """更新进度显示"""
        if self._state == DiagnosticState.IDLE:
            completed = 0
        elif self._state == DiagnosticState.FAILED:
            completed = self._current_step  # 失败时计入已完成步骤
        else:
            completed = self._current_step

        self.progress_bar.setValue(completed)
        self.progress_label.setText(f"进度: {completed}/6")

    def _on_diagnostic_complete(self, success: bool):
        """诊断流程完成"""
        self._state = DiagnosticState.SUCCESS if success else DiagnosticState.FAILED
        self._timeout_timer.stop()

        self.go_button.setEnabled(True)
        self.go_button.setText("Go")

        if success:
            self.status_label.setText("✓ 诊断完成 - 全部通过")
            self._log("=" * 40)
            self._log("诊断完成：全部步骤通过！")
            self._log("=" * 40)
        else:
            self.status_label.setText(f"✗ 诊断失败 - 步骤 {self._current_step + 1} 出错")
            self._log("=" * 40)
            self._log(f"诊断终止：步骤 {self._current_step + 1} 失败")
            self._log("=" * 40)

        self.diagnostic_complete.emit(success)

    def _on_step_timeout(self):
        """步骤超时处理"""
        self._waiting_response = False
        self._on_step_failed(self._current_step, "操作超时")

    def _on_troubleshoot(self, step_index: int):
        """排查按钮点击"""
        self._log(f"[排查] 步骤 {step_index + 1}: {STEPS[step_index][0]}")
        # TODO: 打开故障向导或显示详细排查信息

    def _log(self, message: str):
        """添加日志"""
        from datetime import datetime
        timestamp = datetime.now().strftime("%H:%M:%S")
        self.log_text.append(f"[{timestamp}] {message}")
        # 滚动到底部
        scrollbar = self.log_text.verticalScrollBar()
        scrollbar.setValue(scrollbar.maximum())

    def _clear_log(self):
        """清空日志"""
        self.log_text.clear()

    def _simulate_step(self, step_index: int):
        """模拟步骤执行（用于测试）"""
        # 模拟所有步骤都成功
        self._on_step_success(step_index, f"模拟成功")


# ==================== 测试代码 ====================

if __name__ == "__main__":
    import sys
    from PyQt6.QtWidgets import QApplication

    app = QApplication(sys.argv)

    window = GoPanel()
    window.setWindowTitle("GoPanel 测试")
    window.resize(800, 900)

    # 连接信号
    window.diagnostic_complete.connect(
        lambda success: print(f"诊断{'成功' if success else '失败'}")
    )
    window.step_progress.connect(
        lambda idx, ok, detail: print(f"Step {idx + 1}: {'[OK]' if ok else '[FAIL]'} {detail}")
    )

    window.show()
    sys.exit(app.exec())
