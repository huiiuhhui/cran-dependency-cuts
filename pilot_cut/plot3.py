"""λ 对比图与机制示意图。"""
import json, math, matplotlib; matplotlib.use('Agg'); import matplotlib.pyplot as plt
from matplotlib.patches import Circle, FancyArrowPatch
plt.rcParams['font.sans-serif'] = ['Microsoft YaHei']; plt.rcParams['axes.unicode_minus'] = False
d = json.load(open('mincut.json', encoding='utf-8'))
hb, br = d['hubs'], d['bridges'][:10]
fig, axs = plt.subplots(1, 2, figsize=(13, 4.6), gridspec_kw={'width_ratios': [3, 2]})
ax = axs[0]
lab = [h['target'] for h in hb] + [b['edge'] for b in br]
val = [100*h['share_lambda1'] for h in hb] + [100*b['share_lambda1'] for b in br]
ax.bar(range(len(lab)), val, color=['#c66']*len(hb) + ['#36a']*len(br))
ax.set_xticks(range(len(lab))); ax.set_xticklabels(lab, rotation=60, ha='right', fontsize=8)
ax.set_ylabel('切 1 条连接即可隔开的依赖者占比（%）'); ax.set_ylim(0, 118); ax.grid(axis='y', alpha=.3)
ax.text(4.5, 108, '基础包（红）：λ 中位数 1—3', ha='center', fontsize=9, color='#a33')
ax.text(14.5, 108, '逐步选择的桥（蓝）：λ 中位数 1', ha='center', fontsize=9, color='#235')
ax.set_title('每个依赖者要切几条？（λ=1 的占比，每个目标抽 300 个依赖者）', fontsize=10)
ax = axs[1]
ax.bar(range(len(hb)), [h['best_single_in_edge_loss'] for h in hb], color='#c66', label='基础包：最有效的一条入边')
ax.axhline(17326, color='#36a', ls='--'); ax.text(0, 16200, 'ggplot2→scales 单条 17326', color='#235', fontsize=9)
ax.set_xticks(range(len(hb))); ax.set_xticklabels([h['target'] for h in hb], rotation=60, ha='right', fontsize=8)
ax.set_ylabel('单条连接减少的可达包对'); ax.set_title('切点分散：基础包单条入边最多挡住多少', fontsize=10); ax.legend(fontsize=8, loc='center right')
fig.tight_layout(); fig.savefig('lambda.png', dpi=150)

# 机制示意
R0 = .3
fig, axs = plt.subplots(1, 2, figsize=(12, 4.6))
def node(ax, x, y, t, c='#ddd'):
    ax.add_patch(Circle((x, y), R0, color=c, zorder=2)); ax.text(x, y, t, ha='center', va='center', fontsize=8, zorder=3)
def arrow(ax, a, b, c='#888', lw=1):
    dx, dy = b[0]-a[0], b[1]-a[1]; L = math.hypot(dx, dy); ux, uy = dx/L, dy/L
    ax.add_patch(FancyArrowPatch((a[0]+ux*R0, a[1]+uy*R0), (b[0]-ux*R0, b[1]-uy*R0), arrowstyle='-|>', mutation_scale=10, color=c, lw=lw, zorder=1))
ax = axs[0]; ax.set_title('桥：依赖者共用一个切点', fontsize=11)
for x in range(7): node(ax, x, 3, 'X'); arrow(ax, (x, 3), (3, 1.6))
node(ax, 3, 1.6, 'A', '#9bd'); node(ax, 3, 0.1, 'B', '#9bd'); arrow(ax, (3, 1.6), (3, 0.1), '#c33', 2.5)
ax.text(3.5, 0.85, '切这一条：\n所有 X 都与 B 隔开', color='#c33', fontsize=9, va='center')
ax = axs[1]; ax.set_title('基础包：每个依赖者 1—3 条路，切点各不相同', fontsize=11)
mids = [(x, 1.6) for x in (0, 1.5, 3, 4.5, 6)]
for m in mids: node(ax, *m, 'M', '#eee'); arrow(ax, m, (3, 0.1))
node(ax, 3, 0.1, 'rlang', '#f99')
for i in range(7):
    node(ax, i, 3, 'X')
    for j in sorted({min(int(i / 1.5), 4), min(int(i / 1.5) + 1, 4)}): arrow(ax, (i, 3), mids[j])
ax.text(6.6, 0.6, '切任何一条\nM→rlang，\n多数 X 还有\n别的路', color='#a33', fontsize=9, va='center')
for a in axs: a.set_xlim(-.6, 8.2); a.set_ylim(-.4, 3.5); a.set_aspect('equal'); a.axis('off')
fig.text(.5, .02, '示意图，不是真实子图。箭头 A→B 表示 A 依赖 B。', ha='center', fontsize=8, color='#666')
fig.tight_layout(); fig.savefig('mechanism.png', dpi=150)
