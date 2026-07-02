from __future__ import annotations

from html import escape
from pathlib import Path
from textwrap import wrap


ROOT = Path(__file__).resolve().parents[1]
OUT = ROOT / "report_assets"


def svg_header(width: int, height: int, title: str) -> list[str]:
    return [
        f'<svg xmlns="http://www.w3.org/2000/svg" width="{width}" height="{height}" viewBox="0 0 {width} {height}">',
        "<defs>",
        '<marker id="arrow" markerWidth="12" markerHeight="12" refX="10" refY="6" orient="auto" markerUnits="strokeWidth">',
        '<path d="M2,2 L10,6 L2,10 Z" fill="#314155"/>',
        "</marker>",
        '<style><![CDATA[',
        'text { font-family: "Songti SC","SimSun","STSong",serif; fill: #1f2937; }',
        '.en { font-family: "Times New Roman", serif; }',
        '.title { font-size: 34px; font-weight: 700; }',
        '.subtitle { font-size: 17px; fill: #475569; }',
        '.boxTitle { font-size: 22px; font-weight: 700; fill: #0f172a; }',
        '.boxText { font-size: 17px; fill: #334155; }',
        '.stateTitle { font-size: 19px; font-weight: 700; fill: #0f172a; }',
        '.small { font-size: 15px; fill: #475569; }',
        '.tiny { font-size: 13px; fill: #64748b; }',
        '.caption { font-size: 16px; fill: #475569; }',
        '.arrowText { font-size: 14px; fill: #334155; }',
        '.module { fill: #f8fafc; stroke: #334155; stroke-width: 2; rx: 14; }',
        '.core { fill: #eff6ff; stroke: #1d4ed8; stroke-width: 2.4; rx: 16; }',
        '.green { fill: #f0fdf4; stroke: #15803d; stroke-width: 2; rx: 14; }',
        '.amber { fill: #fffbeb; stroke: #b45309; stroke-width: 2; rx: 14; }',
        '.rose { fill: #fff1f2; stroke: #be123c; stroke-width: 2; rx: 14; }',
        '.purple { fill: #faf5ff; stroke: #7e22ce; stroke-width: 2; rx: 14; }',
        '.line { stroke: #314155; stroke-width: 2.2; fill: none; marker-end: url(#arrow); }',
        '.softline { stroke: #64748b; stroke-width: 1.8; fill: none; marker-end: url(#arrow); }',
        '.dash { stroke-dasharray: 8 6; }',
        "]]></style>",
        "</defs>",
        f'<rect x="0" y="0" width="{width}" height="{height}" fill="#ffffff"/>',
        f'<text x="{width / 2}" y="52" text-anchor="middle" class="title">{escape(title)}</text>',
    ]


def text_block(lines: list[str], x: int, y: int, cls: str = "boxText", gap: int = 24) -> list[str]:
    parts = []
    for i, line in enumerate(lines):
        parts.append(f'<text x="{x}" y="{y + i * gap}" class="{cls}">{escape(line)}</text>')
    return parts


def wrapped_text(text: str, width: int = 18) -> list[str]:
    if len(text) <= width:
        return [text]
    return wrap(text, width=width, break_long_words=True, break_on_hyphens=False)


def box(
    x: int,
    y: int,
    w: int,
    h: int,
    title: str,
    lines: list[str] | None = None,
    cls: str = "module",
    title_y: int = 34,
) -> list[str]:
    lines = lines or []
    parts = [f'<rect x="{x}" y="{y}" width="{w}" height="{h}" class="{cls}"/>']
    parts.append(f'<text x="{x + w / 2}" y="{y + title_y}" text-anchor="middle" class="boxTitle">{escape(title)}</text>')
    if lines:
        tx = x + 22
        ty = y + title_y + 32
        parts += text_block(lines, tx, ty)
    return parts


def arrow(x1: int, y1: int, x2: int, y2: int, label: str = "", cls: str = "line") -> list[str]:
    parts = [f'<path d="M{x1},{y1} L{x2},{y2}" class="{cls}"/>']
    if label:
        parts.append(
            f'<text x="{(x1 + x2) / 2}" y="{(y1 + y2) / 2 - 8}" text-anchor="middle" class="arrowText">{escape(label)}</text>'
        )
    return parts


