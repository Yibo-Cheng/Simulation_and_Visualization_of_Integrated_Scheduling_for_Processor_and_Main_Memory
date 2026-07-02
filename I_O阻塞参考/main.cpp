#include <iostream>    // cin/cout 输入输出
#include <iomanip>     // setw 控制输出列宽, setprecision 控制小数位
#include <list>        // list 双向链表, 节点地址永不改变, 存指针安全
#include <string>      // string 类型, 进程名用
#include <random>      // mt19937 伪随机数引擎, 模拟 I/O 阻塞
using namespace std;   // 省去 std:: 前缀

/* ============================================================
   全局常量 — 模拟系统的物理参数
   ============================================================ */
const int TOTAL_MEM  = 1024;   // 系统物理内存总量(KB), MemMgr 据此创建初始空闲块
const int TIME_SLICE = 2;      // RR 调度的时间片长度, 每跑 2 步强制切换
const int MIN_FRAG   = 8;      // 碎片阈值: 空闲块切剩 < 8KB 就不再切, 整块分配

/* ============================================================
   进程控制块 PCB — 每个被模拟进程对应一个实例
   ============================================================ */
enum State { READY, RUNNING, BLOCKED, TERMINATED }; // 进程四种状态

struct PCB {
    int pid;           // 进程唯一编号, 创建时自增 (1,2,3...)
    int priority;      // 优先级, 值越小越高. Priority 调度据此选进程
    int arrive;        // 到达时间. 当前时钟 ≥ arrive 才能分配内存
    int burst;         // 总 CPU 需求时间. 创建后不变, 用于最后算等待时间
    int remain;        // 剩余 CPU 时间. 每跑一步 -1, 减到 0 进程终止. SJF 据此选进程
    int mem;           // 所需内存大小(KB). 向 MemMgr 申请的字节数
    int addr = -1;     // 已分配到内存的起始地址. -1 = 尚未分配
    State state = READY;  // 当前状态, 初始为就绪(实际创建后放入 jobs 队列)
    int block_left = 0;   // 剩余阻塞时间. >0 表示正在等 I/O, 每时钟 -1
    int io_prob = 0;      // I/O 触发概率(%). 每跑一步有 io_prob% 概率卡住. 0=纯计算
    int finish = 0;       // 进程终止时的时钟值, 用于算周转时间
    int turnaround = 0;   // 周转时间 = finish - arrive. 衡量系统整体效率
    int wait = 0;         // 等待时间 = turnaround - burst. 衡量调度公平性
    int start = -1;       // 首次获得 CPU 的时钟值. -1 = 还没上过 CPU
};

/* ============================================================
   内存块 — 双向链表节点, 表示内存中一段连续区域
   ============================================================ */
struct MemBlock {
    int start;        // 起始地址 (0 ~ 1023)
    int size;         // 段大小 (KB)
    int pid = -1;     // 占用进程编号. -1 = 空闲块. 这是判断"空/占"的唯一标志
    MemBlock *prev = nullptr;  // 前驱指针. 用于向左合并空闲块
    MemBlock *next = nullptr;  // 后继指针. 用于遍历链表和向右合并空闲块
};

/* ============================================================
   内存管理器 — 维护内存块链表, 提供分配/释放/统计
   ============================================================ */
struct MemMgr {
    MemBlock* head;      // 内存块链表头指针. 整个内存管理的唯一入口
    int total;           // 总内存大小, 存着 TOTAL_MEM(1024)
    int peak = 0;        // 模拟过程中内存占用的峰值(KB). 用于算内存利用率

    // 构造函数: 初始化一块占满全部内存的空闲块
    MemMgr(int sz) : total(sz) { head = new MemBlock{0, sz}; }

