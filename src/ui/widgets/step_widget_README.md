# StepWidget 使用说明

## 简介

StepWidget 是一个用于显示诊断步骤状态的 PyQt6 自定义组件，支持四种状态（等待/进行中/成功/失败）的视觉展示。

## 类/接口说明

### StepStatus 枚举

```python
class StepStatus(Enum):
    PENDING = "pending"    # 等待 ⏳
    RUNNING = "running"    # 进行中 🔄
    SUCCESS = "success"    # 成功 ✅
    FAILED = "failed"      # 失败 ❌
```

### StepWidget 类

#### 构造函数

```python
widget = StepWidget(
    step_number: int,      # 步骤编号（1-6）
    title: str = "",       # 步骤标题
    description: str = "", # 步骤描述
    parent=None            # 父控件
)
```

#### 公共方法

| 方法 | 参数 | 说明 |
|------|------|------|
| `set_status(status, detail)` | status: StepStatus<br>detail: str | 设置步骤状态，可选详情 |
| `set_title(title)` | title: str | 设置标题 |
| `set_description(desc)` | desc: str | 设置描述 |
| `get_status()` | - | 获取当前状态 |
| `reset()` | - | 重置为 PENDING 状态 |

#### 信号

| 信号 | 参数 | 说明 |
|------|------|------|
| `action_clicked` | - | 排查按钮被点击时发射（仅在 FAILED 状态显示） |

## 使用示例

```python
from PyQt6.QtWidgets import QApplication, QVBoxLayout, QWidget
from ui.widgets import StepWidget, StepStatus

app = QApplication([])

window = QWidget()
layout = QVBoxLayout(window)

# 创建步骤组件
step1 = StepWidget(1, "通讯检测", "验证串口连接")
step1.set_status(StepStatus.RUNNING)
layout.addWidget(step1)

# 设置为成功状态
step1.set_status(StepStatus.SUCCESS)

# 设置为失败状态并显示详情
step1.set_status(StepStatus.FAILED, "串口未响应")

# 连接排查按钮信号
step1.action_clicked.connect(lambda: print("点击排查"))

window.show()
app.exec()
```

## 样式说明

| 状态 | 边框颜色 | 背景色 | 编号圆圈 | 图标 |
|------|----------|--------|----------|------|
| PENDING | 灰色 #9e9e9e | 浅灰 #f5f5f5 | 灰色 | ⏳ |
| RUNNING | 蓝色 #2196f3 | 浅蓝 #e3f2fd | 蓝色 | 🔄 |
| SUCCESS | 绿色 #4caf50 | 浅绿 #e8f5e9 | 绿色 | ✅ |
| FAILED | 红色 #f44336 | 浅红 #ffebee | 红色 | ❌ |

## 依赖关系

```
step_widget.py
├── PyQt6.QtWidgets (QFrame, QHBoxLayout, QVBoxLayout, QLabel, QPushButton, QSizePolicy)
├── PyQt6.QtCore (Qt, pyqtSignal, QPropertyAnimation, QEasingCurve)
├── PyQt6.QtGui (QColor)
└── enum (Enum)
```

## 文件位置

```
GoDrive/src/ui/widgets/step_widget.py
```

## 注意事项

1. 排查按钮只在 `FAILED` 状态时显示
2. `RUNNING` 状态有透明度动画效果
3. 建议最小高度 70px，最大高度 100px
4. 支持通过 `setStyleSheet` 进一步自定义样式
