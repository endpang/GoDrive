# GoPanel 使用说明

## 简介

GoPanel 是六步诊断流程的主控制面板，提供可视化界面执行电机诊断测试。

## 界面布局

```
+-----------------------------+
|           [Go]              |  <- 大圆形按钮（直径200px）
+-----------------------------+
| 1. 通讯检测 ⏳              |
| 2. 零位校准 ⏳              |
| 3. 参数获取 ⏳              |  <- 6个 StepWidget
| 4. 开环测试 ⏳              |
| 5. 闭环运动 ⏳              |
| 6. 功能测试 ⏳              |
+-----------------------------+
| [日志区域..............]    |
+-----------------------------+
| 进度: 3/6 [████░░░░░░░░]   |  <- 进度条
+-----------------------------+
```

## 六步诊断流程

| 步骤 | 名称 | 命令 | 说明 |
|------|------|------|------|
| 1 | 通讯检测 | `get_state` (0x20) | 验证串口连接和协议响应 |
| 2 | 零位校准 | `get_calibration` (0x25) | 检查编码器校准状态 |
| 3 | 参数获取 | `get_motor_params` (0x43) | 读取电机电气参数 |
| 4 | 开环测试 | `set_current` (0x12) | 强制矢量转动测试，0.5A |
| 5 | 闭环运动 | `set_position` (0x10) | 位置模式定位测试，1圈(2π rad) |
| 6 | 功能测试 | `play_song` (0x26) | 播放测试曲子验证高频响应 |

## 类/接口说明

### DiagnosticState 枚举

```python
class DiagnosticState(Enum):
    IDLE = "idle"       # 空闲
    RUNNING = "running" # 运行中
    SUCCESS = "success" # 全部成功
    FAILED = "failed"   # 有步骤失败
```

### GoPanel 类

#### 构造函数

```python
panel = GoPanel(parent=None)
```

#### 公共方法

| 方法 | 参数 | 说明 |
|------|------|------|
| `set_command_callback(callback)` | callback: Callable | 设置命令执行回调函数 |
| `start_diagnostic()` | - | 开始六步诊断流程 |
| `run_step(step_index)` | step_index: int | 执行单步诊断 |
| `on_step_success(step_index, detail)` | step_index: int<br>detail: str | 单步成功回调 |
| `on_step_failed(step_index, error)` | step_index: int<br>error: str | 单步失败回调 |
| `reset()` | - | 重置面板状态 |

#### 信号

| 信号 | 参数 | 说明 |
|------|------|------|
| `diagnostic_complete` | success: bool | 诊断完成信号，参数为是否全部成功 |
| `step_progress` | (int, bool, str) | 步骤进度：(步骤索引, 是否成功, 详情) |

## 使用示例

### 基本使用

```python
from PyQt6.QtWidgets import QApplication
from ui.widgets import GoPanel

app = QApplication([])

panel = GoPanel()

# 连接信号
panel.diagnostic_complete.connect(
    lambda success: print(f"诊断{'成功' if success else '失败'}")
)

panel.show()
app.exec()
```

### 集成实际命令执行

```python
from ui.widgets import GoPanel, STEPS

class MyWindow(QMainWindow):
    def __init__(self):
        super().__init__()

        self.panel = GoPanel()
        self.panel.set_command_callback(self._execute_command)
        self.panel.diagnostic_complete.connect(self._on_diagnostic_complete)

        # 设置为主窗口中心部件
        self.setCentralWidget(self.panel)

    def _execute_command(self, command_name: str, args: list) -> tuple[bool, str]:
        """
        执行协议命令

        Returns:
            (success: bool, result: str)
        """
        # 调用实际的协议实现
        if command_name == "get_state":
            result = self.protocol.get_state()
            return True, f"状态: {result.mode}"
        elif command_name == "set_current":
            self.protocol.set_current(args[0])
            return True, f"电流: {args[0]}A"
        # ... 其他命令
        else:
            return False, "未知命令"

    def _on_diagnostic_complete(self, success: bool):
        if success:
            QMessageBox.information(self, "完成", "六步诊断全部通过！")
        else:
            QMessageBox.warning(self, "失败", "诊断过程中有步骤失败")
```

### 模拟测试模式

如果不设置 `command_callback`，GoPanel 会自动进入模拟模式：

```python
panel = GoPanel()
# 不设置 callback，点击 Go 后会模拟所有步骤成功
```

## 命令回调函数规范

### 函数签名

```python
def command_callback(command_name: str, args: list) -> tuple[bool, str]:
    """
    执行协议命令

    Args:
        command_name: 命令名称
        args: 命令参数列表

    Returns:
        (是否成功, 结果详情)
    """
    pass
```

### 支持的命令

```python
COMMANDS = {
    0: ("get_state", []),           # 获取状态
    1: ("get_calibration", []),     # 获取校准数据
    2: ("get_motor_params", []),    # 获取电机参数
    3: ("set_current", [0.5]),      # 设置电流 0.5A
    4: ("set_position", [6.28]),    # 设置位置 1圈(2π rad)
    5: ("play_song", [0]),          # 播放曲子
}
```

## 状态机流程

```
IDLE ──(点击Go)──► RUNNING ──(步骤0成功)──► RUNNING
                                          │
                                          ▼
                              RUNNING ──(步骤5成功)──► SUCCESS
                                │
                                └──(任何步骤失败)──► FAILED
```

## 超时处理

- 每步超时时间为 **5秒**
- 超时后自动标记该步骤为失败
- 触发 `diagnostic_complete(False)` 信号

## 依赖关系

```
go_panel.py
├── PyQt6.QtWidgets (QWidget, QVBoxLayout, QHBoxLayout, QPushButton, QTextEdit, QProgressBar, QLabel, QFrame)
├── PyQt6.QtCore (Qt, pyqtSignal, QTimer)
├── .step_widget (StepWidget, StepStatus)
└── enum (Enum)
```

## 文件位置

```
GoDrive/src/ui/widgets/go_panel.py
```

## 注意事项

1. **必须先设置 command_callback**，否则进入模拟模式
2. **任何一步失败会立即停止**后续步骤
3. **运行中 Go 按钮禁用**，防止重复点击
4. **失败时显示"排查"按钮**，可点击获取帮助
5. **日志自动滚动**，显示时间戳

## 待完善功能

- [ ] 故障向导对话框（点击排查按钮）
- [ ] 步骤重试机制
- [ ] 诊断报告导出
- [ ] 历史记录保存