def poly(points: list[tuple[int, int]], label: str = "", cls: str = "line") -> list[str]:
    d = " ".join([("M" if i == 0 else "L") + f"{x},{y}" for i, (x, y) in enumerate(points)])
    parts = [f'<path d="{d}" class="{cls}"/>']
    if label:
        x = sum(p[0] for p in points) / len(points)
        y = sum(p[1] for p in points) / len(points)
        parts.append(f'<text x="{x}" y="{y - 8}" text-anchor="middle" class="arrowText">{escape(label)}</text>')
    return parts


def overall_svg() -> str:
    s = svg_header(1280, 860, "处理机与主存储器综合调度模拟系统总体结构")
    s += box(90, 100, 250, 130, "交互入口 main.py", ["选择 CPU 调度算法", "选择内存分配算法", "运行模拟 / 比较算法"], "module")
    s += box(90, 285, 250, 115, "数据输入", ["sample_data.py 预设进程", "Process 对象列表"], "green")
    s += box(475, 185, 330, 185, "综合模拟器 Simulator", ["维护系统时间与队列", "协调内存分配和 CPU 调度", "记录日志、快照和统计结果"], "core")
    s += box(905, 100, 285, 145, "处理机调度 Scheduler", ["select_process(ready_queue)", "run_time_for(process)", "should_requeue(process)"], "amber")
    s += box(905, 315, 285, 165, "主存管理 MemoryManager", ["allocate(pid, size, algorithm)", "free(pid)", "snapshot() / utilization()"], "purple")
    s += box(475, 485, 330, 145, "公共模型 models.py", ["Process / ProcessState", "MemoryBlock", "SimulationResult"], "green")
    s += box(475, 685, 330, 100, "结果输出 utils.py / 可视化快照", ["进程表、运行日志、性能指标", "snapshots 支持逐步播放"], "rose")
    s += arrow(340, 165, 475, 235, "用户配置")
    s += arrow(340, 342, 475, 285, "进程数据")
    s += arrow(805, 235, 905, 170, "选择进程")
    s += arrow(905, 395, 805, 295, "分配/释放主存")
    s += arrow(640, 370, 640, 485, "读写 PCB")
    s += arrow(640, 630, 640, 685, "封装结果")
    s += poly([(1048, 245), (1048, 285), (1048, 315)], "进程完成后释放内存", "softline dash")
    s += [
        '<text x="640" y="820" text-anchor="middle" class="caption">核心流程：进程到达 -> 申请主存 -> 进入就绪队列 -> CPU 调度运行 -> 完成后释放主存 -> 重试等待内存进程</text>',
        "</svg>",
    ]
    return "\n".join(s)


