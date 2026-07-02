# Simulator 类详解

`Simulator` 是整个项目中最核心的类，位置在：

```text
simulator.py
```

它的作用是把两个原本分开的部分连接起来：

- 处理机调度：决定哪个进程使用 CPU；
- 主存管理：决定进程能不能进入内存，以及进程结束后如何释放内存。

所以，`Simulator` 可以理解为整个模拟系统的“总控制器”。

## 一、Simulator 负责什么

`Simulator` 主要负责以下事情：

1. 维护当前系统时间；
2. 维护所有进程的状态；
3. 让到达的进程申请内存；
4. 把分配内存成功的进程放入就绪队列；
5. 调用 CPU 调度算法选择运行进程；
6. 推进进程运行时间；
7. 进程完成后释放主存；
8. 让等待内存的进程重新尝试分配；
9. 记录调度日志；
10. 生成最终统计结果。

一句话概括：

```text
Simulator 负责控制整个系统从开始运行到所有进程结束的完整过程。
```

## 二、成员变量说明

下面这些变量都在 `__init__()` 方法中初始化。

### 1. `self.processes`

```python
self.processes = [process.clone() for process in processes]
```

保存本次模拟中的所有进程。

这里没有直接使用传入的 `processes`，而是复制了一份。
原因是：同一批测试数据可能会被用于多次算法比较，如果直接修改原始进程对象，下一次模拟会受到上一次结果影响。

这个列表中的每个元素都是一个 `Process` 对象，也就是简化版 PCB。

### 2. `self.cpu_algorithm`

```python
self.cpu_algorithm = cpu_algorithm
```

保存当前选择的 CPU 调度算法。

可选值包括：

```text
fcfs
sjf
rr
priority
```

### 3. `self.memory_algorithm`

```python
self.memory_algorithm = memory_algorithm
```

保存当前选择的内存分配算法。

可选值包括：

```text
first_fit
next_fit
best_fit
worst_fit
```

### 4. `self.memory`

```python
self.memory = MemoryManager(total_memory)
```

内存管理器对象。

它负责：

- 维护内存分区表；
- 分配内存；
- 释放内存；
- 合并相邻空闲分区；
- 计算内存利用率。

`Simulator` 不直接操作内存分区细节，而是通过 `MemoryManager` 完成。

### 5. `self.scheduler`

```python
self.scheduler = Scheduler(cpu_algorithm, time_slice)
```

CPU 调度器对象。

它负责从就绪队列中选择一个进程运行。

`Simulator` 不直接判断 FCFS、SJF、RR、Priority 的具体选择规则，而是把这个工作交给 `Scheduler`。

### 6. `self.time`

```python
self.time = 0
```

当前系统时间。

模拟一开始时间为 0。
随着 CPU 运行进程，`self.time` 会不断增加。

例如：

```text
时刻 0：P1 开始运行
P1 运行 6 个时间单位
时刻 6：P1 完成
```

### 7. `self.logs`

```python
self.logs: List[str] = []
```

调度过程日志。

系统运行时发生的重要事件都会写入这个列表，例如：

- 进程到达；
- 进程申请内存；
- 内存分配成功；
- 内存不足，进入等待队列；
- CPU 运行某进程；
- 进程完成；
- 主存释放。

这些日志最后会通过 `utils.py` 打印出来，适合放进课程设计报告或答辩展示。

### 8. `self.ready_queue`

```python
self.ready_queue: List[Process] = []
```

就绪队列。

进入这个队列的进程满足两个条件：

1. 进程已经到达；
2. 已经成功分配到内存。

CPU 调度器每次都是从 `ready_queue` 中选择进程运行。

### 9. `self.waiting_memory_queue`

```python
self.waiting_memory_queue: List[Process] = []
```

等待内存队列。

如果进程已经到达，但是主存空间不足，不能分配内存，就会进入这个队列。

它体现了课设题目中“处理机调度和主存管理结合”的要求：

```text
进程不是一到达就可以被 CPU 调度；
它必须先成功进入主存。
```

### 10. `self.finished`

```python
self.finished: List[Process] = []
```

完成队列。

已经运行结束或者被撤销的进程会放入这里。

模拟器判断一次模拟是否结束，就是看：

```python
len(self.finished) < len(self.processes)
```

当 `finished` 中的进程数量等于全部进程数量时，模拟结束。

### 11. `self.peak_memory_utilization`

```python
self.peak_memory_utilization = 0.0
```

记录模拟过程中出现过的最高内存利用率。

因为所有进程结束后内存都会被释放，如果只看结束时内存利用率，结果一定是 0。
所以这里记录“运行过程中最高使用了多少内存”，更适合做性能展示。

## 三、公开方法说明

