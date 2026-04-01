"""
MainWindow – 顶层窗口

布局：SimView（左，80%）+ ParamPanel（右，20%），通过 QSplitter 分割。
"""

from PyQt5.QtWidgets import QMainWindow, QWidget, QHBoxLayout, QSplitter
from PyQt5.QtCore import Qt

from ..constants import VERSION
from .param_panel import ParamPanel
from .sim_view import SimView


class MainWindow(QMainWindow):
    """打点仿真软件主窗口。"""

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
        self.sim_view    = SimView(
            self.param_panel.get_params,
            self.param_panel.update_max_count,
            self.param_panel.update_min_count,
        )

        splitter = QSplitter(Qt.Horizontal)
        splitter.addWidget(self.sim_view)
        splitter.addWidget(self.param_panel)
        splitter.setSizes([960, 240])
        splitter.setHandleWidth(4)
        root.addWidget(splitter)

    def _on_apply(self):
        self.sim_view.reset()
