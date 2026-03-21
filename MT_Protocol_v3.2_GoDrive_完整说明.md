# MT Protocol v3.2 完整协议说明（GoDrive版）

> 版本: v3.2.1 (GoDrive扩展)  
> 更新: 2025-03-19  
> 适用固件: TEST (STM32G474)  >= v3.2.1

---

## 1. 帧格式

```
+--------+--------+--------+---------+-----+-----------+--------+---------+
|  SOF   |  CMD   |  LEN   |  ADDR   | SEQ | TIMESTAMP |  DATA  |   CRC   |
| (0xAA) |  (1)   |  (1)   |   (2)   | (1) |    (4)    |   (N)  |   (2)   |
+--------+--------+--------+---------+-----+-----------+--------+---------+
   1B       1B       1B       2B       1B       4B         NB       2B
```

**总开销**: 12字节 (头部10字节 + CRC 2字节)  
**最大帧长**: 12 + 256 = 268字节

### 字段说明

| 字段 | 长度 | 说明 |
|------|------|------|
| **SOF** | 1字节 | 帧头，固定 `0xAA` |
| **CMD** | 1字节 | 命令码 |
| **LEN** | 1字节 | 数据长度 N (0-255) |
| **ADDR**| 2字节 | 总线地址 (小端序) |
| **SEQ** | 1字节 | 序列号 (上位机递增) |
| **TIMESTAMP** | 4字节 | 时间戳 ms (小端序) |
| **DATA**| N字节 | 命令数据 |
| **CRC** | 2字节 | CRC16-Modbus (小端序) |

### 地址定义

```c
#define BUS_ADDR_BROADCAST   0x0000   // 广播地址
#define BUS_ADDR_MIN         0x0001   // 最小设备地址
#define BUS_ADDR_MAX         0xFFFE   // 最大设备地址
#define BUS_ADDR_RESERVED    0xFFFF   // 保留地址
```

### CRC16 计算

```c
uint16_t CRC16_Calc(const uint8_t* data, uint16_t length) {
    uint16_t crc = 0xFFFF;
    for (uint16_t i = 0; i < length; i++) {
        crc ^= data[i];
        for (uint8_t j = 0; j < 8; j++) {
            if (crc & 0x0001)
                crc = (crc >> 1) ^ 0xA001;
            else
                crc >>= 1;
        }
    }
    return crc;
}
```

**注意**: CRC 计算范围从 SOF 到 DATA 结束，不包括 CRC 本身。

---

## 2. 命令码总表

### 2.1 基础命令 (0x00-0x0F)

| 命令 | 代码 | 功能 | 数据方向 |
|------|------|------|---------|
| CMD_PING | 0x01 | 设备检测 | 上位机→电机 |
| CMD_PONG | 0x02 | 设备响应 | 电机→上位机 |
| CMD_RESET | 0x03 | 复位设备 | 上位机→电机 |
| CMD_ERROR | 0x04 | 错误响应 | 电机→上位机 |

### 2.2 控制命令 (0x10-0x1F)

| 命令 | 代码 | 功能 | 数据长度 | 数据格式 |
|------|------|------|---------|---------|
| CMD_SET_POS | 0x10 | 设置位置 | 4字节 | float (rad) |
| CMD_SET_VEL | 0x11 | 设置速度 | 4字节 | float (rad/s) |
| CMD_SET_CUR | 0x12 | 设置电流 | 4字节 | float (A) |
| CMD_SET_MODE | 0x13 | 设置模式 | 1字节 | uint8 |
| CMD_EMERGENCY | 0x14 | 紧急停止 | 0字节 | - |
| CMD_STOP | 0x15 | 停止 | 0字节 | - |

**控制模式**:
- 0: MODE_POSITION - 位置模式
- 1: MODE_VELOCITY - 速度模式
- 2: MODE_CURRENT - 电流模式
- 3: MODE_FORCE_FB - 力反馈模式
- 4: MODE_IDLE - 空闲模式

### 2.3 查询命令 (0x20-0x2F) ⭐ GoDrive核心

| 命令 | 代码 | 功能 | 请求数据 | 响应数据 |
|------|------|------|---------|---------|
| **CMD_GET_STATE** | **0x20** | 获取状态 | 0字节 | StateFrame_t (42字节) |
| CMD_GET_PARAMS | 0x21 | 获取参数 | 0字节 | LimitConfig等 |
| CMD_GET_DEVICE_ID | 0x22 | 获取设备ID | 0字节 | DeviceInfo_t (31字节) |
| CMD_SET_DEVICE_NAME | 0x23 | 设置设备名 | 1-16字节 | 设备信息 |
| CMD_SET_BUS_ADDR | 0x24 | 设置总线地址 | 2字节 | 设备信息 |
| **CMD_GET_CALIBRATION** | **0x25** | ⭐获取校准数据 | 0字节 | CalibrationData_t (17字节) |
| **CMD_PLAY_SONG** | **0x26** | ⭐**播放曲子（GoDrive新增）** | 1字节 | 1字节状态 |