def process_svg() -> str:
    s = svg_header(1280, 900, "Process 类（简化 PCB）设计")
    s += box(70, 105, 350, 250, "输入属性", ["pid：进程编号", "arrival_time：到达时间", "service_time：服务时间", "memory_required：主存需求", "priority：优先级，数值越小越高"], "green")
    s += box(465, 105, 350, 250, "运行时状态", ["remaining_time：剩余运行时间", "state：NEW / READY / RUNNING", "memory_start：内存起始地址", "start_time：首次运行时间", "finish_time：完成时间"], "core")
    s += box(860, 105, 350, 250, "接口与用途", ["__post_init__()", "clone()", "供 Scheduler 选择进程", "供 MemoryManager 绑定 pid", "供 Simulator 统计指标"], "amber")
    s += arrow(420, 230, 465, 230, "初始化")
    s += arrow(815, 230, 860, 230, "被各模块读取")
    states = [
        ("NEW\n新建", 80, 520, 165),
        ("WAITING_MEMORY\n等待内存", 270, 520, 210),
        ("READY\n就绪", 530, 520, 165),
        ("RUNNING\n运行", 730, 520, 170),
        ("FINISHED\n完成", 940, 455, 165),
        ("TERMINATED\n撤销", 940, 585, 165),
    ]
    for label, x, y, w in states:
        lines = label.split("\n")
        title_cls = "small en" if len(lines[0]) > 10 else "stateTitle en"
        s.append(f'<rect x="{x}" y="{y}" width="{w}" height="72" class="module"/>')
        s.append(f'<text x="{x + w / 2}" y="{y + 30}" text-anchor="middle" class="{title_cls}">{escape(lines[0])}</text>')
        s.append(f'<text x="{x + w / 2}" y="{y + 55}" text-anchor="middle" class="small">{escape(lines[1])}</text>')
    s += arrow(245, 556, 270, 556)
    s += arrow(480, 556, 530, 556)
    s += arrow(695, 556, 730, 556)
    s += arrow(900, 530, 940, 492)
    s += arrow(900, 586, 940, 622)
    s += [
        '<text x="258" y="542" text-anchor="middle" class="arrowText">内存不足</text>',
        '<text x="505" y="542" text-anchor="middle" class="arrowText">重新分配成功</text>',
        '<text x="713" y="542" text-anchor="middle" class="arrowText">CPU 选中</text>',
        '<text x="918" y="512" text-anchor="middle" class="arrowText">运行结束</text>',
        '<text x="918" y="616" text-anchor="middle" class="arrowText">手动撤销</text>',
    ]
    s += poly([(815, 592), (815, 670), (612, 670), (612, 592)], "RR 时间片用完", "softline")
    s += [
        '<rect x="70" y="740" width="1140" height="80" class="rose"/>',
        '<text x="640" y="775" text-anchor="middle" class="boxTitle">统计指标依赖</text>',
        '<text x="640" y="807" text-anchor="middle" class="boxText">周转时间 = finish_time - arrival_time；等待时间 = 周转时间 - service_time；内存状态由 memory_start 与 state 共同描述。</text>',
        "</svg>",
    ]
    return "\n".join(s)


def memory_svg() -> str:
    s = svg_header(1280, 900, "MemoryManager 模块设计")
    s += box(70, 110, 300, 155, "内部状态", ["total_size：主存总量", "blocks：按地址排序的分区表", "next_fit_index：下次适应起点"], "purple")
    s += box(490, 95, 300, 185, "allocate(pid, size, algorithm)", ["1. _find_block_index()", "2. 找不到则返回 None", "3. 刚好匹配则标记 pid", "4. 否则拆成占用区+空闲区"], "core")
    s += box(910, 110, 300, 155, "free(pid)", ["定位进程占用分区", "pid 置空表示释放", "_merge_free_blocks() 合并相邻空闲区"], "green")
    s += arrow(370, 188, 490, 188, "申请主存")
    s += arrow(790, 188, 910, 188, "进程完成/撤销")
    s += [
        '<text x="640" y="350" text-anchor="middle" class="boxTitle">分配算法策略</text>',
    ]
    algos = [
        ("First Fit", "从低地址开始，选择第一个足够大的空闲分区", 80, 390),
        ("Next Fit", "从上次分配位置继续扫描，末尾后回到表头", 375, 390),
        ("Best Fit", "选择满足需求且剩余空间最小的空闲分区", 670, 390),
        ("Worst Fit", "选择满足需求且容量最大的空闲分区", 965, 390),
    ]
    for title, desc, x, y in algos:
        s += box(x, y, 235, 130, title, wrapped_text(desc, 15), "module")
        s += arrow(x + 118, y, 640, 280, "", "softline")
    s += [
        '<text x="640" y="595" text-anchor="middle" class="boxTitle">分区表变化示意</text>',
        '<rect x="125" y="635" width="240" height="58" class="green"/>',
        '<text x="245" y="672" text-anchor="middle" class="boxText">空闲 640KB</text>',
        '<path d="M365,664 L430,664" class="line"/>',
        '<rect x="430" y="635" width="135" height="58" class="amber"/>',
        '<text x="497" y="672" text-anchor="middle" class="boxText">P1 120KB</text>',
        '<rect x="565" y="635" width="300" height="58" class="green"/>',
        '<text x="715" y="672" text-anchor="middle" class="boxText">空闲 520KB</text>',
        '<path d="M865,664 L930,664" class="line"/>',
        '<rect x="930" y="635" width="135" height="58" class="amber"/>',
        '<text x="997" y="672" text-anchor="middle" class="boxText">P1 120KB</text>',
        '<rect x="1065" y="635" width="150" height="58" class="core"/>',
        '<text x="1140" y="672" text-anchor="middle" class="boxText">P2 180KB</text>',
        '<rect x="930" y="735" width="115" height="58" class="green"/>',
        '<text x="987" y="772" text-anchor="middle" class="boxText">空闲</text>',
        '<rect x="1045" y="735" width="170" height="58" class="core"/>',
        '<text x="1130" y="772" text-anchor="middle" class="boxText">P2 占用</text>',
        '<text x="640" y="842" text-anchor="middle" class="caption">snapshot() 将分区表转换为 start / end / size / status / pid，供日志输出与可视化界面使用。</text>',
        "</svg>",
    ]
    return "\n".join(s)


