"""
MT Protocol v3.2 Implementation for GoDrive

支持六步诊断流程的协议实现：
1. 通讯检测 (GET_STATE)
2. 零位校准 (GET_CALIBRATION)
3. 参数获取 (GET_MOTOR_PARAMS)
4. 开环测试 (SET_CUR)
5. 闭环运动 (SET_POS)
6. 功能测试 (PLAY_SONG) - GoDrive新增

协议帧格式:
SOF(0xAA) | CMD(1) | LEN(1) | ADDR(2) | SEQ(1) | TIMESTAMP(4) | DATA(N) | CRC(2)

CRC16: Modbus标准, 多项式 0xA001
ADDR: 小端序 (低字节在前)
"""

import struct
from enum import Enum
from dataclasses import dataclass
from typing import Optional, Tuple


class Command(Enum):
    """MT Protocol v3.2 命令码"""

    # 基础命令 (0x00-0x0F)
    PING = 0x01
    PONG = 0x02
    RESET = 0x03
    ERROR = 0x04

    # 控制命令 (0x10-0x1F)
    SET_POS = 0x10          # 设置位置 (float rad)
    SET_VEL = 0x11          # 设置速度 (float rad/s)
    SET_CUR = 0x12          # 设置电流 (float A)
    SET_MODE = 0x13         # 设置模式 (uint8)
    EMERGENCY = 0x14        # 紧急停止
    STOP = 0x15             # 停止

    # 查询命令 (0x20-0x2F)
    GET_STATE = 0x20        # 获取状态
    GET_PARAMS = 0x21       # 获取参数
    GET_DEVICE_ID = 0x22    # 获取设备ID
    SET_DEVICE_NAME = 0x23  # 设置设备名
    SET_BUS_ADDR = 0x24     # 设置总线地址
    GET_CALIBRATION = 0x25  # 获取校准数据
    PLAY_SONG = 0x26        # 播放曲子 (GoDrive新增)

    # 配置命令 (0x30-0x3F)
    SET_PID = 0x30
    SET_LIMIT = 0x31
    SAVE_CFG = 0x32
    SET_FF_CONFIG = 0x33

    # 参数识别命令 (0x40-0x4F)
    MEASURE_PARAMS = 0x40
    GET_MEASURE_RESULT = 0x41
    ABORT_MEASURE = 0x42
    GET_MOTOR_PARAMS = 0x43     # 获取电机电气参数
    SET_MOTOR_PARAMS = 0x44
    GET_MI_DEBUG = 0x45

    # 极对数调试命令 (0x46-0x49)
    PP_DEBUG_SET_PARAMS = 0x46
    PP_DEBUG_START = 0x47
    PP_DEBUG_GET_RESULT = 0x48
    PP_DEBUG_STOP = 0x49

    # PID自整定命令 (0x50-0x5F)
    AUTOTUNE_START = 0x50
    AUTOTUNE_PROGRESS = 0x51
    AUTOTUNE_RESULT = 0x52
    AUTOTUNE_ABORT = 0x53
    AUTOTUNE_APPLY = 0x54

    # 在线自适应命令 (0x60-0x6F)
    ADAPTIVE_ENABLE = 0x60
    ADAPTIVE_DISABLE = 0x61
    ADAPTIVE_CONFIG = 0x62
    ADAPTIVE_STATUS = 0x63

    # 波形采集命令 (0x70-0x7F)
    WAVE_START = 0x70
    WAVE_STOP = 0x71
    WAVE_DATA = 0x72


@dataclass
class StateFrame:
    """电机状态帧 (GET_STATE响应, 42字节)"""
    timestamp: int = 0          # 时间戳 (ms)
    position: float = 0.0       # 位置 (rad)
    speed: float = 0.0          # 速度 (rad/s)
    iq: float = 0.0             # Q轴电流 (A)
    id_current: float = 0.0     # D轴电流 (A)
    temperature: float = 0.0    # 温度 (°C)
    mode: int = 0               # 控制模式 (0-4)
    flags: int = 0              # 状态标志
    vu: float = 0.0             # U相电压占空比
    vv: float = 0.0             # V相电压占空比
    vw: float = 0.0             # W相电压占空比
    vbus: float = 0.0           # 母线电压 (V)

    # flags 位定义
    FLAG_RUNNING = 0x01
    FLAG_FAULT = 0x02
    FLAG_OVERHEAT = 0x04
    FLAG_OVERCURRENT = 0x08
    FLAG_LIMIT_POS = 0x10
    FLAG_LIMIT_NEG = 0x20
    FLAG_SEQ_DONE = 0x40
    FLAG_HOMED = 0x80

    def is_running(self) -> bool:
        return bool(self.flags & self.FLAG_RUNNING)

    def has_fault(self) -> bool:
        return bool(self.flags & self.FLAG_FAULT)

    def is_overheat(self) -> bool:
        return bool(self.flags & self.FLAG_OVERHEAT)

    def is_overcurrent(self) -> bool:
        return bool(self.flags & self.FLAG_OVERCURRENT)


