"""
GoDrive Core Module

包含协议实现和通信核心功能
"""

from .protocol import (
    Command,
    StateFrame,
    CalibrationData,
    MotorElectricalParams,
    MTProtocol
)

__all__ = [
    'Command',
    'StateFrame',
    'CalibrationData',
    'MotorElectricalParams',
    'MTProtocol'
]