def scheduler_svg() -> str:
    s = svg_header(1280, 880, "CPU 调度模块 Scheduler 设计")
    s += box(70, 120, 290, 155, "输入", ["ready_queue：已分配主存", "Process.remaining_time", "Process.priority"], "green")
    s += box(495, 105, 290, 185, "Scheduler", ["algorithm：fcfs / sjf / rr / priority", "time_slice：RR 时间片", "只选择进程，不管理内存"], "core")
    s += box(920, 120, 290, 155, "输出给 Simulator", ["当前运行进程", "本次运行时长", "是否需要重新入队"], "amber")
    s += arrow(360, 198, 495, 198, "select_process()")
    s += arrow(785, 198, 920, 198, "调度结果")
    rows = [
        ("FCFS", "ready_queue.pop(0)", "保持进入就绪队列的先后顺序"),
        ("SJF", "min(remaining_time)", "选择剩余运行时间最短的进程"),
        ("RR", "pop(0) + time_slice", "最多运行一个时间片，未完成回队尾"),
        ("Priority", "min(priority)", "数值越小优先级越高"),
    ]
    x0, y0, w, h = 120, 380, 1040, 64
    s += [
        '<text x="640" y="350" text-anchor="middle" class="boxTitle">算法分派规则</text>',
        f'<rect x="{x0}" y="{y0}" width="{w}" height="{h}" fill="#e2e8f0" stroke="#334155" stroke-width="2"/>',
        f'<text x="{x0 + 80}" y="{y0 + 40}" text-anchor="middle" class="boxTitle">算法</text>',
        f'<text x="{x0 + 315}" y="{y0 + 40}" text-anchor="middle" class="boxTitle">选择接口</text>',
        f'<text x="{x0 + 720}" y="{y0 + 40}" text-anchor="middle" class="boxTitle">调度含义</text>',
    ]
    for i, (name, rule, desc) in enumerate(rows):
        y = y0 + h * (i + 1)
        fill = "#ffffff" if i % 2 == 0 else "#f8fafc"
        s.append(f'<rect x="{x0}" y="{y}" width="{w}" height="{h}" fill="{fill}" stroke="#94a3b8" stroke-width="1.4"/>')
        s.append(f'<text x="{x0 + 80}" y="{y + 40}" text-anchor="middle" class="boxText en">{escape(name)}</text>')
        s.append(f'<text x="{x0 + 315}" y="{y + 40}" text-anchor="middle" class="boxText en">{escape(rule)}</text>')
        s.append(f'<text x="{x0 + 720}" y="{y + 40}" text-anchor="middle" class="boxText">{escape(desc)}</text>')
    s += [
        '<rect x="120" y="695" width="1040" height="82" class="rose"/>',
        '<text x="640" y="730" text-anchor="middle" class="boxTitle">模块边界</text>',
        '<text x="640" y="762" text-anchor="middle" class="boxText">Scheduler 不创建进程、不分配或释放内存；这些动作由 Simulator 调用 MemoryManager 完成。</text>',
        "</svg>",
    ]
    return "\n".join(s)


