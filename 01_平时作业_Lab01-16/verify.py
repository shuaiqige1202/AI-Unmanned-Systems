"""离线检查提交文件与已记录的实验结果。不会启动仿真或改写原始材料。"""

from pathlib import Path
import csv, gzip, json, re, shutil, sqlite3, subprocess, tempfile
from urllib.parse import unquote
import cv2
import numpy as np
import yaml

root = Path(__file__).resolve().parent
a = root / "labs/Lab01-10"
b = root / "labs/Lab11-16"


def check(cond, msg):
    if not cond:
        raise ValueError(str(msg))


def read(f):
    with f.open(encoding="utf-8-sig") as stream:
        return list(csv.DictReader(stream))


def run(*args):
    return subprocess.check_output(args, text=True, stderr=subprocess.STDOUT)


def events(f):
    return [json.loads(x) for x in f.read_text().splitlines()]


for i in range(1, 17):
    folder = a / f"实验{i:02}" if i <= 10 else b / f"lab{i}"
    check(folder.is_dir() and any(folder.iterdir()), folder)
files = [
    p
    for p in root.rglob("*")
    if p.is_file() and ".git" not in p.parts and "__pycache__" not in p.parts
]
for p in files:
    ext = p.suffix.lower()
    if p.name != "camera_bag_0.db3":
        check(0 < p.stat().st_size < 100 * 1024**2, p)
    if ext == ".py":
        compile(p.read_text(), str(p), "exec")
    if ext == ".sh":
        run("bash", "-n", str(p))
    if ext == ".yaml":
        list(yaml.safe_load_all(p.read_text()))
    if ext == ".jsonl":
        events(p)
    if ext in (".png", ".pgm", ".jpg"):
        check(cv2.imread(str(p)) is not None, p)
    if ext == ".pdf":
        run("/usr/bin/pdfinfo", str(p))
    if ext in (".html", ".md"):
        links = (
            re.findall(r'(?:href|src)="([^"]+)"', p.read_text())
            if ext == ".html"
            else re.findall(r"\]\(([^)]+)\)", p.read_text())
        )
        for x in links:
            if "://" not in x and not x.startswith("#"):
                check((p.parent / unquote(x.split("#")[0])).exists(), (p, x))
    if ext == ".mp4":
        t = float(
            run(
                "ffprobe",
                "-v",
                "error",
                "-show_entries",
                "format=duration",
                "-of",
                "csv=p=0",
                str(p),
            )
        )
        check(t > 0 and (p.name != "巡检实录.mp4" or 180 <= t <= 300), p)
        run("ffmpeg", "-v", "error", "-xerror", "-i", str(p), "-f", "null", "-")
        print(p.name, round(t, 2), "s", flush=True)
print("16 个目录、文件格式、静态链接和视频解码通过")
check("1 package finished" in (a / "实验01/编译记录.txt").read_text(), "Lab01")
act = (a / "实验02/动作记录.txt").read_text()
check(
    act.count("Feedback:") == 3
    and "SUCCEEDED" in act
    and "sum=7" in (a / "实验02/服务结果.txt").read_text(),
    "Lab02",
)
check("终点" in (a / "实验03/遥控记录.txt").read_text(), "Lab03")
check(len(read(a / "实验04/方形漂移.csv")) == 3, "Lab04")
for name in ["map", "lapmap"]:
    meta = yaml.safe_load((a / f"实验05/{name}.yaml").read_text())
    check((a / "实验05" / meta["image"]).exists() and meta["resolution"] == 0.05, name)
for n in (2000, 5000):
    rows = read(a / f"实验06/定位{n}.csv")
    check(len(rows) == 5, "Lab06")
    err = [
        np.hypot(
            float(r["gz_x"]) - float(r["amcl_x"]), float(r["gz_y"]) - float(r["amcl_y"])
        )
        for r in rows
    ]
    check(np.allclose(err, [float(r["error_m"]) for r in rows]), n)
    print(
        "AMCL",
        n,
        "mean / P95",
        round(np.mean(err), 3),
        round(np.percentile(err, 95), 3),
    )
