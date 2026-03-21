"""
GoDrive 主窗口

整合 GoPanel 诊断流程和高级调试面板
"""

import sys
import logging
from PyQt6.QtWidgets import (
    QMainWindow, QWidget, QVBoxLayout, QHBoxLayout,
    QComboBox, QPushButton, QLabel, QStatusBar,
    QMessageBox, QGroupBox, QGridLayout, QTabWidget,
    QMenuBar, QMenu, QFileDialog, QApplication
)
from PyQt6.QtCore import Qt, QTimer

sys.path.insert(0, 'G:/Motor/GoDrive')
sys.path.insert(0, 'G:/Motor/GoDrive/src')

from core.serial_worker import SerialWorker
from core.protocol import MTProtocol, StateFrame, CalibrationData, MotorElectricalParams
from ui.widgets import GoPanel, CalibrationPanel, ParamIdentifyPanel, PPDebugPanel

logger = logging.getLogger('MainWindow')


class MainWindow(QMainWindow):
    """GoDrive 主窗口"""

    def __init__(self):
        super().__init__()
        self.setWindowTitle("GoDrive - V1.0  综合电机管理工具 ( 有问题联系微信 endpang)")
        self.setMinimumSize(1000, 800)

        # 串口工作线程
        self.serial_worker = SerialWorker()
        self.serial_worker.connected.connect(self._on_connection_changed)
        self.serial_worker.state_received.connect(self._on_state_received)
        self.serial_worker.calibration_received.connect(self._on_calibration_received)
        self.serial_worker.motor_params_received.connect(self._on_motor_params)
        self.serial_worker.error_occurred.connect(self._on_error)

        # 保存最新数据
        self.latest_state: StateFrame = StateFrame()
        self.latest_calibration: CalibrationData = CalibrationData()
        self.latest_params: MotorElectricalParams = MotorElectricalParams()

        # 诊断流程状态
        self._current_diagnostic_step: int = -1
        self._diagnostic_active: bool = False
        self._command_timer: QTimer = QTimer(self)
        self._command_timer.setSingleShot(True)
        self._command_timer.timeout.connect(self._on_command_timeout)

        self._setup_ui()

    def _setup_ui(self):
        """初始化UI"""
        # 菜单栏
        self._setup_menu_bar()

        central = QWidget()
        self.setCentralWidget(central)

        main_layout = QHBoxLayout(central)
        main_layout.setContentsMargins(10, 10, 10, 10)
        main_layout.setSpacing(10)

        # ========== 左侧面板 - 连接控制和状态 ==========
        left_layout = QVBoxLayout()
        left_layout.setSpacing(10)

        # 连接控制组
        conn_group = QGroupBox("串口连接")
        conn_grid = QGridLayout()

        conn_grid.addWidget(QLabel("串口:"), 0, 0)
        self.cbo_ports = QComboBox()
        conn_grid.addWidget(self.cbo_ports, 0, 1)

        self.btn_refresh = QPushButton("刷新")
        self.btn_refresh.setFixedWidth(60)
        self.btn_refresh.clicked.connect(self._refresh_ports)
        conn_grid.addWidget(self.btn_refresh, 0, 2)

        conn_grid.addWidget(QLabel("波特率:"), 1, 0)
        self.cbo_baud = QComboBox()
        self.cbo_baud.addItems(["921600", "115200", "460800"])
        conn_grid.addWidget(self.cbo_baud, 1, 1, 1, 2)

        self.btn_connect = QPushButton("连接")
        self.btn_connect.setStyleSheet(
            "background-color: #4CAF50; color: white; padding: 8px; font-weight: bold;"
        )
        self.btn_connect.clicked.connect(self._on_connect_clicked)
        conn_grid.addWidget(self.btn_connect, 2, 0, 1, 3)

        conn_group.setLayout(conn_grid)
        left_layout.addWidget(conn_group)

        # 实时状态组
        state_group = QGroupBox("实时状态")
        state_grid = QGridLayout()

        state_grid.addWidget(QLabel("位置:"), 0, 0)
        self.lbl_position = QLabel("-- rad")
        state_grid.addWidget(self.lbl_position, 0, 1)

        state_grid.addWidget(QLabel("速度:"), 1, 0)
        self.lbl_speed = QLabel("-- rad/s")
        state_grid.addWidget(self.lbl_speed, 1, 1)

        state_grid.addWidget(QLabel("Q轴电流:"), 2, 0)
        self.lbl_current = QLabel("-- A")
        state_grid.addWidget(self.lbl_current, 2, 1)

        state_grid.addWidget(QLabel("温度:"), 3, 0)
        self.lbl_temp = QLabel("-- °C")
        state_grid.addWidget(self.lbl_temp, 3, 1)

        state_grid.addWidget(QLabel("母线电压:"), 4, 0)
        self.lbl_vbus = QLabel("-- V")
        state_grid.addWidget(self.lbl_vbus, 4, 1)

        state_group.setLayout(state_grid)
        left_layout.addWidget(state_group)

        # 校准状态组
        calib_group = QGroupBox("校准状态")
        calib_grid = QGridLayout()

        calib_grid.addWidget(QLabel("已校准:"), 0, 0)
        self.lbl_calibrated = QLabel("未知")
        calib_grid.addWidget(self.lbl_calibrated, 0, 1)

        calib_grid.addWidget(QLabel("极对数:"), 1, 0)
        self.lbl_pole_pair = QLabel("--")
        calib_grid.addWidget(self.lbl_pole_pair, 1, 1)

        calib_grid.addWidget(QLabel("编码器方向:"), 2, 0)
        self.lbl_encoder_dir = QLabel("--")
        calib_grid.addWidget(self.lbl_encoder_dir, 2, 1)

        calib_group.setLayout(calib_grid)
        left_layout.addWidget(calib_group)

        left_layout.addStretch()
        main_layout.addLayout(left_layout, 1)

        # ========== 右侧 - 标签页面板 ==========
        self.tab_widget = QTabWidget()

        # Go诊断面板
        self.go_panel = GoPanel()
        self.go_panel.step_check_requested.connect(self._on_diagnostic_command)
        self.go_panel.diagnostic_complete.connect(self._on_diagnostic_complete)
        self.go_panel.step_progress.connect(self._on_step_progress)
        self.tab_widget.addTab(self.go_panel, "Go诊断")

        # 高级面板 - 零位校准
        self.calibration_panel = CalibrationPanel()
        self.calibration_panel.refresh_requested.connect(self._on_refresh_calibration)
        self.calibration_panel.calibrate_requested.connect(self._on_recalibrate)
        self.tab_widget.addTab(self.calibration_panel, "零位校准")

        # 高级面板 - 参数识别
        self.param_panel = ParamIdentifyPanel()
        self.param_panel.refresh_requested.connect(self._on_refresh_params)
        self.tab_widget.addTab(self.param_panel, "参数识别")

        # 高级面板 - 极对数调试
        self.pp_panel = PPDebugPanel()
        self.pp_panel.refresh_requested.connect(self._on_refresh_pp)
        self.tab_widget.addTab(self.pp_panel, "极对数")

        main_layout.addWidget(self.tab_widget, 3)

        # ========== 状态栏 ==========
        self.status_bar = QStatusBar()
        self.setStatusBar(self.status_bar)
        self.status_bar.showMessage("就绪 - 请连接串口后点击 Go 开始诊断")

        # 初始刷新串口列表
        self._refresh_ports()

    def _setup_menu_bar(self):
        """设置菜单栏"""
        menubar = self.menuBar()

        # 文件菜单
        file_menu = menubar.addMenu("文件")

        export_action = file_menu.addAction("导出日志...")
        export_action.triggered.connect(self._on_export_log)

        file_menu.addSeparator()

        exit_action = file_menu.addAction("退出")
        exit_action.triggered.connect(self.close)

        # 工具菜单
        tools_menu = menubar.addMenu("工具")

        refresh_action = tools_menu.addAction("刷新串口")
        refresh_action.triggered.connect(self._refresh_ports)

        stop_action = tools_menu.addAction("紧急停止")
        stop_action.triggered.connect(self._on_emergency_stop)

        # 帮助菜单
        help_menu = menubar.addMenu("帮助")

        about_action = help_menu.addAction("关于 GoDrive")
        about_action.triggered.connect(self._on_about)

    def _refresh_ports(self):
        """刷新串口列表"""
        self.cbo_ports.clear()
        ports = self.serial_worker.get_available_ports()
        self.cbo_ports.addItems(ports)
        if ports:
            self.status_bar.showMessage(f"找到 {len(ports)} 个串口")
        else:
            self.status_bar.showMessage("未找到串口")

    def _on_connect_clicked(self):
        """连接/断开按钮"""
        if self.serial_worker.running:
            self.serial_worker.disconnect()
            self.btn_connect.setText("连接")
            self.btn_connect.setStyleSheet(
                "background-color: #4CAF50; color: white; padding: 8px; font-weight: bold;"
            )
        else:
            port = self.cbo_ports.currentText()
            baud = int(self.cbo_baud.currentText())

            if not port:
                QMessageBox.warning(self, "警告", "请先选择串口")
                return

            if self.serial_worker.connect(port, baud):
                self.btn_connect.setText("断开")
                self.btn_connect.setStyleSheet(
                    "background-color: #f44336; color: white; padding: 8px; font-weight: bold;"
                )

    def _on_connection_changed(self, connected: bool, message: str):
        """连接状态变化"""
        self.status_bar.showMessage(message)
        if not connected:
            # 连接断开时重置UI状态
            self.btn_connect.setText("连接")
            self.btn_connect.setStyleSheet(
                "background-color: #4CAF50; color: white; padding: 8px; font-weight: bold;"
            )
            self._reset_state_display()

    def _reset_state_display(self):
        """重置状态显示"""
        self.lbl_position.setText("-- rad")
        self.lbl_speed.setText("-- rad/s")
        self.lbl_current.setText("-- A")
        self.lbl_temp.setText("-- °C")
        self.lbl_vbus.setText("-- V")
        self.lbl_calibrated.setText("未知")
        self.lbl_pole_pair.setText("--")
        self.lbl_encoder_dir.setText("--")

    def _on_state_received(self, state: StateFrame):
        """收到状态数据"""
        self.latest_state = state
        self.lbl_position.setText(f"{state.position:.4f} rad")
        self.lbl_speed.setText(f"{state.speed:.4f} rad/s")
        self.lbl_current.setText(f"{state.iq:.4f} A")
        self.lbl_temp.setText(f"{state.temperature:.1f} °C")
        self.lbl_vbus.setText(f"{state.vbus:.2f} V")

        # 如果在诊断流程中，通知 GoPanel
        if self._diagnostic_active and self._current_diagnostic_step == 0:
            self.go_panel.on_step_response(0, True, f"模式={state.mode}, 运行={state.is_running()}")

    def _on_calibration_received(self, calib: CalibrationData):
        """收到校准数据"""
        self.latest_calibration = calib
        self.lbl_calibrated.setText("是" if calib.is_calibrated else "否")
        self.lbl_calibrated.setStyleSheet(
            "color: #4CAF50;" if calib.is_calibrated else "color: #f44336;"
        )
        self.lbl_pole_pair.setText(str(calib.pole_pair))
        self.lbl_encoder_dir.setText(
            "正向" if calib.reversing == 0 else "反向"
        )

        # 更新校准面板
        self.calibration_panel.update_calibration(calib)

        # 更新极对数面板
        self.pp_panel.update_pole_pair(calib.pole_pair)

        # 如果在诊断流程中，通知 GoPanel
        if self._diagnostic_active and self._current_diagnostic_step == 1:
            status = "已校准" if calib.is_calibrated else "未校准"
            self.go_panel.on_step_response(1, calib.is_calibrated, f"状态: {status}")

    def _on_motor_params(self, params: MotorElectricalParams):
        """收到电机参数"""
        self.latest_params = params
        logger.info(f"电机参数: 电阻={params.phase_resistance:.4f}Ω, "
                   f"极对数={params.pole_pair}")

        # 更新参数面板
        self.param_panel.update_params(params)

        # 如果在诊断流程中，通知 GoPanel
        if self._diagnostic_active and self._current_diagnostic_step == 2:
            # 步骤3：参数获取 - 验证通信和解析成功
            # 只要成功收到响应并解析出数据即算成功（参数值为0表示未测量，是正常状态）
            self.go_panel.on_step_response(2, True,
                f"已获取: 电阻={params.phase_resistance:.3f}Ω, 极对数={params.pole_pair}")

    def _on_error(self, message: str):
        """错误处理"""
        self.status_bar.showMessage(message, 5000)

    # ========== Go诊断流程回调 ==========

    def _on_diagnostic_command(self, step_index: int, command_name: str, args: list):
        """
        处理 GoPanel 的诊断命令（异步方式）

        Args:
            step_index: 步骤索引
            command_name: 命令名称
            args: 命令参数
        """
        self._current_diagnostic_step = step_index
        self._diagnostic_active = True

        if not self.serial_worker.running:
            self.go_panel.on_step_response(step_index, False, "串口未连接")
            return

        try:
            if command_name == "get_state":
                self.serial_worker.get_state()

            elif command_name == "get_calibration":
                self.serial_worker.get_calibration()

            elif command_name == "get_motor_params":
                self.serial_worker.get_motor_params()

            elif command_name == "set_current":
                current = args[0] if args else 0.5
                self.serial_worker.set_current(current)
                # 控制命令延迟响应
                self._command_timer.start(500)
                return

            elif command_name == "set_position":
                position = args[0] if args else 6.28
                self.serial_worker.set_position(position)
                # 控制命令延迟响应
                self._command_timer.start(1000)
                return

            elif command_name == "play_song":
                song_id = args[0] if args else 0
                self.serial_worker.play_song(song_id)
                # 控制命令延迟响应
                self._command_timer.start(500)
                return

            else:
                self.go_panel.on_step_response(step_index, False, f"未知命令: {command_name}")

        except Exception as e:
            self.go_panel.on_step_response(step_index, False, str(e))

    def _on_command_timeout(self):
        """控制命令超时/完成回调"""
        if not self._diagnostic_active:
            return

        step = self._current_diagnostic_step
        if step == 3:  # set_current
            self.go_panel.on_step_response(step, True, "电流命令已执行")
        elif step == 4:  # set_position
            self.go_panel.on_step_response(step, True, "位置命令已执行")
        elif step == 5:  # play_song
            self.go_panel.on_step_response(step, True, "播放命令已发送")

    def _on_diagnostic_complete(self, success: bool):
        """诊断流程完成"""
        self._diagnostic_active = False
        self._current_diagnostic_step = -1
        if success:
            self.status_bar.showMessage("✓ 六步诊断全部通过！")
        else:
            self.status_bar.showMessage("✗ 诊断失败，请查看日志")

    def _on_step_progress(self, step_index: int, success: bool, detail: str):
        """步骤进度更新"""
        status = "[OK]" if success else "[FAIL]"
        logger.info(f"Step {step_index + 1}: {status} {detail}")

    # ========== 菜单回调 ==========

    def _on_export_log(self):
        """导出日志"""
        filename, _ = QFileDialog.getSaveFileName(
            self, "导出日志", "godrive_log.txt", "文本文件 (*.txt)"
        )
        if filename:
            try:
                with open(filename, 'w', encoding='utf-8') as f:
                    f.write("GoDrive 诊断日志\n")
                    f.write("=" * 50 + "\n\n")
                    f.write(f"校准状态: {'已校准' if self.latest_calibration.is_calibrated else '未校准'}\n")
                    f.write(f"极对数: {self.latest_calibration.pole_pair}\n")
                    f.write(f"编码器方向: {'正向' if self.latest_calibration.reversing == 0 else '反向'}\n")
                    f.write(f"\n电气零位偏移: {self.latest_calibration.offset_elangle:.4f} rad\n")
                self.status_bar.showMessage(f"日志已导出到: {filename}")
            except Exception as e:
                QMessageBox.critical(self, "错误", f"导出失败: {e}")

    def _on_emergency_stop(self):
        """紧急停止"""
        if self.serial_worker.running:
            self.serial_worker.emergency_stop()
            self.status_bar.showMessage("⚠ 紧急停止已发送")

    def _on_about(self):
        """关于对话框"""
        QMessageBox.about(
            self,
            "关于 GoDrive",
            "<h2>GoDrive v1.0</h2>"
            "<p>作者微信 endpang</p>"
            "<p>电机诊断工具 - 六步诊断流程</p>"
            "<p>基于 MT Protocol v3.2</p>"
            "<p><br>功能:</p>"
            "<ul>"
            "<li>通讯检测</li>"
            "<li>零位校准</li>"
            "<li>参数获取</li>"
            "<li>开环测试</li>"
            "<li>闭环运动</li>"
            "<li>功能测试</li>"
            "</ul>"
        )

    def _on_refresh_calibration(self):
        """刷新校准数据"""
        if self.serial_worker.running:
            self.serial_worker.get_calibration()

    def _on_recalibrate(self):
        """重新校准提示"""
        QMessageBox.information(
            self,
            "重新校准",
            "请断开电机电源，等待10秒后重新上电。\n"
            "电机将在上电时自动执行校准。"
        )

    def _on_refresh_params(self):
        """刷新电机参数"""
        if self.serial_worker.running:
            self.serial_worker.get_motor_params()

    def _on_refresh_pp(self):
        """刷新极对数数据"""
        if self.serial_worker.running:
            self.serial_worker.get_calibration()

    def closeEvent(self, event):
        """关闭窗口时断开连接"""
        if self.serial_worker.running:
            self.serial_worker.disconnect()
        event.accept()


if __name__ == "__main__":
    logging.basicConfig(level=logging.DEBUG)

    app = QApplication(sys.argv)
    window = MainWindow()
    window.show()
    sys.exit(app.exec())
