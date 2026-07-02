"""
models.py

本模块集中定义课程设计中会用到的基础数据结构。
这些结构相当于系统中的“公共语言”，调度器、内存管理器和模拟器都会使用它们。

为了便于大二课程设计阅读，这里没有使用复杂框架，只使用 Python 标准库 dataclass。
"""

from dataclasses import dataclass, field
from enum import Enum
from typing import Any, Dict, List, Optional


class ProcessState(Enum):
    """进程状态枚举，用于模拟进程生命周期。"""

    NEW = "新建"
    WAITING_MEMORY = "等待内存"
    READY = "就绪"
    RUNNING = "运行"
    BLOCKED = "阻塞"
    FINISHED = "完成"
    TERMINATED = "撤销"


@dataclass
class Process:
    """
    进程控制块 PCB 的简化版本。

    课程设计中不需要真正创建操作系统进程，只需要用这个对象记录一个进程的状态、
    调度信息和内存需求。

    可以把 Process 理解成教材中的 PCB（Process Control Block）。
    操作系统调度进程时，并不是只需要知道进程名字，还要知道：
    - 它什么时候到达；
    - 它总共要运行多久；
    - 它还剩多少时间没运行；
    - 它需要多少主存；
    - 它现在处于什么状态；
    - 它什么时候开始运行、什么时候完成。

    本类中的字段就是围绕这些信息设计的。

    主要变量解释表：

    | 变量名 | 类型 | 含义 |
    | --- | --- | --- |
    | pid | str | 进程编号，用于区分不同进程 |
    | arrival_time | int | 到达时间，系统时间达到该值后进程进入系统 |
    | service_time | int | 服务时间，表示进程总共需要运行多久 |
    | memory_required | int | 所需主存大小，单位 KB |
    | priority | int | 优先级，数值越小优先级越高 |
    | io_probability | int | 每运行一个时间单位触发 I/O 阻塞的概率，0 表示不会主动阻塞 |
    | remaining_time | int | 剩余运行时间，随着 CPU 运行逐渐减少 |
    | state | ProcessState | 当前进程状态，例如 NEW、READY、RUNNING、FINISHED |
    | start_time | Optional[int] | 第一次获得 CPU 的时间 |
    | finish_time | Optional[int] | 进程完成时间 |
    | memory_start | Optional[int] | 分配到的内存起始地址 |
    | block_remaining | int | 处于阻塞队列时剩余 I/O 等待时间 |
    """

    # 进程编号，用于区分不同进程，例如 P1、P2、P3。
    # 在内存分区表中，也会用 pid 标记某个分区属于哪个进程。
    pid: str

    # 到达时间。
    # 当系统时间 self.time >= arrival_time 时，模拟器才会把该进程接收进系统。
    arrival_time: int

    # 服务时间，也就是该进程总共需要占用 CPU 运行多少个时间单位。
    # 例如 service_time=6 表示该进程需要运行 6 个时间单位才能完成。
    service_time: int

    # 进程需要的主存大小，单位是 KB。
    # 只有内存管理器成功分配这么多空间后，进程才能进入就绪队列。
    memory_required: int

    # 进程优先级。
    # 在 Priority 调度算法中使用，当前约定：数值越小，优先级越高。
    priority: int = 5

    # I/O 阻塞触发概率，单位是百分比。
    # 例如 io_probability=20 表示进程每运行 1 个时间单位后，有 20% 概率发起 I/O。
    # io_probability=0 表示纯 CPU 计算进程，不会主动进入阻塞队列。
    io_probability: int = 0

    # 剩余运行时间。
    # 程序创建 Process 对象时不需要手动传入，它会在 __post_init__ 中
    # 自动初始化为 service_time。进程每运行一段时间，该值就会减少。
    remaining_time: int = field(init=False)

    # 当前进程状态。
    # 初始状态是 NEW，之后会随着模拟过程变化为 READY、RUNNING、
    # WAITING_MEMORY、FINISHED 等。
    state: ProcessState = field(default=ProcessState.NEW)

    # 第一次获得 CPU 的时间。
    # 如果进程还没有运行过，该值为 None。
    # 它可以用来观察进程的响应情况。
    start_time: Optional[int] = None

    # 进程完成时间。
    # 如果进程还没有完成，该值为 None。
    # 计算周转时间时会用到它：周转时间 = finish_time - arrival_time。
    finish_time: Optional[int] = None

    # 进程被分配到的内存起始地址。
    # 如果还没有成功分配内存，该值为 None。
    memory_start: Optional[int] = None

    # 阻塞剩余时间。
    # 进程发起 I/O 后进入阻塞队列，该值会被设置为 1~5 的整数；
    # 系统时间每推进 1 个单位，该值减 1，减到 0 时唤醒回就绪队列。
    block_remaining: int = 0

    def __post_init__(self) -> None:
        """
        dataclass 对象初始化完成后自动调用的方法。

        remaining_time 不让外部手动传入，而是在这里统一设置为 service_time。
        这样可以保证：
        - 新创建的进程一开始剩余运行时间一定等于总服务时间；
        - 使用者创建 Process 时只需要填写最核心的输入数据；
        - 后续 CPU 每运行一次，再由模拟器减少 remaining_time。
        """

        self.remaining_time = self.service_time

    def clone(self) -> "Process":
        """
        复制一个新的进程对象。

        多次模拟不同算法时，不能复用同一批进程对象，否则上一次模拟留下的
        remaining_time、state 等字段会影响下一次结果。

        例如：
        第一次运行 FCFS 后，P1 的 remaining_time 已经变成 0，state 已经变成 FINISHED。
        如果第二次运行 SJF 还继续使用这个 P1 对象，SJF 得到的就不是初始进程了。

        所以每次模拟开始前，Simulator 都会调用 clone()，得到一批干净的新进程。
        """

        return Process(
            pid=self.pid,
            arrival_time=self.arrival_time,
            service_time=self.service_time,
            memory_required=self.memory_required,
            priority=self.priority,
            io_probability=self.io_probability,
        )


@dataclass
class MemoryBlock:
    """
    可变分区主存管理中的一个内存分区。

    start 表示分区起始地址，size 表示分区大小，pid 为空时表示该分区空闲。
    """

    start: int
    size: int
    pid: Optional[str] = None

    @property
    def is_free(self) -> bool:
        return self.pid is None

    @property
    def end(self) -> int:
        return self.start + self.size - 1


@dataclass
class SimulationResult:
    """一次完整模拟的结果，用于输出日志和性能指标。"""

    cpu_algorithm: str
    memory_algorithm: str
    logs: List[str]
    processes: List[Process]
    average_turnaround_time: float
    average_waiting_time: float
    peak_memory_utilization: float
    total_time: int
    snapshots: List[Dict[str, Any]] = field(default_factory=list)
