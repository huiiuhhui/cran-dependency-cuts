import json, matplotlib; matplotlib.use('Agg'); import matplotlib.pyplot as plt
plt.rcParams['font.sans-serif'] = ['Microsoft YaHei']; plt.rcParams['axes.unicode_minus'] = False
d = json.load(open('results.json', encoding='utf-8'))
fig, axs = plt.subplots(1, 2, figsize=(11, 4.2), sharey=True)
for ax, t, title in zip(axs, ('main', 'side'), ('主图（含 LinkingTo，安装/编译口径）', '副图（Depends+Imports，运行口径）')):
    b = d[t]['reachable_pairs']; k = range(1, 21)
    ax.plot(k, [100*e['cum_loss']/b for e in d[t]['greedy']], 'o-', label='逐步选择')
    ax.plot(k, [100*x/b for x in d[t]['single_rank_cum']], 's--', label='按单边影响排名')
    ax.axhline(100*d[t]['random_cum_K']['max']/b, color='gray', ls=':', label='随机 20 条（100 次最大值）')
    ax.set_title(title, fontsize=10); ax.set_xlabel('断开的连接数'); ax.grid(alpha=.3)
axs[0].set_ylabel('可达包对减少（%）'); axs[0].legend(fontsize=9)
fig.tight_layout(); fig.savefig('cut_curves.png', dpi=150)