nav = (a / "实验07/命令行导航反馈.txt").read_text()
check(
    "distance_remaining" in nav
    and "SUCCEEDED" in nav
    and len(read(a / "实验07/航点.csv")) == 4,
    "Lab07",
)
for row in read(a / "实验08/汇总.csv"):
    g = row["group"]
    data = [r for i in range(1, 4) for r in read(a / f"实验08/{g}{i}.csv")]
    ts = [float(r["time_s"]) for r in data if r["reached"] == "True"]
    check(
        len(data) == 12
        and len(ts) == int(row["reached"])
        and np.allclose(
            [np.mean(ts), np.percentile(ts, 95)],
            [float(row["mean_s"]), float(row["p95_s"])],
            atol=0.0051,
        ),
        g,
    )
with tempfile.TemporaryDirectory() as tmp:
    d = Path(tmp)
    lab = a / "实验09"
    subprocess.run(
        ["python3", "calibrate.py", "--use-recorded", "--output", str(d / "test.yaml")],
        cwd=lab,
        check=True,
    )
    saved, new = [
        yaml.safe_load(p.read_text()) for p in (lab / "实拍相机.yaml", d / "test.yaml")
    ]
    check(
        len(new["images"]) == 11
        and all(np.allclose(saved[k], new[k], atol=1e-4) for k in ("K", "D", "rms_px")),
        "Lab09",
    )
    check(len(read(a / "实验10/模型与阈值.csv")) == 6, "Lab10")
    with gzip.open(b / "lab11/camera_bag/camera_bag_0.db3.gz") as f, (
        d / "bag.db3"
    ).open("wb") as dest:
        shutil.copyfileobj(f, dest)
    with sqlite3.connect(str(d / "bag.db3")) as conn:
        check(
            conn.execute("pragma integrity_check").fetchone()[0] == "ok",
            "ROS bag integrity",
        )
        check(
            conn.execute("select count(*) from messages").fetchone()[0] == 142,
            "ROS bag frames",
        )
for before, after in zip(
    read(b / "lab11/指标.csv"), read(b / "lab11/回放复算.csv"), strict=True
):
    check(all(before[k] == after[k] for k in before if k != "mean_ms"), "Lab11")
for f in [b / "lab12/fsm", b / "lab12/launch_run", b / "lab16/复跑"]:
    ev = events(f / "events.jsonl")
    check(
        ev[-1]["event"] == "DONE"
        and ev[-1]["reports"] >= 1
        and any(x["event"] == "REACT" for x in ev),
        f,
    )
    goals = read(f / "goals.csv")
    check(len(goals) == 3 and all(x["result"] == "arrived" for x in goals), f)
check((b / "lab13/开题.html").exists() and (b / "src/bt_park.py").exists(), "Lab13")
idx = read(b / "lab14/evidence/index.csv")
check(
    len(idx) == 21 and all((b / "lab14/evidence" / r["image"]).exists() for r in idx),
    "Lab14",
)
for r in read(b / "lab15/分组结果.csv"):
    folders = [b / f"lab15/{r['group']}_{i}" for i in range(1, 4)]
    ts = [
        float(x["sim_seconds"])
        for f in folders
        for x in read(f / "goals.csv")
        if x["result"] == "arrived"
    ]
    reports = sum(events(f / "events.jsonl")[-1]["reports"] for f in folders)
    check(
        len(ts) == int(r["arrivals"]) == 9
        and reports == int(r["reports"])
        and abs(sum(ts) / 3 - float(r["mean_mission_s"])) < 0.0051,
        r,
    )
    print(r["group"], len(ts), "arrived,", reports, "reports")