    // 切块分配: 在找到的空闲块 t 中切出 size 大小给进程 pid
    void split_alloc(MemBlock* t, int pid, int size, int& addr) {
        if (t->size - size < MIN_FRAG) {    // 切剩 < 8KB, 不切了
            t->pid = pid;                   // 整块标为己分配
            addr = t->start;                // 返回起始地址
        } else {
            // 创建新的已分配块, 插入到空闲块 t 的前面
            auto* nb = new MemBlock{t->start, size, pid};
            nb->prev = t->prev;             // 新块的前驱 = t 原来的前驱
            nb->next = t;                   // 新块的后继 = t
            if (t->prev) t->prev->next = nb; // 原前驱的后继指向新块
            else head = nb;                  // t 是头节点, 更新头指针
            t->prev = nb;                    // t 的前驱指向新块
            t->start += size;               // 调整剩余空闲块的起始地址
            t->size  -= size;               // 调整剩余空闲块的大小
            addr = nb->start;               // 返回新块的起始地址
        }
        // 更新内存占用峰值
        int cur = 0;
        for (auto* b = head; b; b = b->next)  // 遍历链表算当前总占用
            if (b->pid != -1) cur += b->size;
        if (cur > peak) peak = cur;           // 比历史峰值大就更新
    }

    // 释放进程占用的内存, 并自动合并相邻空闲块
    void free(int pid) {
        for (auto* b = head; b; b = b->next) {  // 遍历链表找 pid 对应的块
            if (b->pid != pid) continue;         // 不是这块, 跳过
            b->pid = -1;                          // 标为空闲

            // 先合并右邻居 (如果右邻空闲)
            if (b->next && b->next->pid == -1) {
                b->size += b->next->size;        // 吞并大小
                auto* r = b->next;               // 暂存右邻
                b->next = r->next;               // 跳过右邻, 连到更右边
                if (r->next) r->next->prev = b;  // 新右邻指回来
                delete r;                        // 释放被合并的节点
            }
            // 再合并左邻居 (如果左邻空闲)
            // 注意: 必须先右后左. 如果先合并左边, b 会被 delete, 无法再访问 b->next
            if (b->prev && b->prev->pid == -1) {
                b->prev->size += b->size;        // 左邻吞并当前块大小
                b->prev->next = b->next;         // 左邻跳过当前块
                if (b->next) b->next->prev = b->prev; // 右邻指回左邻
                delete b;                        // 释放当前块
            }
            return;  // 找到了, 退出
        }
    }

    // 内存峰值利用率: peak / total × 100%
    double util() const { return (double)peak / total * 100; }

    // 外部碎片数量: 统计链表中空闲块个数. 1 = 无碎片, 越大碎片越严重
    int fragments() const {
        int n = 0;
        for (auto* b = head; b; b = b->next)
            if (b->pid == -1) n++;  // pid == -1 表示空闲块
        return n;
    }
};

/* ============================================================
   四种内存分配算法 — 各自独立的查找函数
   统一签名: MemBlock* xxx(MemMgr&, int)
   ============================================================ */

// 函数指针类型定义: 指向"接收 MemMgr 引用和需求尺寸, 返回找到的空闲块"的函数
using MemFindFn = MemBlock* (*)(MemMgr&, int);

// ---- 首次适应 (First Fit) ----
// 从链表头开始顺序扫描, 遇到第一个空闲且够大的块就返回
// 优点: 实现简单, 搜索快. 缺点: 低地址区碎片累积
MemBlock* ff_find(MemMgr& mm, int size) {
    for (auto* b = mm.head; b; b = b->next)     // 从头到尾遍历
        if (b->pid == -1 && b->size >= size)     // 空闲 且 够大
            return b;                            // 立刻返回, 不再往后看
    return nullptr;                              // 找不到
}

// ---- 下次适应 (Next Fit) ----
// 从上次分配的位置继续搜索, 到链表尾则回绕到头
// 使用全局指针 nf_hint 记住上次停在哪
MemBlock* nf_hint = nullptr;  // 下次适应的搜索起点, 初始为空