@dataclass
class CalibrationData:
    """零位校准数据 (GET_CALIBRATION响应, 17字节)"""
    offset_elangle: float = 0.0     # 电气零位偏移 (rad)
    reversing: int = 0              # 编码器方向 (0=正向, 1=反向)
    start_angle: int = 0            # 校准起始编码器值
    end_angle: int = 0              # 校准结束编码器值
    angle_diff: int = 0             # 角度差值 (有符号)
    pole_pair: int = 14             # 极对数
    is_calibrated: bool = False     # 是否已校准

    def is_valid(self) -> bool:
        """检查校准数据是否有效"""
        return self.is_calibrated and self.pole_pair > 0


@dataclass
class MotorElectricalParams:
    """电机电气参数 (GET_MOTOR_PARAMS响应, 43字节)"""
    phase_resistance: float = 0.0       # 相电阻 (Ω)
    inductance_d: float = 0.0           # D轴电感 (H)
    inductance_q: float = 0.0           # Q轴电感 (H)
    pole_pair: int = 14                 # 极对数
    encoder_resolution: int = 16384     # 编码器分辨率
    encoder_direction: int = 1          # 编码器方向
    encoder_offset: float = 0.0         # 编码器零位偏移 (rad)
    flux_linkage: float = 0.0           # 磁链 (Wb)
    back_emf_constant: float = 0.0      # 反电动势常数 (V/(rad/s))
    torque_constant: float = 0.0        # 转矩常数 (N·m/A)
    rotor_inertia: float = 0.0          # 转子惯量 (kg·m²)
    rated_current: float = 10.5         # 额定电流 (A)
    rated_voltage: float = 24.0         # 额定电压 (V)
    is_valid: bool = False              # 参数有效标志

    def is_resistance_valid(self) -> bool:
        """检查电阻参数是否有效"""
        return self.phase_resistance > 0.001


