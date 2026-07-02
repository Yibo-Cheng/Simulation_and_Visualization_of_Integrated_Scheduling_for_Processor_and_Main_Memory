from __future__ import annotations

from pathlib import Path

from docx import Document
from docx.enum.section import WD_SECTION
from docx.enum.table import WD_ALIGN_VERTICAL, WD_TABLE_ALIGNMENT
from docx.enum.text import WD_ALIGN_PARAGRAPH
from docx.oxml import OxmlElement
from docx.oxml.ns import qn
from docx.shared import Cm, Inches, Pt


ROOT = Path(__file__).resolve().parents[1]
ASSETS = ROOT / "report_assets"
OUT = ASSETS / "sections_2_3_embedded.docx"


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


FIGURES = [
    ("png_sips/figure_3_1_overall_structure.png", "图 3-1 系统总体结构图"),
    ("png_sips/figure_3_2_process_design.png", "图 3-2 Process 类进程控制块设计图"),
    ("png_sips/figure_3_3_memory_manager_design.png", "图 3-3 MemoryManager 主存管理模块设计图"),
    ("png_sips/figure_3_4_scheduler_design.png", "图 3-4 CPU 调度模块设计图"),
]


def set_run_font(run, size_pt: float = 12, bold: bool = False) -> None:
    run.font.name = "Times New Roman"
    run.font.size = Pt(size_pt)
    run.font.bold = bold
    rpr = run._element.get_or_add_rPr()
    rfonts = rpr.rFonts
    if rfonts is None:
        rfonts = OxmlElement("w:rFonts")
        rpr.append(rfonts)
    rfonts.set(qn("w:ascii"), "Times New Roman")
    rfonts.set(qn("w:hAnsi"), "Times New Roman")
    rfonts.set(qn("w:eastAsia"), "宋体")


def set_paragraph_format(paragraph, first_indent: bool = True, align=None) -> None:
    fmt = paragraph.paragraph_format
    fmt.line_spacing = 1.25
    fmt.space_before = Pt(0)
    fmt.space_after = Pt(0)
    if first_indent:
        fmt.first_line_indent = Pt(24)
    else:
        fmt.first_line_indent = Pt(0)
    if align is not None:
        paragraph.alignment = align


def add_text(paragraph, text: str, size_pt: float = 12, bold: bool = False) -> None:
    run = paragraph.add_run(text)
    set_run_font(run, size_pt=size_pt, bold=bold)


def add_heading(doc: Document, text: str) -> None:
    p = doc.add_paragraph()
    set_paragraph_format(p, first_indent=False)
    add_text(p, text, size_pt=14, bold=True)


def add_body(doc: Document, text: str) -> None:
    p = doc.add_paragraph()
    set_paragraph_format(p, first_indent=True)
    add_text(p, text)


def add_caption(doc: Document, text: str) -> None:
    p = doc.add_paragraph()
    set_paragraph_format(p, first_indent=False, align=WD_ALIGN_PARAGRAPH.CENTER)
    add_text(p, text, bold=True)


def shade_cell(cell, fill: str) -> None:
    tc_pr = cell._tc.get_or_add_tcPr()
    shd = OxmlElement("w:shd")
    shd.set(qn("w:fill"), fill)
    tc_pr.append(shd)


def set_cell_width(cell, width_cm: float) -> None:
    tc_pr = cell._tc.get_or_add_tcPr()
    tc_w = tc_pr.first_child_found_in("w:tcW")
    if tc_w is None:
        tc_w = OxmlElement("w:tcW")
        tc_pr.append(tc_w)
    tc_w.set(qn("w:w"), str(int(width_cm * 567)))
    tc_w.set(qn("w:type"), "dxa")


