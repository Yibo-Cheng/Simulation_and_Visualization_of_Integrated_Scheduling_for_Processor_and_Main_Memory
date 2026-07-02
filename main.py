"""
main.py

课程设计程序入口。
本文件负责控制台菜单交互，把用户选择的 CPU 调度算法和内存分配算法
交给 Simulator 运行，并把结果打印出来。
"""

from memory_manager import MemoryManager
from models import ProcessState
from sample_data import load_sample_processes
from simulator import Simulator
from utils import (
    CPU_ALGORITHMS,
    MEMORY_ALGORITHMS,
    print_algorithm_options,
    print_logs,
    print_process_table,
    print_project_tree,
    print_result,
)


def main() -> None:
    """主菜单循环。"""

    while True:
        print("\n========== 处理机和主存储器综合调度模拟系统 ==========")
        print("1. 查看预设进程数据")
        print("2. 选择算法并运行一次模拟")
        print("3. 比较四种 CPU 调度算法")
        print("4. 演示进程创建、阻塞、唤醒、撤销")
        print("5. 查看项目目录树")
        print("0. 退出")

        choice = input("请输入选项：").strip()

        if choice == "1":
            print_process_table(load_sample_processes())
        elif choice == "2":
            run_single_simulation()
        elif choice == "3":
            compare_cpu_algorithms()
        elif choice == "4":
            demo_process_states()
        elif choice == "5":
            print_project_tree()
        elif choice == "0":
            print("程序结束。")
            break
        else:
            print("输入无效，请重新选择。")


def run_single_simulation() -> None:
    """让用户选择算法，运行一次完整模拟。"""

    cpu_algorithm = choose_cpu_algorithm()#返回的是算法的字符串标识符，比如 "fcfs"、"sjf"、"rr" 或 "priority"
    memory_algorithm = choose_memory_algorithm()#返回的是算法的字符串标识符，比如 "first_fit"、"next_fit"、"best_fit" 或 "worst_fit"

    simulator = Simulator(
        processes=load_sample_processes(),#返回的是一组固定测试进程的列表，每个进程是一个 Process 对象，包含 pid、arrival_time、service_time、memory_required 和 priority 等字段
        cpu_algorithm=cpu_algorithm,#CPU 调度算法的字符串标识符
        memory_algorithm=memory_algorithm,#内存分配算法的字符串标识符
    )
    result = simulator.run()

    print_result(result)
    print_logs(result.logs)


def compare_cpu_algorithms() -> None:
    """
    使用同一种内存算法，比较不同 CPU 调度算法的性能。

    这样可以较清楚地观察 FCFS、SJF、RR、Priority 对平均周转时间和等待时间的影响。
    """

    memory_algorithm = choose_memory_algorithm()
    print("\nCPU 调度算法性能比较：")
    print("算法        总时间  平均周转时间  平均等待时间")
    print("-" * 46)

    for algorithm, label in [value for value in CPU_ALGORITHMS.values()]:
        simulator = Simulator(
            processes=load_sample_processes(),
            cpu_algorithm=algorithm,
            memory_algorithm=memory_algorithm,
        )
        result = simulator.run()
        print(
            f"{label:<22}{result.total_time:<8}"
            f"{result.average_turnaround_time:<14.2f}{result.average_waiting_time:<10.2f}"
        )


