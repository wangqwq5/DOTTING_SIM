"""
全局常量与样式辅助函数
"""

VERSION = 'v1.2'

# ── 颜色常量 ────────────────────────────────────────────────────────
BG_DARK  = '#f8fafc'   # 浅灰背景（slate-50）
BG_PANEL = '#f1f5f9'   # 面板背景（slate-100）
TICK_COL = '#334155'   # 刻度文字颜色（slate-700）


def style_ax(ax, fig) -> None:
    """为 matplotlib axes 应用统一主题。"""
    fig.patch.set_facecolor(BG_DARK)
    ax.set_facecolor(BG_PANEL)
    ax.tick_params(colors=TICK_COL, labelsize=10)
    for spine in ax.spines.values():
        spine.set_edgecolor('#94a3b8')
