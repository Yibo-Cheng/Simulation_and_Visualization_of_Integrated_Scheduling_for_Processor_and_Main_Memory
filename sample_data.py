"""
sample_data.py

本模块提供预设测试数据。
数据规模故意保持较小，方便在答辩时逐步解释每个进程如何进入内存、
如何被 CPU 调度，以及完成后如何释放内存。
"""

from typing import List

from models import Process


def load_sample_processes() -> List[Process]:
    """
    返回一组固定测试进程。

    字段含义：
    pid: 进程编号
    arrival_time: 到达时间
    service_time: 需要 CPU 运行的总时间
    memory_required: 所需主存大小，单位 KB
    priority: 优先级，数值越小优先级越高
    """

    return [
        Process("P1", arrival_time=0, service_time=6, memory_required=120, priority=3),
        Process("P2", arrival_time=1, service_time=4, memory_required=180, priority=1),
        Process("P3", arrival_time=2, service_time=8, memory_required=90, priority=4),
        Process("P4", arrival_time=3, service_time=3, memory_required=220, priority=2),
        Process("P5", arrival_time=5, service_time=5, memory_required=160, priority=5),
    ]