公开方法是外部模块可以直接调用的方法。

### 1. `run()`

```python
def run(self) -> SimulationResult:
```

这是最重要的方法。

它负责启动并完成一次完整模拟。

主要流程：

1. 写入开始日志；
2. 进入主循环；
3. 检查是否有新进程到达；
4. 尝试给等待内存的进程重新分配内存；
5. 从就绪队列中选择一个进程；
6. 如果没有进程可运行，CPU 空闲，时间加 1；
7. 如果有进程可运行，调用 `_run_process()`；
8. 所有进程完成后，调用 `_build_result()` 生成结果。

关键代码逻辑：

```python
while len(self.finished) < len(self.processes):
    self._admit_arrived_processes()
    self._retry_waiting_memory_processes()

    current = self.scheduler.select_process(self.ready_queue)
    if current is None:
        self.logs.append(f"时刻 {self.time}: CPU 空闲")
        self.time += 1
        continue

    self._run_process(current)
```

阅读这个方法时要重点理解：

```text
只要还有进程没结束，系统就不断推进。
```

### 2. `block_process(pid)`

```python
def block_process(self, pid: str) -> bool:
```

手动阻塞一个就绪进程。

这个方法主要用于演示“阻塞”状态。
因为当前课设没有真实 I/O 设备，所以阻塞事件不是自动发生的，而是作为状态转换演示提供。

它会：

1. 在就绪队列中查找指定 PID 的进程；
2. 找到后从就绪队列移除；
3. 把状态改成 `BLOCKED`；
4. 写入日志；
5. 返回 `True`。

如果没找到，返回 `False`。

### 3. `wake_process(process)`

```python
def wake_process(self, process: Process) -> None:
```

唤醒一个阻塞进程。

它会：

1. 把进程状态改成 `READY`；
2. 放回就绪队列；
3. 写入日志。

### 4. `terminate_process(pid)`

```python
def terminate_process(self, pid: str) -> bool:
```

撤销一个进程。

它会在以下队列中查找进程：

- `ready_queue`
- `waiting_memory_queue`

找到后：

1. 从原队列移除；
2. 状态改成 `TERMINATED`；
3. 释放该进程占用的内存；
4. 加入 `finished`；
5. 写入日志。

## 四、内部方法说明

内部方法以下划线开头，表示它们主要由 `Simulator` 自己调用。

### 1. `_admit_arrived_processes()`

```python
def _admit_arrived_processes(self) -> None:
```

检查当前时刻是否有新进程到达。

判断条件：

```python
process.state == ProcessState.NEW and process.arrival_time <= self.time
```

如果进程到达，就调用 `_try_allocate_memory(process)` 尝试分配内存。

### 2. `_retry_waiting_memory_processes()`

```python
def _retry_waiting_memory_processes(self) -> None:
```

重新尝试给等待内存的进程分配内存。

这个方法通常在以下情况后发挥作用：

```text
某个进程完成 -> 释放内存 -> 等待内存的进程可能可以进入主存
```

注意代码中使用：

```python
for process in self.waiting_memory_queue[:]:
```

这里遍历的是队列副本。
原因是遍历过程中可能会从原队列中删除进程，直接遍历原列表容易出错。

### 3. `_try_allocate_memory(process)`

```python
def _try_allocate_memory(self, process: Process) -> bool:
```

尝试给某个进程分配内存。

如果分配失败：

1. 状态改为 `WAITING_MEMORY`；
2. 放入 `waiting_memory_queue`；
3. 写入日志；
4. 返回 `False`。

如果分配成功：

1. 记录内存起始地址 `memory_start`；
2. 状态改为 `READY`；
3. 放入 `ready_queue`；
4. 更新最高内存利用率；
5. 写入日志；
6. 返回 `True`。

这个方法是主存管理和进程状态转换连接最紧密的位置。

### 4. `_record_memory_utilization()`

```python
def _record_memory_utilization(self) -> None:
```

记录当前内存利用率是否超过历史最高值。

代码逻辑：

```python
self.peak_memory_utilization = max(
    self.peak_memory_utilization,
    self.memory.utilization()
)
```

### 5. `_run_process(process)`

```python
def _run_process(self, process: Process) -> None:
```

运行调度器选中的进程。

主要流程：

1. 如果进程第一次运行，记录 `start_time`；
2. 状态改为 `RUNNING`；
3. 根据调度算法确定本次运行时间；
4. 按时间单位推进系统时间；
5. 每推进一个时间单位，都检查是否有新进程到达；
6. 减少进程的 `remaining_time`；
7. 如果进程完成，调用 `_finish_process()`；
8. 如果是 RR 且没完成，把进程放回就绪队列。

这里特别重要的是：

