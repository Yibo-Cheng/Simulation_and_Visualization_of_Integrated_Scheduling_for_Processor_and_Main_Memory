"""
utils.py

本模块存放输出相关的辅助函数。
这些函数不参与算法计算，只负责把进程表、统计结果、内存分区表打印得更清楚。
"""

from typing import Iterable, List

from memory_manager import MemoryManager
from models import Process, SimulationResult


CPU_ALGORITHMS = {
    "1": ("fcfs", "先来先服务 FCFS"),
    "2": ("sjf", "短作业优先 SJF"),
    "3": ("rr", "时间片轮转 RR"),
    "4": ("priority", "优先级调度 Priority"),
}

MEMORY_ALGORITHMS = {
    "1": ("first_fit", "首次适应 First Fit"),
    "2": ("next_fit", "下次适应 Next Fit"),
    "3": ("best_fit", "最优适应 Best Fit"),
    "4": ("worst_fit", "最坏适应 Worst Fit"),
}


def print_process_table(processes: Iterable[Process]) -> None:
    """打印进程测试数据表。"""

    print("\n进程测试数据：")
    print("PID  到达时间  服务时间  所需内存(KB)  优先级")
    print("-" * 48)
    for process in processes:
        print(
            f"{process.pid:<4}{process.arrival_time:<10}{process.service_time:<10}"
            f"{process.memory_required:<14}{process.priority:<6}"
        )


def print_result(result: SimulationResult) -> None:
    """打印一次模拟的性能统计和每个进程的结果。"""

    print("\n模拟结果：")
    print(f"CPU 调度算法：{result.cpu_algorithm}")
    print(f"内存分配算法：{result.memory_algorithm}")
    print(f"总运行时间：{result.total_time}")
    print(f"平均周转时间：{result.average_turnaround_time:.2f}")
    print(f"平均等待时间：{result.average_waiting_time:.2f}")
    print(f"最高内存利用率：{result.peak_memory_utilization:.2%}")

    print("\n进程完成情况：")
    print("PID  开始时间  完成时间  周转时间  等待时间")
    print("-" * 46)
    for process in result.processes:
        finish_time = process.finish_time if process.finish_time is not None else 0
        turnaround = finish_time - process.arrival_time
        waiting = turnaround - process.service_time
        print(
            f"{process.pid:<4}{str(process.start_time):<10}{finish_time:<10}"
            f"{turnaround:<10}{waiting:<10}"
        )


def print_logs(logs: List[str], limit: int = 80) -> None:
    """打印调度日志。默认最多打印 80 行，避免控制台过长。"""

    print("\n调度过程日志：")
    print("-" * 60)
    for line in logs[:limit]:
        print(line)
    if len(logs) > limit:
        print(f"... 还有 {len(logs) - limit} 行日志未显示")


def print_memory_blocks(memory: MemoryManager) -> None:
    """打印当前内存分区表。"""

    print("\n当前内存分区表：")
    print("起始地址  结束地址  大小(KB)  状态")
    print("-" * 42)
    for block in memory.snapshot():
        owner = "空闲" if block.is_free else f"进程 {block.pid}"
        print(f"{block.start:<10}{block.end:<10}{block.size:<10}{owner}")


def print_algorithm_options(options: dict) -> None:
    """打印算法选择菜单。"""

    for key, (_, label) in options.items():
        print(f"{key}. {label}")


def print_project_tree() -> None:
    """打印项目目录树，便于报告中引用。"""

    print(
        """
topic1_scheduler_memory_sim/
├── main.py                  # 程序入口和菜单
├── models.py                # PCB、内存块、模拟结果等数据结构
├── memory_manager.py        # 四种可变分区内存分配算法
├── scheduler.py             # 四种处理机调度算法
├── simulator.py             # 综合调度模拟核心流程
├── sample_data.py           # 预设测试进程
├── utils.py                 # 表格和日志输出工具
├── README.md                # 运行说明和算法分析
└── docs/
    └── architecture.md      # Mermaid 架构图
"""
    )
