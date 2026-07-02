"""
scheduler.py

本模块实现处理机调度算法。
调度器只负责“从就绪队列中选择谁运行”，不直接管理内存。
这样可以让 CPU 调度和主存管理保持清晰分工。
"""

from typing import List, Optional

from models import Process


class Scheduler:
    """
    处理机调度器。

    这个类只负责一件事：

    从 ready_queue（就绪队列）中选出下一个应该运行的进程。

    注意：
    Scheduler 不负责创建进程、不负责分配内存、不负责释放内存。
    这些工作分别由 Simulator 和 MemoryManager 完成。

    在本课程设计中，Scheduler 实现了四种处理机调度算法：

    | 算法名 | 代码中的值 | 选择规则 |
    | --- | --- | --- |
    | 先来先服务 FCFS | fcfs | 选择就绪队列队首进程 |
    | 短作业优先 SJF | sjf | 选择剩余运行时间最短的进程 |
    | 时间片轮转 RR | rr | 选择队首进程，运行一个时间片，未完成再回队尾 |
    | 优先级调度 Priority | priority | 选择优先级最高的进程，当前约定数值越小优先级越高 |

    主要变量解释表：

    | 变量名 | 类型 | 含义 |
    | --- | --- | --- |
    | self.algorithm | str | 当前使用的 CPU 调度算法 |
    | self.time_slice | int | RR 时间片长度，默认 2 |

    主要方法解释表：

    | 方法名 | 作用 |
    | --- | --- |
    | describe_selection() | 解释当前算法会如何选择进程 |
    | select_process() | 从就绪队列中选择一个进程 |
    | run_time_for() | 决定本次调度运行多长时间 |
    | should_requeue() | 判断进程是否需要重新回到就绪队列 |
    | _pop_shortest_job() | SJF 选择剩余时间最短的进程 |
    | _pop_highest_priority() | Priority 选择优先级最高的进程 |
    """

    def __init__(self, algorithm: str, time_slice: int = 2) -> None:
        """
        初始化处理机调度器。

        algorithm 决定使用哪一种调度算法。
        time_slice 只在 RR 时间片轮转算法中使用。
        """

        # 当前调度算法。它决定 select_process() 使用哪种规则选进程。
        self.algorithm: str = algorithm

        # RR 时间片大小。
        # 例如 time_slice=2 表示一个进程最多连续运行 2 个时间单位。
        self.time_slice: int = time_slice

        # 说明：
        # 本类没有单独定义 rr_queue。
        # 时间片轮转 RR 直接使用 Simulator 维护的 ready_queue：
        # - select_process() 从 ready_queue 队首取出进程；
        # - 如果进程没运行完，Simulator 再把它追加回 ready_queue 队尾。

    def describe_selection(self, ready_queue: List[Process]) -> str:
        """
        返回当前调度算法的选择原因，但不修改就绪队列。

        可视化界面需要在进程真正被 pop 出队列之前展示“为什么选择它”。
        因此这个方法只观察 ready_queue，不会删除其中的进程。
        """

        if not ready_queue:
            return "就绪队列为空，CPU 没有可调度进程。"

        if self.algorithm == "fcfs":
            process = ready_queue[0]
            return f"FCFS 按进入就绪队列的先后顺序选择队首进程 {process.pid}。"

        if self.algorithm == "sjf":
            process = min(ready_queue, key=lambda item: item.remaining_time)
            return (
                f"SJF 选择剩余运行时间最短的进程 {process.pid}，"
                f"remaining_time={process.remaining_time}。"
            )

        if self.algorithm == "priority":
            process = min(ready_queue, key=lambda item: item.priority)
            return (
                f"Priority 选择优先级最高的进程 {process.pid}，"
                f"priority={process.priority}，数值越小优先级越高。"
            )

        if self.algorithm == "rr":
            process = ready_queue[0]
            return (
                f"RR 按时间片轮转选择队首进程 {process.pid}，"
                f"本次最多运行 {self.time_slice} 个时间单位。"
            )

        return f"未知处理机调度算法：{self.algorithm}"

    def select_process(self, ready_queue: List[Process]) -> Optional[Process]:
        """
        从就绪队列中选择一个进程运行。

        对非抢占式算法，每次选择一个进程运行到完成。
        对 RR 算法，每次选择一个进程运行一个时间片。

        参数 ready_queue 是 Simulator 维护的就绪队列。
        本方法会直接从 ready_queue 中取出进程，所以调用后队列内容会发生变化。

        返回值：
        - 如果就绪队列为空，返回 None；
        - 如果有可运行进程，返回被选中的 Process 对象。
        """

        if not ready_queue:
            # 没有进程已经准备好运行，CPU 暂时没有可调度对象。
            return None

        if self.algorithm == "fcfs":
            # FCFS：谁先进入就绪队列，谁先运行。
            # ready_queue.pop(0) 表示取出队首进程。
            return ready_queue.pop(0)
        if self.algorithm == "sjf":
            # SJF：从所有就绪进程中选择剩余运行时间最短的进程。
            return self._pop_shortest_job(ready_queue)
        if self.algorithm == "priority":
            # Priority：从所有就绪进程中选择优先级最高的进程。
            return self._pop_highest_priority(ready_queue)
        if self.algorithm == "rr":
            # RR：和 FCFS 一样先取队首，但只运行一个时间片。
            # 如果进程没完成，Simulator 会把它重新放回队尾。
            return ready_queue.pop(0)

        raise ValueError(f"未知处理机调度算法：{self.algorithm}")

    def run_time_for(self, process: Process) -> int:
        """
        返回本次进程可以连续运行的时间。

        RR 只运行一个时间片；其他算法为了简化教学演示，采用非抢占式运行到结束。

        例：
        - P1 remaining_time=6，FCFS 下返回 6；
        - P1 remaining_time=6，RR 时间片为 2，则返回 2；
        - P1 remaining_time=1，RR 时间片为 2，则返回 1。
        """

        if self.algorithm == "rr":
            # RR 不能超过时间片，也不能超过进程剩余时间。
            return min(self.time_slice, process.remaining_time)

        # 非 RR 算法采用非抢占式处理：本次直接运行到该进程完成。
        return process.remaining_time

    def should_requeue(self, process: Process) -> bool:
        """
        判断进程本次运行后是否还需要回到就绪队列。

        只有 RR 算法存在这种情况：
        一个进程运行完一个时间片后，如果 remaining_time 仍然大于 0，
        说明它还没完成，需要重新排到就绪队列队尾。
        """

        return self.algorithm == "rr" and process.remaining_time > 0

    def _pop_shortest_job(self, ready_queue: List[Process]) -> Process:
        """
        短作业优先：选择剩余运行时间最短的进程。

        ready_queue 中保存的是已经分配主存并等待 CPU 的进程。
        这里通过 min() 找到 remaining_time 最小的进程下标，
        然后用 pop(index) 把它从就绪队列中取出。
        """

        index = min(range(len(ready_queue)), key=lambda i: ready_queue[i].remaining_time)
        return ready_queue.pop(index)

    def _pop_highest_priority(self, ready_queue: List[Process]) -> Process:
        """
        优先级调度：选择优先级最高的进程。

        当前约定 priority 数值越小，优先级越高。
        例如 priority=1 的进程优先于 priority=3 的进程运行。
        """

        index = min(range(len(ready_queue)), key=lambda i: ready_queue[i].priority)
        return ready_queue.pop(index)
