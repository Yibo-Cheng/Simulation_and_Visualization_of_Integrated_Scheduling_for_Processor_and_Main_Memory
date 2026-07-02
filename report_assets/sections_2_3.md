# 二. 系统分析

本系统面向操作系统课程设计中的处理机调度与主存储器管理综合模拟问题。系统不直接创建真实操作系统进程，而是用 Process 对象模拟进程控制块，用 MemoryBlock 模拟可变分区主存，用 Scheduler 和 MemoryManager 分别完成 CPU 调度与主存分配回收。Simulator 作为主控制器，将进程到达、内存申请、就绪排队、CPU 运行和主存释放串联为完整流程。

<p align="center">表 2-1 系统分析表</p>

| 分析项 | 具体内容 | 设计落实 |
| --- | --- | --- |
| 系统功能 | 模拟处理机调度与可变分区主存管理的协同过程。系统能够接收预设进程，完成进程到达、申请主存、进入就绪队列、CPU 调度运行、完成释放主存等流程。 | 由 Simulator 统一维护系统时间、就绪队列、等待内存队列和完成队列。 |
| CPU 调度能力 | 支持 FCFS、SJF、RR、Priority 四类算法，便于比较不同调度策略对周转时间和等待时间的影响。 | 由 Scheduler.select_process()、run_time_for() 和 should_requeue() 实现。 |
| 主存管理能力 | 采用可变分区管理方式，支持首次适应、下次适应、最优适应和最坏适应四种分配策略，并在回收后合并相邻空闲分区。 | 由 MemoryManager.allocate()、free()、_merge_free_blocks() 实现。 |
| 输入约束 | 输入进程需包含 pid、arrival_time、service_time、memory_required、priority 等字段；内存需求超过可用连续空闲区时不能进入就绪队列。 | 通过 Process 数据类和等待内存队列限制进程流转。 |
| 输出与可观察性 | 系统输出调度日志、进程结果表、平均周转时间、平均等待时间、峰值内存利用率以及可视化快照。 | 由 SimulationResult、utils.py 和 snapshots 字段承载。 |
| 性能关注 | 主要关注模拟时间推进效率、平均周转时间、平均等待时间、总完成时间和内存利用率。由于课程设计规模较小，算法复杂度以清晰可解释为优先。 | SJF/Priority 通过线性扫描就绪队列选择进程；内存算法通过线性扫描分区表选择空闲块。 |
| 系统边界 | 系统是教学模拟程序，不真正创建操作系统进程，也不真实占用物理内存；I/O 阻塞只作为状态转换演示。 | Process 对象表示 PCB，MemoryBlock 表示模拟分区。 |
| 解决方案 | 采用“主控模拟器 + CPU 调度器 + 内存管理器 + 公共数据模型”的分层结构，使调度策略和内存策略可以独立替换、组合和比较。 | 模块职责清晰，适合课程设计展示和后续扩展。 |

# 三. 总体设计

系统总体上采用分层设计。交互入口负责选择算法和触发模拟；综合模拟器负责系统主循环和状态维护；CPU 调度器只负责从就绪队列中选择运行进程；主存管理器只负责可变分区的分配、释放、合并和快照输出；公共数据模型提供 Process、MemoryBlock 和 SimulationResult 等核心数据结构。

<p align="center"><img src="report_assets/figure_3_1_overall_structure.svg" width="680"></p>
<p align="center">图 3-1 系统总体结构图</p>

<p align="center"><img src="report_assets/figure_3_2_process_design.svg" width="680"></p>
<p align="center">图 3-2 Process 类进程控制块设计图</p>

<p align="center"><img src="report_assets/figure_3_3_memory_manager_design.svg" width="680"></p>
<p align="center">图 3-3 MemoryManager 主存管理模块设计图</p>

<p align="center"><img src="report_assets/figure_3_4_scheduler_design.svg" width="680"></p>
<p align="center">图 3-4 CPU 调度模块设计图</p>