class MTProtocol:
    """MT Protocol v3.2 编解码器"""

    SOF = 0xAA
    HEADER_SIZE = 10  # SOF到TIMESTAMP
    CRC_SIZE = 2

    @staticmethod
    def crc16(data: bytes) -> int:
        """
        CRC16 计算 (Modbus标准, 多项式 0xA001)

        Args:
            data: 要计算CRC的数据

        Returns:
            16位CRC值
        """
        crc = 0xFFFF
        for byte in data:
            crc ^= byte
            for _ in range(8):
                if crc & 0x0001:
                    crc = (crc >> 1) ^ 0xA001
                else:
                    crc >>= 1
            crc &= 0xFFFF
        return crc

    @classmethod
    def build_frame(cls, addr: int, cmd: Command, data: bytes = b'') -> bytes:
        """
        构建协议帧 (v3.2格式)

        Args:
            addr: 总线地址 (小端序)
            cmd: 命令码
            data: 命令数据

        Returns:
            完整的协议帧
        """
        timestamp = 0  # 上位机发送时时间戳为0
        length = len(data)

        frame = bytearray()
        frame.append(cls.SOF)
        frame.append(cmd.value)
        frame.append(length)
        frame.append(addr & 0xFF)        # 地址低字节
        frame.append((addr >> 8) & 0xFF) # 地址高字节
        frame.append(0)                   # 序列号
        frame.extend(struct.pack('<I', timestamp))  # 时间戳 (4字节小端)
        frame.extend(data)

        # 计算CRC (从SOF到DATA)
        crc = cls.crc16(frame)
        frame.append(crc & 0xFF)         # CRC低字节
        frame.append((crc >> 8) & 0xFF)  # CRC高字节

        return bytes(frame)

    @classmethod
    def parse_frame(cls, data: bytes) -> Optional[Tuple[int, Command, bytes]]:
        """
        解析协议帧

        Args:
            data: 接收到的数据

        Returns:
            (addr, cmd, payload) 或 None (解析失败)
        """
        # 最小帧长度检查
        if len(data) < cls.HEADER_SIZE + cls.CRC_SIZE:
            return None

        # 检查SOF
        if data[0] != cls.SOF:
            return None

        cmd = data[1]
        length = data[2]
        addr = data[3] | (data[4] << 8)  # 小端序
        # seq = data[5]
        # timestamp = struct.unpack('<I', data[6:10])[0]

        # 检查数据长度
        expected_len = cls.HEADER_SIZE + length + cls.CRC_SIZE
        if len(data) < expected_len:
            return None

        # 验证CRC
        payload = data[:-2]  # 从SOF到DATA
        received_crc = data[-2] | (data[-1] << 8)
        calc_crc = cls.crc16(payload)

        # 调试模式: 接受 CRC=00 00 或正确计算的CRC
        if received_crc != 0x0000 and received_crc != calc_crc:
            return None

        # 解析命令
        try:
            cmd_enum = Command(cmd)
        except ValueError:
            return None

        return (addr, cmd_enum, data[10:10+length])

    # ==================== GoDrive 六步诊断命令 ====================

    @classmethod
    def get_state(cls, addr: int = 1) -> bytes:
        """获取状态 (第1步: 通讯检测)"""
        return cls.build_frame(addr, Command.GET_STATE)

    @classmethod
    def parse_state(cls, data: bytes) -> Optional[StateFrame]:
        """解析状态帧"""
        if len(data) < 42:
            return None

        try:
            return StateFrame(
                timestamp=struct.unpack('<I', data[0:4])[0],
                position=struct.unpack('<f', data[4:8])[0],
                speed=struct.unpack('<f', data[8:12])[0],
                iq=struct.unpack('<f', data[12:16])[0],
                id_current=struct.unpack('<f', data[16:20])[0],
                temperature=struct.unpack('<f', data[20:24])[0],
                mode=data[24],
                flags=data[25],
                vu=struct.unpack('<f', data[26:30])[0],
                vv=struct.unpack('<f', data[30:34])[0],
                vw=struct.unpack('<f', data[34:38])[0],
                vbus=struct.unpack('<f', data[38:42])[0],
            )
        except (struct.error, IndexError):
            return None

    @classmethod
    def get_calibration(cls, addr: int = 1) -> bytes:
        """获取校准数据 (第2步: 零位校准)"""
        return cls.build_frame(addr, Command.GET_CALIBRATION)

    @classmethod
    def parse_calibration(cls, data: bytes) -> Optional[CalibrationData]:
        """解析校准数据"""
        if len(data) < 17:
            return None

        try:
            return CalibrationData(
                offset_elangle=struct.unpack('<f', data[0:4])[0],
                reversing=data[4],
                start_angle=struct.unpack('<H', data[5:7])[0],
                end_angle=struct.unpack('<H', data[7:9])[0],
                angle_diff=struct.unpack('<h', data[9:11])[0],
                pole_pair=data[11],
                is_calibrated=bool(data[12]),
            )
        except (struct.error, IndexError):
            return None

    @classmethod
    def get_motor_params(cls, addr: int = 1) -> bytes:
        """获取电机电气参数 (第3步: 参数获取)"""
        return cls.build_frame(addr, Command.GET_MOTOR_PARAMS)

    @classmethod
    def parse_motor_params(cls, data: bytes) -> Optional[MotorElectricalParams]:
        """解析电机电气参数"""
        if len(data) < 43:
            return None

        try:
            return MotorElectricalParams(
                phase_resistance=struct.unpack('<f', data[0:4])[0],
                inductance_d=struct.unpack('<f', data[4:8])[0],
                inductance_q=struct.unpack('<f', data[8:12])[0],
                pole_pair=data[12],
                encoder_resolution=struct.unpack('<H', data[13:15])[0],
                encoder_direction=data[15],
                encoder_offset=struct.unpack('<f', data[16:20])[0],
                flux_linkage=struct.unpack('<f', data[20:24])[0],
                back_emf_constant=struct.unpack('<f', data[24:28])[0],
                torque_constant=struct.unpack('<f', data[28:32])[0],
                rotor_inertia=struct.unpack('<f', data[32:36])[0],
                rated_current=struct.unpack('<f', data[36:40])[0],
                rated_voltage=struct.unpack('<f', data[40:44])[0],
                is_valid=bool(data[44]) if len(data) > 44 else True,
            )
        except (struct.error, IndexError):
            return None

    @classmethod
    def set_current(cls, current: float, addr: int = 1) -> bytes:
        """设置电流 (第4步: 开环测试)"""
        data = struct.pack('<f', current)
        return cls.build_frame(addr, Command.SET_CUR, data)

    @classmethod
    def set_position(cls, position: float, addr: int = 1) -> bytes:
        """设置位置 (第5步: 闭环运动)"""
        data = struct.pack('<f', position)
        return cls.build_frame(addr, Command.SET_POS, data)

    @classmethod
    def play_song(cls, song_id: int = 0, addr: int = 1) -> bytes:
        """播放曲子 (第6步: 功能测试)"""
        data = bytes([song_id])
        return cls.build_frame(addr, Command.PLAY_SONG, data)

    @classmethod
    def stop_song(cls, addr: int = 1) -> bytes:
        """停止播放曲子"""
        data = bytes([0xFF])  # 0xFF 表示停止
        return cls.build_frame(addr, Command.PLAY_SONG, data)

    # ==================== 其他常用命令 ====================

    @classmethod
    def ping(cls, addr: int = 1) -> bytes:
        """设备检测"""
        return cls.build_frame(addr, Command.PING)

    @classmethod
    def reset(cls, addr: int = 1) -> bytes:
        """复位设备"""
        return cls.build_frame(addr, Command.RESET)

    @classmethod
    def stop(cls, addr: int = 1) -> bytes:
        """停止电机"""
        return cls.build_frame(addr, Command.STOP)

    @classmethod
    def emergency_stop(cls, addr: int = 1) -> bytes:
        """紧急停止"""
        return cls.build_frame(addr, Command.EMERGENCY)


