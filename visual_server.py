"""
visual_server.py

答辩展示用可视化服务。

本文件只负责两件事：
1. 使用现有 Simulator 生成 snapshots；
2. 提供一个浏览器页面，用自动播放或单步执行的方式展示 snapshots。

它不重写任何调度算法或内存分配算法。
"""

import json
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from urllib.parse import parse_qs, urlparse

from models import Process
from sample_data import load_sample_processes
from simulator import Simulator
from utils import CPU_ALGORITHMS, MEMORY_ALGORITHMS


CPU_LABELS = {value[0]: value[1] for value in CPU_ALGORITHMS.values()}
MEMORY_LABELS = {value[0]: value[1] for value in MEMORY_ALGORITHMS.values()}


HTML = r"""<!doctype html>
<html lang="zh-CN">
<head>
  <meta charset="utf-8" />
  <meta name="viewport" content="width=device-width, initial-scale=1" />
  <title>处理机与主存综合调度可视化</title>
  <style>
    :root {
      --bg: #eef3f8;
      --panel: #ffffff;
      --line: #d5dde8;
      --text: #172033;
      --muted: #677287;
      --brand: #2563eb;
      --brand-weak: #dbeafe;
      --accent: #0f766e;
      --accent-weak: #ccfbf1;
      --ok: #0f766e;
      --warn: #b45309;
      --free: #e7edf5;
      --used: #93c5fd;
      --running: #fef3c7;
      --ready: #dcfce7;
      --waiting: #fee2e2;
      --finished: #e0e7ff;
    }

    * { box-sizing: border-box; }

    body {
      margin: 0;
      font-family: -apple-system, BlinkMacSystemFont, "Segoe UI", sans-serif;
      color: var(--text);
      background: var(--bg);
      height: 100vh;
      overflow: hidden;
    }

    header {
      height: 58px;
      padding: 10px 18px 8px;
      border-bottom: 1px solid var(--line);
      background: linear-gradient(180deg, #ffffff 0%, #f8fbff 100%);
    }

    h1 {
      margin: 0 0 3px;
      font-size: 20px;
      font-weight: 700;
    }

    .subtitle {
      margin: 0;
      color: var(--muted);
      font-size: 12px;
    }

    .layout {
      display: grid;
      grid-template-columns: 300px 1fr;
      gap: 10px;
      padding: 10px;
      height: calc(100vh - 58px);
      overflow: hidden;
    }

    .panel {
      background: var(--panel);
      border: 1px solid var(--line);
      border-radius: 8px;
      padding: 10px;
      min-width: 0;
      box-shadow: 0 8px 24px rgba(15, 23, 42, 0.06);
    }

    .panel h2 {
      margin: 0 0 8px;
      font-size: 13px;
      font-weight: 700;
      display: flex;
      align-items: center;
      gap: 8px;
    }

    .panel h2::before {
      content: "";
      display: inline-block;
      width: 4px;
      height: 13px;
      border-radius: 999px;
      background: var(--brand);
    }

    .controls {
      display: grid;
      gap: 9px;
      position: sticky;
      top: 10px;
      align-self: start;
      max-height: calc(100vh - 78px);
      overflow: auto;
    }

    label {
      display: grid;
      gap: 4px;
      font-size: 12px;
      color: var(--muted);
    }

    select, input[type="range"], input[type="number"], input[type="text"] {
      width: 100%;
    }

    select, input[type="number"], input[type="text"] {
      height: 30px;
      border: 1px solid var(--line);
      border-radius: 6px;
      background: white;
      color: var(--text);
      padding: 0 8px;
    }

    .button-row {
      display: grid;
      grid-template-columns: repeat(2, minmax(0, 1fr));
      gap: 8px;
    }

    button {
      border: 1px solid var(--line);
      border-radius: 6px;
      background: #fff;
      color: var(--text);
      height: 30px;
      cursor: pointer;
      font-weight: 600;
      transition: background 0.15s ease, border-color 0.15s ease, transform 0.15s ease;
    }

    button:hover:not(:disabled) {
      transform: translateY(-1px);
      border-color: #93a4bd;
    }

    button.primary {
      background: var(--brand);
      border-color: var(--brand);
      color: white;
    }

    button.secondary {
      background: var(--accent-weak);
      border-color: #99f6e4;
      color: #115e59;
    }

    button:disabled {
      color: #9aa4b2;
      cursor: not-allowed;
      background: #f1f3f6;
    }

    .status-line {
      display: flex;
      justify-content: space-between;
      gap: 8px;
      color: var(--muted);
      font-size: 13px;
    }

    .main {
      display: grid;
      gap: 10px;
      grid-template-rows: 146px 154px 156px 1fr;
      min-height: 0;
      overflow: hidden;
    }

    .top-grid {
      display: grid;
      grid-template-columns: 0.95fr 1.35fr;
      gap: 10px;
      min-height: 0;
    }

    .metrics {
      display: grid;
      grid-template-columns: repeat(3, minmax(0, 1fr));
      gap: 8px;
    }

    .metric {
      border: 1px solid var(--line);
      border-radius: 8px;
      padding: 8px;
      background: linear-gradient(180deg, #ffffff 0%, #f8fafc 100%);
    }

    .metric .label {
      color: var(--muted);
      font-size: 11px;
      margin-bottom: 3px;
    }

    .metric .value {
      font-size: 17px;
      font-weight: 700;
      overflow-wrap: anywhere;
    }

    .reason {
      margin-top: 12px;
      padding: 8px;
      border-radius: 8px;
      background: var(--brand-weak);
      color: #1e3a8a;
      line-height: 1.5;
      min-height: 38px;
      max-height: 64px;
      overflow: auto;
      font-size: 12px;
    }

    .phase-list {
      display: flex;
      flex-wrap: wrap;
      gap: 5px;
    }

    .phase {
      padding: 4px 7px;
      border-radius: 999px;
      border: 1px solid var(--line);
      color: var(--muted);
      font-size: 11px;
      background: #fff;
    }

    .phase.active {
      color: #1d4ed8;
      background: var(--brand-weak);
      border-color: #93c5fd;
      font-weight: 700;
    }

    .queue-grid {
      display: grid;
      grid-template-columns: repeat(4, minmax(0, 1fr));
      gap: 10px;
      min-height: 0;
    }

    .cards {
      display: flex;
      align-content: flex-start;
      align-items: flex-start;
      flex-wrap: wrap;
      gap: 8px;
      min-height: 42px;
      max-height: 100px;
      overflow: auto;
    }

    .queue-chip {
      min-width: 48px;
      height: 42px;
      padding: 4px 7px;
      border: 1px solid var(--line);
      border-left: 4px solid var(--brand);
      border-radius: 8px;
      background: linear-gradient(180deg, #ffffff 0%, #f8fbff 100%);
      display: flex;
      flex-direction: column;
      justify-content: center;
      align-items: center;
      gap: 2px;
      font-size: 11px;
      font-weight: 700;
      color: var(--text);
    }

    .queue-chip .queue-sub {
      font-size: 10px;
      font-weight: 600;
      color: var(--muted);
    }

    .queue-chip.ready {
      border-left-color: #16a34a;
      background: #f0fdf4;
    }

    .queue-chip.waiting {
      border-left-color: #dc2626;
      background: #fff1f2;
    }

    .queue-chip.arrival {
      border-left-color: #2563eb;
      background: #eff6ff;
    }

    .queue-chip.blocked {
      border-left-color: #b45309;
      background: #fffbeb;
    }

    .process-card {
      border: 1px solid var(--line);
      border-left: 4px solid var(--brand);
      border-radius: 8px;
      padding: 7px;
      background: linear-gradient(180deg, #ffffff 0%, #fbfdff 100%);
      font-size: 11px;
    }

    .process-title {
      display: flex;
      justify-content: space-between;
      align-items: center;
      margin-bottom: 4px;
      font-weight: 700;
    }

    .badge {
      border-radius: 999px;
      padding: 1px 6px;
      font-size: 10px;
      color: #172033;
      background: #eef2f7;
    }

    .badge.ready { background: var(--ready); }
    .badge.waiting { background: var(--waiting); }
    .badge.running { background: var(--running); }
    .badge.finished { background: var(--finished); }

    .process-meta {
      display: grid;
      grid-template-columns: repeat(2, minmax(0, 1fr));
      gap: 2px 8px;
      color: var(--muted);
    }

    .memory-bar {
      display: flex;
      height: 70px;
      border: 1px solid var(--line);
      border-radius: 8px;
      overflow: hidden;
      background: var(--free);
    }

    .mem-block {
      position: relative;
      display: flex;
      align-items: center;
      justify-content: center;
      min-width: 38px;
      border-right: 1px solid rgba(23, 32, 51, 0.12);
      color: #0f172a;
      font-size: 11px;
      text-align: center;
      padding: 6px;
      overflow: hidden;
    }

    .mem-block.used { background: linear-gradient(135deg, #93c5fd, #bfdbfe); }
    .mem-block.free { background: var(--free); color: var(--muted); }

    .editor-head {
      display: flex;
      justify-content: space-between;
      gap: 12px;
      align-items: center;
      margin-bottom: 12px;
    }

    .editor-actions {
      display: flex;
      gap: 8px;
      flex-wrap: wrap;
      margin-top: 8px;
    }

    .editor-table input {
      min-width: 52px;
      height: 30px;
      font-size: 12px;
    }

    .editor-table input.pid-input {
      min-width: 48px;
      font-weight: 700;
    }

    .editor-table button {
      height: 30px;
      padding: 0 10px;
      color: #991b1b;
      border-color: #fecaca;
      background: #fff5f5;
    }

    .hint {
      color: var(--muted);
      font-size: 12px;
      line-height: 1.5;
      margin-top: 8px;
    }

    .memory-detail {
      margin-top: 6px;
      display: grid;
      grid-template-columns: repeat(2, minmax(0, 1fr));
      gap: 4px 8px;
      font-size: 11px;
      color: var(--muted);
      max-height: 45px;
      overflow: auto;
    }

    table {
      width: 100%;
      border-collapse: collapse;
      font-size: 11px;
    }

    th, td {
      padding: 5px 6px;
      border-bottom: 1px solid var(--line);
      text-align: left;
      white-space: nowrap;
    }

    th {
      color: var(--muted);
      font-weight: 700;
      background: #fbfcfe;
    }

    tbody tr:hover {
      background: #f8fafc;
    }

    .log-box {
      height: 96px;
      overflow: auto;
      border: 1px solid #1e293b;
      border-radius: 8px;
      background: #0f172a;
      color: #dbeafe;
      padding: 8px;
      font-family: ui-monospace, SFMono-Regular, Menlo, monospace;
      font-size: 11px;
      line-height: 1.45;
    }

    .log-box div:last-child {
      color: #ffffff;
      font-weight: 700;
    }

    .event {
      margin-top: 8px;
      margin-bottom: 0;
      padding: 8px;
      border-radius: 8px;
      background: #fff7ed;
      border: 1px solid #fed7aa;
      color: #7c2d12;
      line-height: 1.4;
      font-size: 12px;
      max-height: 54px;
      overflow: auto;
      font-weight: 700;
    }

    .empty {
      color: var(--muted);
      font-size: 13px;
      padding: 8px;
      border: 1px dashed var(--line);
      border-radius: 8px;
      background: #fbfcfe;
    }

    .log-panel {
      min-height: 0;
    }

    .bottom-grid {
      display: grid;
      grid-template-columns: 0.95fr 1.35fr;
      gap: 10px;
      min-height: 0;
    }

    .process-table-wrap {
      max-height: 188px;
      overflow: auto;
      border: 1px solid var(--line);
      border-radius: 8px;
    }

    .process-table-wrap table th {
      position: sticky;
      top: 0;
      z-index: 1;
    }

    details.editor-panel {
      border-top: 1px solid var(--line);
      padding-top: 8px;
    }

    details.editor-panel summary {
      cursor: pointer;
      font-weight: 700;
      font-size: 12px;
      color: var(--text);
    }

    details.editor-panel .editor-head {
      margin-top: 8px;
      display: block;
    }

    @media (max-width: 980px) {
      body {
        height: auto;
        overflow: auto;
      }

      .layout, .top-grid, .queue-grid, .bottom-grid {
        grid-template-columns: 1fr;
        height: auto;
      }

      .main {
        grid-template-rows: none;
        overflow: visible;
      }
    }
  </style>
</head>
<body>
  <header>
    <h1>处理机与主存储器综合调度可视化</h1>
    <p class="subtitle">基于 Simulator 生成的 snapshots 展示完整模拟过程，支持自动播放和单步讲解。</p>
  </header>

  <div class="layout">
    <aside class="panel controls">
      <h2>控制区</h2>
      <label>
        CPU 调度算法
        <select id="cpuSelect">
          <option value="fcfs">先来先服务 FCFS</option>
          <option value="sjf">短作业优先 SJF</option>
          <option value="rr">时间片轮转 RR</option>
          <option value="priority">优先级调度 Priority</option>
        </select>
      </label>
      <label>
        内存分配算法
        <select id="memorySelect">
          <option value="first_fit">首次适应 First Fit</option>
          <option value="next_fit">下次适应 Next Fit</option>
          <option value="best_fit">最优适应 Best Fit</option>
          <option value="worst_fit">最坏适应 Worst Fit</option>
        </select>
      </label>
      <label>
        主存总大小 KB
        <input id="totalMemoryInput" type="number" min="128" max="4096" step="1" value="640" />
      </label>
      <label>
        播放速度：<span id="speedLabel">700ms / step</span>
        <input id="speedRange" type="range" min="200" max="1600" step="100" value="700" />
      </label>
      <div class="button-row">
        <button id="startBtn" class="primary">开始</button>
        <button id="pauseBtn">暂停</button>
        <button id="stepBtn">单步</button>
        <button id="resetBtn">重置</button>
      </div>
      <div class="status-line">
        <span>Snapshot</span>
        <strong id="positionText">0 / 0</strong>
      </div>
      <div class="status-line">
        <span>当前算法</span>
        <strong id="algorithmText">-</strong>
      </div>
      <details class="editor-panel">
        <summary>进程数据输入</summary>
        <div class="editor-head">
          <div class="hint">修改后点击“开始”或“单步”，会用当前表格数据重新生成 snapshots。</div>
          <div class="editor-actions">
            <button id="addProcessBtn" class="secondary">新增进程</button>
            <button id="resetSampleBtn">恢复示例数据</button>
          </div>
        </div>
        <div style="overflow:auto">
          <table class="editor-table">
            <thead>
              <tr>
                <th>PID</th>
                <th>到达</th>
                <th>运行</th>
                <th>内存</th>
                <th>优先级</th>
                <th>I/O%</th>
                <th>操作</th>
              </tr>
            </thead>
            <tbody id="processEditor"></tbody>
          </table>
        </div>
      </details>
    </aside>

    <main class="main">
      <section class="panel log-panel">
        <h2>事件日志区</h2>
        <div class="log-box" id="logBox"></div>
      </section>

      <section class="top-grid">
        <div class="panel">
          <h2>CPU 状态区</h2>
          <div class="metrics">
            <div class="metric">
              <div class="label">系统时间</div>
              <div class="value" id="timeValue">0</div>
            </div>
            <div class="metric">
              <div class="label">CPU 状态</div>
              <div class="value" id="cpuStatus">空闲</div>
            </div>
            <div class="metric">
              <div class="label">运行进程</div>
              <div class="value" id="cpuPid">-</div>
            </div>
          </div>
          <div class="reason" id="selectionReason">等待开始模拟。</div>
        </div>

        <div class="panel">
          <h2>流程阶段区</h2>
          <div class="phase-list" id="phaseList"></div>
          <div class="event" id="eventText">当前事件会显示在这里。</div>
        </div>
      </section>

      <section class="queue-grid">
        <div class="panel">
          <h2>后备区</h2>
          <div class="cards" id="arrivalQueue"></div>
        </div>
        <div class="panel">
          <h2>Ready Queue</h2>
          <div class="cards" id="readyQueue"></div>
        </div>
        <div class="panel">
          <h2>Waiting Queue</h2>
          <div class="cards" id="waitingQueue"></div>
        </div>
        <div class="panel">
          <h2>Blocked Queue</h2>
          <div class="cards" id="blockedQueue"></div>
        </div>
      </section>

      <section class="bottom-grid">
        <div class="panel">
          <h2>内存可视化区</h2>
          <div class="memory-bar" id="memoryBar"></div>
          <div class="memory-detail" id="memoryDetail"></div>
        </div>

        <div class="panel">
          <h2>所有进程状态</h2>
          <div class="process-table-wrap">
            <table>
              <thead>
                <tr>
                  <th>PID</th>
                  <th>到达</th>
                  <th>运行</th>
                  <th>剩余</th>
                  <th>内存</th>
                  <th>优先级</th>
                  <th>I/O%</th>
                  <th>阻塞</th>
                  <th>状态</th>
                  <th>起址</th>
                </tr>
              </thead>
              <tbody id="processTable"></tbody>
            </table>
          </div>
        </div>
      </section>
    </main>
  </div>

  <script>
    const phases = [
      ["SIMULATION_START", "模拟开始"],
      ["PROCESS_ARRIVAL", "进程到达"],
      ["MEMORY_ALLOCATED", "内存申请成功"],
      ["MEMORY_ALLOCATE_FAILED", "内存申请失败"],
      ["WAITING_RETRY", "等待队列重试"],
      ["WAITING_RETRY_SUCCESS", "重试成功"],
      ["CPU_SCHEDULING", "CPU 调度"],
      ["CPU_SELECTED", "选中进程"],
      ["CPU_IDLE", "CPU 空闲"],
      ["CPU_RUNNING_START", "开始运行"],
      ["CPU_RUNNING", "进程运行"],
      ["PROCESS_REQUEUED", "回到就绪队列"],
      ["PROCESS_FINISHED", "进程完成"],
      ["SIMULATION_FINISHED", "模拟结束"]
    ];

    let snapshots = [];
    let currentIndex = 0;
    let timer = null;
    let summary = null;
    let simulationDirty = true;
    let editableProcesses = [
      { pid: "P1", arrival_time: 0, service_time: 6, memory_required: 120, priority: 3, io_probability: 30 },
      { pid: "P2", arrival_time: 1, service_time: 4, memory_required: 180, priority: 1, io_probability: 0 },
      { pid: "P3", arrival_time: 2, service_time: 8, memory_required: 90, priority: 4, io_probability: 20 },
      { pid: "P4", arrival_time: 3, service_time: 3, memory_required: 220, priority: 2, io_probability: 0 },
      { pid: "P5", arrival_time: 5, service_time: 5, memory_required: 160, priority: 5, io_probability: 15 }
    ];

    const $ = (id) => document.getElementById(id);

    function initPhases() {
      $("phaseList").innerHTML = phases.map(([key, label]) =>
        `<span class="phase" data-phase="${key}">${label}</span>`
      ).join("");
    }

    function speed() {
      return Number($("speedRange").value);
    }

    function renderProcessEditor() {
      $("processEditor").innerHTML = editableProcesses.map((process, index) => `
        <tr>
          <td><input class="pid-input" data-field="pid" data-index="${index}" type="text" value="${process.pid}" /></td>
          <td><input data-field="arrival_time" data-index="${index}" type="number" min="0" step="1" value="${process.arrival_time}" /></td>
          <td><input data-field="service_time" data-index="${index}" type="number" min="1" step="1" value="${process.service_time}" /></td>
          <td><input data-field="memory_required" data-index="${index}" type="number" min="1" step="1" value="${process.memory_required}" /></td>
          <td><input data-field="priority" data-index="${index}" type="number" min="1" step="1" value="${process.priority}" /></td>
          <td><input data-field="io_probability" data-index="${index}" type="number" min="0" max="100" step="1" value="${process.io_probability ?? 0}" /></td>
          <td><button data-delete-index="${index}" ${editableProcesses.length <= 1 ? "disabled" : ""}>删除</button></td>
        </tr>
      `).join("");

      document.querySelectorAll("#processEditor input").forEach((input) => {
        input.addEventListener("input", (event) => {
          const target = event.target;
          const index = Number(target.dataset.index);
          const field = target.dataset.field;
          editableProcesses[index][field] =
            field === "pid" ? target.value.trim() : Number(target.value);
          simulationDirty = true;
        });
      });

      document.querySelectorAll("[data-delete-index]").forEach((button) => {
        button.addEventListener("click", (event) => {
          const index = Number(event.target.dataset.deleteIndex);
          editableProcesses.splice(index, 1);
          simulationDirty = true;
          renderProcessEditor();
        });
      });
    }

    function collectProcessInput() {
      const totalMemory = Number($("totalMemoryInput").value);
      const processes = editableProcesses.map((process) => ({
        pid: String(process.pid || "").trim(),
        arrival_time: Number(process.arrival_time),
        service_time: Number(process.service_time),
        memory_required: Number(process.memory_required),
        priority: Number(process.priority),
        io_probability: Number(process.io_probability || 0)
      }));
      return { total_memory: totalMemory, processes };
    }

    function processByPid(snapshot, pid) {
      return snapshot.processes.find((item) => item.pid === pid);
    }

    function stateClass(state) {
      if (state === "就绪") return "ready";
      if (state === "等待内存" || state === "阻塞") return "waiting";
      if (state === "运行") return "running";
      if (state === "完成" || state === "撤销") return "finished";
      return "";
    }

    function renderQueueChip(process, type, subText = "") {
      return `
        <div class="queue-chip ${type}" title="${process.pid}：到达=${process.arrival_time}, 运行=${process.burst_time}, 剩余=${process.remaining_time}, 内存=${process.memory_required}KB">
          <div>${process.pid}</div>
          ${subText ? `<div class="queue-sub">${subText}</div>` : ""}
        </div>
      `;
    }

    function renderQueue(containerId, queue, snapshot) {
      const container = $(containerId);
      if (!queue.length) {
        container.innerHTML = `<div class="empty">队列为空</div>`;
        return;
      }
      container.innerHTML = queue
        .map((pid) => processByPid(snapshot, pid))
        .filter(Boolean)
        .map((process) => {
          if (containerId === "waitingQueue") return renderQueueChip(process, "waiting");
          if (containerId === "blockedQueue") return renderQueueChip(process, "blocked", `I/O=${process.block_remaining}`);
          return renderQueueChip(process, "ready");
        })
        .join("");
    }

    function renderArrivalQueue(snapshot) {
      const upcoming = snapshot.processes
        .filter((process) => process.state === "新建")
        .sort((a, b) => a.arrival_time - b.arrival_time);
      const container = $("arrivalQueue");
      if (!upcoming.length) {
        container.innerHTML = `<div class="empty">没有未到达进程</div>`;
        return;
      }
      container.innerHTML = upcoming
        .map((process) => renderQueueChip(process, "arrival", `t=${process.arrival_time}`))
        .join("");
    }

    function renderMemory(snapshot) {
      const total = snapshot.memory.reduce((sum, block) => sum + block.size, 0) || 1;
      $("memoryBar").innerHTML = snapshot.memory.map((block) => {
        const width = Math.max(7, block.size / total * 100);
        const label = block.status === "free" ? "空闲" : block.pid;
        return `
          <div class="mem-block ${block.status}" style="flex-basis:${width}%"
               title="start=${block.start}, size=${block.size}KB">
            <div>${label}<br>${block.size}KB</div>
          </div>
        `;
      }).join("");

      $("memoryDetail").innerHTML = snapshot.memory.map((block) => {
        const owner = block.status === "free" ? "空闲" : `进程 ${block.pid}`;
        return `<div>${block.start} - ${block.end}：${block.size}KB，${owner}</div>`;
      }).join("");
    }

    function renderProcessTable(snapshot) {
      $("processTable").innerHTML = snapshot.processes.map((process) => `
        <tr>
          <td><strong>${process.pid}</strong></td>
          <td>${process.arrival_time}</td>
          <td>${process.burst_time}</td>
          <td>${process.remaining_time}</td>
          <td>${process.memory_required}KB</td>
          <td>${process.priority}</td>
          <td>${process.io_probability ?? 0}%</td>
          <td>${process.block_remaining ?? 0}</td>
          <td><span class="badge ${stateClass(process.state)}">${process.state}</span></td>
          <td>${process.memory_start ?? "-"}</td>
        </tr>
      `).join("");
    }

    function renderLogs(snapshot) {
      const lines = snapshot.logs.slice(-80);
      $("logBox").innerHTML = lines.length
        ? lines.map((line) => `<div>${line}</div>`).join("")
        : "<div>暂无日志</div>";
      $("logBox").scrollTop = $("logBox").scrollHeight;
    }

    function renderSnapshot(index) {
      if (!snapshots.length) return;
      currentIndex = Math.max(0, Math.min(index, snapshots.length - 1));
      const snapshot = snapshots[currentIndex];

      $("positionText").textContent = `${currentIndex + 1} / ${snapshots.length}`;
      $("timeValue").textContent = snapshot.time;
      $("cpuStatus").textContent = snapshot.cpu.status === "running" ? "运行中" : "空闲";
      $("cpuPid").textContent = snapshot.cpu.pid || "-";
      $("selectionReason").textContent =
        snapshot.cpu.selection_reason || "当前阶段不涉及新的调度选择。";
      $("eventText").textContent = `[${snapshot.phase}] ${snapshot.event}`;

      document.querySelectorAll(".phase").forEach((node) => {
        node.classList.toggle("active", node.dataset.phase === snapshot.phase);
      });

      renderQueue("readyQueue", snapshot.ready_queue, snapshot);
      renderQueue("waitingQueue", snapshot.waiting_queue, snapshot);
      renderQueue("blockedQueue", snapshot.blocked_queue || [], snapshot);
      renderArrivalQueue(snapshot);
      renderMemory(snapshot);
      renderProcessTable(snapshot);
      renderLogs(snapshot);

      if (summary) {
        $("algorithmText").textContent = `${summary.cpu_label} + ${summary.memory_label}`;
      }
    }

    async function loadSimulation() {
      stop();
      const cpu = $("cpuSelect").value;
      const memory = $("memorySelect").value;
      const payload = {
        cpu_algorithm: cpu,
        memory_algorithm: memory,
        ...collectProcessInput()
      };
      const response = await fetch("/api/simulate", {
        method: "POST",
        headers: { "Content-Type": "application/json" },
        body: JSON.stringify(payload)
      });
      if (!response.ok) {
        const error = await response.json().catch(() => ({ error: "加载模拟数据失败" }));
        alert(error.error || "加载模拟数据失败");
        return;
      }
      const data = await response.json();
      snapshots = data.snapshots;
      summary = data.summary;
      currentIndex = 0;
      simulationDirty = false;
      renderSnapshot(0);
    }

    function play() {
      if (!snapshots.length) return;
      stop();
      timer = setInterval(() => {
        if (currentIndex >= snapshots.length - 1) {
          stop();
          return;
        }
        renderSnapshot(currentIndex + 1);
      }, speed());
    }

    function stop() {
      if (timer) {
        clearInterval(timer);
        timer = null;
      }
    }

    $("startBtn").addEventListener("click", async () => {
      await loadSimulation();
      play();
    });
    $("pauseBtn").addEventListener("click", stop);
    $("stepBtn").addEventListener("click", async () => {
      if (!snapshots.length || simulationDirty) await loadSimulation();
      stop();
      renderSnapshot(currentIndex + 1);
    });
    $("resetBtn").addEventListener("click", () => {
      stop();
      renderSnapshot(0);
    });
    $("speedRange").addEventListener("input", () => {
      $("speedLabel").textContent = `${speed()}ms / step`;
      if (timer) play();
    });
    $("addProcessBtn").addEventListener("click", () => {
      const next = editableProcesses.length + 1;
      editableProcesses.push({
        pid: `P${next}`,
        arrival_time: next - 1,
        service_time: 4,
        memory_required: 100,
        priority: next,
        io_probability: 0
      });
      simulationDirty = true;
      renderProcessEditor();
    });
    $("resetSampleBtn").addEventListener("click", () => {
      editableProcesses = [
        { pid: "P1", arrival_time: 0, service_time: 6, memory_required: 120, priority: 3, io_probability: 30 },
        { pid: "P2", arrival_time: 1, service_time: 4, memory_required: 180, priority: 1, io_probability: 0 },
        { pid: "P3", arrival_time: 2, service_time: 8, memory_required: 90, priority: 4, io_probability: 20 },
        { pid: "P4", arrival_time: 3, service_time: 3, memory_required: 220, priority: 2, io_probability: 0 },
        { pid: "P5", arrival_time: 5, service_time: 5, memory_required: 160, priority: 5, io_probability: 15 }
      ];
      $("totalMemoryInput").value = 640;
      simulationDirty = true;
      renderProcessEditor();
    });
    $("cpuSelect").addEventListener("change", () => { simulationDirty = true; });
    $("memorySelect").addEventListener("change", () => { simulationDirty = true; });
    $("totalMemoryInput").addEventListener("input", () => { simulationDirty = true; });

    initPhases();
    renderProcessEditor();
    loadSimulation();
  </script>
</body>
</html>
"""


