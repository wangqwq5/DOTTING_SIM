"""
SimView – 仿真主视图

包含：
  - Bitmap 面板（左）：可滚动的 bitmap 视图，黄框标记当前窗口位置
  - 打点面板（右）：N×N 网格，绿色打点 + 文字标签
  - 控制按钮行
  - 状态栏标签
"""

import numpy as np
import matplotlib
import matplotlib.patches as mpatches
from PyQt5.QtWidgets import (
    QWidget, QVBoxLayout, QHBoxLayout, QLabel, QPushButton,
)
from PyQt5.QtCore import Qt, QTimer
from PyQt5.QtWidgets import QApplication

from ..constants import TICK_COL, style_ax
from ..core import compute_M, bmp_value, read_window
from .canvas import CanvasWithToolbar


class SimView(QWidget):
    """仿真主视图：bitmap 面板 + 打点面板 + 控制按钮。"""

    def __init__(self, get_params, update_max_count=None, update_min_count=None):
        super().__init__()
        self.get_params       = get_params
        self.update_max_count = update_max_count
        self.update_min_count = update_min_count

        # 仿真状态
        self.N   = 3
        self.m   = 2
        self.M   = 1
        self.step        = 0
        self.y           = 0
        self.dot_first   = None
        self.dot_count   = None
        self.dot_current = None
        self._history    = []

        # bitmap 面板持久对象
        self._ax_bmp       = None
        self._bmp_img      = None
        self._win_patch    = None
        self._win_text     = None
        self._bmp_view_top = 0
        self._hlines       = []

        self.timer = QTimer()
        self.timer.timeout.connect(self._auto_step)

        self._build_ui()
        self.reset()

        self.cv_dots.canvas.mpl_connect('button_press_event', self._on_dots_click)

    # ── UI 构建 ──────────────────────────────────────────────────────

    def _build_ui(self):
        vlay = QVBoxLayout(self)
        vlay.setContentsMargins(4, 4, 4, 4)
        vlay.setSpacing(4)

        hlay = QHBoxLayout()
        self.cv_bmp  = CanvasWithToolbar(figsize=(3, 9))
        self.cv_dots = CanvasWithToolbar(figsize=(5, 5))
        hlay.addWidget(self.cv_bmp,  2)
        hlay.addWidget(self.cv_dots, 3)
        vlay.addLayout(hlay, 1)

        btn_lay = QHBoxLayout()
        self.btn_run   = QPushButton('▶  自动步进')
        self.btn_stop  = QPushButton('⏹  停止')
        self.btn_fwd   = QPushButton('▷  前进一步')
        self.btn_bwd   = QPushButton('◁  后退一步')
        self.btn_quick = QPushButton('⚡  快速打点')
        self.btn_quick.setStyleSheet(
            'QPushButton{background:#fef3c7;color:#92400e;border:1px solid #f59e0b;'
            'border-radius:4px;padding:4px 10px;font-size:13pt;}'
            'QPushButton:hover{background:#fde68a;color:#78350f;}'
            'QPushButton:pressed{background:#fcd34d;}')
        self.btn_reset = QPushButton('↺  重置')
        self.lbl_status = QLabel('就绪')
        self.lbl_status.setAlignment(Qt.AlignCenter)
        self.lbl_status.setStyleSheet('color:#334155; font-size:12pt;')

        for b in (self.btn_run, self.btn_stop, self.btn_fwd,
                  self.btn_bwd, self.btn_quick, self.btn_reset):
            b.setMinimumHeight(34)
            btn_lay.addWidget(b)
        btn_lay.addWidget(self.lbl_status, 1)
        vlay.addLayout(btn_lay)

        self.btn_run.clicked.connect(self._start)
        self.btn_stop.clicked.connect(self._stop)
        self.btn_fwd.clicked.connect(self._step_fwd)
        self.btn_bwd.clicked.connect(self._step_bwd)
        self.btn_quick.clicked.connect(self._quick_run)
        self.btn_reset.clicked.connect(self.reset)

    # ── 控制 ─────────────────────────────────────────────────────────

    def reset(self):
        self.timer.stop()
        NOR, m, N, timer_ms = self.get_params()
        self.N = N
        self.m = m
        self.M = compute_M(NOR, N)
        self.timer.setInterval(timer_ms)

        self.y    = -(N - 1)   # 窗口右下角对齐 row 0 高亮
        self.step = 0
        self.dot_first   = np.full((N, N), -1, dtype=np.int32)
        self.dot_count   = np.zeros((N, N), dtype=np.int32)
        self.dot_current = np.zeros((N, N), dtype=bool)
        self._history.clear()

        if self.update_max_count:
            self.update_max_count(0)
        if self.update_min_count:
            self.update_min_count(0)

        M = self.M
        m_val = self.m
        max_y = M
        total = max(0, (max_y - (-(N - 1)) + m_val - 1) // m_val)
        self.lbl_status.setText(f'就绪  N={N}  M={M}  m={m_val}  总步数≈{total}')

        self._bmp_view_top = -(N - 1)

        self._init_bitmap_display()
        self._draw_dots()

    def _start(self):
        self.timer.start()

    def _stop(self):
        self.timer.stop()
        self.lbl_status.setText(f'暂停  步={self.step}  y={self.y}')

    def _auto_step(self):
        if not self._do_step():
            self.timer.stop()
            N = self.N
            dotted = int((self.dot_first >= 0).sum())
            self.lbl_status.setText(f'遍历完成  共打点={dotted}/{N*N}')

    def _step_fwd(self):
        if not self._do_step():
            N = self.N
            dotted = int((self.dot_first >= 0).sum())
            self.lbl_status.setText(f'已到末尾  共打点={dotted}/{N*N}')

    def _step_bwd(self):
        if not self._history:
            self.lbl_status.setText('已是初始状态')
            return
        self.timer.stop()
        step, y, df, dc, dcu = self._history.pop()
        self.step        = step
        self.y           = y
        self.dot_first   = df
        self.dot_count   = dc
        self.dot_current = dcu
        self._draw_bitmap()
        self._draw_dots()
        self.lbl_status.setText(f'后退  步={self.step}  y={self.y}')

    def _quick_run(self):
        """向量化计算所有步骤，跳过逐步绘图，直接显示最终结果。"""
        self.timer.stop()
        NOR, m, N, _ = self.get_params()
        M = compute_M(NOR, N)
        self.N = N
        self.m = m
        self.M = M

        self.lbl_status.setText('计算中…')
        QApplication.processEvents()

        period   = N * N + 1
        y_start  = -(N - 1)
        first_col = np.array(
            [0 if (c + 1) == N else 1 + N * (c + 1) for c in range(N)],
            dtype=np.int64)

        dot_first = np.full((N, N), -1, dtype=np.int32)
        dot_count = np.zeros((N, N), dtype=np.int32)

        y    = y_start
        step = 0
        while y < M:
            rows  = np.arange(N, dtype=np.int64) + y
            valid = (rows >= 0) & (rows < M)
            rel   = rows[:, None] - first_col[None, :]
            hit   = valid[:, None] & (rel >= 0) & (rel % period == 0)
            dot_count += hit.astype(np.int32)
            new_first  = hit & (dot_first < 0)
            dot_first[new_first] = step
            step += 1
            y = min(y + m, M)

        self.step        = step
        self.y           = M
        self.dot_first   = dot_first
        self.dot_count   = dot_count
        self.dot_current = np.zeros((N, N), dtype=bool)
        self._history.clear()
        self._bmp_view_top = float(M - 1)

        dotted  = int((dot_first >= 0).sum())
        pos_cnt = dot_count[dot_count > 0]
        max_cnt = int(pos_cnt.max()) if pos_cnt.size > 0 else 0
        min_cnt = int(pos_cnt.min()) if pos_cnt.size > 0 else 0
        self.lbl_status.setText(
            f'快速完成  总步={step}  已打={dotted}/{N*N}'
            f'  最大={max_cnt}  最小={min_cnt}')
        if self.update_max_count:
            self.update_max_count(max_cnt)
        if self.update_min_count:
            self.update_min_count(min_cnt)

        self._win_patch = None
        self._ax_bmp    = None
        self._init_bitmap_display()
        self._draw_dots()

    # ── 核心步进 ─────────────────────────────────────────────────────

    def _do_step(self) -> bool:
        """执行一步仿真，返回 False 表示已到末尾。"""
        N = self.N
        M = self.M
        m = self.m

        if self.y >= M:
            return False

        # 保存历史（上限 2000 步）
        self._history.append((
            self.step, self.y,
            self.dot_first.copy(),
            self.dot_count.copy(),
            self.dot_current.copy(),
        ))
        if len(self._history) > 2000:
            self._history.pop(0)

        window = read_window(self.y, N, M)
        cur = np.zeros((N, N), dtype=bool)
        for r in range(N):
            for c in range(N):
                if window[r, c] == 1:
                    cur[r, c] = True
                    self.dot_count[r, c] += 1
                    if self.dot_first[r, c] < 0:
                        self.dot_first[r, c] = self.step
        self.dot_current = cur

        self._draw_bitmap()
        self._draw_dots()

        dotted  = int((self.dot_first >= 0).sum())
        pos_cnt = self.dot_count[self.dot_count > 0]
        max_cnt = int(pos_cnt.max()) if pos_cnt.size > 0 else 0
        min_cnt = int(pos_cnt.min()) if pos_cnt.size > 0 else 0
        self.lbl_status.setText(f'步={self.step}  y={self.y}  已打={dotted}/{N*N}')
        if self.update_max_count:
            self.update_max_count(max_cnt)
        if self.update_min_count:
            self.update_min_count(min_cnt)

        self.step += 1
        self.y = min(self.y + m, M)
        return self.y < M

    # ── Bitmap 面板 ──────────────────────────────────────────────────

    def _bmp_ylim(self, vt: int):
        N = self.N
        return vt + 2 * N - 0.5, vt - 0.5

    def _clamp_view_top(self, vt: float) -> float:
        N = self.N
        M = self.M
        return max(float(-(N - 1)), min(float(M), vt))

    def _get_visible_bmp(self) -> np.ndarray:
        """计算当前视口（2N 行）的 bitmap 片段，按需生成。"""
        N   = self.N
        M   = self.M
        vt  = int(self._bmp_view_top)
        rows = 2 * N
        data = np.zeros((rows, N), dtype=np.float32)
        for i in range(rows):
            row = vt + i
            if 0 <= row < M:
                for c in range(N):
                    data[i, c] = bmp_value(row, c, N)
        return np.fliplr(data)

    def _auto_follow(self):
        """步进时将视口对齐到窗口当前位置。"""
        self._bmp_view_top = self._clamp_view_top(float(self.y))

    def _update_hlines(self, vt: int):
        for i, line in enumerate(self._hlines):
            ry = vt + i - 0.5
            line.set_ydata([ry, ry])

    def _update_bmp_view(self):
        """更新 imshow 数据 + 行分隔线 + ylim（不重建 figure）。"""
        vt   = int(self._bmp_view_top)
        N    = self.N
        data = self._get_visible_bmp()
        self._bmp_img.set_data(data)
        self._bmp_img.set_extent([-0.5, N - 0.5, vt + 2 * N - 0.5, vt - 0.5])
        self._update_hlines(vt)
        self._ax_bmp.set_ylim(*self._bmp_ylim(vt))

        tick_fs = max(6, 14 - N // 4)
        M = self.M
        visible = [r for r in range(vt, vt + 2 * N) if 0 <= r < M]
        self._ax_bmp.set_yticks(visible)
        self._ax_bmp.set_yticklabels(
            [str(r) for r in visible], fontsize=tick_fs, color=TICK_COL)

    def _on_bmp_scroll(self, event):
        """bitmap 专属滚轮：平移视口（上=行号减小，下=行号增大）。"""
        if self._ax_bmp is None:
            return
        N    = self.N
        step = N if event.key == 'control' else 1
        delta = -step if event.button == 'up' else step
        self._bmp_view_top = self._clamp_view_top(self._bmp_view_top + delta)
        self._update_bmp_view()
        self.cv_bmp.canvas.draw_idle()

    def _init_bitmap_display(self):
        """完整重建 bitmap 面板（仅在 reset/参数变化时调用）。"""
        N  = self.N
        M  = self.M
        vt = int(self._bmp_view_top)

        fig = self.cv_bmp.fig
        fig.clear()
        ax = fig.add_subplot(111)
        self._ax_bmp = ax
        style_ax(ax, fig)
        ax.grid(False)

        data = self._get_visible_bmp()
        self._bmp_img = ax.imshow(
            data, origin='upper', cmap='Blues', aspect='equal',
            extent=[-0.5, N - 0.5, vt + 2 * N - 0.5, vt - 0.5],
            vmin=0, vmax=1, alpha=0.92, interpolation='nearest', zorder=1)

        # 列分隔线
        for c in range(N + 1):
            ax.axvline(c - 0.5, color='#94a3b8', lw=0.6, alpha=0.7, zorder=2)

        # 行分隔线（可随视口滚动移动）
        self._hlines = []
        xs = [-0.5, N - 0.5]
        for i in range(2 * N + 1):
            ry = vt + i - 0.5
            line, = ax.plot(xs, [ry, ry], color='#94a3b8', lw=0.6, alpha=0.7, zorder=2)
            self._hlines.append(line)

        # bitmap 边界
        ax.axhline(-0.5,     color='#ff6644', lw=1.5, alpha=0.95, zorder=3)
        ax.axhline(M - 0.5,  color='#f97316', lw=1.5, alpha=0.95, zorder=3)

        # 窗口黄框
        y  = self.y
        ls = '--' if y < 0 else '-'
        self._win_patch = mpatches.Rectangle(
            (-0.5, y - 0.5), N, N,
            facecolor='#d9770618', edgecolor='#d97706',
            linewidth=2.0, linestyle=ls, zorder=6)
        ax.add_patch(self._win_patch)

        self._win_text = ax.text(
            N - 0.5 + 0.15, y + (N - 1) / 2.0,
            f'y={y}', fontsize=11, color='#d97706',
            va='center', ha='left', zorder=7)

        ax.set_aspect('equal')
        ax.set_xlim(-0.5, N + 0.45)
        ax.set_ylim(*self._bmp_ylim(vt))

        col_step = max(1, N // 12)
        col_fs   = max(9, 14 - N // 8)
        ax.set_xticks(range(0, N, col_step))
        ax.set_xticklabels(
            [f'c{c+1}' for c in range(0, N, col_step)],
            fontsize=col_fs, color=TICK_COL)

        tick_fs = max(6, 14 - N // 4)
        visible = [r for r in range(vt, vt + 2 * N) if 0 <= r < M]
        ax.set_yticks(visible)
        ax.set_yticklabels([str(r) for r in visible], fontsize=tick_fs, color=TICK_COL)

        ax.set_xlabel('列', color=TICK_COL, fontsize=13)
        ax.set_ylabel('行  (滚轮↑↓)', color=TICK_COL, fontsize=13)
        ax.set_title(
            f'Bitmap  ({N}列 × {M}行)\n'
            f'视口=2N={2*N}行  滚轮平移  Ctrl+滚轮=×N',
            fontsize=12, color='#1e293b', pad=4)

        self.cv_bmp.set_scroll_handler(self._on_bmp_scroll)
        self.cv_bmp._home_lims.clear()
        fig.tight_layout(pad=0.8)
        self.cv_bmp.draw()

    def _draw_bitmap(self):
        """步进时更新视口内容并移动黄框（不重建 figure）。"""
        if self._win_patch is None or self._ax_bmp is None:
            self._init_bitmap_display()
            return

        y = self.y
        N = self.N
        self._auto_follow()
        self._update_bmp_view()

        self._win_patch.set_xy((-0.5, y - 0.5))
        self._win_patch.set_linestyle('--' if y < 0 else '-')
        self._win_text.set_position((N - 0.5 + 0.15, y + (N - 1) / 2.0))
        self._win_text.set_text(f'y={y}')
        self.cv_bmp.canvas.draw_idle()

    # ── 打点面板 ─────────────────────────────────────────────────────

    def _draw_dots(self):
        """重绘打点区域（绿色中心点 + 顺序/叠加标签；N > 12 省略文字）。"""
        N         = self.N
        dot_first = self.dot_first
        dot_count = self.dot_count

        fig = self.cv_dots.fig
        fig.clear()
        ax = fig.add_subplot(111)
        style_ax(ax, fig)
        ax.grid(False)

        # 背景格子
        bg = np.full((N, N, 3), [0.96, 0.97, 0.98], dtype=np.float32)
        ax.imshow(bg, origin='upper', aspect='equal',
                  extent=[-0.5, N - 0.5, N - 0.5, -0.5],
                  interpolation='nearest', zorder=1)

        for i in range(N + 1):
            ax.axhline(i - 0.5, color='#cbd5e1', lw=0.6, zorder=2)
            ax.axvline(i - 0.5, color='#cbd5e1', lw=0.6, zorder=2)

        dot_current = self.dot_current
        dotted_mask = dot_first >= 0
        dot_ms = max(4, min(120, 800 // max(N, 1)))

        cmap_g = (matplotlib.colormaps.get_cmap('Greens')
                  if hasattr(matplotlib.colormaps, 'get_cmap')
                  else matplotlib.cm.get_cmap('Greens'))

        if dotted_mask.any():
            rs, cs = np.where(dotted_mask)
            counts = dot_count[rs, cs].astype(float)
            c_min, c_max = counts.min(), counts.max()
            norm = (counts - c_min) / (c_max - c_min) if c_max > c_min else np.ones_like(counts)
            colors = cmap_g(0.30 + 0.65 * norm)
            ax.scatter(N - 1 - cs, rs, s=dot_ms, c=colors,
                       marker='o', linewidths=0, zorder=4)

            if N <= 12:
                fs  = max(7, 16 - N)
                fs2 = max(6, fs - 2)
                for r, c in zip(rs, cs):
                    s   = dot_first[r, c]
                    cnt = dot_count[r, c]
                    ax.text(N - 1 - c, r - 0.15, str(s),
                            ha='center', va='center',
                            fontsize=fs, color='#1e293b',
                            fontweight='bold', zorder=6)
                    if cnt > 1:
                        ax.text(N - 1 - c, r + 0.28, f'×{cnt}',
                                ha='center', va='center',
                                fontsize=fs2, color='#fbbf24', zorder=6)

        # 红色高亮：本步新增
        if dot_current is not None and dot_current.any():
            rr, rc = np.where(dot_current)
            ax.scatter(N - 1 - rc, rr, s=dot_ms, color='#ef4444',
                       marker='o', linewidths=0, zorder=5)

        ax.set_xlim(-0.5, N - 0.5)
        ax.set_ylim(N - 0.5, -0.5)
        ax.set_aspect('equal')

        tick_step   = max(1, N // 16)
        dot_tick_fs = max(8, 13 - N // 8)
        ax.set_xticks(range(0, N, tick_step))
        ax.set_xticklabels(
            [f'c{c+1}' for c in range(0, N, tick_step)],
            fontsize=dot_tick_fs, color=TICK_COL)
        ax.set_yticks(range(0, N, tick_step))
        ax.set_yticklabels(
            [f'r{r}' for r in range(0, N, tick_step)],
            fontsize=dot_tick_fs, color=TICK_COL)

        dotted   = int(dotted_mask.sum())
        lbl_hint = ('数字=首次步骤  ×n=叠加次数'
                    if N <= 12
                    else '(N>12时省略步骤标签，可缩放查看)')
        ax.set_title(
            f'打点区域  {N}×{N}    已打={dotted}/{N*N}\n{lbl_hint}',
            fontsize=13, color='#1e293b', pad=6)

        self.cv_dots._home_lims.clear()
        fig.tight_layout(pad=1.0)
        self.cv_dots.draw()

    # ── 打点区域点击 ─────────────────────────────────────────────────

    def _on_dots_click(self, event):
        if event.inaxes is None or event.xdata is None or event.ydata is None:
            return
        if self.timer.isActive():
            return
        N = self.N
        c = N - 1 - int(round(event.xdata))
        r = int(round(event.ydata))
        if 0 <= r < N and 0 <= c < N:
            cnt   = int(self.dot_count[r, c])
            first = int(self.dot_first[r, c])
            if cnt > 0:
                self.lbl_status.setText(
                    f'[r={r}, c={c}]  打点次数={cnt}  首次步骤={first}')
            else:
                self.lbl_status.setText(f'[r={r}, c={c}]  未打点')