### 2.4 配置命令 (0x30-0x3F)

| 命令 | 代码 | 功能 |
|------|------|------|
| CMD_SET_PID | 0x30 | 设置PID参数 |
| CMD_SET_LIMIT | 0x31 | 设置限制参数 |
| CMD_SAVE_CFG | 0x32 | 保存配置到Flash |
| CMD_SET_FF_CONFIG | 0x33 | 设置力反馈参数 |

### 2.5 参数识别命令 (0x40-0x4F) ⭐ GoDrive高级

| 命令 | 代码 | 功能 | GoDrive使用 |
|------|------|------|------------|
| CMD_MEASURE_PARAMS | 0x40 | 启动参数测量 | 参数识别 |
| CMD_GET_MEASURE_RESULT | 0x41 | 获取测量结果 | 进度查询 |
| CMD_ABORT_MEASURE | 0x42 | 中止测量 | 中断测量 |
| **CMD_GET_MOTOR_PARAMS** | **0x43** | ⭐获取电机电气参数 | 第3步诊断 |
| CMD_SET_MOTOR_PARAMS | 0x44 | 设置电机参数 | 参数写入 |
| CMD_GET_MI_DEBUG | 0x45 | 获取测量调试日志 | 调试用 |

### 2.6 极对数调试命令 (0x46-0x49) ⭐ GoDrive高级

| 命令 | 代码 | 功能 |
|------|------|------|
| CMD_PP_DEBUG_SET_PARAMS | 0x46 | 设置极对数调试参数 |
| CMD_PP_DEBUG_START | 0x47 | 执行极对数测试 |
| CMD_PP_DEBUG_GET_RESULT | 0x48 | 获取极对数结果 |
| CMD_PP_DEBUG_STOP | 0x49 | 停止极对数调试 |

### 2.7 PID自整定命令 (0x50-0x5F) ⭐ GoDrive高级

| 命令 | 代码 | 功能 |
|------|------|------|
| CMD_AUTOTUNE_START | 0x50 | 启动PID自整定 |
| CMD_AUTOTUNE_PROGRESS | 0x51 | 查询整定进度 |
| CMD_AUTOTUNE_RESULT | 0x52 | 获取整定结果 |
| CMD_AUTOTUNE_ABORT | 0x53 | 中止自整定 |
| CMD_AUTOTUNE_APPLY | 0x54 | 应用整定结果 |

### 2.8 在线自适应命令 (0x60-0x6F)

| 命令 | 代码 | 功能 |
|------|------|------|
| CMD_ADAPTIVE_ENABLE | 0x60 | 启用在线自适应 |
| CMD_ADAPTIVE_DISABLE | 0x61 | 禁用在线自适应 |
| CMD_ADAPTIVE_CONFIG | 0x62 | 配置自适应参数 |
| CMD_ADAPTIVE_STATUS | 0x63 | 获取自适应状态 |

### 2.9 波形采集命令 (0x70-0x7F)

| 命令 | 代码 | 功能 |
|------|------|------|
| CMD_WAVE_START | 0x70 | 启动波形采集 |
| CMD_WAVE_STOP | 0x71 | 停止波形采集 |
| CMD_WAVE_DATA | 0x72 | 波形数据上传 |

---

## 3. GoDrive 六步诊断命令详解

### 第1步：通讯检测

**请求帧** (上位机→电机):
```
AA 06 01 20 00 00 00 00 00 00 CRC_L CRC_H
│  │  │  │  │  │  │  │  │  │
│  │  │  │  │  │  │  │  │  └── 时间戳 (4字节，暂时为0)
│  │  │  │  │  │  │  │  └─────
│  │  │  │  │  │  │  └────────
│  │  │  │  │  │  └───────────
│  │  │  │  │  └────────────── SEQ (0)
│  │  │  │  └───────────────── ADDR=0x0001 (小端)
│  │  │  └──────────────────── LEN=0
│  │  └─────────────────────── CMD=0x20
│  └────────────────────────── ADDR_L=0x01
└───────────────────────────── SOF=0xAA
```

**响应帧** (电机→上位机): StateFrame_t (42字节数据)

**成功判断**: 收到有效响应帧

