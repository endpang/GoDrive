"""
GoDrive - 电机诊断工具

主程序入口
"""

import sys
import logging
from pathlib import Path

# 添加 src 到路径
src_dir = Path(__file__).parent
sys.path.insert(0, str(src_dir))

from PyQt6.QtWidgets import QApplication
from PyQt6.QtCore import Qt
from ui.main_window import MainWindow


def setup_logging():
    """配置日志"""
    logging.basicConfig(
        level=logging.INFO,
        format='%(asctime)s - %(name)s - %(levelname)s - %(message)s',
        handlers=[
            logging.StreamHandler(sys.stdout)
        ]
    )


def main():
    """主函数"""
    setup_logging()
    logger = logging.getLogger('GoDrive')
    logger.info("=" * 50)
    logger.info("GoDrive 启动")
    logger.info("=" * 50)

    # 启用高DPI支持
    if hasattr(Qt, 'AA_EnableHighDpiScaling'):
        QApplication.setAttribute(Qt.ApplicationAttribute.AA_EnableHighDpiScaling, True)
    if hasattr(Qt, 'AA_UseHighDpiPixmaps'):
        QApplication.setAttribute(Qt.ApplicationAttribute.AA_UseHighDpiPixmaps, True)

    app = QApplication(sys.argv)
    app.setApplicationName("GoDrive")
    app.setApplicationVersion("1.0.0")

    # 设置应用样式
    app.setStyle('Fusion')

    window = MainWindow()
    window.show()

    logger.info("主窗口已显示")

    sys.exit(app.exec())


if __name__ == "__main__":
    main()