SYSTEM_ANALYSIS_ROWS = [
    ("系统功能", "模拟处理机调度与可变分区主存管理的协同过程。系统能够接收预设进程，完成进程到达、申请主存、进入就绪队列、CPU 调度运行、完成释放主存等流程。", "由 Simulator 统一维护系统时间、就绪队列、等待内存队列和完成队列。"),
    ("CPU 调度能力", "支持 FCFS、SJF、RR、Priority 四类算法，便于比较不同调度策略对周转时间和等待时间的影响。", "由 Scheduler.select_process()、run_time_for() 和 should_requeue() 实现。"),
    ("主存管理能力", "采用可变分区管理方式，支持首次适应、下次适应、最优适应和最坏适应四种分配策略，并在回收后合并相邻空闲分区。", "由 MemoryManager.allocate()、free()、_merge_free_blocks() 实现。"),
    ("输入约束", "输入进程需包含 pid、arrival_time、service_time、memory_required、priority 等字段；内存需求超过可用连续空闲区时不能进入就绪队列。", "通过 Process 数据类和等待内存队列限制进程流转。"),
    ("输出与可观察性", "系统输出调度日志、进程结果表、平均周转时间、平均等待时间、峰值内存利用率以及可视化快照。", "由 SimulationResult、utils.py 和 snapshots 字段承载。"),
    ("性能关注", "主要关注模拟时间推进效率、平均周转时间、平均等待时间、总完成时间和内存利用率。由于课程设计规模较小，算法复杂度以清晰可解释为优先。", "SJF/Priority 通过线性扫描就绪队列选择进程；内存算法通过线性扫描分区表选择空闲块。"),
    ("系统边界", "系统是教学模拟程序，不真正创建操作系统进程，也不真实占用物理内存；I/O 阻塞只作为状态转换演示。", "Process 对象表示 PCB，MemoryBlock 表示模拟分区。"),
    ("解决方案", "采用“主控模拟器 + CPU 调度器 + 内存管理器 + 公共数据模型”的分层结构，使调度策略和内存策略可以独立替换、组合和比较。", "模块职责清晰，适合课程设计展示和后续扩展。"),
]


def write_markdown() -> None:
    lines = [
        "# 二. 系统分析",
        "",
        "本系统面向操作系统课程设计中的处理机调度与主存储器管理综合模拟问题。系统不直接创建真实操作系统进程，而是用 Process 对象模拟进程控制块，用 MemoryBlock 模拟可变分区主存，用 Scheduler 和 MemoryManager 分别完成 CPU 调度与主存分配回收。Simulator 作为主控制器，将进程到达、内存申请、就绪排队、CPU 运行和主存释放串联为完整流程。",
        "",
        "<p align=\"center\">表 2-1 系统分析表</p>",
        "",
        "| 分析项 | 具体内容 | 设计落实 |",
        "| --- | --- | --- |",
    ]
    for row in SYSTEM_ANALYSIS_ROWS:
        lines.append("| " + " | ".join(row) + " |")
    lines += [
        "",
        "# 三. 总体设计",
        "",
        "系统总体上采用分层设计。交互入口负责选择算法和触发模拟；综合模拟器负责系统主循环和状态维护；CPU 调度器只负责从就绪队列中选择运行进程；主存管理器只负责可变分区的分配、释放、合并和快照输出；公共数据模型提供 Process、MemoryBlock 和 SimulationResult 等核心数据结构。",
        "",
        '<p align="center"><img src="report_assets/figure_3_1_overall_structure.svg" width="680"></p>',
        '<p align="center">图 3-1 系统总体结构图</p>',
        "",
        '<p align="center"><img src="report_assets/figure_3_2_process_design.svg" width="680"></p>',
        '<p align="center">图 3-2 Process 类进程控制块设计图</p>',
        "",
        '<p align="center"><img src="report_assets/figure_3_3_memory_manager_design.svg" width="680"></p>',
        '<p align="center">图 3-3 MemoryManager 主存管理模块设计图</p>',
        "",
        '<p align="center"><img src="report_assets/figure_3_4_scheduler_design.svg" width="680"></p>',
        '<p align="center">图 3-4 CPU 调度模块设计图</p>',
        "",
    ]
    (OUT / "sections_2_3.md").write_text("\n".join(lines), encoding="utf-8")


