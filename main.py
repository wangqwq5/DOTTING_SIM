"""
打点仿真软件 (Dotting Simulation)  v1.0
参数: NOR (DMD使用行数), m (步进个数), N (倾斜因子)
"""
import sys
import math
import numpy as np
import matplotlib
matplotlib.rcParams['font.sans-serif'] = ['Microsoft YaHei', 'SimHei', 'Arial Unicode MS', 'Arial']
matplotlib.rcParams['axes.unicode_minus'] = False
matplotlib.use('Qt5Agg')
import matplotlib.patches as mpatches
from matplotlib.backends.backend_qt5agg import FigureCanvasQTAgg as FigureCanvas
from matplotlib.figure import Figure


from PyQt5.QtWidgets import (
    QApplication, QMainWindow, QWidget, QHBoxLayout, QVBoxLayout,
    QSplitter, QLabel, QSpinBox, QPushButton, QGroupBox, QFormLayout,
    QSizePolicy, QFrame
)
from PyQt5.QtCore import Qt, QTimer, QObject, QEvent
from PyQt5.QtGui import QFont

VERSION = 'v1.2'

# ================================================================
# 回车触发应用的事件过滤器（安装到 QSpinBox）
# ================================================================
class EnterFilter(QObject):
    def __init__(self, callback, parent=None):
        super().__init__(parent)
        self._cb = callback

    def eventFilter(self, obj, event):
        if event.type() == QEvent.KeyPress:
            if event.key() in (Qt.Key_Return, Qt.Key_Enter):
                self._cb()
                return True
        return False


BG_DARK  = '#f8fafc'
BG_PANEL = '#f1f5f9'
TICK_COL = '#334155'


def _style_ax(ax, fig):
    fig.patch.set_facecolor(BG_DARK)
    ax.set_facecolor(BG_PANEL)
    ax.tick_params(colors=TICK_COL, labelsize=10)
    for spine in ax.spines.values():
        spine.set_edgecolor('#94a3b8')


# ================================================================
# 核心计算（按需、无需预建完整 bitmap）
# ================================================================
def compute_M(NOR: int, N: int) -> int:
    return 2 + (NOR - 1) * N + math.floor((NOR - 2) / N)


def bmp_value(row: int, col: int, N: int) -> int:
    """
    按需计算 bitmap 某格值（0或1），col 为 0-indexed。
    无需预建完整数组，支持无限行查询。
    """
    if row < 0:
        return 0
    n = col + 1          # 1-indexed
    period = N * N + 1
    first = 0 if n == N else (1 + N * n)
    if row < first:
        return 0
    return 1 if (row - first) % period == 0 else 0


def read_window(y: int, N: int, M: int) -> np.ndarray:
    """读取窗口 [y, y+N) 的 N×N bitmap 片段，越界行视为0。"""
    w = np.zeros((N, N), dtype=np.int32)
    for r in range(N):
        br = y + r
        if 0 <= br < M:
            for c in range(N):
                w[r, c] = bmp_value(br, c, N)
    return w


# ================================================================
# Canvas 组件
# ================================================================
class MplCanvas(FigureCanvas):
    def __init__(self, figsize=(5, 5), dpi=90):
        self.fig = Figure(figsize=figsize, dpi=dpi)
        self.fig.patch.set_facecolor('#f8fafc')
        super().__init__(self.fig)
        self.setSizePolicy(QSizePolicy.Expanding, QSizePolicy.Expanding)
        self.setMinimumSize(80, 80)