### 第2步：零位校准检测

**请求帧**:
```
AA 06 01 25 00 00 00 00 00 00 CRC_L CRC_H
│           │
│           └── CMD=0x25
└─────────────── GET_CALIBRATION
```

**响应帧**: CalibrationData_t (17字节数据)

**成功判断**: `is_calibrated == 1`

### 第3步：参数获取

**请求帧**:
```
AA 06 01 43 00 00 00 00 00 00 CRC_L CRC_H
│           │
│           └── CMD=0x43
└─────────────── GET_MOTOR_PARAMS
```

**响应帧**: MotorElectricalParams_t (43字节数据)

**成功判断**: 返回有效参数 (resistance > 0)

### 第4步：开环测试

**请求帧** (设置电流0.5A，电流模式):
```
AA 0A 01 12 04 00 00 00 00 3F 00 00 00 CRC_L CRC_H
│           │  │           │
│           │  │           └── 0.5f (小端float)
│           │  └────────────── LEN=4
│           └───────────────── CMD=0x12 (SET_CUR)
└───────────────────────────── ADDR=0x0001
```

**成功判断**: 电机能转动

### 第5步：闭环运动

**请求帧** (位置模式，转1圈 = 2π rad ≈ 6.28):
```
AA 0A 01 10 04 00 00 00 00 C3 F5 48 40 CRC_L CRC_H
│           │  │           │
│           │  │           └── 6.28f (小端float, 0x4048F5C3)
│           │  └────────────── LEN=4
│           └───────────────── CMD=0x10 (SET_POS)
└───────────────────────────── ADDR=0x0001
```

**成功判断**: 位置到达目标 (误差 < 0.1 rad)

### 第6步：功能测试 ⭐ 新增

**请求帧** (播放内置曲子):
```
AA 07 01 26 01 00 00 00 00 00 CRC_L CRC_H
│           │  │
│           │  └── DATA: song_id = 0x00 (测试音阶)
│           └───── LEN=1
└───────────────── CMD=0x26 (PLAY_SONG)
```

**响应帧**:
```
AA 07 01 26 01 00 00 00 00 00 CRC_L CRC_H
│              │
│              └── DATA: 0x00=成功, 0x01=失败
└──────────────────
```

**停止播放请求**:
```
AA 07 01 26 01 00 00 00 00 FF CRC_L CRC_H
│                          │
│                          └── DATA: 0xFF=停止
└──────────────────────────────
```

**成功判断**: 听到连续音阶 (Do Re Mi Fa So La Si Do)

---

## 4. 数据结构定义

### 4.1 StateFrame_t - 状态帧 (GET_STATE响应, 42字节)

| 字段 | 偏移 | 类型 | 说明 |
|------|------|------|------|
| timestamp | 0 | uint32_t | 时间戳 (ms) |
| position | 4 | float | 位置 (rad) |
| speed | 8 | float | 速度 (rad/s) |
| iq | 12 | float | Q轴电流 (A) |
| id | 16 | float | D轴电流 (A) |
| temperature | 20 | float | 温度 (°C) |
| mode | 24 | uint8_t | 控制模式 (0-4) |
| flags | 25 | uint8_t | 状态标志 |
| vu | 26 | float | U相电压占空比 |
| vv | 30 | float | V相电压占空比 |
| vw | 34 | float | W相电压占空比 |
| vbus | 38 | float | 母线电压 (V) |

**flags 位定义**:
- bit 0 (0x01): FLAG_RUNNING - 运行中
- bit 1 (0x02): FLAG_FAULT - 故障
- bit 2 (0x04): FLAG_OVERHEAT - 过热
- bit 3 (0x08): FLAG_OVERCURRENT - 过流
- bit 4 (0x10): FLAG_LIMIT_POS - 正向限位
- bit 5 (0x20): FLAG_LIMIT_NEG - 负向限位
- bit 6 (0x40): FLAG_SEQ_DONE - 序列完成
- bit 7 (0x80): FLAG_HOMED - 已归零

### 4.2 CalibrationData_t - 校准数据 (GET_CALIBRATION响应, 17字节)

| 字段 | 偏移 | 类型 | 说明 |
|------|------|------|------|
| offset_elangle | 0 | float | 电气零位偏移 (rad) |
| reversing | 4 | uint8_t | 编码器方向 (0=正向, 1=反向) |
| start_angle | 5 | uint16_t | 校准起始编码器值 |
| end_angle | 7 | uint16_t | 校准结束编码器值 |
| angle_diff | 9 | int16_t | 角度差值 (有符号) |
| pole_pair | 11 | uint8_t | 极对数 |
| is_calibrated | 12 | uint8_t | 是否已校准 (0/1) |
| reserved | 13 | uint8_t[4] | 保留 |

