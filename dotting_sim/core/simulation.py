"""
核心仿真计算函数（按需计算，无需预建完整 bitmap）

Bitmap 规则：
  - N 列，M 行
  - 周期 = N² + 1
  - 第 N 列（0-indexed col = N-1）首高亮行 = 0
  - 第 n 列（0-indexed col = n-1，n < N）首高亮行 = 1 + N×n
"""

import math
import numpy as np


def compute_M(NOR: int, N: int) -> int:
    """根据 NOR 和 N 计算 bitmap 总行数 M。"""
    return 2 + (NOR - 1) * N + math.floor((NOR - 2) / N)


def bmp_value(row: int, col: int, N: int) -> int:
    """
    按需计算 bitmap 某格值（0 或 1），col 为 0-indexed。
    不依赖预建数组，支持任意行查询。
    """
    if row < 0:
        return 0
    n = col + 1          # 转为 1-indexed
    period = N * N + 1
    first = 0 if n == N else (1 + N * n)
    if row < first:
        return 0
    return 1 if (row - first) % period == 0 else 0


def read_window(y: int, N: int, M: int) -> np.ndarray:
    """
    读取窗口 [y, y+N) 对应的 N×N bitmap 片段。
    越界行（< 0 或 >= M）视为全 0。
    """
    w = np.zeros((N, N), dtype=np.int32)
    for r in range(N):
        br = y + r
        if 0 <= br < M:
            for c in range(N):
                w[r, c] = bmp_value(br, c, N)
    return w
