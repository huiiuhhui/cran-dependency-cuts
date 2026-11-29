#!/usr/bin/env python
# -*- coding: utf-8 -*-
"""检验切边实验选出的 20 条关键连接是否跨越社区（生态圈）。

输入：
  cran_required_edges.csv        主图边表
  cran_load_namespace_edges.csv  副图边表（Depends + Imports）
  community/communities.csv      detect.py 产出的社区划分
  pilot_cut/results.json         组长切边实验的 20 条贪心关键边
输出：
  community/results.json
"""

import csv
import json
import os
import random
import sys
from collections import Counter, defaultdict

import networkx as nx

try:
    sys.stdout.reconfigure(encoding="utf-8")
except Exception:
    pass

HERE = os.path.dirname(os.path.abspath(__file__))
ROOT = os.path.dirname(HERE)
SEED = 20261129
N_RANDOM = 10000


def build_digraph(filename):
    graph = nx.DiGraph()
    path = os.path.join(ROOT, filename)
    with open(path, newline="", encoding="utf-8") as handle:
        for row in csv.DictReader(handle):
            graph.add_edge(row["source"], row["target"])
    return graph


def load_labels():
    labels = {}
    hubs = {}
    sizes = {}
    path = os.path.join(HERE, "communities.csv")
    with open(path, newline="", encoding="utf-8") as handle:
        for row in csv.DictReader(handle):
            package = row["package"]
            labels[package] = int(row["community"])
            hubs[int(row["community"])] = row["community_hub"]
            sizes[int(row["community"])] = int(row["community_size"])
    return labels, hubs, sizes


def louvain_labels(graph, seed, resolution=1.0):
    parts = nx.community.louvain_communities(
        graph, seed=seed, resolution=resolution)
    labels = {}
    for index, block in enumerate(parts):
        for node in block:
            labels[node] = index
    return labels


def degree_bin(degree):
    if degree <= 1:
        return "1"
    if degree == 2:
        return "2"
    if degree <= 5:
        return "3-5"
    if degree <= 10:
        return "6-10"
    if degree <= 30:
        return "11-30"
    if degree <= 100:
        return "31-100"
    return "101+"


