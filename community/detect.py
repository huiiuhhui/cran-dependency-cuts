#!/usr/bin/env python
# -*- coding: utf-8 -*-
"""在 CRAN 依赖网络上做社区检测（Louvain），并评估划分的稳定性。

输入：仓库根目录的 cran_required_edges.csv（主图，A->B 表示 A 依赖 B）
输出：community/communities.csv、community/detect.json
"""

import argparse
import csv
import json
import os
import sys
import time
from collections import Counter

import networkx as nx

try:
    sys.stdout.reconfigure(encoding="utf-8")
except Exception:
    pass

HERE = os.path.dirname(os.path.abspath(__file__))
ROOT = os.path.dirname(HERE)


def load_main_graph():
    path = os.path.join(ROOT, "cran_required_edges.csv")
    graph = nx.DiGraph()
    with open(path, newline="", encoding="utf-8") as handle:
        for row in csv.DictReader(handle):
            graph.add_edge(row["source"], row["target"])
    return graph


def louvain_partition(graph, seed, resolution):
    parts = nx.community.louvain_communities(
        graph, seed=seed, resolution=resolution
    )
    labels = {}
    for index, block in enumerate(parts):
        for node in block:
            labels[node] = index
    return labels, parts


def adjusted_rand(labels_a, labels_b):
    """两套划分的调整兰德指数（手写，避免额外依赖）。"""
    nodes = list(set(labels_a) & set(labels_b))
    n = len(nodes)
    if n < 2:
        return 1.0
    count_a = Counter(labels_a[x] for x in nodes)
    count_b = Counter(labels_b[x] for x in nodes)
    count_ab = Counter((labels_a[x], labels_b[x]) for x in nodes)

    def pair(x):
        return x * (x - 1) / 2.0

    sum_ab = sum(pair(v) for v in count_ab.values())
    sum_a = sum(pair(v) for v in count_a.values())
    sum_b = sum(pair(v) for v in count_b.values())
    total = pair(n)
    expected = sum_a * sum_b / total if total else 0.0
    maximum = 0.5 * (sum_a + sum_b)
    if maximum == expected:
        return 1.0
    return (sum_ab - expected) / (maximum - expected)


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument("--seed", type=int, default=20261129)
    parser.add_argument("--resolution", type=float, default=1.0)
    parser.add_argument("--stability", type=int, default=3,
                        help="额外跑几个随机种子评估稳定性")
    args = parser.parse_args()

    started = time.time()
    graph = load_main_graph()
    undirected = graph.to_undirected()
    print("节点 %d，有向边 %d，无向边 %d" % (
        graph.number_of_nodes(), graph.number_of_edges(),
        undirected.number_of_edges()))

    labels, parts = louvain_partition(undirected, args.seed, args.resolution)
    print("Louvain 主划分：%d 个社区，用时 %.1fs" % (
        len(parts), time.time() - started))

    # 稳定性：不同随机种子下的划分与主划分的一致性
    ari_values = []
    stability_runs = []
    for offset in range(1, args.stability + 1):
        other_seed = args.seed + offset
        other_labels, other_parts = louvain_partition(
            undirected, other_seed, args.resolution)
        value = adjusted_rand(labels, other_labels)
        ari_values.append(value)
        stability_runs.append({
            "seed": other_seed,
            "n_communities": len(other_parts),
            "ari_vs_main": round(value, 4),
        })
        print("  seed=%d：%d 个社区，ARI=%.4f" % (
            other_seed, len(other_parts), value))

    # 社区大小与代表包（该社区中全图无向度数最大的包，同度时按包名排序）
    size_by_label = Counter(labels.values())
    hub_by_label = {}
    for node, label in labels.items():
        degree = undirected.degree(node)
        if (label not in hub_by_label
                or degree > hub_by_label[label][1]
                or (degree == hub_by_label[label][1] and node < hub_by_label[label][0])):
            hub_by_label[label] = (node, degree)

    ordered = sorted(size_by_label.items(), key=lambda kv: (-kv[1], kv[0]))
    renumber = {old: new for new, (old, _) in enumerate(ordered)}
    old_by_new = {new: old for old, new in renumber.items()}
    relabeled = {node: renumber[label] for node, label in labels.items()}

    rows = []
    for node in sorted(relabeled, key=lambda n: (relabeled[n], -undirected.degree(n), n)):
        label = relabeled[node]
        old_label = old_by_new[label]
        hub, hub_degree = hub_by_label[old_label]
        rows.append({
            "package": node,
            "community": label,
            "community_size": size_by_label[old_label],
            "community_hub": hub,
            "community_hub_degree": hub_degree,
            "degree_undirected": undirected.degree(node),
        })

    with open(os.path.join(HERE, "communities.csv"), "w", newline="",
              encoding="utf-8") as handle:
        writer = csv.DictWriter(handle, fieldnames=list(rows[0].keys()))
        writer.writeheader()
        writer.writerows(rows)

    modularity = nx.community.modularity(undirected, parts, resolution=args.resolution)
    largest_label = ordered[0][0]
    largest_size = ordered[0][1]

    summary = {
        "graph_scope": "主图（Depends + Imports + LinkingTo）的无向投影",
        "resolution": args.resolution,
        "seed": args.seed,
        "n_nodes": graph.number_of_nodes(),
        "n_directed_edges": graph.number_of_edges(),
        "n_undirected_edges": undirected.number_of_edges(),
        "n_communities": len(parts),
        "modularity": round(modularity, 4),
        "largest_community_size": largest_size,
        "largest_community_share": round(largest_size / graph.number_of_nodes(), 4),
        "largest_community_hub": hub_by_label[largest_label][0],
        "sizes_top20": [
            {"community": renumber[label],
             "size": size,
             "hub": hub_by_label[label][0],
             "hub_degree": hub_by_label[label][1]}
            for label, size in ordered[:20]
        ],
        "stability": {
            "n_extra_seeds": args.stability,
            "ari_mean": round(sum(ari_values) / len(ari_values), 4) if ari_values else None,
            "ari_min": round(min(ari_values), 4) if ari_values else None,
            "runs": stability_runs,
        },
        "runtime_seconds": round(time.time() - started, 1),
    }
    with open(os.path.join(HERE, "detect.json"), "w", encoding="utf-8") as handle:
        json.dump(summary, handle, ensure_ascii=False, indent=2)

    print("社区数 %d，模块度 %.4f，最大社区 %d 个包（%.1f%%，代表包 %s）" % (
        summary["n_communities"], summary["modularity"], largest_size,
        100 * summary["largest_community_share"],
        summary["largest_community_hub"]))
    print("稳定性 ARI：均值 %.4f，最小 %.4f" % (
        summary["stability"]["ari_mean"] or 0,
        summary["stability"]["ari_min"] or 0))
    print("用时 %.1fs，已写 communities.csv 与 detect.json" % (time.time() - started))


if __name__ == "__main__":
    main()
