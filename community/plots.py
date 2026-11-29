#!/usr/bin/env python
# -*- coding: utf-8 -*-
"""为社区结构子课题作图，读 results.json / detect.json / communities.csv。"""

import csv
import json
import os
import random
import sys

import matplotlib

matplotlib.use("Agg")
import matplotlib.pyplot as plt

try:
    sys.stdout.reconfigure(encoding="utf-8")
except Exception:
    pass

plt.rcParams["font.sans-serif"] = ["Microsoft YaHei", "SimHei", "DejaVu Sans"]
plt.rcParams["axes.unicode_minus"] = False
plt.rcParams["axes.edgecolor"] = "#888888"
plt.rcParams["axes.linewidth"] = 0.8

HERE = os.path.dirname(os.path.abspath(__file__))
ROOT = os.path.dirname(HERE)
FIG = os.path.join(HERE, "figures")
os.makedirs(FIG, exist_ok=True)

CROSS = "#d9534f"
INNER = "#4a7ebb"
GRAY = "#777777"


def load_results():
    with open(os.path.join(HERE, "results.json"), encoding="utf-8") as handle:
        return json.load(handle)


def load_detect():
    with open(os.path.join(HERE, "detect.json"), encoding="utf-8") as handle:
        return json.load(handle)


def load_labels():
    labels = {}
    with open(os.path.join(HERE, "communities.csv"), newline="", encoding="utf-8") as handle:
        for row in csv.DictReader(handle):
            labels[row["package"]] = int(row["community"])
    return labels


def load_edges():
    edges = []
    with open(os.path.join(ROOT, "cran_required_edges.csv"), newline="",
              encoding="utf-8") as handle:
        for row in csv.DictReader(handle):
            edges.append((row["source"], row["target"]))
    return edges


def fig_cross_rate(res, labels, edges):
    random_counts = []
    rng = random.Random(res["seed"])
    for _ in range(10000):
        sample = rng.sample(edges, 20)
        random_counts.append(sum(1 for u, v in sample if labels.get(u) != labels.get(v)))

    fig, axes = plt.subplots(1, 2, figsize=(12, 4.6))
    ax = axes[0]
    names = ["关键 20 条\n（逐步选择）", "全部边\n（总体比例）", "随机 20 条\n（10000 次均值）", "度匹配 20 条\n（10000 次均值）"]
    values = [
        100 * res["key_edges"]["cross_rate"],
        100 * res["baselines"]["all_edges_cross_rate"],
        100 * res["baselines"]["random20"]["mean"] / 20,
        100 * res["baselines"]["degree_matched20"]["mean"] / 20,
    ]
    colors = [CROSS, GRAY, "#9aa7b4", "#9aa7b4"]
    bars = ax.bar(names, values, color=colors, width=0.62)
    lower = [0, 0,
             100 * (res["baselines"]["random20"]["mean"] - res["baselines"]["random20"]["p2_5"]) / 20,
             100 * (res["baselines"]["degree_matched20"]["mean"] - res["baselines"]["degree_matched20"]["p2_5"]) / 20]
    upper = [0, 0,
             100 * (res["baselines"]["random20"]["p97_5"] - res["baselines"]["random20"]["mean"]) / 20,
             100 * (res["baselines"]["degree_matched20"]["p97_5"] - res["baselines"]["degree_matched20"]["mean"]) / 20]
    ax.errorbar(range(4), values, yerr=[lower, upper], fmt="none", ecolor="#444444",
                capsize=4, linewidth=1)
    for bar, value in zip(bars, values):
        ax.text(bar.get_x() + bar.get_width() / 2, value + 1.2, "%.1f%%" % value,
                ha="center", va="bottom", fontsize=10)
    ax.set_ylim(0, 78)
    ax.set_ylabel("跨社区（生态圈）的连接比例")
    ax.set_title("关键连接的跨圈比例低于随机水平", fontsize=12)
    ax.grid(axis="y", alpha=0.25)

    ax = axes[1]
    ax.hist(random_counts, bins=range(0, 22), color="#9aa7b4", edgecolor="white",
            alpha=0.9, label="随机抽 20 条")
    observed = res["key_edges"]["cross"]
    ax.axvline(observed, color=CROSS, linewidth=2.2, label="关键 20 条：%d 条跨圈" % observed)
    mean = res["baselines"]["random20"]["mean"]
    ax.axvline(mean, color=GRAY, linestyle="--", linewidth=1.6, label="随机均值：%.1f 条" % mean)
    ax.set_xlabel("20 条连接中跨社区的条数")
    ax.set_ylabel("出现次数")
    ax.set_title("关键连接落在随机分布的左尾", fontsize=12)
    ax.legend(frameon=False, fontsize=9)
    ax.grid(axis="y", alpha=0.25)

    fig.tight_layout()
    path = os.path.join(FIG, "cross_rate.png")
    fig.savefig(path, dpi=160)
    plt.close(fig)
    return path


