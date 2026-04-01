"""
打点仿真软件 (Dotting Simulation)  v1.2
入口：启动 PyQt5 应用并显示主窗口。
"""

import sys
import matplotlib
matplotlib.rcParams['font.sans-serif'] = ['Microsoft YaHei', 'SimHei', 'Arial Unicode MS', 'Arial']
matplotlib.rcParams['axes.unicode_minus'] = False
matplotlib.use('Qt5Agg')

from PyQt5.QtWidgets import QApplication

from dotting_sim.ui.main_window import MainWindow


def main():
    app = QApplication(sys.argv)
    app.setStyle('Fusion')
    win = MainWindow()
    win.show()
    sys.exit(app.exec_())


if __name__ == '__main__':
    main()
