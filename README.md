# CRAN 包依赖网络：切边实验

复杂系统分析期末项目的小组仓库。目前只有切边实验这一部分；组员的部分加进来的方法见下文"组员怎样参与"。

切边实验问的是：一个 R 包出问题，会沿依赖链波及直接和间接依赖它的包，这些波及关系是否集中在少数依赖连接上？这些连接在哪里？

完整说明（做了什么、结果、方法、限制、复现）：[docs/切边实验说明.md](docs/切边实验说明.md)

## 主要结果

- 网络：CRAN 2026-10-26 的源包索引，25529 个包，119772 条依赖（A→B 表示 A 依赖 B）。
- 逐步选择的 20 条连接（0.017%）切断 20.2% 的可达包对，随机 20 条最多 0.1%。
- 关键连接在中层（ggplot2→scales、car→pbkrtest），不在 rlang 等基础包上；边介数能近似找到（17.5%），按目标包热度选几乎无效。
- 基础包难挡是因为切点分散（依赖者 λ 中位数 1—3，但各自的切点不同），桥的依赖者共用一个切点。
- 保护包与设卡孰先取决于代价比（1 倍时以保护包为主，31.7%；3 倍以上几乎只设卡）。
- 对依赖类型口径稳健；2021、2023、2026 年集中程度分别为 30.3%、24.7%、20.2%。

## 文件地图

| 路径 | 内容 |
|---|---|
| `PACKAGES.gz`、`source_manifest.json` | CRAN 源包索引（2026-10-26）与来源、哈希 |
| `nodes.csv` | 包信息表（版本、是否需要编译、许可证） |
| `cran_required_edges.csv` | **主图边表**：source 依赖 target（Depends + Imports + LinkingTo） |
| `cran_load_namespace_edges.csv` | 副图边表（Depends + Imports） |
| `typed_edges.csv`、`declared_edges.csv` | 按依赖类型拆开的边，含版本约束；含 Suggests、Enhances |
| `required_boundary_edges.csv` | 指向 CRAN 以外的包的依赖（不在主图内） |
| `phase1_*.py` | 建网与审计；`20261026_第一阶段_建网口径与数据核查.md` 为建网口径说明 |
| `phase2/`、`phase3_b/`、`phase4_b/` | 早期探索与依赖类型口径实验 |
| `pilot_cut/` | 切边实验：`cutlib.py`（增量可达计算）、各实验脚本、结果 JSON、图 |
| `pilot_cut/snapshots/` | 2021-11-01、2023-11-01 历史快照（索引与结果） |
| `pilot_cut/试算说明.txt` | 各轮实验的过程记录 |
| `docs/` | 说明文档 |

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

## 组员怎样参与

想直接用这张网络：读 `nodes.csv` 和 `cran_required_edges.csv` 就够了。Python 示例：

```python
import csv, networkx as nx
G = nx.DiGraph()
G.add_edges_from((r['source'], r['target']) for r in csv.DictReader(open('cran_required_edges.csv', encoding='utf-8')))
```

历史快照的原始索引在 `pilot_cut/snapshots/日期/PACKAGES.gz`，建图方法见 `pilot_cut/snapshot.py`。

提交自己的工作：

1. 接受仓库邀请后克隆：`git clone https://github.com/huiiuhhui/cran-dependency-cuts.git`
2. 在根目录新建自己的文件夹（如 `community/`、`evolution/`），代码、结果、图、说明都放在里面，另写一个 `README.md`，说明问题、做法、结果和复现方法。
3. 不修改别人文件夹里的文件和根目录的数据文件；需要改的，先在群里说。
4. 提交前先 `git pull`，再 `git add 你的文件夹`、`git commit -m "简短说明"`、`git push`。各人只改自己的文件夹，一般不会冲突。
5. 大文件（超过 50 MB）不要提交，写明怎样重新生成。

## 给 AI 的说明

如果你是帮组员工作的 AI，先读本文件，再读 `docs/切边实验说明.md`。需要注意：

- 边的方向是 A→B 表示 A 依赖 B；"可达包对 (X, T)"表示 X 直接或间接依赖 T。
- 主图是静态声明图：版本约束未求解，不等于实际安装；只含 CRAN 内部依赖；无有向环。
- 第一阶段的数据文件是冻结的，不要重新下载覆盖；需要别的口径就另建文件。
- `pilot_cut/` 的结果是切边实验的正式数值，引用时以 JSON 为准，不要自己重算一套口径不同的数值后混用。

## 范围

断开连接是度量手段，不是删依赖建议；可达不等于故障一定传播。历史快照来自 Posit Package Manager 的 CRAN 镜像，不是 CRAN 官方存档。