### 4.3 MotorElectricalParams_t - 电机电气参数 (GET_MOTOR_PARAMS响应, 43字节)

| 字段 | 偏移 | 类型 | 说明 |
|------|------|------|------|
| phase_resistance | 0 | float | 相电阻 (Ω) |
| inductance_d | 4 | float | D轴电感 (H) |
| inductance_q | 8 | float | Q轴电感 (H) |
| pole_pair | 12 | uint8_t | 极对数 |
| encoder_resolution | 13 | uint16_t | 编码器分辨率 |
| encoder_direction | 15 | int8_t | 编码器方向 |
| encoder_offset | 16 | float | 编码器零位偏移 (rad) |
| flux_linkage | 20 | float | 磁链 (Wb) |
| back_emf_constant | 24 | float | 反电动势常数 (V/(rad/s)) |
| torque_constant | 28 | float | 转矩常数 (N·m/A) |
| rotor_inertia | 32 | float | 转子惯量 (kg·m²) |
| rated_current | 36 | float | 额定电流 (A) |
| rated_voltage | 40 | float | 额定电压 (V) |
| is_valid | 44 | uint8_t | 参数有效标志 |

---

## 5. 协议实现示例

### Python (上位机)

```python
import struct

def build_frame(cmd, data=b'', addr=0x0001):
    """构建协议帧"""
    length = len(data)
    frame = bytearray()
    frame.append(0xAA)           # SOF
    frame.append(cmd)            # CMD
    frame.append(length)         # LEN
    frame.append(addr & 0xFF)    # ADDR_L
    frame.append((addr >> 8) & 0xFF)  # ADDR_H
    frame.append(0)              # SEQ
    frame.extend([0, 0, 0, 0])   # TIMESTAMP
    frame.extend(data)           # DATA
    
    # CRC16
    crc = crc16(frame)
    frame.append(crc & 0xFF)     # CRC_L
    frame.append((crc >> 8) & 0xFF)  # CRC_H
    
    return bytes(frame)

# GoDrive 六步诊断命令
def get_state(addr=1):
    return build_frame(0x20, b'', addr)

def get_calibration(addr=1):
    return build_frame(0x25, b'', addr)

def get_motor_params(addr=1):
    return build_frame(0x43, b'', addr)

def set_current(current, addr=1):
    return build_frame(0x12, struct.pack('<f', current), addr)

def set_position(pos, addr=1):
    return build_frame(0x10, struct.pack('<f', pos), addr)

def play_song(song_id=0, addr=1):
    return build_frame(0x26, bytes([song_id]), addr)

def stop_song(addr=1):
    return build_frame(0x26, bytes([0xFF]), addr)
```

### C (固件端)

```c
// 发送状态响应
void send_state_response(uint16_t addr) {
    StateFrame_t state;
    state.timestamp = HAL_GetTick();
    state.position = motor1.position;
    state.speed = motor1.speed;
    // ... 填充其他字段
    
    MT_SendFrame(CMD_GET_STATE, (uint8_t*)&state, sizeof(state), addr);
}

// 发送校准数据响应
void send_calibration_response(uint16_t addr) {
    CalibrationData_t calib;
    calib.offset_elangle = motor1.mt6701.offset_elangle;
    calib.reversing = motor1.reversing;
    calib.is_calibrated = motor1.is_calibrated;
    // ... 填充其他字段
    
    MT_SendFrame(CMD_GET_CALIBRATION, (uint8_t*)&calib, sizeof(calib), addr);
}
```

---

## 6. 版本历史

| 版本 | 日期 | 变更 |
|------|------|------|
| v3.2.0 | 2025-03-15 | 初始版本 |
| v3.2.1 | 2025-03-19 | ⭐ 新增 CMD_PLAY_SONG (0x26) |

---

## 附录：常见问题

**Q: ADDR 为什么是小端序？**  
A: 与 STM32 的内存布局一致，方便固件处理。

**Q: TIMESTAMP 有什么用？**  
A: 用于计算通信延迟和同步，GoDrive 暂时不用。

**Q: 为什么响应也要发 ADDR？**  
A: 方便上位机识别是哪个电机的响应（多设备场景）。

**Q: CMD_PLAY_SONG 的曲子存在哪里？**  
A: 固件 Flash 中，const 数组，不占用 RAM。

---

**文档版本**: v3.2.1  
**最后更新**: 2025-03-19  
**作者**: Craft Agent