class CanvasWithToolbar(QWidget):
    def __init__(self, figsize=(5, 5), dpi=90, parent=None):
        super().__init__(parent)
        self.canvas = MplCanvas(figsize=figsize, dpi=dpi)

        self._btn_home = QPushButton('⌂  复位')
        self._btn_home.setMaximumHeight(24)
        self._btn_home.setStyleSheet(
            'QPushButton{background:#e2e8f0;color:#1d4ed8;border:none;'
            'font-size:11pt;padding:0 6px;border-radius:2px;}'
            'QPushButton:hover{background:#cbd5e1;}')
        self._btn_home.clicked.connect(self._reset_view)

        lay = QVBoxLayout(self)
        lay.setContentsMargins(0, 0, 0, 0)
        lay.setSpacing(0)
        lay.addWidget(self._btn_home)
        lay.addWidget(self.canvas)

        self._press_data = None
        self._press_lims = None
        self._home_lims  = {}

        self._scroll_cid = self.canvas.mpl_connect('scroll_event', self._on_scroll)
        self.canvas.mpl_connect('button_press_event',   self._on_press)
        self.canvas.mpl_connect('button_release_event', self._on_release)
        self.canvas.mpl_connect('motion_notify_event',  self._on_motion)

    def set_scroll_handler(self, handler):
        """替换滚轮事件处理函数（用于将缩放滚轮改为平移滚轮）。"""
        self.canvas.mpl_disconnect(self._scroll_cid)
        self._scroll_cid = self.canvas.mpl_connect('scroll_event', handler)

    @property
    def fig(self):
        return self.canvas.fig

    def draw(self):
        self.canvas.draw()
        for ax in self.canvas.fig.axes:
            if ax not in self._home_lims:
                self._home_lims[ax] = (ax.get_xlim(), ax.get_ylim())

    def _on_scroll(self, event):
        ax = event.inaxes
        if ax is None or event.xdata is None:
            return
        factor = 0.82 if event.button == 'up' else 1.0 / 0.82
        xd, yd = event.xdata, event.ydata
        xl, xr = ax.get_xlim(); yb, yt = ax.get_ylim()
        ax.set_xlim(xd + (xl - xd) * factor, xd + (xr - xd) * factor)
        ax.set_ylim(yd + (yb - yd) * factor, yd + (yt - yd) * factor)
        self.canvas.draw_idle()

    def _on_press(self, event):
        if event.button != 1 or event.inaxes is None or event.xdata is None:
            return
        ax = event.inaxes
        self._press_data = (event.xdata, event.ydata)
        self._press_lims = (list(ax.get_xlim()), list(ax.get_ylim()), ax)

    def _on_motion(self, event):
        if self._press_data is None or event.inaxes is None:
            return
        if event.xdata is None or event.ydata is None:
            return
        ax = self._press_lims[2]
        dx = event.xdata - self._press_data[0]
        dy = event.ydata - self._press_data[1]
        xl0, xr0 = self._press_lims[0]; yb0, yt0 = self._press_lims[1]
        ax.set_xlim(xl0 - dx, xr0 - dx)
        ax.set_ylim(yb0 - dy, yt0 - dy)
        self.canvas.draw_idle()

    def _on_release(self, event):
        if event.button == 1:
            self._press_data = None
            self._press_lims = None

    def _reset_view(self):
        for ax, (xl, yl) in self._home_lims.items():
            ax.set_xlim(xl); ax.set_ylim(yl)
        self.canvas.draw_idle()


