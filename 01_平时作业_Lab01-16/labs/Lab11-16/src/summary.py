"""只读取原始任务记录，输出逐轮统计、按组汇总及对照图。"""

from pathlib import Path
import csv, json, numpy as np
import matplotlib

matplotlib.use("Agg")
from matplotlib import pyplot as plt, font_manager

root = Path(__file__).resolve().parents[1]
folder = root / "lab15"


def read(folder):
    with (folder / "goals.csv").open() as f:
        goals = list(csv.DictReader(f))
    events = [json.loads(s) for s in (folder / "events.jsonl").read_text().splitlines()]
    assert len(goals) == 3 and events[-1]["event"] == "DONE"
    return (
        [float(g["sim_seconds"]) for g in goals],
        sum(g["result"] == "arrived" for g in goals),
        events[-1]["reports"],
    )


groups = []
with (folder / "分组结果.csv").open("w") as f:
    w = csv.writer(f)
    w.writerow(
        [
            "group",
            "arrivals",
            "attempts",
            "mean_goal_s",
            "P95_goal_s",
            "mean_mission_s",
            "reports",
        ]
    )
    for label in ["full", "ablated"]:
        data = [read(folder / f"{label}_{i}") for i in range(1, 4)]
        ts = np.array([d[0] for d in data])
        reports = [d[2] for d in data]
        groups.append((ts.sum(axis=1), reports))
        w.writerow(
            [
                label,
                sum(d[1] for d in data),
                ts.size,
                round(ts.mean(), 2),
                round(np.percentile(ts, 95), 2),
                round(ts.sum(axis=1).mean(), 2),
                sum(reports),
            ]
        )
plt.rcParams["font.family"] = "Noto Sans CJK JP"
fig, axes = plt.subplots(1, 2, figsize=(10, 3.3), layout="constrained")
for j, ax in enumerate(axes):
    for i, (name, color) in enumerate(
        [("空间合并", "#007f77"), ("关闭合并", "#bd552b")]
    ):
        bars = ax.bar(
            np.arange(3) + i * 0.36, groups[i][j], width=0.34, label=name, color=color
        )
        ax.bar_label(bars, fmt="%.1f" if not j else "%d", padding=2)
    ax.set_xticks(np.arange(3) + 0.18, ["第一轮", "第二轮", "第三轮"])
    ax.set_title(["每轮总耗时（仿真秒）", "每轮上报数（次）"][j])
    ax.margins(y=0.25)
    ax.spines[["right", "top"]].set_visible(False)
axes[0].legend(ncol=2, loc="upper center", fontsize=8)
fig.savefig(folder / "对照.png", dpi=160)
