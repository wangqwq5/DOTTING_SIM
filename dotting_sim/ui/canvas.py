"""
可复用的 Matplotlib 画布组件

MplCanvas          – FigureCanvas 的轻量包装
CanvasWithToolbar  – 带复位按钮、鼠标平移/缩放支持的容器 Widget
"""

from matplotlib.backends.backend_qt5agg import FigureCanvasQTAgg as FigureCanvas
from matplotlib.figure import Figure
from PyQt5.QtWidgets import QWidget, QVBoxLayout, QPushButton, QSizePolicy


class MplCanvas(FigureCanvas):
    """内嵌 matplotlib Figure 的 Qt Widget。"""

    def __init__(self, figsize=(5, 5), dpi=90):
        self.fig = Figure(figsize=figsize, dpi=dpi)
        self.fig.patch.set_facecolor('#f8fafc')
        super().__init__(self.fig)
        self.setSizePolicy(QSizePolicy.Expanding, QSizePolicy.Expanding)
        self.setMinimumSize(80, 80)


class CanvasWithToolbar(QWidget):
    """
    在 MplCanvas 上方添加「复位」按钮，并内置鼠标交互：
      - 左键拖动：平移
      - 滚轮：缩放（可由外部替换为平移）
      - 复位按钮：恢复初始视图
    """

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
        """替换滚轮事件处理函数（例如将缩放改为平移）。"""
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

    # ── 内部鼠标事件处理 ────────────────────────────────────────────

    def _on_scroll(self, event):
        ax = event.inaxes
        if ax is None or event.xdata is None:
            return
        factor = 0.82 if event.button == 'up' else 1.0 / 0.82
        xd, yd = event.xdata, event.ydata
        xl, xr = ax.get_xlim()
        yb, yt = ax.get_ylim()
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
        xl0, xr0 = self._press_lims[0]
        yb0, yt0 = self._press_lims[1]
        ax.set_xlim(xl0 - dx, xr0 - dx)
        ax.set_ylim(yb0 - dy, yt0 - dy)
        self.canvas.draw_idle()

    def _on_release(self, event):
        if event.button == 1:
            self._press_data = None
            self._press_lims = None

    def _reset_view(self):
        for ax, (xl, yl) in self._home_lims.items():
            ax.set_xlim(xl)
            ax.set_ylim(yl)
        self.canvas.draw_idle()