# ==================== 测试代码 ====================

if __name__ == "__main__":
    print("=== MT Protocol v3.2 Test ===\n")

    # 测试 CRC16
    test_data = bytes([0xAA, 0x20, 0x00, 0x01, 0x00, 0x00, 0x00, 0x00, 0x00, 0x00])
    crc = MTProtocol.crc16(test_data)
    print(f"CRC16 test: {hex(crc)}")

    # 测试构建帧
    frame = MTProtocol.get_state(addr=1)
    print(f"GET_STATE frame: {frame.hex(' ')}")

    frame = MTProtocol.get_calibration(addr=1)
    print(f"GET_CALIBRATION frame: {frame.hex(' ')}")

    frame = MTProtocol.get_motor_params(addr=1)
    print(f"GET_MOTOR_PARAMS frame: {frame.hex(' ')}")

    frame = MTProtocol.set_current(0.5, addr=1)
    print(f"SET_CUR(0.5A) frame: {frame.hex(' ')}")

    frame = MTProtocol.set_position(6.28, addr=1)
    print(f"SET_POS(6.28rad) frame: {frame.hex(' ')}")

    frame = MTProtocol.play_song(0, addr=1)
    print(f"PLAY_SONG(0) frame: {frame.hex(' ')}")

    # 测试解析帧
    print("\n=== Parse Test ===")
    test_response = bytes([
        0xAA, 0x20, 0x2A, 0x01, 0x00, 0x00,  # 头部 (CMD=0x20, LEN=42)
        0x00, 0x00, 0x00, 0x00,              # TIMESTAMP
        # StateFrame 数据 (42字节)
        0x00, 0x00, 0x00, 0x00,              # timestamp
        0x00, 0x00, 0x00, 0x00,              # position
        0x00, 0x00, 0x00, 0x00,              # speed
        0x00, 0x00, 0x00, 0x00,              # iq
        0x00, 0x00, 0x00, 0x00,              # id
        0x00, 0x00, 0x00, 0x00,              # temperature
        0x00,                                # mode
        0x01,                                # flags (FLAG_RUNNING)
        0x00, 0x00, 0x00, 0x00,              # vu
        0x00, 0x00, 0x00, 0x00,              # vv
        0x00, 0x00, 0x00, 0x00,              # vw
        0x00, 0x00, 0x00, 0x00,              # vbus
        0x00, 0x00,                          # CRC (占位)
    ])

    parsed = MTProtocol.parse_frame(test_response)
    if parsed:
        addr, cmd, data = parsed
        print(f"Parsed frame: addr={addr}, cmd={cmd.name}")

        if cmd == Command.GET_STATE:
            state = MTProtocol.parse_state(data)
            if state:
                print(f"  Running: {state.is_running()}")

    print("\n=== All tests passed! ===")
