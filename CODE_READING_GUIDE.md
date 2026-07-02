# 代码阅读顺序指南

这份文档用于帮助你从整体到局部理解本课程设计项目。
建议不要一开始就逐行阅读所有代码，而是先建立“系统怎么跑起来”的整体认知，再分别看数据结构、内存管理、CPU 调度和综合模拟。

## 推荐阅读顺序

### 1. 先读 `README.md`

重点阅读：

- 项目实现了哪些功能；
- 课程设计要求和代码实现之间的对应关系；
- 项目目录树；
- CPU 调度算法和内存分配算法的优缺点。

阅读目标：

先知道这个项目是做什么的，以及它为什么满足课设1要求。

### 2. 再读 `main.py`

重点阅读：

- `main()` 主菜单循环；
- `run_single_simulation()` 如何运行一次模拟；
- `compare_cpu_algorithms()` 如何比较不同 CPU 调度算法；
- `demo_process_states()` 如何演示创建、阻塞、唤醒、撤销。

阅读目标：

弄清楚用户在控制台输入选项后，程序会调用哪些模块。
`main.py` 不负责具体算法，只负责把用户选择传给模拟器。

### 3. 阅读 `models.py`

重点阅读：

- `ProcessState`：进程有哪些状态；
- `Process`：简化版 PCB 记录了哪些信息；
- `MemoryBlock`：一个内存分区如何表示；
- `SimulationResult`：一次模拟结束后保存哪些结果。

阅读目标：

建立项目中的核心数据概念。
后面所有模块都会围绕 `Process` 和 `MemoryBlock` 工作。

### 4. 阅读 `sample_data.py`

重点阅读：

- `load_sample_processes()` 中每个进程的到达时间、服务时间、内存需求、优先级。

阅读目标：

理解程序默认测试数据。
看模拟日志时，可以对照这些数据理解为什么某个进程在某个时刻到达、为什么需要等待内存。

### 5. 阅读 `memory_manager.py`

重点阅读：

- `allocate()`：进程如何申请内存；
- `free()`：进程完成后如何释放内存；
- `_merge_free_blocks()`：释放后如何合并相邻空闲分区；
- `_first_fit()`、`_next_fit()`、`_best_fit()`、`_worst_fit()` 四种算法。

阅读目标：

理解可变分区主存管理。
这个模块只关心“内存能不能分配、怎么分配、怎么回收”，不关心 CPU 先运行谁。

### 6. 阅读 `scheduler.py`

重点阅读：

- `select_process()`：从就绪队列中选择哪个进程；
- `run_time_for()`：一次调度运行多长时间；
- `should_requeue()`：RR 时间片轮转时是否回到就绪队列；
- `_pop_shortest_job()` 和 `_pop_highest_priority()` 的选择规则。

阅读目标：

理解处理机调度算法。
这个模块只关心“谁使用 CPU”，不直接申请或释放内存。

### 7. 最后重点阅读 `simulator.py`

重点阅读：

- `run()`：完整模拟主循环；
- `_admit_arrived_processes()`：进程到达后如何进入系统；
- `_try_allocate_memory()`：进程如何从新建状态进入就绪队列或等待内存队列；
- `_run_process()`：CPU 如何运行进程，时间如何推进；
- `_finish_process()`：进程完成后如何释放内存；
- `_build_result()`：如何计算平均周转时间和平均等待时间。

阅读目标：

理解本项目最核心的逻辑：

```text
进程到达
  -> 申请主存
  -> 分配成功则进入就绪队列
  -> CPU 调度运行
  -> 进程完成后释放主存
  -> 等待内存的进程再次尝试分配
```

`simulator.py` 是 CPU 调度和主存管理结合的地方，也是最符合课设1题目要求的核心模块。

### 8. 阅读 `utils.py`

重点阅读：

- `print_process_table()`：如何输出进程测试数据；
- `print_result()`：如何输出模拟结果；
- `print_logs()`：如何输出调度日志；
- `print_project_tree()`：如何输出目录树。