def main():
    rng = random.Random(SEED)
    labels, hubs, sizes = load_labels()
    graph = build_digraph("cran_required_edges.csv")
    undirected = graph.to_undirected()
    edges = [(u, v) for u, v in graph.edges()]

    key = json.load(open(os.path.join(ROOT, "pilot_cut", "results.json"),
                         encoding="utf-8"))["main"]
    single_loss = {item["edge"]: item["single_loss"] for item in key["single_rank"]}
    key_edges = []
    for item in key["greedy"]:
        source, target = item["edge"].split("->")
        key_edges.append({
            "edge": item["edge"],
            "source": source,
            "target": target,
            "cum_loss": item["cum_loss"],
            "single_loss": single_loss.get(item["edge"]),
        })

    # 关键边的社区归属与圈内角色
    details = []
    cross_count = 0
    for item in key_edges:
        s, t = item["source"], item["target"]
        cs, ct = labels.get(s), labels.get(t)
        is_cross = cs != ct
        cross_count += int(is_cross)
        inner_out = sum(1 for _, v in graph.out_edges(s) if labels.get(v) == cs)
        inner_in = sum(1 for u, _ in graph.in_edges(t) if labels.get(u) == ct)
        details.append({
            **item,
            "source_community": cs,
            "target_community": ct,
            "source_hub": hubs.get(cs),
            "target_hub": hubs.get(ct),
            "source_community_size": sizes.get(cs),
            "target_community_size": sizes.get(ct),
            "source_inner_out_degree": inner_out,
            "target_inner_in_degree": inner_in,
            "cross": bool(is_cross),
        })

    # 全边基线
    all_cross = sum(1 for u, v in edges if labels.get(u) != labels.get(v))
    all_cross_rate = all_cross / len(edges)

    # 跨社区边与社区内边的画像：跨圈边是否更多指向基础包
    cross_edges = [(u, v) for u, v in edges if labels.get(u) != labels.get(v)]
    inner_edges = [(u, v) for u, v in edges if labels.get(u) == labels.get(v)]
    degree = {node: undirected.degree(node) for node in undirected.nodes()}
    top20_hubs = set(sorted(degree, key=lambda n: -degree[n])[:20])

    def median(values):
        ordered_values = sorted(values)
        n = len(ordered_values)
        if n == 0:
            return None
        if n % 2:
            return ordered_values[n // 2]
        return (ordered_values[n // 2 - 1] + ordered_values[n // 2]) / 2

    cross_profile = {
        "n_cross_edges": len(cross_edges),
        "n_inner_edges": len(inner_edges),
        "cross_target_degree_median": median([degree[v] for u, v in cross_edges]),
        "inner_target_degree_median": median([degree[v] for u, v in inner_edges]),
        "cross_source_degree_median": median([degree[u] for u, v in cross_edges]),
        "inner_source_degree_median": median([degree[u] for u, v in inner_edges]),
        "cross_target_in_top20_share": round(
            sum(1 for u, v in cross_edges if v in top20_hubs) / len(cross_edges), 4),
        "inner_target_in_top20_share": round(
            sum(1 for u, v in inner_edges if v in top20_hubs) / len(inner_edges), 4),
        "top20_hubs": sorted(top20_hubs, key=lambda n: -degree[n]),
    }

    community_edge_pairs = Counter()
    for u, v in cross_edges:
        community_edge_pairs[tuple(sorted([labels[u], labels[v]]))] += 1
    top_community_edge_pairs = [
        {
            "communities": list(pair),
            "hubs": [hubs.get(pair[0]), hubs.get(pair[1])],
            "n_edges": count,
        }
        for pair, count in community_edge_pairs.most_common(10)
    ]

    # 全图视角：跨圈边与圈内边各自"成为关键边"的概率
    inner_key = len(key_edges) - cross_count
    hit_rate = {
        "cross_edges": len(cross_edges),
        "cross_key_edges": cross_count,
        "inner_edges": len(inner_edges),
        "inner_key_edges": inner_key,
        "cross_rate_per_10k": round(1e4 * cross_count / len(cross_edges), 3),
        "inner_rate_per_10k": round(1e4 * inner_key / len(inner_edges), 3),
        "ratio": round((inner_key / len(inner_edges)) / (cross_count / len(cross_edges)), 2),
    }

    # 随机 20 条
    random_cross = []
    for _ in range(N_RANDOM):
        sample = rng.sample(edges, 20)
        random_cross.append(sum(1 for u, v in sample if labels.get(u) != labels.get(v)))
    random_cross.sort()

    # 按目标端度数匹配的随机 20 条
    target_degree = {node: undirected.degree(node) for node in undirected.nodes()}
    pools = defaultdict(list)
    for u, v in edges:
        pools[degree_bin(target_degree[v])].append((u, v))
    need = Counter(degree_bin(target_degree[item["target"]]) for item in key_edges)
    matched_cross = []
    for _ in range(N_RANDOM):
        sample = []
        for bucket, count in need.items():
            sample.extend(rng.sample(pools[bucket], count))
        matched_cross.append(sum(1 for u, v in sample if labels.get(u) != labels.get(v)))
    matched_cross.sort()

    def quantile(values, q):
        index = min(len(values) - 1, max(0, int(round(q * (len(values) - 1)))))
        return values[index]

    def p_value(values, observed):
        return (sum(1 for x in values if x >= observed) + 1) / (len(values) + 1)

    # 不同随机种子下的划分稳定性：关键边跨社区数
    seed_cross = []
    for offset in range(1, 11):
        other = louvain_labels(undirected, SEED + offset)
        count = sum(1 for item in key_edges
                    if other.get(item["source"]) != other.get(item["target"]))
        seed_cross.append({"seed": SEED + offset, "cross": count})

    # 副图口径
    side_graph = build_digraph("cran_load_namespace_edges.csv")
    side_undirected = side_graph.to_undirected()
    side_labels = louvain_labels(side_undirected, SEED)
    side_edges = [(u, v) for u, v in side_graph.edges()]
    side_cross = sum(1 for u, v in side_edges
                     if side_labels.get(u) != side_labels.get(v))
    side_key_cross = sum(1 for item in key_edges
                         if side_labels.get(item["source"]) != side_labels.get(item["target"]))
    side = {
        "n_nodes": side_graph.number_of_nodes(),
        "n_edges": side_graph.number_of_edges(),
        "n_communities": len(set(side_labels.values())),
        "all_edges_cross_rate": round(side_cross / len(side_edges), 4),
        "key_edges_in_graph": sum(1 for item in key_edges
                                  if side_graph.has_edge(item["source"], item["target"])),
        "key_edges_cross": side_key_cross,
        "key_edges_cross_rate": round(side_key_cross / len(key_edges), 4),
    }

    # 分辨率敏感性
    resolution_runs = []
    for resolution in (0.5, 1.0, 2.0):
        res_labels = louvain_labels(undirected, SEED, resolution)
        res_cross = sum(1 for u, v in edges if res_labels.get(u) != res_labels.get(v))
        res_key_cross = sum(1 for item in key_edges
                            if res_labels.get(item["source"]) != res_labels.get(item["target"]))
        res_random = sorted(
            sum(1 for u, v in rng.sample(edges, 20)
                if res_labels.get(u) != res_labels.get(v))
            for _ in range(2000))
        resolution_runs.append({
            "resolution": resolution,
            "n_communities": len(set(res_labels.values())),
            "all_edges_cross_rate": round(res_cross / len(edges), 4),
            "key_edges_cross": res_key_cross,
            "key_edges_cross_rate": round(res_key_cross / len(key_edges), 4),
            "random20_mean": round(sum(res_random) / len(res_random), 2),
            "random20_p2_5": quantile(res_random, 0.025),
            "random20_p97_5": quantile(res_random, 0.975),
        })

    # 社区对统计：关键边连接了哪些社区
    pairs = Counter()
    for item in details:
        if item["cross"]:
            pair = tuple(sorted([item["source_community"], item["target_community"]]))
            pairs[pair] += 1
    top_pairs = [
        {
            "communities": list(pair),
            "hubs": [hubs.get(pair[0]), hubs.get(pair[1])],
            "count": count,
        }
        for pair, count in pairs.most_common(10)
    ]

    result = {
        "seed": SEED,
        "n_random": N_RANDOM,
        "graph": {
            "n_nodes": graph.number_of_nodes(),
            "n_edges": graph.number_of_edges(),
            "n_isolated_outside_edges": 25529 - graph.number_of_nodes(),
        },
        "community": {
            "n_communities": len(set(labels.values())),
            "largest_size": max(sizes.values()),
            "largest_hub": hubs[max(sizes, key=sizes.get)],
            "top11": sorted(
                [{"community": c, "size": s, "hub": hubs[c]} for c, s in sizes.items()],
                key=lambda x: -x["size"])[:11],
        },
        "key_edges": {
            "n": len(key_edges),
            "cross": cross_count,
            "same": len(key_edges) - cross_count,
            "cross_rate": round(cross_count / len(key_edges), 4),
            "details": details,
        },
        "baselines": {
            "all_edges_cross_rate": round(all_cross_rate, 4),
            "random20": {
                "mean": round(sum(random_cross) / len(random_cross), 2),
                "p2_5": quantile(random_cross, 0.025),
                "p50": quantile(random_cross, 0.5),
                "p97_5": quantile(random_cross, 0.975),
                "max": random_cross[-1],
                "p_value": p_value(random_cross, cross_count),
                "p_value_low": round(
                    (sum(1 for x in random_cross if x <= cross_count) + 1) / (len(random_cross) + 1), 4),
            },
            "degree_matched20": {
                "mean": round(sum(matched_cross) / len(matched_cross), 2),
                "p2_5": quantile(matched_cross, 0.025),
                "p50": quantile(matched_cross, 0.5),
                "p97_5": quantile(matched_cross, 0.975),
                "max": matched_cross[-1],
                "p_value": p_value(matched_cross, cross_count),
                "p_value_low": round(
                    (sum(1 for x in matched_cross if x <= cross_count) + 1) / (len(matched_cross) + 1), 4),
                "target_degree_bins": dict(need),
            },
        },
        "cross_edge_profile": cross_profile,
        "key_edge_hit_rate": hit_rate,
        "top_community_edge_pairs": top_community_edge_pairs,
        "seed_stability": seed_cross,
        "side_graph": side,
        "resolution_sensitivity": resolution_runs,
        "top_community_pairs": top_pairs,
    }

    with open(os.path.join(HERE, "results.json"), "w", encoding="utf-8") as handle:
        json.dump(result, handle, ensure_ascii=False, indent=2)

    print("关键边 %d 条，跨社区 %d 条（%.0f%%）" % (
        len(key_edges), cross_count, 100 * cross_count / len(key_edges)))
    print("全边跨社区率：%.3f" % all_cross_rate)
    print("随机 20 条：均值 %.1f，95%% 区间 [%d, %d]，p=%.4f" % (
        result["baselines"]["random20"]["mean"],
        result["baselines"]["random20"]["p2_5"],
        result["baselines"]["random20"]["p97_5"],
        result["baselines"]["random20"]["p_value"]))
    print("度匹配 20 条：均值 %.1f，95%% 区间 [%d, %d]，p=%.4f" % (
        result["baselines"]["degree_matched20"]["mean"],
        result["baselines"]["degree_matched20"]["p2_5"],
        result["baselines"]["degree_matched20"]["p97_5"],
        result["baselines"]["degree_matched20"]["p_value"]))
    print("不同 seed 下关键边跨社区数：", [x["cross"] for x in seed_cross])
    print("副图：关键边跨社区 %d/%d，全边跨社区率 %.3f" % (
        side["key_edges_cross"], len(key_edges), side["all_edges_cross_rate"]))
    print("分辨率敏感性：", [(r["resolution"], r["n_communities"], r["key_edges_cross"],
                             r["random20_mean"]) for r in resolution_runs])
    print("跨社区边 target 度中位数 %.1f，社区内 %.1f；指向 top20 hub 的比例 %.1f%% vs %.1f%%" % (
        cross_profile["cross_target_degree_median"],
        cross_profile["inner_target_degree_median"],
        100 * cross_profile["cross_target_in_top20_share"],
        100 * cross_profile["inner_target_in_top20_share"]))
    print("跨社区边最多的社区对：", [
        (p["hubs"], p["n_edges"]) for p in top_community_edge_pairs[:5]])
    print("关键边命中率：圈内 %.3f/万 vs 跨圈 %.3f/万（圈内是跨圈的 %.2f 倍）" % (
        hit_rate["inner_rate_per_10k"], hit_rate["cross_rate_per_10k"],
        hit_rate["ratio"]))
    print("已写 results.json")


if __name__ == "__main__":
    main()
