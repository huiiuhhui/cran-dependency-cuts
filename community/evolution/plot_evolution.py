"""画网络演化图：左 = 新包挂靠头部集中度 vs 随机基线；右 = 三年入度分布的头部占比。

用法（在仓库根目录）：
  python evolution/plot_evolution.py
输出 evolution/figures/evolution.png
"""
import json
from pathlib import Path

import matplotlib
matplotlib.use('Agg')
import matplotlib.pyplot as plt
from matplotlib import font_manager

ROOT = Path(__file__).resolve().parent
FIGDIR = ROOT / 'figures'
FIGDIR.mkdir(exist_ok=True)
d = json.load(open(ROOT / 'evolution_result.json', encoding='utf-8'))

# 中文字体：优先系统已有字体，找不到就退回默认（数字仍可读）
for fp in [
    r'C:\Windows\Fonts\msyh.ttc',
    r'C:\Windows\Fonts\simhei.ttf',
    '/System/Library/Fonts/PingFang.ttc',
    '/usr/share/fonts/opentype/noto/NotoSansCJK-Regular.ttc',
]:
    if Path(fp).exists():
        font_manager.fontManager.addfont(fp)
        plt.rcParams['font.family'] = font_manager.FontProperties(fname=fp).get_name()
        break
plt.rcParams['axes.unicode_minus'] = False

fig, (ax1, ax2) = plt.subplots(1, 2, figsize=(13.2, 5.0), dpi=170)

ev = d['evolution']
labels = [e['window'] for e in ev]
hit = [e['top10_hit_rate_pct'] for e in ev]
null = [e['permutation_null_mean_pct'] for e in ev]
x = range(len(labels))
w = 0.32
b1 = ax1.bar([i - w / 2 for i in x], hit, w, label='新包实际挂靠', color='#1E4FA8', edgecolor='white')
b2 = ax1.bar([i + w / 2 for i in x], null, w, label='随机挂靠基线', color='#9AA7B8', edgecolor='white')
for bs in (b1, b2):
    for b in bs:
        ax1.annotate(f'{b.get_height():.1f}%', (b.get_x() + b.get_width() / 2, b.get_height()),
                     xytext=(0, 3), textcoords='offset points', ha='center', fontsize=10,
                     color='#1A2230')
ax1.set_xticks(list(x))
ax1.set_xticklabels(labels, fontsize=11)
ax1.set_ylabel('连向早快照头部 10% 包的比例', fontsize=11)
ax1.set_ylim(0, 108)
ax1.set_title('新包高度集中在少数 hub 上', fontsize=13, fontweight='bold', color='#0E3F8C')
ax1.legend(fontsize=10, loc='upper left')
ax1.grid(axis='y', alpha=0.25)
ax1.text(0.5, 0.06, '两次窗口置换检验 p < 0.001', transform=ax1.transAxes,
         ha='center', fontsize=10, color='#D9534F',
         bbox=dict(boxstyle='round,pad=0.3', fc='#FFF4F4', ec='#D9534F', alpha=0.9))

years = ['2021', '2023', '2026']
ov = d['overview']
top1 = [ov[y]['top1pct_share'] for y in years]
top10 = [ov[y]['top10pct_share'] for y in years]
x2 = range(len(years))
ax2.plot(x2, top10, 'o-', color='#0E3F8C', lw=2.4, ms=8, label='头部 10% 包承载的依赖')
ax2.plot(x2, top1, 's--', color='#D9534F', lw=2.2, ms=7, label='头部 1% 包承载的依赖')
for i, v in enumerate(top10):
    ax2.annotate(f'{v:.1f}%', (i, v), xytext=(0, 8), textcoords='offset points',
                 ha='center', fontsize=10, color='#0E3F8C')
for i, v in enumerate(top1):
    ax2.annotate(f'{v:.1f}%', (i, v), xytext=(0, -16), textcoords='offset points',
                 ha='center', fontsize=10, color='#D9534F')
ax2.set_xticks(list(x2))
ax2.set_xticklabels([y + ' 快照' for y in years], fontsize=11)
ax2.set_ylabel('占全部入度的比例 (%)', fontsize=11)
ax2.set_ylim(60, 102)
ax2.set_title('依赖长期高度倾斜，且逐年加剧', fontsize=13, fontweight='bold', color='#0E3F8C')
ax2.legend(fontsize=10, loc='lower right')
ax2.grid(alpha=0.25)

fig.suptitle('CRAN 依赖网络演化：新包挂靠与头部集中', fontsize=15, fontweight='bold', color='#0E3F8C')
fig.tight_layout(rect=[0, 0, 1, 0.94])
out = FIGDIR / 'evolution.png'
fig.savefig(out, bbox_inches='tight', facecolor='white')
print('saved', out, out.stat().st_size)