MemBlock* nf_find(MemMgr& mm, int size) {
    // 校验 nf_hint 是否还指向当前链表中有效的块
    // (防止上一次 simulate 结束后内存已被销毁, hint 变成野指针)
    bool valid = false;
    if (nf_hint) {
        for (auto* x = mm.head; x; x = x->next)
            if (x == nf_hint) { valid = true; break; } // 找到了, 说明还有效
    }
    if (!valid) nf_hint = mm.head;  // 无效就重置为链表头

    auto* start = nf_hint;   // 记录起点, 用于判断是否绕了一圈
    auto* b = start;
    do {
        if (b->pid == -1 && b->size >= size) {  // 空闲且够大
            nf_hint = b;                         // 更新搜索起点
            return b;
        }
        b = b->next ? b->next : mm.head;         // 往下走, 到头就回绕
    } while (b != start);                        // 回到起点说明全找过了
    return nullptr;                              // 找不到
}

// ---- 最优适应 (Best Fit) ----
// 全表扫描, 选择 size 最小且满足需求的空闲块
// 目的: 尽量保留大块给后续大需求
// 代价: 必须扫完全表, 速度慢; 会产生大量微小碎片
MemBlock* bf_find(MemMgr& mm, int size) {
    MemBlock* best = nullptr;
    int min_sz = mm.total + 1;   // 初始化为"比任何可能块都大"的值(1025)
    for (auto* b = mm.head; b; b = b->next)
        if (b->pid == -1 && b->size >= size && b->size < min_sz)
            best = b, min_sz = b->size;  // 找到更小的, 更新最优解
    return best;
}

// ---- 最坏适应 (Worst Fit) ----
// 全表扫描, 选择 size 最大的空闲块
// 目的: 切完后剩余部分仍然够大, 可以继续分配
// 代价: 最大块最先被消耗, 后续大需求可能无法满足
MemBlock* wf_find(MemMgr& mm, int size) {
    MemBlock* worst = nullptr;
    int max_sz = -1;             // 初始化为"比任何可能块都小"的值(-1)
    for (auto* b = mm.head; b; b = b->next)
        if (b->pid == -1 && b->size >= size && b->size > max_sz)
            worst = b, max_sz = b->size; // 找到更大的, 更新
    return worst;
}

// 封装: 调算法找块 → 找到了就切 → 返回是否成功
bool mem_alloc(MemFindFn fn, MemMgr& mm, int pid, int size, int& addr) {
    auto* t = fn(mm, size);                    // 调用具体算法查找
    if (!t) return false;                      // 没找到, 分配失败
    mm.split_alloc(t, pid, size, addr);        // 找到了, 执行切割
    return true;
}

/* ============================================================
   四种 CPU 调度算法 — 各自独立的选人函数
   统一签名: PCB* xxx(list<PCB*>&)
   ============================================================ */

// 函数指针类型定义: 指向"接收就绪队列引用, 返回选中的进程"的函数
using CPUPickFn = PCB* (*)(list<PCB*>&);

// ---- 先来先服务 (FCFS) ----
// 取就绪队列队头. 谁先排队谁先上 CPU
PCB* fcfs_pick(list<PCB*>& ready) {
    if (ready.empty()) return nullptr;     // 队列空, 没人可选
    auto* p = ready.front();               // 取队头
    ready.pop_front();                     // 从队列摘除
    return p;
}

// ---- 短作业优先 (SJF) ----
// 遍历整个就绪队列, 选 remaining_time 最小的进程
// 理论最优: 平均等待时间最短
PCB* sjf_pick(list<PCB*>& ready) {
    if (ready.empty()) return nullptr;
    auto best = ready.begin();             // 暂定第一个是最优
    for (auto it = ready.begin(); it != ready.end(); ++it)
        if ((*it)->remain < (*best)->remain) // 找到剩余时间更短的
            best = it;
    auto* p = *best;                       // 取出最优进程的指针
    ready.erase(best);                     // 从队列删除
    return p;
}

// ---- 优先级调度 (Priority) ----
// 遍历整个就绪队列, 选 priority 值最小的进程 (值越小优先级越高)
PCB* priority_pick(list<PCB*>& ready) {
    if (ready.empty()) return nullptr;
    auto best = ready.begin();
    for (auto it = ready.begin(); it != ready.end(); ++it)
        if ((*it)->priority < (*best)->priority) // 找到优先级更高的
            best = it;
    auto* p = *best;
    ready.erase(best);
    return p;
}