class VisualHandler(BaseHTTPRequestHandler):
    """简单 HTTP 请求处理器。"""

    def do_GET(self) -> None:
        parsed = urlparse(self.path)
        if parsed.path == "/":
            self._send_html(HTML)
            return
        if parsed.path == "/favicon.ico":
            self.send_response(204)
            self.end_headers()
            return
        if parsed.path == "/api/simulate":
            self._send_json(self._build_simulation_payload(parsed.query))
            return
        self.send_error(404, "Not Found")

    def do_POST(self) -> None:
        parsed = urlparse(self.path)
        if parsed.path != "/api/simulate":
            self.send_error(404, "Not Found")
            return

        try:
            length = int(self.headers.get("Content-Length", "0"))
            body = self.rfile.read(length).decode("utf-8")
            payload = json.loads(body or "{}")
            self._send_json(self._build_simulation_payload_from_json(payload))
        except json.JSONDecodeError:
            self._send_json({"error": "请求体不是合法 JSON。"}, status=400)
        except ValueError as exc:
            self._send_json({"error": str(exc)}, status=400)

    def log_message(self, format: str, *args) -> None:
        """减少控制台噪声，只保留服务启动信息。"""

    def _build_simulation_payload(self, query: str) -> dict:
        params = parse_qs(query)
        cpu_algorithm = params.get("cpu", ["fcfs"])[0]
        memory_algorithm = params.get("memory", ["first_fit"])[0]
        total_memory = int(params.get("total_memory", ["640"])[0])
        processes = load_sample_processes()

        return self._run_simulation(
            cpu_algorithm=cpu_algorithm,
            memory_algorithm=memory_algorithm,
            processes=processes,
            total_memory=total_memory,
        )

    def _build_simulation_payload_from_json(self, payload: dict) -> dict:
        cpu_algorithm = payload.get("cpu_algorithm", "fcfs")
        memory_algorithm = payload.get("memory_algorithm", "first_fit")
        total_memory = int(payload.get("total_memory", 640))
        processes = self._parse_processes(payload.get("processes", []), total_memory)

        return self._run_simulation(
            cpu_algorithm=cpu_algorithm,
            memory_algorithm=memory_algorithm,
            processes=processes,
            total_memory=total_memory,
        )

    def _run_simulation(
        self,
        cpu_algorithm: str,
        memory_algorithm: str,
        processes: list[Process],
        total_memory: int,
    ) -> dict:
        if cpu_algorithm not in CPU_LABELS:
            cpu_algorithm = "fcfs"
        if memory_algorithm not in MEMORY_LABELS:
            memory_algorithm = "first_fit"
        if total_memory <= 0:
            raise ValueError("主存总大小必须大于 0。")

        simulator = Simulator(
            processes=processes,
            cpu_algorithm=cpu_algorithm,
            memory_algorithm=memory_algorithm,
            total_memory=total_memory,
        )
        result = simulator.run()
        return {
            "summary": {
                "cpu_algorithm": cpu_algorithm,
                "cpu_label": CPU_LABELS[cpu_algorithm],
                "memory_algorithm": memory_algorithm,
                "memory_label": MEMORY_LABELS[memory_algorithm],
                "total_time": result.total_time,
                "average_turnaround_time": result.average_turnaround_time,
                "average_waiting_time": result.average_waiting_time,
                "peak_memory_utilization": result.peak_memory_utilization,
                "snapshot_count": len(result.snapshots),
            },
            "snapshots": result.snapshots,
        }

    def _parse_processes(self, raw_processes: list, total_memory: int) -> list[Process]:
        if not raw_processes:
            raise ValueError("至少需要输入一个进程。")
        if len(raw_processes) > 12:
            raise ValueError("答辩展示建议最多输入 12 个进程。")

        processes: list[Process] = []
        seen_pids: set[str] = set()
        for index, item in enumerate(raw_processes, start=1):
            pid = str(item.get("pid", "")).strip()
            if not pid:
                raise ValueError(f"第 {index} 行进程 PID 不能为空。")
            if pid in seen_pids:
                raise ValueError(f"进程 PID 不能重复：{pid}。")
            seen_pids.add(pid)

            arrival_time = int(item.get("arrival_time", 0))
            service_time = int(item.get("service_time", 0))
            memory_required = int(item.get("memory_required", 0))
            priority = int(item.get("priority", 5))
            io_probability = int(item.get("io_probability", 0))

            if arrival_time < 0:
                raise ValueError(f"{pid} 的到达时间不能小于 0。")
            if service_time <= 0:
                raise ValueError(f"{pid} 的运行时间必须大于 0。")
            if memory_required <= 0:
                raise ValueError(f"{pid} 的所需内存必须大于 0。")
            if memory_required > total_memory:
                raise ValueError(
                    f"{pid} 所需内存 {memory_required}KB 超过主存总大小 {total_memory}KB。"
                )
            if priority <= 0:
                raise ValueError(f"{pid} 的优先级必须大于 0。")
            if io_probability < 0 or io_probability > 100:
                raise ValueError(f"{pid} 的 I/O 概率必须在 0 到 100 之间。")

            processes.append(
                Process(
                    pid=pid,
                    arrival_time=arrival_time,
                    service_time=service_time,
                    memory_required=memory_required,
                    priority=priority,
                    io_probability=io_probability,
                )
            )

        return processes

    def _send_html(self, content: str) -> None:
        data = content.encode("utf-8")
        self.send_response(200)
        self.send_header("Content-Type", "text/html; charset=utf-8")
        self.send_header("Content-Length", str(len(data)))
        self.end_headers()
        self.wfile.write(data)

    def _send_json(self, payload: dict, status: int = 200) -> None:
        data = json.dumps(payload, ensure_ascii=False).encode("utf-8")
        self.send_response(status)
        self.send_header("Content-Type", "application/json; charset=utf-8")
        self.send_header("Content-Length", str(len(data)))
        self.end_headers()
        self.wfile.write(data)


def main() -> None:
    host = "127.0.0.1"
    port = 8000
    server = ThreadingHTTPServer((host, port), VisualHandler)
    print(f"可视化服务已启动：http://{host}:{port}")
    print("按 Ctrl+C 停止服务。")
    server.serve_forever()


if __name__ == "__main__":
    main()