```python
for _ in range(run_time):
    self.time += 1
    process.remaining_time -= 1
    self._admit_arrived_processes()
```

这样写的原因是：

如果一个进程从时刻 0 运行到时刻 6，期间时刻 1、2、3、5 可能有其他进程到达。
按单位时间推进，可以保证这些进程按真实到达时间进入系统。

### 6. `_finish_process(process)`

```python
def _finish_process(self, process: Process) -> None:
```

处理进程完成。

它会：

1. 把状态改成 `FINISHED`；
2. 记录完成时间 `finish_time`；
3. 调用 `self.memory.free(process.pid)` 释放内存；
4. 加入 `finished`；
5. 写入日志。

这一步体现了：

```text
CPU 调度结束后，会影响主存状态。
```

### 7. `_build_result()`

```python
def _build_result(self) -> SimulationResult:
```

生成最终结果。

它会计算：

- 每个进程的周转时间；
- 每个进程的等待时间；
- 平均周转时间；
- 平均等待时间；
- 总运行时间；
- 最高内存利用率。

计算公式：

```text
周转时间 = 完成时间 - 到达时间
等待时间 = 周转时间 - 服务时间
```

然后把这些结果封装成 `SimulationResult` 返回。

## 五、整体运行过程顺序

下面是 `Simulator.run()` 的完整运行顺序。

### 第一步：初始化模拟器

创建对象时会准备好：

```text
所有进程 processes
内存管理器 memory
CPU 调度器 scheduler
系统时间 time = 0
就绪队列 ready_queue = []
等待内存队列 waiting_memory_queue = []
完成队列 finished = []
日志 logs = []
```

### 第二步：进入主循环

只要还有进程没完成，就继续循环：

```python
while len(self.finished) < len(self.processes):
```

### 第三步：接收已经到达的进程

调用：

```python
self._admit_arrived_processes()
```

把到达时间小于等于当前时间的新进程接收进系统。

### 第四步：为进程申请内存

新到达的进程会调用：

```python
self._try_allocate_memory(process)
```

结果有两种：

```text
分配成功 -> READY -> ready_queue
分配失败 -> WAITING_MEMORY -> waiting_memory_queue
```

### 第五步：等待内存的进程重新尝试分配

调用：

```python
self._retry_waiting_memory_processes()
```

如果之前有进程因为内存不足而等待，现在可能因为其他进程释放内存而成功进入就绪队列。

### 第六步：CPU 调度器选择进程

调用：

```python
current = self.scheduler.select_process(self.ready_queue)
```

调度器会根据当前算法从就绪队列中选进程。

### 第七步：CPU 空闲或运行进程

如果没有就绪进程：

```text
CPU 空闲，time += 1
```

如果有进程：

```python
self._run_process(current)
```

### 第八步：进程运行

在 `_run_process()` 中：

```text
设置 RUNNING 状态
确定运行时间
推进系统时间
减少 remaining_time
运行期间继续接收新到达进程
```

### 第九步：判断进程是否完成

如果完成：

```python
self._finish_process(process)
```

进程进入 `finished`，并释放内存。

如果没有完成，并且是 RR：

```text
进程回到 ready_queue，等待下一轮时间片
```

### 第十步：所有进程完成，生成结果

当：

```python
len(self.finished) == len(self.processes)
```

主循环结束，调用：

```python
self._build_result()
```

返回 `SimulationResult`。

## 六、核心流程图

```mermaid
flowchart TD
    A[创建 Simulator 对象] --> B[初始化进程、内存管理器、调度器、队列]
    B --> C{是否所有进程完成}
    C -->|否| D[接收当前时刻已到达进程]
    D --> E[新进程尝试申请内存]
    E --> F{内存是否足够}
    F -->|是| G[进入 ready_queue]
    F -->|否| H[进入 waiting_memory_queue]
    G --> I[等待内存队列重新尝试申请]
    H --> I
    I --> J[Scheduler 从 ready_queue 选择进程]
    J --> K{是否有可运行进程}
    K -->|否| L[CPU 空闲 time加1]
    L --> C
    K -->|是| M[运行进程并推进时间]
    M --> N{进程是否完成}
    N -->|否 RR| O[回到 ready_queue]
    O --> C
    N -->|是| P[释放内存并加入 finished]
    P --> C
    C -->|是| Q[生成 SimulationResult]
```

## 七、最关键的理解点

理解 `Simulator` 时，最重要的是记住这三句话：

```text
1. 进程先申请内存，成功后才能进入就绪队列。
2. CPU 调度器只从就绪队列中选择进程运行。
3. 进程完成后释放内存，等待内存的进程才有机会继续进入系统。
```

这三点正好对应课题1的核心要求：

```text
结合处理机调度算法，模拟主存的分配回收。
```

