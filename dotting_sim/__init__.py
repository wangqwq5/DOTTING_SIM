"""
dotting_sim – 打点仿真软件包

子模块：
  constants   – 全局常量与样式辅助
  core        – 核心仿真计算（compute_M, bmp_value, read_window）
  ui          – Qt/Matplotlib 界面组件
"""

from .constants import VERSION

__version__ = VERSION
__all__ = ['VERSION']
