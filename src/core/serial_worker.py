"""
GoDrive 串口通信工作线程

基于 MotorStudio 的 SerialWorker 简化版，专注于六步诊断流程
"""

import serial
import serial.tools.list_ports
import time
import logging
from PyQt6.QtCore import QThread, pyqtSignal
from typing import Optional
from .protocol import (
    MTProtocol, StateFrame, CalibrationData, Command,
    MotorElectricalParams
)

logger = logging.getLogger('SerialWorker')


class SerialWorker(QThread):
    """串口通信后台线程"""

    # 信号定义
    connected = pyqtSignal(bool, str)
    state_received = pyqtSignal(StateFrame)
    calibration_received = pyqtSignal(CalibrationData)
    motor_params_received = pyqtSignal(MotorElectricalParams)
    response_received = pyqtSignal(int, bytes)
    error_occurred = pyqtSignal(str)

    def __init__(self, parent=None):
        super().__init__(parent)
        self.serial: Optional[serial.Serial] = None
        self.running = False
        self.port_name = ""
        self.baudrate = 921600
        self.motor_addr = 1
        self.auto_query = False  # GoDrive 不自动查询，由诊断流程控制
        self.query_interval = 100

        # 接收缓冲区
        self.rx_buffer = bytearray()

    def get_available_ports(self) -> list:
        """获取可用串口列表"""
        return [p.device for p in serial.tools.list_ports.comports()]

    def connect(self, port: str, baudrate: int = 921600) -> bool:
        """连接串口"""
        logger.info(f"尝试连接 {port} @ {baudrate}")

        # 如果还在运行，强制断开清理
        if self.isRunning() or self.serial:
            logger.info("清理现有连接...")
            self.disconnect()

        # 强制关闭并清理旧串口
        if self.serial:
            try:
                self.serial.close()
            except Exception as e:
                logger.debug(f"关闭旧串口时出错: {e}")
            finally:
                self.serial = None

        # 等待操作系统释放串口设备
        time.sleep(0.5)

        # 尝试多次连接
        max_retries = 3
        for retry in range(max_retries):
            try:
                logger.info(f"打开串口 {port}... (尝试 {retry+1}/{max_retries})")

                # 创建串口对象
                self.serial = serial.Serial()
                self.serial.port = port
                self.serial.baudrate = baudrate
                self.serial.bytesize = serial.EIGHTBITS
                self.serial.parity = serial.PARITY_NONE
                self.serial.stopbits = serial.STOPBITS_ONE
                self.serial.timeout = 0.1
                self.serial.write_timeout = 0.5
                # 禁用流控制
                self.serial.rtscts = False
                self.serial.dsrdtr = False
                self.serial.xonxoff = False

                # 打开串口
                self.serial.open()

                # 重置串口状态
                self.serial.dtr = False
                self.serial.rts = False
                time.sleep(0.05)
                self.serial.reset_input_buffer()
                self.serial.reset_output_buffer()

                self.port_name = port
                self.baudrate = baudrate
                self.running = True
                self.rx_buffer.clear()

                # 给固件启动时间
                time.sleep(0.3)

                self.start()
                logger.info("连接成功，线程已启动")
                self._connected_at = time.time() * 1000
                self.connected.emit(True, f"已连接到 {port} @ {baudrate}")
                return True
            except Exception as e:
                logger.warning(f"连接尝试 {retry+1} 失败: {str(e)}")
                if self.serial:
                    try:
                        self.serial.close()
                    except:
                        pass
                    self.serial = None
                if retry < max_retries - 1:
                    wait_time = 0.5 + retry * 0.3
                    logger.info(f"等待 {wait_time}s 后重试...")
                    time.sleep(wait_time)
                else:
                    logger.error(f"连接失败，已重试 {max_retries} 次")
                    self.serial = None
                    self.error_occurred.emit(f"连接失败: {str(e)}")
                    return False

    def disconnect(self):
        """断开连接"""
        logger.info("正在断开连接...")

        self.running = False
        self.rx_buffer.clear()

        # 等待线程停止
        if self.isRunning():
            if not self.wait(2000):
                logger.warning("线程未能正常停止，强制终止")
                self.terminate()
                self.wait(500)

        # 彻底关闭串口
        if self.serial:
            try:
                if self.serial.is_open:
                    try:
                        self.serial.reset_input_buffer()
                        self.serial.reset_output_buffer()
                    except:
                        pass
                    self.serial.close()
                    logger.info("串口已关闭")
            except Exception as e:
                logger.debug(f"关闭串口时出错: {e}")
            finally:
                self.serial = None

        # 给 Windows 时间释放设备
        time.sleep(0.3)

        logger.info("连接已断开")
        self.connected.emit(False, "已断开连接")

    def send_command(self, data: bytes) -> bool:
        """发送命令"""
        if not self.serial:
            return False
        try:
            bytes_written = self.serial.write(data)
            if bytes_written != len(data):
                logger.warning(f"发送不完整: {bytes_written}/{len(data)} bytes")
            return True
        except (serial.SerialException, OSError) as e:
            logger.error(f"发送失败(连接断开): {str(e)}")
            return False
        except Exception as e:
            logger.error(f"发送失败: {str(e)}")
            self.error_occurred.emit(f"发送失败: {str(e)}")
            return False

    # ========== 六步诊断命令 ==========

    def get_state(self, addr: int = None) -> bool:
        """获取状态 (第1步)"""
        addr = addr or self.motor_addr
        return self.send_command(MTProtocol.get_state(addr))

    def get_calibration(self, addr: int = None) -> bool:
        """获取校准数据 (第2步)"""
        addr = addr or self.motor_addr
        return self.send_command(MTProtocol.get_calibration(addr))

    def get_motor_params(self, addr: int = None) -> bool:
        """获取电机参数 (第3步)"""
        addr = addr or self.motor_addr
        return self.send_command(MTProtocol.get_motor_params(addr))

    def set_current(self, current: float, addr: int = None) -> bool:
        """设置电流 (第4步)"""
        addr = addr or self.motor_addr
        return self.send_command(MTProtocol.set_current(current, addr))

    def set_position(self, position: float, addr: int = None) -> bool:
        """设置位置 (第5步)"""
        addr = addr or self.motor_addr
        return self.send_command(MTProtocol.set_position(position, addr))

    def play_song(self, song_id: int = 0, addr: int = None) -> bool:
        """播放曲子 (第6步)"""
        addr = addr or self.motor_addr
        return self.send_command(MTProtocol.play_song(song_id, addr))

    def stop_song(self, addr: int = None) -> bool:
        """停止播放曲子"""
        addr = addr or self.motor_addr
        return self.send_command(MTProtocol.stop_song(addr))

    def stop_motor(self, addr: int = None) -> bool:
        """停止电机"""
        addr = addr or self.motor_addr
        return self.send_command(MTProtocol.stop(addr))

    def emergency_stop(self, addr: int = None) -> bool:
        """紧急停止"""
        addr = addr or self.motor_addr
        return self.send_command(MTProtocol.emergency_stop(addr))

    # ========== 主循环 ==========

    def run(self):
        """主循环线程"""
        last_rx_time = time.time() * 1000
        disconnect_reported = False
        self._connected_at = time.time() * 1000

        while self.running:
            try:
                current_time = time.time() * 1000

                # 检查串口是否打开
                if not self.serial:
                    if not disconnect_reported:
                        logger.warning("串口已关闭")
                        self.connected.emit(False, "连接已断开")
                        disconnect_reported = True
                    self.running = False
                    break

                try:
                    if not self.serial.is_open:
                        if not disconnect_reported:
                            logger.warning("串口已关闭")
                            self._handle_disconnect()
                            disconnect_reported = True
                        time.sleep(0.1)
                        continue
                except Exception:
                    if not disconnect_reported:
                        logger.warning("串口访问失败，设备可能已移除")
                        self._handle_disconnect()
                        disconnect_reported = True
                    time.sleep(0.1)
                    continue

                # 检测连接断开
                time_since_connect = current_time - getattr(self, '_connected_at', 0)
                time_since_rx = current_time - last_rx_time
                if time_since_connect > 60000 and time_since_rx > 2000:
                    if not disconnect_reported:
                        logger.warning(f"数据接收超时: {time_since_rx:.0f}ms 未收到数据")
                        self._handle_disconnect()
                        disconnect_reported = True
                    time.sleep(0.1)
                    continue

                disconnect_reported = False

                # 读取数据
                try:
                    waiting = self.serial.in_waiting
                    if waiting > 0:
                        data = self.serial.read(waiting)
                        if data:
                            self.rx_buffer.extend(data)
                            last_rx_time = current_time
                            self._process_buffer()
                except (serial.SerialException, OSError) as e:
                    if not disconnect_reported:
                        self._handle_disconnect()
                        disconnect_reported = True
                    time.sleep(0.1)
                    continue

                time.sleep(0.001)

            except serial.SerialException as e:
                logger.error(f"串口错误: {str(e)}")
                if not disconnect_reported:
                    self._handle_disconnect()
                    disconnect_reported = True
            except Exception as e:
                logger.error(f"通信错误: {str(e)}")

    def _handle_disconnect(self):
        """处理连接断开"""
        logger.warning("串口连接已断开")
        if self.serial:
            try:
                self.serial.close()
            except Exception as e:
                logger.debug(f"关闭串口时出错: {e}")
            self.serial = None
        self.connected.emit(False, "连接已断开 - 电机可能已复位或断开")

    def _process_buffer(self):
        """处理接收缓冲区"""
        while len(self.rx_buffer) >= 12:
            # 查找帧头
            if self.rx_buffer[0] != 0xAA:
                self.rx_buffer.pop(0)
                continue

            # 检查长度
            if len(self.rx_buffer) < 2:
                return

            cmd = self.rx_buffer[1]
            length = self.rx_buffer[2]
            frame_len = 12 + length

            if len(self.rx_buffer) < frame_len:
                return

            # 提取完整帧
            frame = bytes(self.rx_buffer[:frame_len])
            self.rx_buffer = self.rx_buffer[frame_len:]

            # 解析帧
            result = MTProtocol.parse_frame(frame)
            if result:
                addr, cmd_enum, payload = result
                self._handle_response(cmd_enum, payload)

    def _handle_response(self, cmd: Command, payload: bytes):
        """处理回复"""
        if cmd == Command.GET_STATE:
            state = MTProtocol.parse_state(payload)
            if state:
                self.state_received.emit(state)

        elif cmd == Command.GET_CALIBRATION:
            calib = MTProtocol.parse_calibration(payload)
            if calib:
                self.calibration_received.emit(calib)

        elif cmd == Command.GET_MOTOR_PARAMS:
            params = MTProtocol.parse_motor_params(payload)
            if params:
                self.motor_params_received.emit(params)

        elif cmd == Command.PONG:
            self.response_received.emit(cmd.value, payload)

        elif cmd == Command.ERROR:
            logger.error(f"设备错误: {payload.hex()}")
            self.error_occurred.emit(f"设备错误: {payload.hex()}")
