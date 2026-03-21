# MT Protocol v3.2 使用说明

## 简介

MT Protocol v3.2 是 GoDrive 与电机驱动器通信的协议实现，支持 RS485/串口通信。

## 协议帧格式

```
+--------+--------+--------+---------+-----+-----------+--------+---------+
|  SOF   |  CMD   |  LEN   |  ADDR   | SEQ | TIMESTAMP |  DATA  |   CRC   |
| (0xAA) |  (1)   |  (1)   |   (2)   | (1) |    (4)    |   (N)  |   (2)   |
+--------+--------+--------+---------+-----+-----------+--------+---------+
   1B       1B       1B       2B       1B       4B         NB       2B
```

**总开销**: 12字节 (头部10字节 + CRC 2字节)

**地址格式**: 小端序 (低字节在前)

## 核心类

### Command 枚举

```python
from core.protocol import Command

# GoDrive 六步诊断命令
Command.GET_STATE           # 0x20 - 获取状态
Command.GET_CALIBRATION     # 0x25 - 获取校准数据
Command.GET_MOTOR_PARAMS    # 0x43 - 获取电机参数
Command.SET_CUR             # 0x12 - 设置电流
Command.SET_POS             # 0x10 - 设置位置
Command.PLAY_SONG           # 0x26 - 播放曲子 (新增)
```

### 数据结构

#### StateFrame - 电机状态 (42字节)

```python
from core.protocol import StateFrame

state = StateFrame(
    timestamp=0,           # 时间戳 (ms)
    position=0.0,          # 位置 (rad)
    speed=0.0,             # 速度 (rad/s)
    iq=0.0,                # Q轴电流 (A)
    id_current=0.0,        # D轴电流 (A)
    temperature=0.0,       # 温度 (°C)
    mode=0,                # 控制模式
    flags=0,               # 状态标志
    vu=0.0,                # U相电压占空比
    vv=0.0,                # V相电压占空比
    vw=0.0,                # W相电压占空比
    vbus=0.0               # 母线电压 (V)
)

# 状态检查
state.is_running()       # 是否运行中
state.has_fault()        # 是否有故障
state.is_overheat()      # 是否过热
state.is_overcurrent()   # 是否过流
```

#### CalibrationData - 校准数据 (17字节)

```python
from core.protocol import CalibrationData

calib = CalibrationData(
    offset_elangle=0.0,    # 电气零位偏移 (rad)
    reversing=0,           # 编码器方向 (0=正向, 1=反向)
    start_angle=0,         # 校准起始编码器值
    end_angle=0,           # 校准结束编码器值
    angle_diff=0,          # 角度差值
    pole_pair=14,          # 极对数
    is_calibrated=False    # 是否已校准
)

# 验证
if calib.is_valid():
    print(f"已校准，极对数: {calib.pole_pair}")
```

#### MotorElectricalParams - 电机电气参数 (43字节)

```python
from core.protocol import MotorElectricalParams

params = MotorElectricalParams(
    phase_resistance=0.44,      # 相电阻 (Ω)
    inductance_d=0.00023,       # D轴电感 (H)
    inductance_q=0.00023,       # Q轴电感 (H)
    pole_pair=14,               # 极对数
    encoder_resolution=16384,   # 编码器分辨率
    encoder_direction=1,        # 编码器方向
    encoder_offset=0.0,         # 编码器零位偏移
    flux_linkage=0.0,           # 磁链 (Wb)
    back_emf_constant=0.0,      # 反电动势常数
    torque_constant=0.47,       # 转矩常数 (N·m/A)
    rotor_inertia=0.0,          # 转子惯量
    rated_current=10.5,         # 额定电流 (A)
    rated_voltage=24.0,         # 额定电压 (V)
    is_valid=True               # 参数有效标志
)

# 验证
if params.is_resistance_valid():
    print(f"相电阻: {params.phase_resistance}Ω")
```

### MTProtocol 类

#### CRC16 计算

```python
from core.protocol import MTProtocol

crc = MTProtocol.crc16(b'\xAA\x20\x00\x01\x00\x00\x00\x00\x00\x00')
print(f"CRC: {hex(crc)}")  # CRC: 0xbcXX (实际值)
```

