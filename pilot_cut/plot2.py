"""第三轮图：拓扑指标对照、代价比扫描、时间快照。"""
import json, matplotlib; matplotlib.use('Agg'); import matplotlib.pyplot as plt
plt.rcParams['font.sans-serif'] = ['Microsoft YaHei']; plt.rcParams['axes.unicode_minus'] = False
r = json.load(open('results.json', encoding='utf-8'))['main']; t = json.load(open('topo.json', encoding='utf-8'))['methods']
fig, axs = plt.subplots(1, 3, figsize=(15, 4.4))
lab = [('逐步选择', 100*r['greedy'][-1]['cum_loss']/r['reachable_pairs']), ('单边影响排名', 100*r['single_rank_cum'][-1]/r['reachable_pairs']),
       ('边介数（精确）', t['edge_betweenness_exact']['pct']), ('上下游规模乘积', t['reach_product']['pct']),
       ('经过的路径数', t['path_count']['pct']), ('目标包依赖者数', t['target_all_dependents']['pct']),
       ('随机（100次最大）', 100*r['random_cum_K']['max']/r['reachable_pairs'])]
ax = axs[0]; ax.barh([a for a, _ in lab][::-1], [b for _, b in lab][::-1], color=['#999','#c66','#c66','#69c','#69c','#69c','#36a'])
for i, (_, b) in enumerate(lab[::-1]): ax.text(b+0.3, i, f'{b:.1f}%', va='center', fontsize=9)
ax.set_xlabel('前 20 条断开后可达包对减少（%）'); ax.set_title('一、按什么选连接', fontsize=11)
ax = axs[1]; cs = range(1, 7); m = [json.load(open(f'mixed_{c}.json', encoding='utf-8'))['steps'] for c in cs]
ax.plot(cs, [s[-1]['cum_pct'] for s in m], 'o-', label='减少比例（%）'); ax.set_xlabel('保护一个包的代价 ÷ 设一个卡的代价'); ax.set_ylabel('减少比例（%）')
ax2 = ax.twinx(); ax2.bar(cs, [sum(x['kind']=='node' for x in s) for s in m], alpha=.25, color='C1', label='选中的包数'); ax2.set_ylabel('选中保护的包数（预算 20）')
ax.set_title('二、保护包还是设卡（预算 20）', fontsize=11); ax.grid(alpha=.3)
ax = axs[2]; ys = ['2021-11-01', '2023-11-01']; sn = [json.load(open(f'snapshots/{y}/result.json', encoding='utf-8')) for y in ys]
pct = [s['greedy_pct'] for s in sn] + [100*r['greedy'][-1]['cum_loss']/r['reachable_pairs']]
ov = [len(s['overlap_with_2026_greedy']) for s in sn] + [20]
x = ['2021-11', '2023-11', '2026-10']; ax.bar(x, pct, color='#36a')
for i in range(3): ax.text(i, pct[i]+0.5, f'{pct[i]:.1f}%\n与今重合 {ov[i]}/20', ha='center', fontsize=9)
ax.set_ylim(0, 38); ax.set_ylabel('逐步选择 20 条的减少比例（%）'); ax.set_title('三、不同年份', fontsize=11)
fig.tight_layout(); fig.savefig('round3.png', dpi=150)