// ---- 时间片轮转 (RR) ----
// 选人逻辑和 FCFS 完全一样 (取队头)
// 区别在 simulate 循环里: RR 跑满时间片后会被抢占塞回队尾
PCB* rr_pick(list<PCB*>& ready) {
    return fcfs_pick(ready);  // 直接复用 FCFS
}

/* ============================================================
   模拟引擎 — 整个系统的核心
   ============================================================ */

// 模拟结果结构体: 存放一次模拟的五个性能指标
struct Result { double tat, wait, cpu_util, mem_util; int frags; };

// simulate 接收: 内存算法函数指针 + CPU 算法函数指针 + 是否RR + 场景编号
Result simulate(MemFindFn mem_fn, CPUPickFn cpu_fn, bool is_rr, int scene_id) {
    MemMgr mm(TOTAL_MEM);           // 创建一个 1024KB 的空内存
    list<PCB> procs;                // 进程档案盒 — 所有进程的 PCB 都存在这里
    list<PCB*> jobs;                // 等待内存的队列 (存的是指针, 不存 PCB 本身)
    list<PCB*> ready;               // 就绪队列 — 已拿到内存, 等 CPU
    list<PCB*> blocked;             // 阻塞队列 — 正在等 I/O
    PCB* running = nullptr;         // 当前占据 CPU 的进程, nullptr = CPU 空闲
    int clock = 0;                  // 系统时钟, 每轮 +1, 模拟时间推进
    int idle  = 0;                  // CPU 空闲的轮数. 用于算 CPU 利用率
    int slice = 0;                  // 当前进程本轮已连续运行的步数. RR 用来判时间片
    mt19937 rng(42);                // 随机数引擎, 种子 42 确保每次运行结果可复现

    // 匿名函数: 创建一个进程并插入 jobs 队列
    // [&] 表示捕获外部所有变量 (procs, jobs 等) 的引用
    auto create = [&](const char* nm, int ar, int bu, int ms, int pr, int io) {
        procs.push_back({(int)procs.size()+1, pr, ar, bu, bu, ms});
        //                    ↑ pid自增        ↑ burst  ↑ remain(初始=burst)
        auto& p = procs.back();   // 获取刚创建的 PCB 引用
        p.io_prob = io;           // 单独设置 I/O 概率 (初始化列表里没包含)
        // 按到达时间排序插入 jobs (小的在前)
        auto it = jobs.begin();
        while (it != jobs.end() && (*it)->arrive <= ar) ++it;
        jobs.insert(it, &p);      // 插入指针, PCB 本体仍在 procs 里
    };

    // ---- 加载测试场景 ----
    // 场景 2: 内存碎片测试 — 8 个进程, 总内存需求 1580KB > 1024KB, 压测内存算法
    if (scene_id == 2) {
        //          名  到达 CPU 内存 优 I/O%
        create("A1",0,  5, 200, 2, 10);
        create("A2",1,  3, 300, 1,  0);  // I/O=0 表示纯计算, 从不阻塞
        create("A3",2,  7, 150, 3, 15);
        create("A4",3,  2, 350, 2,  0);
        create("A5",4,  6, 100, 4, 20);
        create("A6",5,  4, 180, 1,  0);
        create("A7",6,  8, 220, 5, 10);
        create("A8",7,  3,  80, 3,  0);
    }
    // 场景 3: CPU 密集型 — 6 个进程, 长作业为主, 长作业先到, 压测 CPU 调度
    else {
        create("C1",0, 15, 200, 3, 5);
        create("C2",1, 20, 300, 2, 0);  // 最长: 20 单位
        create("C3",2,  3, 128, 1, 0);  // 短: 3 单位
        create("C4",3, 18, 256, 4, 5);
        create("C5",4,  2,  64, 1, 0);  // 最短: 2 单位
        create("C6",5, 12, 192, 3, 0);
    }

    // ═══════════ 主循环 — 时钟驱动的模拟核心 ═══════════
    // 条件: 只要还有任何一个进程没终止, 就继续
    while (!jobs.empty() || !ready.empty() || !blocked.empty() || running) {

        /* 步骤①: 内存分配 — 为已到达的进程分配内存 */
        for (auto it = jobs.begin(); it != jobs.end(); ) {
            auto* p = *it;                       // p 是指向进程的指针
            if (p->arrive > clock) {             // 还没到到达时间, 跳过
                ++it; continue;
            }
            int addr;
            if (mem_alloc(mem_fn, mm, p->pid, p->mem, addr)) {
                // 分配成功: 记录地址, 移入就绪队列, 从 jobs 摘除
                p->addr = addr;
                ready.push_back(p);
                it = jobs.erase(it);             // erase 返回下一个迭代器
            } else {
                ++it;                            // 分配失败, 留在 jobs 等下一轮
            }
        }

        /* 步骤②: 阻塞管理 — 递减阻塞计时, 唤醒到期的 */
        // 所有阻塞进程 block_left -1
        for (auto* p : blocked)
            if (p->block_left > 0) p->block_left--;
        // 唤醒到期进程: 移回就绪队列
        for (auto it = blocked.begin(); it != blocked.end(); ) {
            if ((*it)->block_left <= 0) {
                (*it)->state = READY;
                ready.push_back(*it);
                it = blocked.erase(it);
            } else ++it;
        }

        /* 步骤③: CPU 调度 — CPU 空闲时从就绪队列选一个运行 */
        if (!running && !ready.empty()) {
            running = cpu_fn(ready);              // 调用用户选的调度算法
            running->state = RUNNING;             // 标记为运行态
            if (running->start < 0)               // 首次获得 CPU, 记录时间
                running->start = clock;
            slice = 0;                            // 重置时间片计数器
        }
        // CPU 空闲计数 (既没进程在跑也没人排队)
        if (!running && ready.empty()) idle++;

        /* 步骤④: 指令执行 — 当前运行进程跑一步 */
        if (running) {
            running->remain--;                    // 剩余时间 -1
            slice++;                              // 本轮已连续运行步数 +1

            // 情况 1: 进程完成 (remain 减到 0)
            if (running->remain <= 0) {
                running->state = TERMINATED;       // 标记终止
                running->finish = clock;           // 记录完成时刻
                running->turnaround = running->finish - running->arrive; // 周转时间
                running->wait = running->turnaround - running->burst;    // 等待时间
                if (running->wait < 0) running->wait = 0; // 防御: 不应为负
                mm.free(running->pid);             // 释放该进程占用的内存
                running = nullptr;                 // CPU 空闲
                slice = 0;
            }
            // 情况 2: RR 时间片用完 → 抢占, 塞回就绪队尾
            else if (is_rr && slice >= TIME_SLICE) {
                running->state = READY;            // 回到就绪态
                ready.push_back(running);          // 排到队尾
                running = nullptr;                 // CPU 空闲
                slice = 0;
            }
            // 情况 3: 随机 I/O 阻塞
            else if (running->io_prob > 0) {
                uniform_int_distribution<int> dist(0, 99); // 0~99 均匀分布
                if (dist(rng) < running->io_prob) {        // 中了
                    running->state = BLOCKED;               // 进入阻塞态
                    // 随机阻塞 1~5 个时间单位
                    running->block_left = uniform_int_distribution<int>(1, 5)(rng);
                    blocked.push_back(running);             // 放入阻塞队列
                    running = nullptr;                      // CPU 空闲
                    slice = 0;
                }
            }
        }
        clock++;  // 时钟前进一格
    } // 主循环结束

    // ---- 统计 ----
    double tat = 0, wt = 0;  // 总周转时间, 总等待时间
    int done = 0;            // 已完成进程数
    for (auto& p : procs)
        if (p.state == TERMINATED) {    // 只统计已终止的进程
            done++;
            tat += p.turnaround;
            wt  += p.wait;
        }
    return {
        done ? tat / done : 0,                         // 平均周转时间
        done ? wt  / done : 0,                         // 平均等待时间
        100.0 * (clock - idle) / clock,                // CPU 利用率(%)
        mm.util(),                                     // 内存峰值利用率(%)
        mm.fragments()                                 // 外部碎片块数
    };
}