def write_html() -> None:
    rows = "\n".join(
        "<tr>" + "".join(f"<td>{escape(cell)}</td>" for cell in row) + "</tr>"
        for row in SYSTEM_ANALYSIS_ROWS
    )
    html = f"""<!doctype html>
<html lang="zh-CN">
<head>
<meta charset="utf-8">
<title>课程设计报告二三章素材</title>
<style>
body {{
  width: 720px;
  margin: 32px auto;
  font-family: "SimSun", "Songti SC", "STSong", serif;
  font-size: 12pt;
  line-height: 1.25;
  color: #111827;
}}
.en {{ font-family: "Times New Roman", serif; }}
h1 {{
  font-family: "SimSun", "Songti SC", "STSong", serif;
  font-size: 14pt;
  line-height: 1.25;
  margin: 18pt 0 8pt;
  font-weight: 700;
}}
p {{
  text-indent: 2em;
  margin: 0 0 6pt;
}}
.caption {{
  text-align: center;
  text-indent: 0;
  margin: 6pt 0 8pt;
  font-weight: 700;
}}
table {{
  border-collapse: collapse;
  width: 100%;
  margin: 0 auto 12pt;
  font-size: 10.5pt;
  line-height: 1.25;
}}
th, td {{
  border: 1px solid #334155;
  padding: 6pt 7pt;
  vertical-align: middle;
}}
th {{
  background: #e8eef5;
  text-align: center;
  font-weight: 700;
}}
td:first-child {{
  width: 15%;
  text-align: center;
  font-weight: 700;
}}
td:nth-child(2) {{ width: 50%; }}
td:nth-child(3) {{ width: 35%; }}
figure {{
  margin: 12pt auto 16pt;
  text-align: center;
  page-break-inside: avoid;
}}
figure img {{
  width: 680px;
  max-width: 100%;
}}
figcaption {{
  font-family: "SimSun", "Songti SC", "STSong", serif;
  font-size: 12pt;
  line-height: 1.25;
  text-align: center;
  margin-top: 4pt;
  font-weight: 700;
}}
</style>
</head>
<body>
<h1>二. 系统分析</h1>
<p>本系统面向操作系统课程设计中的处理机调度与主存储器管理综合模拟问题。系统不直接创建真实操作系统进程，而是用 <span class="en">Process</span> 对象模拟进程控制块，用 <span class="en">MemoryBlock</span> 模拟可变分区主存，用 <span class="en">Scheduler</span> 和 <span class="en">MemoryManager</span> 分别完成 <span class="en">CPU</span> 调度与主存分配回收。<span class="en">Simulator</span> 作为主控制器，将进程到达、内存申请、就绪排队、<span class="en">CPU</span> 运行和主存释放串联为完整流程。</p>
<p class="caption">表 2-1 系统分析表</p>
<table>
<thead><tr><th>分析项</th><th>具体内容</th><th>设计落实</th></tr></thead>
<tbody>
{rows}
</tbody>
</table>
<h1>三. 总体设计</h1>
<p>系统总体上采用分层设计。交互入口负责选择算法和触发模拟；综合模拟器负责系统主循环和状态维护；<span class="en">CPU</span> 调度器只负责从就绪队列中选择运行进程；主存管理器只负责可变分区的分配、释放、合并和快照输出；公共数据模型提供 <span class="en">Process</span>、<span class="en">MemoryBlock</span> 和 <span class="en">SimulationResult</span> 等核心数据结构。</p>
<figure><img src="figure_3_1_overall_structure.svg"><figcaption>图 3-1 系统总体结构图</figcaption></figure>
<figure><img src="figure_3_2_process_design.svg"><figcaption>图 3-2 <span class="en">Process</span> 类进程控制块设计图</figcaption></figure>
<figure><img src="figure_3_3_memory_manager_design.svg"><figcaption>图 3-3 <span class="en">MemoryManager</span> 主存管理模块设计图</figcaption></figure>
<figure><img src="figure_3_4_scheduler_design.svg"><figcaption>图 3-4 <span class="en">CPU</span> 调度模块设计图</figcaption></figure>
</body>
</html>
"""
    (OUT / "sections_2_3.html").write_text(html, encoding="utf-8")


def main() -> None:
    OUT.mkdir(parents=True, exist_ok=True)
    files = {
        "figure_3_1_overall_structure.svg": overall_svg(),
        "figure_3_2_process_design.svg": process_svg(),
        "figure_3_3_memory_manager_design.svg": memory_svg(),
        "figure_3_4_scheduler_design.svg": scheduler_svg(),
    }
    for name, content in files.items():
        (OUT / name).write_text(content, encoding="utf-8")
    write_markdown()
    write_html()
    print(f"generated {len(files)} SVG files and report sections in {OUT}")


if __name__ == "__main__":
    main()