def set_table_borders(table) -> None:
    tbl_pr = table._tbl.tblPr
    borders = tbl_pr.first_child_found_in("w:tblBorders")
    if borders is None:
        borders = OxmlElement("w:tblBorders")
        tbl_pr.append(borders)
    for edge in ("top", "left", "bottom", "right", "insideH", "insideV"):
        tag = f"w:{edge}"
        element = borders.find(qn(tag))
        if element is None:
            element = OxmlElement(tag)
            borders.append(element)
        element.set(qn("w:val"), "single")
        element.set(qn("w:sz"), "6")
        element.set(qn("w:space"), "0")
        element.set(qn("w:color"), "334155")


def style_cell_text(cell, bold: bool = False, center: bool = False) -> None:
    cell.vertical_alignment = WD_ALIGN_VERTICAL.CENTER
    for p in cell.paragraphs:
        set_paragraph_format(
            p,
            first_indent=False,
            align=WD_ALIGN_PARAGRAPH.CENTER if center else WD_ALIGN_PARAGRAPH.LEFT,
        )
        for run in p.runs:
            set_run_font(run, bold=bold)


def add_analysis_table(doc: Document) -> None:
    add_caption(doc, "表 2-1 系统分析表")
    table = doc.add_table(rows=1, cols=3)
    table.alignment = WD_TABLE_ALIGNMENT.CENTER
    table.autofit = False
    widths = [Cm(2.6), Cm(8.4), Cm(5.2)]
    headers = ("分析项", "具体内容", "设计落实")
    for i, header in enumerate(headers):
        cell = table.rows[0].cells[i]
        cell.text = header
        set_cell_width(cell, widths[i].cm)
        shade_cell(cell, "E8EEF5")
        style_cell_text(cell, bold=True, center=True)
    for row in SYSTEM_ANALYSIS_ROWS:
        cells = table.add_row().cells
        for i, text in enumerate(row):
            cells[i].text = text
            set_cell_width(cells[i], widths[i].cm)
            style_cell_text(cells[i], bold=(i == 0), center=(i == 0))
    set_table_borders(table)


def build_docx() -> None:
    doc = Document()
    section = doc.sections[0]
    section.page_width = Cm(21)
    section.page_height = Cm(29.7)
    section.top_margin = Cm(2.54)
    section.bottom_margin = Cm(2.54)
    section.left_margin = Cm(2.54)
    section.right_margin = Cm(2.54)

    normal = doc.styles["Normal"]
    normal.font.name = "Times New Roman"
    normal.font.size = Pt(12)
    normal._element.rPr.rFonts.set(qn("w:eastAsia"), "宋体")

    add_heading(doc, "二. 系统分析")
    add_body(
        doc,
        "本系统面向操作系统课程设计中的处理机调度与主存储器管理综合模拟问题。系统不直接创建真实操作系统进程，而是用 Process 对象模拟进程控制块，用 MemoryBlock 模拟可变分区主存，用 Scheduler 和 MemoryManager 分别完成 CPU 调度与主存分配回收。Simulator 作为主控制器，将进程到达、内存申请、就绪排队、CPU 运行和主存释放串联为完整流程。",
    )
    add_analysis_table(doc)

    add_heading(doc, "三. 总体设计")
    add_body(
        doc,
        "系统总体上采用分层设计。交互入口负责选择算法和触发模拟；综合模拟器负责系统主循环和状态维护；CPU 调度器只负责从就绪队列中选择运行进程；主存管理器只负责可变分区的分配、释放、合并和快照输出；公共数据模型提供 Process、MemoryBlock 和 SimulationResult 等核心数据结构。",
    )
    for figure_path, caption in FIGURES:
        p = doc.add_paragraph()
        set_paragraph_format(p, first_indent=False, align=WD_ALIGN_PARAGRAPH.CENTER)
        run = p.add_run()
        run.add_picture(str(ASSETS / figure_path), width=Inches(6.15))
        add_caption(doc, caption)

    doc.save(OUT)
    print(OUT)


if __name__ == "__main__":
    build_docx()