check(
    len(read(b / "lab15/faults/windows.csv")) == 3
    and (b / "lab15/faults/重定位.csv").is_file(),
    "Lab15",
)
# 补测证据需可从静态归档独立核对。
live = a / "实验09/实时标定"
check((live/"live.yaml").is_file(), "Lab09 camera YAML")
check(np.load(live/"live_corners.npz")["corners"].shape==(40,54,1,2), "Lab09 live corners")
check("ROS K, D verified" in run("python3", str(live/"recheck_live.py")), "Lab09 camera")
print("Lab09 实时标定 40 组 K、D 复算通过")
dual = a / "实验05/双圈"
check(run("python3", str(dual/"compare.py")) == (dual/"重合度.txt").read_text(), "Lab05 overlap")
check(run("python3", str(dual/"compare.py"), str(dual/"retest")) ==
      (dual/"retest/重合度.txt").read_text(), "Lab05 repeat")
check((dual/"retest/map_saver.log").read_text().count("Map saved successfully")==2
      and (dual/"retest/drive.log").read_text().count("corner ")==8, "Lab05 route")
rv = (a/"实验07/RViz/反馈.txt").read_text()
check(all(s in rv for s in ["-2.000 -0.500", "to (-2.00, 0.50)", "Goal succeeded"]), "Lab07 RViz")
print(run("python3", str(a/"实验09/ROS/recheck.py")).strip())
loo = run("python3", str(a/"实验09/leave_one_out.py"))
for actual, expected in zip(loo.splitlines(), (a/"实验09/留一验证.txt").read_text().splitlines(), strict=True):
    check(np.allclose([float(v) for v in re.findall(r"\d+\.\d+", actual)],
                      [float(v) for v in re.findall(r"\d+\.\d+", expected)], atol=.02), "Lab09 LOO")
clean = b/"lab15/clean_run"
goals = read(clean/"goals.csv")
last = events(clean/"events.jsonl")[-1]
check(len(goals)==3 and all(r["result"]=="arrived" for r in goals)
      and (last["event"],last["reports"],last["merged"])==("DONE",1,5), "Lab15 clean run")
print("双圈地图、RViz 到达反馈、留一验证及独立解压巡检记录通过")
baseline = (b/"lab15/eval_baseline.md").read_text()
times = [float(x) for x in re.findall(r"\| 是 \| ([0-9.]+) \|", baseline)]
check(len(times)==9 and round(np.mean(times),2)==11.50 and max(times)==49.66, "Lab15 baseline")
check((b/"lab15/基线恢复日志.txt").read_text().count("Failed to make progress")==4, "Lab15 recovery")
illum = read(b/"lab15/亮度评测.csv")
check(len(illum)==6 and all(int(x["TP"])+int(x["FN"])==65 and
      int(x["TN"])+int(x["FP"])==57 for x in illum), "Lab15 lighting")
for sub in ["隔离复跑"]:
    lab = b/"lab15"/sub
    result = events(lab/"events.jsonl")[-1]
    archive = read(lab/"index.csv")
    goals = read(lab/"goals.csv")
    check(len(goals)==3 and all(x["result"]=="arrived" for x in goals)
          and result["event"]=="DONE" and result["reports"]==1
          and len(archive)==1 and archive[0]["status"]=="saved"
          and (lab/archive[0]["image"]).is_file(), "Lab15 clean environment")
film = b/"lab16/答辩彩排.mp4"
streams = json.loads(run("ffprobe","-v","error","-show_entries","stream=codec_type,duration","-of","json",str(film)))["streams"]
check({x["codec_type"] for x in streams}=={"audio","video"} and
      all(abs(float(x["duration"])-510)<.2 for x in streams), "Lab16 audio/video")
check(len(re.findall("[一-龥]",(b/"lab16/个人反思.txt").read_text()))==200, "Lab16 reflection")
print("Lab15 基线与隔离复跑、Lab16 配音彩排音视频时长及反思字数通过")
print("以上自动检查通过。未验证现场答辩、教师审批与互评。")