#### 构建协议帧

```python
# 构建自定义帧
frame = MTProtocol.build_frame(
    addr=1,                          # 总线地址
    cmd=Command.GET_STATE,           # 命令
    data=b''                         # 数据 (可选)
)
print(frame.hex())
```

#### 解析协议帧

```python
# 解析接收到的数据
result = MTProtocol.parse_frame(received_data)
if result:
    addr, cmd, data = result
    print(f"地址: {addr}, 命令: {cmd.name}, 数据长度: {len(data)}")
```

## GoDrive 六步诊断命令

### 第1步：通讯检测

```python
# 发送请求
frame = MTProtocol.get_state(addr=1)
ser.write(frame)

# 解析响应
response = ser.read(54)  # 12 + 42 = 54字节
parsed = MTProtocol.parse_frame(response)
if parsed:
    _, cmd, data = parsed
    state = MTProtocol.parse_state(data)
    print(f"位置: {state.position:.2f} rad")
```

### 第2步：零位校准

```python
# 发送请求
frame = MTProtocol.get_calibration(addr=1)
ser.write(frame)

# 解析响应
response = ser.read(29)  # 12 + 17 = 29字节
parsed = MTProtocol.parse_frame(response)
if parsed:
    _, cmd, data = parsed
    calib = MTProtocol.parse_calibration(data)
    if calib.is_calibrated:
        print(f"已校准，偏移: {calib.offset_elangle:.4f} rad")
    else:
        print("未校准")
```

### 第3步：参数获取

```python
# 发送请求
frame = MTProtocol.get_motor_params(addr=1)
ser.write(frame)

# 解析响应
response = ser.read(55)  # 12 + 43 = 55字节
parsed = MTProtocol.parse_frame(response)
if parsed:
    _, cmd, data = parsed
    params = MTProtocol.parse_motor_params(data)
    print(f"极对数: {params.pole_pair}")
    print(f"相电阻: {params.phase_resistance:.2f}Ω")
```

### 第4步：开环测试

```python
# 设置电流 0.5A
frame = MTProtocol.set_current(0.5, addr=1)
ser.write(frame)
# 检查电机是否转动
```

### 第5步：闭环运动

```python
# 设置位置 1圈 (2π ≈ 6.28 rad)
frame = MTProtocol.set_position(6.28, addr=1)
ser.write(frame)
# 检查位置是否到达
```

### 第6步：功能测试

```python
# 播放内置测试曲子
frame = MTProtocol.play_song(song_id=0, addr=1)
ser.write(frame)
# 应该听到 Do Re Mi Fa So La Si Do

# 停止播放
frame = MTProtocol.stop_song(addr=1)
ser.write(frame)
```

## 其他命令

```python
# 设备检测
frame = MTProtocol.ping(addr=1)

# 复位设备
frame = MTProtocol.reset(addr=1)

# 停止电机
frame = MTProtocol.stop(addr=1)

# 紧急停止
frame = MTProtocol.emergency_stop(addr=1)
```

## 依赖关系

```
protocol.py
├── struct (pack/unpack)
├── enum (Enum)
├── dataclasses (dataclass)
└── typing (Optional, Tuple)
```

## 文件位置

```
GoDrive/src/core/protocol.py
```

## 测试

```bash
cd /g/Motor/GoDrive
python src/core/protocol.py
```

输出示例：
```
=== MT Protocol v3.2 Test ===

CRC16 test: 0xXXXX
GET_STATE frame: aa 20 00 01 00 00 00 00 00 00 xx xx
GET_CALIBRATION frame: aa 25 00 01 00 00 00 00 00 00 xx xx
...
=== All tests passed! ===
```

## 版本历史

| 版本 | 日期 | 变更 |
|------|------|------|
| v3.2.0 | 2025-03-15 | 初始版本 |
| v3.2.1 | 2025-03-19 | 新增 PLAY_SONG (0x26) |

## 参考资料

- 完整协议文档: `MT_Protocol_v3.2_GoDrive_完整说明.md`
- 固件实现: `TEST/app/Src/mt_protocol.c`
