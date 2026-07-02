"""
simulator.py

本模块是系统的核心控制器。
它把“进程调度”和“主存分配回收”结合起来，形成完整的模拟流程：
进程到达 -> 申请内存 -> 进入就绪队列 -> CPU 调度运行 -> I/O 阻塞/完成释放内存。
"""

import random
from typing import Any, Dict, List, Optional

from memory_manager import MemoryManager
from models import Process, ProcessState, SimulationResult
from scheduler import Scheduler


class Simulator:
    """
    处理机和主存储器综合调度模拟器。

    这个类是整个课程设计的核心。它本身不具体实现某一种 CPU 调度算法，
    也不具体实现某一种内存分配算法，而是负责把两部分组合起来：

    1. 调用 MemoryManager，决定进程能否进入主存；
    2. 调用 Scheduler，决定就绪队列中的哪个进程使用 CPU；
    3. 维护进程状态、系统时间、调度日志和最终统计结果。

    整体运行主线：

    进程到达 -> 申请主存 -> 成功则进入就绪队列 -> CPU 调度运行
    -> 进程完成 -> 释放主存 -> 等待内存的进程重新尝试申请主存。

    主要成员变量表：

    | 变量名 | 类型 | 作用 |
    | --- | --- | --- |
    | self.processes | List[Process] | 本次模拟中的全部进程，相当于系统中的所有 PCB |
    | self.cpu_algorithm | str | 当前选择的 CPU 调度算法名称 |
    | self.memory_algorithm | str | 当前选择的主存分配算法名称 |
    | self.memory | MemoryManager | 主存管理器，维护分区表并负责分配、释放、合并内存 |
    | self.scheduler | Scheduler | CPU 调度器，负责从就绪队列中选择进程 |
    | self.time | int | 当前系统时间，随着进程运行不断增加 |
    | self.logs | List[str] | 调度过程日志，用于记录系统运行过程 |
    | self.ready_queue | List[Process] | 就绪队列，保存已分配内存、等待 CPU 的进程 |
    | self.waiting_memory_queue | List[Process] | 等待内存队列，保存已到达但暂时分配不到内存的进程 |
    | self.blocked_queue | List[Process] | 阻塞队列，保存正在等待 I/O 完成的进程 |
    | self.finished | List[Process] | 完成队列，保存已经完成或撤销的进程 |
    | self.peak_memory_utilization | float | 模拟过程中出现过的最高内存利用率 |
    | self.snapshots | List[Dict] | 可视化界面使用的状态快照列表 |
    """

    def __init__(
        self,
        processes: List[Process],
        cpu_algorithm: str,
        memory_algorithm: str,
        total_memory: int = 640,
        time_slice: int = 2,
        io_random_seed: int = 42,
    ) -> None:
        # 本次模拟中的所有进程。
        # 注意：这里复制了一份新进程，而不是直接使用传入对象。
        # 原因是多次比较算法时，每次模拟都需要从“初始状态”开始。
        self.processes = [process.clone() for process in processes]#进行一次新的进程创建

        # 当前选择的处理机调度算法，例如 fcfs、sjf、rr、priority。
        self.cpu_algorithm = cpu_algorithm

        # 当前选择的主存分配算法，例如 first_fit、next_fit、best_fit、worst_fit。
        self.memory_algorithm = memory_algorithm

        # 主存管理器，内部维护内存分区表。
        # 进程申请内存、释放内存、合并空闲分区都通过它完成。
        self.memory = MemoryManager(total_memory)

        # CPU 调度器，负责从 ready_queue 中选出下一个运行进程。
        self.scheduler = Scheduler(cpu_algorithm, time_slice)

        # 当前系统时间。模拟开始时为 0，CPU 每运行一个时间单位就增加 1。
        self.time = 0

        # 调度日志。系统中的关键事件都会写入这里，最后用于输出运行过程。
        self.logs: List[str] = []

        # 就绪队列。只有“已经到达并且已经成功分配主存”的进程才能进入这里。
        self.ready_queue: List[Process] = []

        # 等待内存队列。进程已经到达，但主存不足时，先放在这里等待。
        self.waiting_memory_queue: List[Process] = []

        # 阻塞队列。进程运行时触发 I/O 后进入这里。
        # 阻塞期间仍然占用已经分配的主存，但不占用 CPU。
        self.blocked_queue: List[Process] = []

        # 完成队列。进程正常完成或被撤销后放入这里。
        # 当 finished 中的进程数量等于 processes 数量时，模拟结束。
        self.finished: List[Process] = []

        # 最高内存利用率。结束时内存通常会全部释放，所以记录运行过程中的峰值更有意义。
        self.peak_memory_utilization = 0.0

        # 状态快照列表。
        # 每个 snapshot 都记录某一时刻系统的 CPU、队列、进程、内存和事件日志。
        # 可视化界面不重新计算调度过程，只按这个列表逐步播放。
        self.snapshots: List[Dict[str, Any]] = []

        # I/O 阻塞使用的伪随机数发生器。
        # 固定种子可以保证同一组数据每次演示结果一致，便于答辩。
        self.io_random = random.Random(io_random_seed)

    def run(self) -> SimulationResult:
        """
        运行一次完整模拟，并返回统计结果。

        这是 Simulator 最重要的方法，可以理解为“系统主循环”。
        只要还有进程没有完成，它就会不断执行：
        1. 接收已经到达的进程；
        2. 尝试给等待内存的进程分配主存；
        3. 从就绪队列中选择一个进程运行；
        4. 如果没有进程可运行，则 CPU 空闲一个时间单位；
        5. 如果有进程可运行，则调用 _run_process() 推进执行。
        """

        self.logs.append(
            f"开始模拟：CPU算法={self.cpu_algorithm}，内存算法={self.memory_algorithm}"
        )
        self._record_snapshot(
            phase="SIMULATION_START",
            event=f"开始模拟：CPU算法={self.cpu_algorithm}，内存算法={self.memory_algorithm}",
        )

        while len(self.finished) < len(self.processes):
            self._admit_arrived_processes()#接收已经到达的进程，尝试分配主存
            self._retry_waiting_memory_processes()

            selection_reason = self.scheduler.describe_selection(self.ready_queue)
            self._record_snapshot(
                phase="CPU_SCHEDULING",
                event=f"准备进行 CPU 调度。{selection_reason}",
                selection_reason=selection_reason,
            )
            current = self.scheduler.select_process(self.ready_queue)
            if current is None:
                # 没有就绪进程时，系统时间向后推进一格，等待新进程到达或内存释放。
                self.logs.append(f"时刻 {self.time}: CPU 空闲")
                self._record_snapshot(
                    phase="CPU_IDLE",
                    event="就绪队列为空，CPU 空闲一个时间单位。",
                    selection_reason=selection_reason,
                )
                self.time += 1
                self._update_blocked_processes()
                continue

            self._record_snapshot(
                phase="CPU_SELECTED",
                event=f"CPU 选中进程 {current.pid}。{selection_reason}",
                cpu_status="running",
                cpu_pid=current.pid,
                current_process=current,
                selection_reason=selection_reason,
            )
            self._run_process(current)

        self._record_snapshot(
            phase="SIMULATION_FINISHED",
            event="所有进程已经完成，模拟结束。",
        )
        return self._build_result()

    def block_process(self, pid: str) -> bool:
        """
        手动阻塞一个就绪进程，用于菜单演示。

        完整自动模拟中没有真实 I/O 事件，因此阻塞/唤醒作为状态转换演示功能提供。
        如果在 ready_queue 中找到了指定进程，就把它移出就绪队列，并把状态改成 BLOCKED。
        """

        for process in self.ready_queue:
            if process.pid == pid:
                process.state = ProcessState.BLOCKED
                self.ready_queue.remove(process)
                self.logs.append(f"时刻 {self.time}: {pid} 被阻塞")
                return True
        return False

    def wake_process(self, process: Process) -> None:
        """
        将阻塞进程唤醒并放回就绪队列。

        这里不重新申请内存，因为阻塞进程在阻塞前已经获得主存。
        唤醒后只需要重新参与 CPU 调度。
        """

        process.state = ProcessState.READY
        self.ready_queue.append(process)
        self.logs.append(f"时刻 {self.time}: {process.pid} 被唤醒，回到就绪队列")

    def terminate_process(self, pid: str) -> bool:
        """
        撤销一个进程，并释放它已经占用的内存。

        撤销可以发生在 ready_queue 或 waiting_memory_queue 中。
        如果进程已经占用内存，就通过 memory.free(pid) 释放。
        """

        for queue in [self.ready_queue, self.waiting_memory_queue]:
            for process in queue:
                if process.pid == pid:
                    queue.remove(process)
                    process.state = ProcessState.TERMINATED
                    process.block_remaining = 0
                    self.memory.free(pid)
                    self.finished.append(process)
                    self.logs.append(f"时刻 {self.time}: {pid} 被撤销，释放内存")
                    return True
        return False

    def _update_blocked_processes(self) -> None:
        """
        更新阻塞队列。

        这是从 C++ 参考实现迁移来的思想：
        阻塞队列中的进程每经过一个时间单位，block_remaining 减 1；
        当 block_remaining 减到 0，说明 I/O 完成，进程被唤醒并回到就绪队列。
        """

        if not self.blocked_queue:
            return

        for process in self.blocked_queue[:]:
            if process.block_remaining > 0:
                process.block_remaining -= 1
                self.logs.append(
                    f"时刻 {self.time}: {process.pid} 正在等待 I/O，剩余阻塞时间 {process.block_remaining}"
                )
                self._record_snapshot(
                    phase="IO_BLOCK_TICK",
                    event=(
                        f"{process.pid} 位于阻塞队列，I/O 等待时间减少为 "
                        f"{process.block_remaining}。"
                    ),
                )

            if process.block_remaining <= 0:
                self.blocked_queue.remove(process)
                process.state = ProcessState.READY
                self.ready_queue.append(process)
                self.logs.append(f"时刻 {self.time}: {process.pid} I/O 完成，唤醒回到就绪队列")
                self._record_snapshot(
                    phase="IO_COMPLETED",
                    event=f"{process.pid} I/O 完成，从阻塞队列进入就绪队列。",
                )

    def _admit_arrived_processes(self) -> None:
        """
        把当前时刻已经到达的新进程加入系统。

        判断依据是 arrival_time。只有 state 仍然是 NEW 的进程才会被接收，
        这样可以避免同一个进程被重复加入系统。
        """

        for process in self.processes:
            if process.state == ProcessState.NEW and process.arrival_time <= self.time:
                self.logs.append(
                    f"时刻 {self.time}: {process.pid} 到达，申请 {process.memory_required}KB 内存"
                )
                self._record_snapshot(
                    phase="PROCESS_ARRIVAL",
                    event=(
                        f"{process.pid} 到达系统，准备申请 "
                        f"{process.memory_required}KB 主存。"
                    ),
                )
                self._try_allocate_memory(process)

    def _retry_waiting_memory_processes(self) -> None:
        """
        尝试给等待内存的进程重新分配内存。

        进程完成释放内存后，原本等待的进程可能就可以进入主存。
        """

        if self.waiting_memory_queue:
            self._record_snapshot(
                phase="WAITING_RETRY",
                event="开始检查等待内存队列，尝试为等待进程重新分配主存。",
            )

        for process in self.waiting_memory_queue[:]:
            if self._try_allocate_memory(process):
                self.waiting_memory_queue.remove(process)
                self._record_snapshot(
                    phase="WAITING_RETRY_SUCCESS",
                    event=f"{process.pid} 从等待内存队列中移除，进入就绪队列。",
                )

    def _try_allocate_memory(self, process: Process) -> bool:
        """
        为进程申请内存，成功则进入就绪队列，失败则等待内存。

        这个方法体现了 CPU 调度和主存管理的结合：
        进程不是到达后马上就能运行，必须先申请到主存。
        """

        before_blocks = self._memory_snapshot()
        start = self.memory.allocate(
            process.pid, process.memory_required, self.memory_algorithm
        )
        if start is None:
            already_waiting = process.state == ProcessState.WAITING_MEMORY
            if process.state != ProcessState.WAITING_MEMORY:
                process.state = ProcessState.WAITING_MEMORY
                self.waiting_memory_queue.append(process)
            self.logs.append(f"时刻 {self.time}: {process.pid} 内存不足，进入等待内存队列")
            self._record_snapshot(
                phase="MEMORY_ALLOCATE_FAILED",
                event=(
                    f"{process.pid} 申请 {process.memory_required}KB 主存失败，"
                    f"{'继续留在' if already_waiting else '进入'}等待内存队列。"
                ),
                extra={"memory_before": before_blocks},
            )
            return False

        process.memory_start = start
        process.state = ProcessState.READY
        self.ready_queue.append(process)
        self._record_memory_utilization()
        self.logs.append(
            f"时刻 {self.time}: {process.pid} 分配内存成功，起始地址={start}KB，进入就绪队列"
        )
        self._record_snapshot(
            phase="MEMORY_ALLOCATED",
            event=(
                f"{process.pid} 申请 {process.memory_required}KB 主存成功，"
                f"分配起始地址 {start}KB，进入就绪队列。"
            ),
            extra={
                "allocated": {
                    "pid": process.pid,
                    "start": start,
                    "size": process.memory_required,
                },
                "memory_before": before_blocks,
            },
        )
        return True

    def _record_memory_utilization(self) -> None:
        """记录模拟过程中出现过的最高内存利用率。"""

        self.peak_memory_utilization = max(
            self.peak_memory_utilization, self.memory.utilization()
        )

    def _run_process(self, process: Process) -> None:
        """
        运行被调度器选中的进程。

        对 FCFS、SJF、Priority 来说，一次通常运行到进程完成。
        对 RR 来说，一次只运行一个时间片，没完成就回到就绪队列尾部。
        """

        if process.start_time is None:
            process.start_time = self.time

        process.state = ProcessState.RUNNING
        run_time = self.scheduler.run_time_for(process)
        self.logs.append(
            f"时刻 {self.time}: CPU 运行 {process.pid}，运行时间={run_time}"
        )
        self._record_snapshot(
            phase="CPU_RUNNING_START",
            event=f"{process.pid} 开始运行，本次计划运行 {run_time} 个时间单位。",
            cpu_status="running",
            cpu_pid=process.pid,
            current_process=process,
        )

        # 按时间单位推进，保证运行期间到达的新进程能按真实到达时间进入系统。
        for _ in range(run_time):
            previous_time = self.time
            self.time += 1
            process.remaining_time -= 1
            self._admit_arrived_processes()
            self._update_blocked_processes()
            self._record_snapshot(
                phase="CPU_RUNNING",
                event=(
                    f"{process.pid} 运行 1 个时间单位："
                    f"系统时间 {previous_time} -> {self.time}，"
                    f"remaining_time={process.remaining_time}。"
                ),
                cpu_status="running",
                cpu_pid=process.pid,
                current_process=process,
            )

            if process.remaining_time > 0 and self._should_block_for_io(process):
                self._block_running_process(process)
                return

        if process.remaining_time == 0:
            self._finish_process(process)
        elif self.scheduler.should_requeue(process):
            process.state = ProcessState.READY
            self.ready_queue.append(process)
            self.logs.append(
                f"时刻 {self.time}: {process.pid} 时间片用完，剩余 {process.remaining_time}，回到就绪队列"
            )
            self._record_snapshot(
                phase="PROCESS_REQUEUED",
                event=(
                    f"{process.pid} 时间片用完但尚未完成，"
                    f"remaining_time={process.remaining_time}，重新回到就绪队列。"
                ),
            )

    def _should_block_for_io(self, process: Process) -> bool:
        """
        判断运行进程是否触发 I/O 阻塞。

        迁移自 C++ 参考实现中的 io_prob 设计：
        每运行 1 个时间单位，生成 0~99 的随机数；
        如果随机数小于 io_probability，则触发 I/O。
        """

        if process.io_probability <= 0:
            return False
        return self.io_random.randrange(100) < process.io_probability

    def _block_running_process(self, process: Process) -> None:
        """
        将当前运行进程放入阻塞队列。

        阻塞时间采用 C++ 参考实现中的 1~5 个时间单位，并使用固定随机种子保证可复现。
        """

        process.state = ProcessState.BLOCKED
        process.block_remaining = self.io_random.randint(1, 5)
        self.blocked_queue.append(process)
        self.logs.append(
            f"时刻 {self.time}: {process.pid} 触发 I/O 阻塞，阻塞时间 {process.block_remaining}"
        )
        self._record_snapshot(
            phase="IO_BLOCKED",
            event=(
                f"{process.pid} 触发 I/O 请求，进入阻塞队列，"
                f"block_remaining={process.block_remaining}。"
            ),
            cpu_status="idle",
        )

    def _finish_process(self, process: Process) -> None:
        """
        进程完成后释放内存，并记录完成时间。

        这一步会改变两个系统状态：
        1. 进程状态变为 FINISHED，并进入 finished 队列；
        2. 该进程占用的主存被释放，等待内存的进程后续可能被调入。
        """

        memory_before = self._memory_snapshot()
        process.state = ProcessState.FINISHED
        process.block_remaining = 0
        process.finish_time = self.time
        self.memory.free(process.pid)
        self.finished.append(process)
        self.logs.append(f"时刻 {self.time}: {process.pid} 完成，释放主存")
        self._record_snapshot(
            phase="PROCESS_FINISHED",
            event=f"{process.pid} 运行完成，状态变为 Finished，并释放占用的主存。",
            extra={"memory_before": memory_before},
        )

    def _record_snapshot(
        self,
        phase: str,
        event: str,
        cpu_status: str = "idle",
        cpu_pid: Optional[str] = None,
        current_process: Optional[Process] = None,
        selection_reason: str = "",
        extra: Optional[Dict[str, Any]] = None,
    ) -> None:
        """
        记录一次系统状态快照，供可视化页面逐步播放。

        这个方法只读取当前系统状态，不改变调度算法和内存分配算法。
        """

        snapshot: Dict[str, Any] = {
            "index": len(self.snapshots),
            "time": self.time,
            "phase": phase,
            "event": event,
            "cpu": {
                "status": cpu_status,
                "pid": cpu_pid,
                "remaining_time": (
                    current_process.remaining_time if current_process else None
                ),
                "selection_reason": selection_reason,
            },
            "ready_queue": [process.pid for process in self.ready_queue],
            "waiting_queue": [process.pid for process in self.waiting_memory_queue],
            "blocked_queue": [process.pid for process in self.blocked_queue],
            "memory": self._memory_snapshot(),
            "processes": self._process_snapshot(),
            "logs": self.logs[:],
        }
        if extra:
            snapshot.update(extra)
        self.snapshots.append(snapshot)

    def _memory_snapshot(self) -> List[Dict[str, Any]]:
        """把当前内存分区表转换成前端容易展示的字典列表。"""

        return [
            {
                "start": block.start,
                "end": block.end,
                "size": block.size,
                "status": "free" if block.is_free else "used",
                "pid": block.pid,
            }
            for block in self.memory.snapshot()
        ]

    def _process_snapshot(self) -> List[Dict[str, Any]]:
        """把所有进程 PCB 的关键字段转换成快照。"""

        return [
            {
                "pid": process.pid,
                "arrival_time": process.arrival_time,
                "burst_time": process.service_time,
                "service_time": process.service_time,
                "remaining_time": process.remaining_time,
                "memory_required": process.memory_required,
                "priority": process.priority,
                "io_probability": process.io_probability,
                "block_remaining": process.block_remaining,
                "state": process.state.value,
                "start_time": process.start_time,
                "finish_time": process.finish_time,
                "memory_start": process.memory_start,
            }
            for process in self.processes
        ]

    def _build_result(self) -> SimulationResult:
        """
        计算平均周转时间、平均等待时间和内存利用率等统计指标。

        周转时间 = 完成时间 - 到达时间。
        等待时间 = 周转时间 - 服务时间。
        最后把所有统计值封装到 SimulationResult 中，交给 utils.py 输出。
        """

        turnaround_times = []
        waiting_times = []

        for process in self.processes:
            finish_time = process.finish_time if process.finish_time is not None else self.time
            turnaround = finish_time - process.arrival_time
            waiting = turnaround - process.service_time
            turnaround_times.append(turnaround)
            waiting_times.append(waiting)

        average_turnaround = sum(turnaround_times) / len(turnaround_times)
        average_waiting = sum(waiting_times) / len(waiting_times)

        return SimulationResult(
            cpu_algorithm=self.cpu_algorithm,
            memory_algorithm=self.memory_algorithm,
            logs=self.logs,
            processes=self.processes,
            average_turnaround_time=average_turnaround,
            average_waiting_time=average_waiting,
            peak_memory_utilization=self.peak_memory_utilization,
            total_time=self.time,
            snapshots=self.snapshots,
        )