# ================================================================
# 仿真主视图
# ================================================================
class SimView(QWidget):
    def __init__(self, get_params, update_max_count=None, update_min_count=None):
        super().__init__()
        self.get_params       = get_params
        self.update_max_count = update_max_count  # 回调：通知参数面板最大打点次数
        self.update_min_count = update_min_count  # 回调：通知参数面板最小打点次数（>0）

        self.N   = 3
        self.m   = 2
        self.M   = 1
        self.step        = 0
        self.y           = 0
        self.dot_first   = None
        self.dot_count   = None
        self.dot_current = None   # 本步新增打点位置（用于红色高亮）
        self._history    = []

        # bitmap 显示用的持久对象（只初始化一次，步进时只移动黄框）
        self.bmp_array    = None   # 预计算的完整 bitmap 数组
        self._ax_bmp      = None   # bitmap 面板的 axes 引用
        self._win_patch   = None   # 黄框 patch（moveable）
        self._win_text    = None   # y 标注文字（moveable）
        self._bmp_view_top = 0     # 当前视口顶部行号（控制 ylim）
        self._hlines      = []     # 横向 bit 分隔线（随视口滚动更新）

        self.timer = QTimer()
        self.timer.timeout.connect(self._auto_step)

        self._build_ui()
        self.reset()
        # 打点区域点击：暂停时显示该格打点次数
        self.cv_dots.canvas.mpl_connect('button_press_event', self._on_dots_click)

    def _on_dots_click(self, event):
        if event.inaxes is None or event.xdata is None or event.ydata is None:
            return
        if self.timer.isActive():
            return   # 运行中不响应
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

    # ---- 控制 ----
    def reset(self):
        self.timer.stop()
        NOR, m, N, timer_ms = self.get_params()
        self.N = N
        self.m = m
        self.M = compute_M(NOR, N)
        self.timer.setInterval(timer_ms)

        # 需求3：从窗口右下角高亮位置开始 → y_start = -(N-1)
        self.y    = -(N - 1)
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
        max_y = M       # 窗口顶行到达 M（完全滑出）时终止
        total = max(0, (max_y - (-(N - 1)) + m - 1) // m)
        self.lbl_status.setText(
            f'就绪  N={N}  M={M}  m={m}  总步数≈{total}')

        # 视口从 y_start 开始，显示 2N 行
        self._bmp_view_top = -(N - 1)

        # 参数变化时完整重绘 bitmap 面板，之后步进只移动黄框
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
        """跳过逐步绘图，向量化计算全部步骤后直接显示最终打点图。"""
        self.timer.stop()
        NOR, m, N, _ = self.get_params()
        M = compute_M(NOR, N)
        self.N = N; self.m = m; self.M = M

        self.lbl_status.setText('计算中…')
        QApplication.processEvents()

        period   = N * N + 1
        y_start  = -(N - 1)
        # 每列的首高亮行（0-indexed col → first highlight row）
        first_col = np.array(
            [0 if (c + 1) == N else 1 + N * (c + 1) for c in range(N)],
            dtype=np.int64)

        dot_first = np.full((N, N), -1, dtype=np.int32)
        dot_count = np.zeros((N, N), dtype=np.int32)

        y    = y_start
        step = 0
        while y < M:
            rows = np.arange(N, dtype=np.int64) + y          # (N,)
            valid = (rows >= 0) & (rows < M)                  # (N,)
            # rel[r, c] = (y+r) - first_col[c]
            rel  = rows[:, None] - first_col[None, :]         # (N, N)
            hit  = valid[:, None] & (rel >= 0) & (rel % period == 0)  # (N, N)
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
            f'快速完成  总步={step}  已打={dotted}/{N*N}  最大={max_cnt}  最小={min_cnt}')
        if self.update_max_count:
            self.update_max_count(max_cnt)
        if self.update_min_count:
            self.update_min_count(min_cnt)

        self._win_patch = None   # 强制 _init_bitmap_display 重建
        self._ax_bmp    = None
        self._init_bitmap_display()
        self._draw_dots()

    def _do_step(self) -> bool:
        """执行一步仿真，返回 False 表示已到末尾。"""
        N = self.N
        M = self.M
        m = self.m

        if self.y >= M:      # 窗口顶行已超出 bitmap，完全滑出
            return False

        # 保存历史
        self._history.append((
            self.step, self.y,
            self.dot_first.copy(),
            self.dot_count.copy(),
            self.dot_current.copy(),
        ))
        if len(self._history) > 2000:
            self._history.pop(0)

        # 按需读取当前窗口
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
        self.lbl_status.setText(
            f'步={self.step}  y={self.y}  已打={dotted}/{N*N}')
        if self.update_max_count:
            self.update_max_count(max_cnt)
        if self.update_min_count:
            self.update_min_count(min_cnt)

        self.step += 1
        self.y = min(self.y + m, M)   # 钳制：窗口最多滑到 y=M（完全离开 bitmap）
        return self.y < M             # True=还有步，False=已完全滑出

    # ================================================================
    # Bitmap 面板：只绘制视口内的 2N 行，步进时更新内容 + 移动黄框
    # ================================================================
    def _bmp_ylim(self, vt: int):
        """视口顶部行号 → axes ylim（倒置：大行号在下）。"""
        N = self.N
        return vt + 2 * N - 0.5, vt - 0.5

    def _clamp_view_top(self, vt: float) -> float:
        """视口顶部行号合法范围：[y_start, M]（允许滚到 bitmap 末尾之后）。"""
        N = self.N
        M = self.M
        lo = float(-(N - 1))
        hi = float(M)          # 允许视口滚到 bitmap 完全之后
        return max(lo, min(hi, vt))

    def _get_visible_bmp(self) -> np.ndarray:
        """按需计算当前视口的 2N×N bitmap 片段（不存全量数组）。"""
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
        """步进时始终将视口对齐到窗口所在位置（窗口在视口上半区，下半区预览后续行）。"""
        vt = float(self.y)
        self._bmp_view_top = self._clamp_view_top(vt)

    def _update_hlines(self, vt: int):
        """将行分隔线平移到当前视口对应的 bit 边界位置。"""
        for i, line in enumerate(self._hlines):
            ry = vt + i - 0.5
            line.set_ydata([ry, ry])

    def _update_bmp_view(self):
        """更新 imshow 数据+范围+ylim+行分隔线（不重建 figure）。"""
        vt   = int(self._bmp_view_top)
        N    = self.N
        data = self._get_visible_bmp()
        # set_data：更新像素内容
        self._bmp_img.set_data(data)
        # set_extent：[xmin, xmax, ymin(底), ymax(顶)] with origin='upper'
        self._bmp_img.set_extent([-0.5, N - 0.5, vt + 2 * N - 0.5, vt - 0.5])
        # 同步行分隔线位置
        self._update_hlines(vt)
        # 同步 ylim
        self._ax_bmp.set_ylim(*self._bmp_ylim(vt))
        # 行号刻度：视口内每一行显示行序号
        N = self.N; M = self.M
        tick_fs = max(6, 14 - N // 4)
        visible = [r for r in range(vt, vt + 2 * N) if 0 <= r < M]
        self._ax_bmp.set_yticks(visible)
        self._ax_bmp.set_yticklabels([str(r) for r in visible],
                                     fontsize=tick_fs, color=TICK_COL)

    def _on_bmp_scroll(self, event):
        """bitmap 专属滚轮：平移视口（上滚=行号减小，下滚=行号增大）。"""
        if self._ax_bmp is None:
            return
        N    = self.N
        step = N if event.key == 'control' else 1
        delta = -step if event.button == 'up' else step
        self._bmp_view_top = self._clamp_view_top(self._bmp_view_top + delta)
        self._update_bmp_view()
        self.cv_bmp.canvas.draw_idle()

    def _init_bitmap_display(self):
        """完整重建 bitmap 面板（仅在 reset / 参数变化时调用）。"""
        N = self.N
        M = self.M
        vt = int(self._bmp_view_top)

        fig = self.cv_bmp.fig
        fig.clear()
        ax = fig.add_subplot(111)
        self._ax_bmp = ax
        _style_ax(ax, fig)
        ax.grid(False)

        # 只渲染当前视口的 2N 行（aspect='equal' → 方形像素）
        data = self._get_visible_bmp()
        self._bmp_img = ax.imshow(
            data, origin='upper', cmap='Blues', aspect='equal',
            extent=[-0.5, N - 0.5, vt + 2 * N - 0.5, vt - 0.5],
            vmin=0, vmax=1, alpha=0.92, interpolation='nearest', zorder=1)

        # 列分隔线（固定 N+1 条竖线，覆盖整个数据高度范围）
        for c in range(N + 1):
            ax.axvline(c - 0.5, color='#94a3b8', lw=0.6, alpha=0.7, zorder=2)

        # 行分隔线：2N+1 条 Line2D，位于视口内每个 bit 的上下边界（y = row ± 0.5）
        # 滚动时调用 _update_hlines() 重新定位，不重建对象
        self._hlines = []
        vt = int(self._bmp_view_top)
        xs = [-0.5, N - 0.5]
        for i in range(2 * N + 1):
            ry = vt + i - 0.5
            line, = ax.plot(xs, [ry, ry],
                            color='#94a3b8', lw=0.6, alpha=0.7, zorder=2)
            self._hlines.append(line)

        # bitmap 顶部边界（row 0 上沿，红线）
        ax.axhline(-0.5, color='#ff6644', lw=1.5, alpha=0.95, zorder=3)
        # bitmap 底部边界（row M-1 下沿，橙线）
        ax.axhline(M - 0.5, color='#f97316', lw=1.5, alpha=0.95, zorder=3)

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

        # x 轴固定；y 轴显示 2N 行（随视口滚动更新）
        ax.set_aspect('equal')
        ax.set_xlim(-0.5, N + 0.45)
        ax.set_ylim(*self._bmp_ylim(vt))

        # 列刻度
        col_step = max(1, N // 12)
        col_fs = max(9, 14 - N // 8)
        ax.set_xticks(range(0, N, col_step))
        ax.set_xticklabels([f'c{c+1}' for c in range(0, N, col_step)],
                           fontsize=col_fs, color=TICK_COL)

        # 行号刻度：初始显示视口内每一行（_update_bmp_view 会动态更新）
        tick_fs = max(6, 14 - N // 4)
        visible = [r for r in range(vt, vt + 2 * N) if 0 <= r < M]
        ax.set_yticks(visible)
        ax.set_yticklabels([str(r) for r in visible],
                           fontsize=tick_fs, color=TICK_COL)

        ax.set_xlabel('列', color=TICK_COL, fontsize=13)
        ax.set_ylabel('行  (滚轮↑↓)', color=TICK_COL, fontsize=13)
        ax.set_title(
            f'Bitmap  ({N}列 × {M}行)\n'
            f'视口=2N={2*N}行  滚轮平移  Ctrl+滚轮=×N',
            fontsize=12, color='#1e293b', pad=4)

        # 替换默认缩放滚轮为平移滚轮
        self.cv_bmp.set_scroll_handler(self._on_bmp_scroll)

        self.cv_bmp._home_lims.clear()
        fig.tight_layout(pad=0.8)
        self.cv_bmp.draw()

    def _draw_bitmap(self):
        """步进时更新 bitmap 视口内容 + 移动黄框（不重建 figure）。"""
        if self._win_patch is None or self._ax_bmp is None:
            self._init_bitmap_display()
            return

        y = self.y
        N = self.N

        # 自动跟随 + 更新 imshow 内容
        self._auto_follow()
        self._update_bmp_view()

        # 更新黄框
        self._win_patch.set_xy((-0.5, y - 0.5))
        self._win_patch.set_linestyle('--' if y < 0 else '-')
        self._win_text.set_position((N - 0.5 + 0.15, y + (N - 1) / 2.0))
        self._win_text.set_text(f'y={y}')
        self.cv_bmp.canvas.draw_idle()

    # ================================================================
    # 绘制打点区域（绿色中心点 + 顺序/叠加次数；大 N 时省略文字标签）
    # ================================================================
    def _draw_dots(self):
        N         = self.N
        dot_first = self.dot_first
        dot_count = self.dot_count

        fig = self.cv_dots.fig
        fig.clear()
        ax = fig.add_subplot(111)
        _style_ax(ax, fig)
        ax.grid(False)

        # ── 背景：用 imshow 一次性绘制 N×N 浅色格子（替代 N² 个 patch）
        bg = np.full((N, N, 3), [0.96, 0.97, 0.98], dtype=np.float32)
        ax.imshow(bg, origin='upper', aspect='equal',
                  extent=[-0.5, N - 0.5, N - 0.5, -0.5],
                  interpolation='nearest', zorder=1)

        # 格子边框（列/行分隔线）
        for i in range(N + 1):
            ax.axhline(i - 0.5, color='#cbd5e1', lw=0.6, zorder=2)
            ax.axvline(i - 0.5, color='#cbd5e1', lw=0.6, zorder=2)

        # ── 深浅绿色中心点：打点次数多→深绿，少→浅绿
        dot_current = self.dot_current
        dotted_mask = dot_first >= 0
        dot_ms = max(4, min(120, 800 // max(N, 1)))
        cmap_g = matplotlib.colormaps.get_cmap('Greens') \
            if hasattr(matplotlib.colormaps, 'get_cmap') \
            else matplotlib.cm.get_cmap('Greens')
        if dotted_mask.any():
            rs, cs = np.where(dotted_mask)
            counts = dot_count[rs, cs].astype(float)
            c_min, c_max = counts.min(), counts.max()
            # 归一化到 [0.3, 0.95]：浅绿→深绿
            if c_max > c_min:
                norm = (counts - c_min) / (c_max - c_min)
            else:
                norm = np.ones_like(counts)
            colors = cmap_g(0.30 + 0.65 * norm)   # shape (n, 4)
            ax.scatter(N - 1 - cs, rs, s=dot_ms, c=colors,
                       marker='o', linewidths=0, zorder=4)

            # ── 文字标签：仅 N ≤ 12 时显示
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

        # ── 红色高亮：本步新增打点位置（覆盖在绿点上方）
        if dot_current is not None and dot_current.any():
            rr, rc = np.where(dot_current)
            ax.scatter(N - 1 - rc, rr, s=dot_ms, color='#ef4444',
                       marker='o', linewidths=0, zorder=5)

        ax.set_xlim(-0.5, N - 0.5)
        ax.set_ylim(N - 0.5, -0.5)
        ax.set_aspect('equal')

        tick_step = max(1, N // 16)
        dot_tick_fs = max(8, 13 - N // 8)
        ax.set_xticks(range(0, N, tick_step))
        ax.set_xticklabels([f'c{c+1}' for c in range(0, N, tick_step)],
                           fontsize=dot_tick_fs, color=TICK_COL)
        ax.set_yticks(range(0, N, tick_step))
        ax.set_yticklabels([f'r{r}' for r in range(0, N, tick_step)],
                           fontsize=dot_tick_fs, color=TICK_COL)

        dotted = int(dotted_mask.sum())
        lbl_hint = '数字=首次步骤  ×n=叠加次数' if N <= 12 else '(N>12时省略步骤标签，可缩放查看)'
        ax.set_title(
            f'打点区域  {N}×{N}    已打={dotted}/{N*N}\n{lbl_hint}',
            fontsize=13, color='#1e293b', pad=6)

        self.cv_dots._home_lims.clear()
        fig.tight_layout(pad=1.0)
        self.cv_dots.draw()


# ================================================================
# 参数面板
# ================================================================
class ParamPanel(QWidget):
    def __init__(self, on_apply):
        super().__init__()
        self.on_apply = on_apply
        self.setMinimumWidth(160)
        self.setMaximumWidth(270)
        self._build_ui()

    def _build_ui(self):
        vlay = QVBoxLayout(self)
        vlay.setContentsMargins(8, 10, 8, 10)
        vlay.setSpacing(8)

        title = QLabel('参 数 设 置')
        title.setFont(QFont('Microsoft YaHei', 16, QFont.Bold))
        title.setAlignment(Qt.AlignCenter)
        title.setStyleSheet('color:#1d4ed8; font-size:16pt;')
        vlay.addWidget(title)

        ver = QLabel(VERSION)
        ver.setAlignment(Qt.AlignCenter)
        ver.setStyleSheet('color:#475569; font-size:10pt;')
        vlay.addWidget(ver)

        sep = QFrame(); sep.setFrameShape(QFrame.HLine)
        sep.setStyleSheet('color:#444')
        vlay.addWidget(sep)

        def lbl(s):
            l = QLabel(s)
            l.setStyleSheet('color:#334155; font-size:13pt;')
            return l

        grp = QGroupBox('仿真参数')
        fl = QFormLayout(); fl.setSpacing(6)

        self.spin_NOR = QSpinBox()
        self.spin_NOR.setRange(2, 1650)
        self.spin_NOR.setValue(4)
        self.spin_NOR.setToolTip('DMD使用行数（2~1650）')
        fl.addRow(lbl('NOR (行数):'), self.spin_NOR)

        self.spin_m = QSpinBox()
        self.spin_m.setRange(1, 2000)
        self.spin_m.setValue(2)
        self.spin_m.setToolTip('步进个数（每步移动行数，1~2000）')
        fl.addRow(lbl('m (步进):'), self.spin_m)

        self.spin_N = QSpinBox()
        self.spin_N.setRange(2, 64)
        self.spin_N.setValue(3)
        self.spin_N.setToolTip('倾斜因子（窗口/bitmap宽=N列，2~64）')
        fl.addRow(lbl('N (倾斜):'), self.spin_N)

        self.spin_timer = QSpinBox()
        self.spin_timer.setRange(1, 3000)
        self.spin_timer.setValue(400)
        self.spin_timer.setSuffix(' ms')
        fl.addRow(lbl('间隔:'), self.spin_timer)

        grp.setLayout(fl)
        vlay.addWidget(grp)

        self.lbl_info = QLabel()
        self.lbl_info.setStyleSheet('color:#475569; font-size:11pt;')
        self.lbl_info.setWordWrap(True)
        vlay.addWidget(self.lbl_info)
        self._update_info()

        self.lbl_max_count = QLabel('最大打点次数：—')
        self.lbl_max_count.setStyleSheet(
            'color:#92400e; font-size:13pt; font-weight:bold;'
            'background:#fffbeb; border:1px solid #f59e0b;'
            'border-radius:4px; padding:4px 8px;')
        self.lbl_max_count.setAlignment(Qt.AlignCenter)
        vlay.addWidget(self.lbl_max_count)

        self.lbl_min_count = QLabel('最小打点次数：—')
        self.lbl_min_count.setStyleSheet(
            'color:#065f46; font-size:13pt; font-weight:bold;'
            'background:#f0fdf4; border:1px solid #6ee7b7;'
            'border-radius:4px; padding:4px 8px;')
        self.lbl_min_count.setAlignment(Qt.AlignCenter)
        vlay.addWidget(self.lbl_min_count)

        self.spin_NOR.valueChanged.connect(self._update_info)
        self.spin_m.valueChanged.connect(self._update_info)
        self.spin_N.valueChanged.connect(self._update_info)

        # 回车即生效
        self._enter_filter = EnterFilter(self.on_apply, self)
        for sp in (self.spin_NOR, self.spin_m, self.spin_N, self.spin_timer):
            sp.installEventFilter(self._enter_filter)

        btn = QPushButton('✔  应用 / 重置仿真')
        btn.setMinimumHeight(38)
        btn.setStyleSheet(
            'QPushButton{background:#1d4ed8;color:#ffffff;border-radius:4px;'
            'font-weight:bold;font-size:13pt;border:1px solid #3b82f6;}'
            'QPushButton:hover{background:#2563eb;}')
        btn.clicked.connect(self.on_apply)
        vlay.addWidget(btn)

        sep2 = QFrame(); sep2.setFrameShape(QFrame.HLine)
        sep2.setStyleSheet('color:#333')
        vlay.addWidget(sep2)

        desc = QLabel(
            'Bitmap规则：\n'
            '  列数=N，行数M=2+(NOR-1)×N+⌊(NOR-2)/N⌋\n'
            '  周期=N²+1\n'
            '  第N列首高亮row=0\n'
            '  第n列首高亮row=1+N×n\n\n'
            '打点窗口：N×N，自上而下\n'
            '起始：右下角对齐row 0高亮\n'
            '（y起始=-(N-1)）'
        )
        desc.setStyleSheet('color:#475569; font-size:10pt;')
        desc.setWordWrap(True)
        vlay.addWidget(desc)

        vlay.addStretch()

    def _update_info(self):
        NOR = self.spin_NOR.value()
        m   = self.spin_m.value()
        N   = self.spin_N.value()
        M      = compute_M(NOR, N)
        period = N * N + 1
        y_start = -(N - 1)
        max_y   = M - N
        total   = max(0, (max_y - y_start) // m) + 1
        self.lbl_info.setText(
            f'M = {M} 行\n'
            f'周期 = N²+1 = {period}\n'
            f'打点窗口 = {N}×{N}\n'
            f'y起始 = {y_start}\n'
            f'总步数 ≈ {total}')

    def update_max_count(self, n: int):
        self.lbl_max_count.setText(f'最大打点次数：{n}')

    def update_min_count(self, n: int):
        text = f'最小打点次数：{n}' if n > 0 else '最小打点次数：—'
        self.lbl_min_count.setText(text)

    def get_params(self):
        return (self.spin_NOR.value(), self.spin_m.value(),
                self.spin_N.value(), self.spin_timer.value())


# ================================================================
# 主窗口
# ================================================================
class MainWindow(QMainWindow):
    def __init__(self):
        super().__init__()
        self.setWindowTitle(f'打点仿真软件  {VERSION}')
        self.resize(1200, 820)
        self.setStyleSheet("""
            QMainWindow, QWidget   { background:#f8fafc; color:#1e293b; }
            QGroupBox              { border:1px solid #94a3b8; border-radius:5px;
                                     margin-top:8px; padding-top:6px;
                                     font-weight:bold; color:#1d4ed8; font-size:13pt; }
            QGroupBox::title       { subcontrol-origin:margin; left:8px; }
            QLabel                 { color:#334155; font-size:13pt; }
            QSpinBox               { background:#ffffff; color:#1e293b;
                                     border:1px solid #94a3b8; border-radius:3px;
                                     padding:2px 4px; font-size:13pt; }
            QSpinBox:focus         { border:1px solid #3b82f6; }
            QPushButton            { background:#e2e8f0; color:#1d4ed8;
                                     border:1px solid #94a3b8; border-radius:4px;
                                     padding:4px 10px; font-size:13pt; }
            QPushButton:hover      { background:#2563eb; color:#ffffff; }
            QPushButton:pressed    { background:#1d4ed8; color:#ffffff; }
            QSplitter::handle      { background:#e2e8f0; width:3px; }
        """)
        self._build_ui()

    def _build_ui(self):
        central = QWidget()
        self.setCentralWidget(central)
        root = QHBoxLayout(central)
        root.setContentsMargins(4, 4, 4, 4)
        root.setSpacing(0)

        self.param_panel = ParamPanel(self._on_apply)
        self.sim_view    = SimView(self.param_panel.get_params,
                                   self.param_panel.update_max_count,
                                   self.param_panel.update_min_count)

        splitter = QSplitter(Qt.Horizontal)
        splitter.addWidget(self.sim_view)
        splitter.addWidget(self.param_panel)
        splitter.setSizes([960, 240])
        splitter.setHandleWidth(4)
        root.addWidget(splitter)

    def _on_apply(self):
        self.sim_view.reset()


# ================================================================
# 入口
# ================================================================
if __name__ == '__main__':
    app = QApplication(sys.argv)
    app.setStyle('Fusion')
    win = MainWindow()
    win.show()
    sys.exit(app.exec_())