阅读目标：

理解程序的输出格式。
这个模块不参与算法，只是让结果更适合展示和写报告。

### 9. 阅读 `docs/architecture.md`

重点阅读：

- 系统总体设计框架图；
- 核心流程图；
- 进程状态变化图。

阅读目标：

把前面读到的代码逻辑转换成报告和答辩中可以讲清楚的设计图。

## 建议的理解路线

可以按照下面这条主线来理解整个系统：

```text
main.py
  -> 用户选择算法
  -> Simulator.run()
  -> 进程到达
  -> MemoryManager.allocate()
  -> Scheduler.select_process()
  -> CPU 运行进程
  -> MemoryManager.free()
  -> SimulationResult 输出统计
```

## 系统运行时维护的主要数据结构

整个系统能运行起来，核心不是靠复杂框架，而是靠几个清晰的数据结构不断维护状态。
理解这些数据结构，就能理解模拟系统为什么能一步一步推进。

### 1. `Process`：进程控制块 PCB

位置：`models.py`

`Process` 是本系统最重要的数据结构，相当于操作系统中的 PCB。
每一个模拟进程都会对应一个 `Process` 对象。

它主要维护：

- `pid`：进程编号，例如 `P1`、`P2`；
- `arrival_time`：进程到达时间；
- `service_time`：进程总共需要运行的 CPU 时间；
- `remaining_time`：进程还剩多少时间没有运行；
- `memory_required`：进程需要多少主存；
- `priority`：进程优先级；
- `state`：进程当前状态；
- `start_time`：第一次获得 CPU 的时间；
- `finish_time`：进程完成时间；
- `memory_start`：进程被分配到的内存起始地址。

系统运行时，进程的 `state` 会不断变化：

```text
NEW -> WAITING_MEMORY -> READY -> RUNNING -> FINISHED
```

或者在演示功能中出现：

```text
READY -> BLOCKED -> READY
READY -> TERMINATED
```

阅读重点：

只要跟踪一个 `Process` 对象的 `state`、`remaining_time` 和 `memory_start`，
就能知道这个进程当前处在什么阶段。

### 2. `MemoryBlock`：内存分区表中的一个分区

位置：`models.py`

`MemoryBlock` 表示一段连续内存。
整个主存由多个 `MemoryBlock` 组成。

它主要维护：

- `start`：分区起始地址；
- `size`：分区大小；
- `pid`：该分区属于哪个进程，如果为 `None` 表示空闲。

例如：

```text
start=0,   size=120, pid=P1
start=120, size=180, pid=P2
start=300, size=340, pid=None
```

表示前两块内存已经分配给进程，最后一块仍然空闲。

阅读重点：

内存分配算法本质上就是在 `MemoryBlock` 列表中寻找合适的空闲块。

### 3. `MemoryManager.blocks`：内存分区表

位置：`memory_manager.py`

`MemoryManager.blocks` 是一个列表，保存当前所有内存分区。

系统刚启动时，内存只有一个完整空闲分区：

```text
[MemoryBlock(start=0, size=640, pid=None)]
```

当进程申请内存时，空闲分区会被拆分：

```text
申请 120KB 后：
[P1占用120KB, 空闲520KB]
```

当进程完成或撤销时，对应分区会释放。
如果释放后旁边也是空闲分区，系统会把它们合并。

阅读重点：

- `allocate()` 会改变 `blocks`；
- `free()` 会改变 `blocks`；
- `_merge_free_blocks()` 会把相邻空闲分区合并。

这就是可变分区存储管理的核心。

### 4. `ready_queue`：就绪队列

位置：`simulator.py`

`ready_queue` 保存已经进入主存、等待 CPU 运行的进程。

一个进程进入 `ready_queue` 必须满足两个条件：

- 进程已经到达；
- 进程所需内存已经分配成功。

CPU 调度器 `Scheduler` 每次都是从 `ready_queue` 中选择一个进程运行。