def demo_process_states() -> None:
    """
    单独演示进程状态变化。

    这里不再简单地直接修改状态，而是模拟一个更接近真实操作系统的场景：
    进程先进入就绪队列，再获得 CPU 运行；运行过程中发起一次 I/O 请求，
    因为等待 I/O 完成而进入阻塞队列；I/O 倒计时结束后，进程被唤醒并回到就绪队列；
    最后再次获得 CPU，运行完毕后再撤销并释放资源。
    """

    process = load_sample_processes()[0]
    memory = MemoryManager(total_size=640)
    ready_queue = []
    blocked_queue = []
    current_time = 0

    print("\n进程状态演示：")
    print(f"时刻 {current_time}: 创建进程 {process.pid}，状态：{process.state.value}")

    start = memory.allocate(process.pid, process.memory_required, "first_fit")
    if start is not None:
        process.memory_start = start
        process.state = ProcessState.READY
        ready_queue.append(process)
        print(
            f"时刻 {current_time}: 为 {process.pid} 分配内存成功，"
            f"起始地址 {start}KB，进入就绪队列，状态：{process.state.value}"
        )

    # CPU 从就绪队列中取出进程运行。
    running_process = ready_queue.pop(0)
    running_process.state = ProcessState.RUNNING
    print(f"时刻 {current_time}: CPU 调度 {running_process.pid} 运行，状态：{running_process.state.value}")

    # 模拟进程先运行 2 个时间单位，然后发起 I/O 请求。
    cpu_run_time = 2
    running_process.remaining_time -= cpu_run_time
    current_time += cpu_run_time
    print(
        f"时刻 {current_time}: {running_process.pid} 已运行 {cpu_run_time} 个时间单位，"
        f"剩余运行时间 {running_process.remaining_time}"
    )

    # 进程发起 I/O 请求。等待 I/O 时不能继续占用 CPU，所以进入阻塞队列。
    io_remaining_time = 3
    running_process.state = ProcessState.BLOCKED
    blocked_queue.append({"process": running_process, "io_remaining_time": io_remaining_time})
    print(
        f"时刻 {current_time}: {running_process.pid} 发起磁盘 I/O 请求，"
        f"预计等待 {io_remaining_time} 个时间单位，进入阻塞队列，状态：{running_process.state.value}"
    )
    print(f"说明：阻塞期间 {running_process.pid} 仍然占有已分配内存，但不占用 CPU。")

    # 模拟 I/O 设备工作。每经过一个时间单位，I/O 剩余时间减 1。
    while blocked_queue:
        current_time += 1
        blocked_item = blocked_queue[0]
        blocked_item["io_remaining_time"] -= 1
        print(
            f"时刻 {current_time}: I/O 处理中，"
            f"剩余 {blocked_item['io_remaining_time']} 个时间单位"
        )

        if blocked_item["io_remaining_time"] == 0:
            wake_process = blocked_item["process"]
            blocked_queue.pop(0)
            wake_process.state = ProcessState.READY
            ready_queue.append(wake_process)
            print(
                f"时刻 {current_time}: I/O 完成，{wake_process.pid} 被唤醒，"
                f"回到就绪队列，状态：{wake_process.state.value}"
            )

    # I/O 完成后，进程重新进入就绪队列，等待 CPU 再次调度。
    resumed_process = ready_queue.pop(0)
    resumed_process.state = ProcessState.RUNNING
    print(
        f"时刻 {current_time}: CPU 再次调度 {resumed_process.pid} 运行，"
        f"状态：{resumed_process.state.value}"
    )

    # 进程继续运行剩余时间，直到运行完毕。
    final_run_time = resumed_process.remaining_time
    resumed_process.remaining_time = 0
    current_time += final_run_time
    resumed_process.finish_time = current_time
    resumed_process.state = ProcessState.FINISHED
    print(
        f"时刻 {current_time}: {resumed_process.pid} 继续运行 {final_run_time} 个时间单位，"
        f"运行完毕，状态：{resumed_process.state.value}"
    )

    # 运行完毕后撤销进程，释放它占用的内存和 PCB 等资源。
    memory.free(resumed_process.pid)
    resumed_process.memory_start = None
    resumed_process.state = ProcessState.TERMINATED
    print(
        f"时刻 {current_time}: 撤销 {resumed_process.pid}，"
        f"释放内存和进程控制块，状态：{resumed_process.state.value}"
    )


def choose_cpu_algorithm() -> str:
    """读取 CPU 调度算法选择。"""

    while True:
        print("\n请选择 CPU 调度算法：")
        print_algorithm_options(CPU_ALGORITHMS)
        choice = input("请输入选项：").strip()
        if choice in CPU_ALGORITHMS:
            return CPU_ALGORITHMS[choice][0]
        print("输入无效，请重新选择。")


def choose_memory_algorithm() -> str:
    """读取内存分配算法选择。"""

    while True:
        print("\n请选择内存分配算法：")
        print_algorithm_options(MEMORY_ALGORITHMS)
        choice = input("请输入选项：").strip()
        if choice in MEMORY_ALGORITHMS:
            return MEMORY_ALGORITHMS[choice][0]
        print("输入无效，请重新选择。")


if __name__ == "__main__":
    main()
