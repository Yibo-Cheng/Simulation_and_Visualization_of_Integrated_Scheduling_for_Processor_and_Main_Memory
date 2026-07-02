# 系统总体设计框架

本系统采用简单的分层结构。
菜单层负责交互，模拟器负责控制流程，调度器和内存管理器分别完成 CPU 调度和主存管理。

```mermaid
flowchart TD
    A[用户菜单 main.py] --> B[读取预设进程 sample_data.py]
    A --> C[综合模拟器 simulator.py]

    C --> D[处理机调度器 scheduler.py]
    C --> E[内存管理器 memory_manager.py]
    C --> F[进程 PCB models.py]

    D --> D1[FCFS 先来先服务]
    D --> D2[SJF 短作业优先]
    D --> D3[RR 时间片轮转]
    D --> D4[Priority 优先级调度]

    E --> E1[First Fit 首次适应]
    E --> E2[Next Fit 下次适应]
    E --> E3[Best Fit 最优适应]
    E --> E4[Worst Fit 最坏适应]

    C --> G[调度日志和性能统计]
    G --> H[utils.py 表格输出]
```

## 核心流程

```mermaid
flowchart LR
    A[进程到达] --> B{申请主存}
    B -->|成功| C[进入就绪队列]
    B -->|失败| D[等待内存队列]
    C --> E[CPU 调度]
    E --> F[运行进程]
    F --> G{是否完成}
    G -->|否 RR时间片用完| C
    G -->|是| H[释放主存]
    H --> I[合并相邻空闲分区]
    I --> J[尝试唤醒等待内存的进程]
    J --> B
```

## 进程状态变化

```mermaid
stateDiagram-v2
    [*] --> 新建
    新建 --> 等待内存: 内存不足
    新建 --> 就绪: 分配内存成功
    等待内存 --> 就绪: 重新分配成功
    就绪 --> 运行: 被CPU选中
    运行 --> 就绪: 时间片用完
    运行 --> 完成: 运行结束
    就绪 --> 阻塞: 等待事件
    阻塞 --> 就绪: 事件完成
    就绪 --> 撤销: 手动撤销
    完成 --> [*]
    撤销 --> [*]
```