阅读重点：

`ready_queue` 是 CPU 调度算法直接操作的数据结构。

不同调度算法对它的使用方式不同：

- FCFS：取队首进程；
- SJF：选择剩余时间最短的进程；
- Priority：选择优先级最高的进程；
- RR：取队首运行一个时间片，没完成再放回队尾。

### 5. `waiting_memory_queue`：等待内存队列

位置：`simulator.py`

`waiting_memory_queue` 保存已经到达、但是因为内存不足而暂时不能进入就绪队列的进程。

这种进程状态是：

```text
WAITING_MEMORY
```

当某个进程完成并释放内存后，模拟器会调用 `_retry_waiting_memory_processes()`，
让等待内存的进程重新尝试分配内存。

阅读重点：

这个队列体现了课题1中“处理机调度和主存管理结合”的要求。
因为一个进程不是到达后就一定能参与 CPU 调度，它必须先获得主存。

### 6. `finished`：完成队列

位置：`simulator.py`

`finished` 保存已经完成或撤销的进程。

模拟器主循环的结束条件是：

```python
while len(self.finished) < len(self.processes):
```

也就是说，只有当所有进程都进入 `finished`，一次模拟才算结束。

阅读重点：

`finished` 不只是记录结果，也控制模拟什么时候停止。

### 7. `logs`：调度过程日志

位置：`simulator.py`

`logs` 保存系统运行过程中的关键事件，例如：

- 进程到达；
- 内存分配成功；
- 内存不足，进入等待队列；
- CPU 开始运行某个进程；
- 时间片用完；
- 进程完成并释放内存。

这些日志最后由 `utils.py` 打印出来。

阅读重点：

日志不是算法必须的数据结构，但它对课程设计非常重要。
它能帮助你在答辩时解释系统每一步发生了什么。

### 8. `SimulationResult`：模拟结果

位置：`models.py`

`SimulationResult` 保存一次完整模拟结束后的汇总信息。

它主要维护：

- 使用的 CPU 调度算法；
- 使用的内存分配算法；
- 调度日志；
- 所有进程的最终状态；
- 平均周转时间；
- 平均等待时间；
- 最高内存利用率；
- 总运行时间。

阅读重点：

这个结构是“系统运行结束后对外输出结果”的统一封装。
菜单中的结果展示和算法比较都依赖它。

## 数据结构之间的关系

可以把系统运行理解成下面这张关系图：

```mermaid
flowchart TD
    A[Process 进程PCB] --> B{是否到达}
    B -->|到达| C[MemoryManager.blocks 内存分区表]
    C -->|分配成功| D[ready_queue 就绪队列]
    C -->|分配失败| E[waiting_memory_queue 等待内存队列]
    D --> F[Scheduler CPU调度器]
    F --> G[RUNNING 运行状态]
    G -->|未完成| D
    G -->|完成| H[finished 完成队列]
    H --> I[MemoryManager.free 释放内存]
    I --> C
    E -->|内存释放后重试| C
    G --> J[logs 调度日志]
    H --> K[SimulationResult 统计结果]
```

最重要的一句话：

```text
Process 保存进程自身状态；
MemoryManager.blocks 保存主存状态；
ready_queue / waiting_memory_queue / finished 保存进程在系统中的位置；
Scheduler 决定 ready_queue 中谁先运行；
SimulationResult 保存最终结果。
```

## 阅读时最重要的几个问题

阅读代码时建议不断问自己这些问题：

- 一个进程什么时候进入系统？
- 一个进程什么时候能进入就绪队列？
- 如果内存不够，进程会去哪里？
- CPU 调度器根据什么选择下一个进程？
- RR 和非 RR 调度在运行时间上有什么区别？
- 进程完成后，内存如何回收？
- 为什么回收后要合并相邻空闲分区？
- 平均周转时间和平均等待时间是怎么计算出来的？

如果这些问题都能回答出来，就说明你已经建立了对整个项目的整体认知。