def fig_community_sizes(detect):
    top = detect["sizes_top20"][:11]
    fig, ax = plt.subplots(figsize=(9, 5))
    names = ["%s（%d 个包）" % (item["hub"], item["size"]) for item in top][::-1]
    sizes = [item["size"] for item in top][::-1]
    ax.barh(range(len(top)), sizes, color="#6f8fb8", height=0.68)
    ax.set_yticks(range(len(top)))
    ax.set_yticklabels(names)
    ax.set_xscale("log")
    ax.set_xlabel("社区规模（包数，对数轴）")
    ax.set_title("Louvain 得到的 11 个主要生态圈（共 %d 个社区）" % detect["n_communities"],
                 fontsize=12)
    for index, size in enumerate(sizes):
        ax.text(size * 1.08, index, str(size), va="center", fontsize=9, color="#333333")
    ax.set_xlim(200, 12000)
    ax.grid(axis="x", alpha=0.25)
    fig.tight_layout()
    path = os.path.join(FIG, "community_sizes.png")
    fig.savefig(path, dpi=160)
    plt.close(fig)
    return path


def fig_key_edges(res):
    details = res["key_edges"]["details"]
    previous = 0
    marginal = []
    for item in details:
        marginal.append(item["cum_loss"] - previous)
        previous = item["cum_loss"]

    fig, ax = plt.subplots(figsize=(9.5, 7))
    colors = [CROSS if item["cross"] else INNER for item in details]
    ax.barh(range(len(details)), marginal, color=colors, height=0.7)
    ax.set_yticks(range(len(details)))
    ax.set_yticklabels([item["edge"] for item in details], fontsize=9)
    ax.invert_yaxis()
    ax.set_xlabel("逐步选择时的边际收益（切断后减少的可达包对）")
    ax.set_title("20 条关键连接：红=跨生态圈，蓝=圈内", fontsize=12)
    for index, value in enumerate(marginal):
        ax.text(value + 120, index, "{:,}".format(value), va="center", fontsize=8,
                color="#333333")
    ax.set_xlim(0, max(marginal) * 1.16)
    ax.grid(axis="x", alpha=0.25)
    fig.tight_layout()
    path = os.path.join(FIG, "key_edges.png")
    fig.savefig(path, dpi=160)
    plt.close(fig)
    return path


def fig_resolution(res):
    runs = res["resolution_sensitivity"]
    x = [item["resolution"] for item in runs]
    key = [item["key_edges_cross"] for item in runs]
    mean = [item["random20_mean"] for item in runs]
    lower = [item["random20_mean"] - item["random20_p2_5"] for item in runs]
    upper = [item["random20_p97_5"] - item["random20_mean"] for item in runs]

    fig, ax = plt.subplots(figsize=(7.2, 4.6))
    ax.errorbar(x, mean, yerr=[lower, upper], fmt="o--", color=GRAY, capsize=4,
                label="随机 20 条（均值与 95% 区间）")
    ax.plot(x, key, "o-", color=CROSS, linewidth=2, markersize=8, label="关键 20 条")
    for xi, yi in zip(x, key):
        ax.annotate(str(yi), (xi, yi), textcoords="offset points", xytext=(0, -16),
                    ha="center", color=CROSS, fontsize=9)
    ax.set_xticks(x)
    ax.set_xticklabels([str(v) for v in x])
    ax.set_xlabel("Louvain 分辨率参数")
    ax.set_ylabel("跨社区条数（20 条中）")
    ax.set_ylim(0, 18)
    ax.set_title("换分辨率也一致：关键连接始终比随机更少跨圈", fontsize=12)
    ax.legend(frameon=False, fontsize=9)
    ax.grid(alpha=0.25)
    fig.tight_layout()
    path = os.path.join(FIG, "resolution.png")
    fig.savefig(path, dpi=160)
    plt.close(fig)
    return path


def fig_community_pairs(res):
    pairs = res["top_community_edge_pairs"][:8]
    fig, ax = plt.subplots(figsize=(8, 4.4))
    names = ["%s 与 %s" % (item["hubs"][0], item["hubs"][1]) for item in pairs][::-1]
    counts = [item["n_edges"] for item in pairs][::-1]
    ax.barh(range(len(pairs)), counts, color="#9aa7b4", height=0.66)
    ax.set_yticks(range(len(pairs)))
    ax.set_yticklabels(names)
    ax.set_xlabel("跨社区边数")
    ax.set_title("跨圈连接集中在生态圈之间的公共依赖通道", fontsize=12)
    for index, value in enumerate(counts):
        ax.text(value + 60, index, "{:,}".format(value), va="center", fontsize=9)
    ax.set_xlim(0, max(counts) * 1.14)
    ax.grid(axis="x", alpha=0.25)
    fig.tight_layout()
    path = os.path.join(FIG, "community_pairs.png")
    fig.savefig(path, dpi=160)
    plt.close(fig)
    return path


def main():
    res = load_results()
    detect = load_detect()
    labels = load_labels()
    edges = load_edges()
    outputs = [
        fig_cross_rate(res, labels, edges),
        fig_community_sizes(detect),
        fig_key_edges(res),
        fig_resolution(res),
        fig_community_pairs(res),
    ]
    for path in outputs:
        print("已生成", os.path.relpath(path, ROOT))


if __name__ == "__main__":
    main()
