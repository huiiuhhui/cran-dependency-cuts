# CRAN 包依赖网络的切边实验

复杂系统分析期末项目（个人负责部分）。问题：一个 R 包出问题会沿依赖链波及其他包，这些波及关系是否集中在少数依赖连接上？这些连接在哪里？

报告草稿：[report/报告.md](report/报告.md)

## 主要结果

- 逐步选择的 20 条连接（0.017%）切断 20.2% 的可达包对，随机 20 条最多 0.1%。
- 关键连接在中层（ggplot2→scales、car→pbkrtest），不在 rlang 等基础包上；边介数能近似找到（17.5%），按目标包热度选几乎无效。
- 基础包难挡是因为切点分散（依赖者 λ 中位数 1—3，但各自切点不同），桥的依赖者共用一个切点。
- 保护包与设卡孰先取决于代价比（1 倍 31.7%，以保护包为主；≥3 倍几乎只设卡）。
- 对依赖类型口径稳健；2021、2023、2026 年集中程度 30.3%、24.7%、20.2%。

## 目录

| 路径 | 内容 |
|---|---|
| `PACKAGES.gz`、`source_manifest.json` | CRAN 源包索引（2026-10-26）与来源、哈希 |
| `phase1_*.py`、`nodes.csv`、`*_edges.csv` | 第一阶段：建网与审计；`cran_required_edges.csv` 为主图，`cran_load_namespace_edges.csv` 为副图 |
| `phase2/`、`phase3_b/`、`phase4_b/` | 探索与依赖类型口径实验（报告 5.6 节与附录） |
| `pilot_cut/` | 切边主线：`cutlib.py`（增量可达计算）、`run.py`、`topo.py`、`mincut.py`、`mixed.py`、`snapshot.py`、作图脚本与结果 |
| `报告提纲_切边主线.txt`、`pilot_cut/试算说明.txt` | 提纲与各轮实验记录 |

## 复现

需要 Python 3 与 networkx、matplotlib。

```bash
python phase1_build.py
python phase1_audit.py
cd pilot_cut
python run.py
python topo.py
python mincut.py
python mixed.py 1 20      # 代价 1—6 各运行一次
python snapshot.py 2021-11-01
python snapshot.py 2023-11-01
python plot.py && python plot2.py && python plot3.py
```

`check.py`、`check_mask.py` 用 networkx 核对增量算法。

## 范围

静态声明图：版本约束未求解，不等于实际安装；只含 CRAN 内部依赖；断开连接是度量手段，不是删依赖建议。历史快照来自 Posit Package Manager 的 CRAN 镜像。