/* ============================================================
   主函数 — 交互菜单, 用户选择算法组合并查看结果
   ============================================================ */
int main() {
    // 四个内存算法函数指针数组. 索引 0=FF, 1=NF, 2=BF, 3=WF
    MemFindFn mem_fns[] = { ff_find, nf_find, bf_find, wf_find };
    // 四个 CPU 调度算法函数指针数组. 索引 0=FCFS, 1=SJF, 2=Priority, 3=RR
    CPUPickFn  cpu_fns[] = { fcfs_pick, sjf_pick, priority_pick, rr_pick };
    // 算法名称数组, 用于显示
    const char *cpu_names[] = {"FCFS","SJF","Priority","RR"};
    const char *mem_names[] = {"FF","NF","BF","WF"};

    cout << "\n  处理机与内存综合调度模拟\n";

    // 外层循环: 反复显示主菜单, 直到用户选退出
    while (true) {
        cout << "\n  ┌─────────────────────┐\n"
             << "  │ 1. 开始模拟         │\n"
             << "  │ 2. 退出             │\n"
             << "  └─────────────────────┘\n"
             << "  选择: ";
        int op; cin >> op;
        if (op == 2) break;      // 选 2: 退出程序
        if (op != 1) continue;   // 非法输入: 重新问

        // ---- 选择 CPU 调度算法 ----
        cout << "\n  选择 CPU 调度算法:\n"
             << "    1. FCFS (先来先服务)\n"
             << "    2. SJF  (短作业优先)\n"
             << "    3. Priority (优先级)\n"
             << "    4. RR   (时间片轮转)\n"
             << "  选择: ";
        int cpu_ch; cin >> cpu_ch;
        if (cpu_ch < 1 || cpu_ch > 4) cpu_ch = 1;  // 非法输入默认 FCFS

        // ---- 选择内存分配算法 ----
        cout << "\n  选择内存分配算法:\n"
             << "    1. FF (首次适应)\n"
             << "    2. NF (下次适应)\n"
             << "    3. BF (最优适应)\n"
             << "    4. WF (最坏适应)\n"
             << "  选择: ";
        int mem_ch; cin >> mem_ch;
        if (mem_ch < 1 || mem_ch > 4) mem_ch = 1;  // 非法输入默认 FF

        // 两个测试场景的名称
        const char* scene_names[] = {"内存碎片测试", "CPU密集型"};

        cout << "\n  ═══ " << cpu_names[cpu_ch-1] << " + "
             << mem_names[mem_ch-1] << " ═══\n";

        // 对场景 2 和场景 3 各跑一次模拟
        for (int s = 2; s <= 3; s++) {
            nf_hint = nullptr;  // ★必须★ 每次模拟前重置 NF 搜索起点
                               // 否则上次模拟的 MemMgr 已销毁, hint 成野指针
            auto r = simulate(
                mem_fns[mem_ch-1],   // 内存算法函数指针
                cpu_fns[cpu_ch-1],   // CPU 调度函数指针
                cpu_ch == 4,         // 是否 RR (第4个是 RR)
                s                    // 场景编号: 2 或 3
            );

            // 打印结果
            printf("\n  ── %s ──\n", scene_names[s-2]);
            printf("    平均周转: %.1f    平均等待: %.1f    CPU利用率: %.1f%%\n",
                   r.tat, r.wait, r.cpu_util);
            printf("    内存利用率: %.1f%%    外部碎片: %d\n",
                   r.mem_util, r.frags);
        }
        cout << "\n";
    }
    cout << "  已退出。\n";
}
