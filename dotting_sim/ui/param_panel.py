"""
参数面板

EnterFilter  – 让 QSpinBox 的回车键触发回调
ParamPanel   – 右侧参数设置区：NOR / m / N / 定时间隔，以及状态展示
"""

from PyQt5.QtWidgets import (
    QWidget, QVBoxLayout, QFormLayout, QGroupBox,
    QLabel, QSpinBox, QPushButton, QFrame,
)
from PyQt5.QtCore import Qt, QObject, QEvent
from PyQt5.QtGui import QFont

from ..constants import VERSION
from ..core import compute_M


class EnterFilter(QObject):
    """事件过滤器：捕获 QSpinBox 的回车键并执行回调。"""

    def __init__(self, callback, parent=None):
        super().__init__(parent)
        self._cb = callback

    def eventFilter(self, obj, event):
        if event.type() == QEvent.KeyPress:
            if event.key() in (Qt.Key_Return, Qt.Key_Enter):
                self._cb()
                return True
        return False


class ParamPanel(QWidget):
    """右侧参数设置面板。"""

    def __init__(self, on_apply):
        super().__init__()
        self.on_apply = on_apply
        self.setMinimumWidth(160)
        self.setMaximumWidth(270)
        self._build_ui()

    # ── 公开接口 ─────────────────────────────────────────────────────

    def get_params(self):
        """返回 (NOR, m, N, timer_ms)。"""
        return (
            self.spin_NOR.value(),
            self.spin_m.value(),
            self.spin_N.value(),
            self.spin_timer.value(),
        )

    def update_max_count(self, n: int):
        self.lbl_max_count.setText(f'最大打点次数：{n}')

    def update_min_count(self, n: int):
        text = f'最小打点次数：{n}' if n > 0 else '最小打点次数：—'
        self.lbl_min_count.setText(text)

    # ── 内部构建 ─────────────────────────────────────────────────────

    def _build_ui(self):
        vlay = QVBoxLayout(self)
        vlay.setContentsMargins(8, 10, 8, 10)
        vlay.setSpacing(8)

        # 标题
        title = QLabel('参 数 设 置')
        title.setFont(QFont('Microsoft YaHei', 16, QFont.Bold))
        title.setAlignment(Qt.AlignCenter)
        title.setStyleSheet('color:#1d4ed8; font-size:16pt;')
        vlay.addWidget(title)

        ver = QLabel(VERSION)
        ver.setAlignment(Qt.AlignCenter)
        ver.setStyleSheet('color:#475569; font-size:10pt;')
        vlay.addWidget(ver)

        sep = QFrame()
        sep.setFrameShape(QFrame.HLine)
        sep.setStyleSheet('color:#444')
        vlay.addWidget(sep)

        # 参数输入组
        grp = QGroupBox('仿真参数')
        fl = QFormLayout()
        fl.setSpacing(6)

        self.spin_NOR = QSpinBox()
        self.spin_NOR.setRange(2, 1650)
        self.spin_NOR.setValue(4)
        self.spin_NOR.setToolTip('DMD使用行数（2~1650）')
        fl.addRow(self._lbl('NOR (行数):'), self.spin_NOR)

        self.spin_m = QSpinBox()
        self.spin_m.setRange(1, 2000)
        self.spin_m.setValue(2)
        self.spin_m.setToolTip('步进个数（每步移动行数，1~2000）')
        fl.addRow(self._lbl('m (步进):'), self.spin_m)

        self.spin_N = QSpinBox()
        self.spin_N.setRange(2, 64)
        self.spin_N.setValue(3)
        self.spin_N.setToolTip('倾斜因子（窗口/bitmap宽=N列，2~64）')
        fl.addRow(self._lbl('N (倾斜):'), self.spin_N)

        self.spin_timer = QSpinBox()
        self.spin_timer.setRange(1, 3000)
        self.spin_timer.setValue(400)
        self.spin_timer.setSuffix(' ms')
        fl.addRow(self._lbl('间隔:'), self.spin_timer)

        grp.setLayout(fl)
        vlay.addWidget(grp)

        # 动态信息
        self.lbl_info = QLabel()
        self.lbl_info.setStyleSheet('color:#475569; font-size:11pt;')
        self.lbl_info.setWordWrap(True)
        vlay.addWidget(self.lbl_info)
        self._update_info()

        # 最大 / 最小打点次数徽章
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

        # 参数变化时更新信息
        self.spin_NOR.valueChanged.connect(self._update_info)
        self.spin_m.valueChanged.connect(self._update_info)
        self.spin_N.valueChanged.connect(self._update_info)

        # 回车即生效
        self._enter_filter = EnterFilter(self.on_apply, self)
        for sp in (self.spin_NOR, self.spin_m, self.spin_N, self.spin_timer):
            sp.installEventFilter(self._enter_filter)

        # 应用按钮
        btn = QPushButton('✔  应用 / 重置仿真')
        btn.setMinimumHeight(38)
        btn.setStyleSheet(
            'QPushButton{background:#1d4ed8;color:#ffffff;border-radius:4px;'
            'font-weight:bold;font-size:13pt;border:1px solid #3b82f6;}'
            'QPushButton:hover{background:#2563eb;}')
        btn.clicked.connect(self.on_apply)
        vlay.addWidget(btn)

        sep2 = QFrame()
        sep2.setFrameShape(QFrame.HLine)
        sep2.setStyleSheet('color:#333')
        vlay.addWidget(sep2)

        # 规则说明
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

    @staticmethod
    def _lbl(text: str) -> QLabel:
        lbl = QLabel(text)
        lbl.setStyleSheet('color:#334155; font-size:13pt;')
        return lbl

    def _update_info(self):
        NOR = self.spin_NOR.value()
        m   = self.spin_m.value()
        N   = self.spin_N.value()
        M       = compute_M(NOR, N)
        period  = N * N + 1
        y_start = -(N - 1)
        max_y   = M - N
        total   = max(0, (max_y - y_start) // m) + 1
        self.lbl_info.setText(
            f'M = {M} 行\n'
            f'周期 = N²+1 = {period}\n'
            f'打点窗口 = {N}×{N}\n'
            f'y起始 = {y_start}\n'
            f'总步数 ≈ {total}')
