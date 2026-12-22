#!/usr/bin/env bash
# 保留课程原始数据，以临时副本重跑视觉回放和消融统计。
set -eo pipefail
cd "$(dirname "$0")"
source /opt/ros/humble/setup.bash
export PYTHONNOUSERSITE=1 OPENBLAS_NUM_THREADS=1
d=$(mktemp -d)
export ROS_LOG_DIR="$d/log" MPLCONFIGDIR="$d/plots"
mkdir -p "$ROS_LOG_DIR" "$MPLCONFIGDIR"
echo "复算结果目录 $d"
python3 verify.py
src="$PWD/labs/Lab11-16"
cp -r "$src"/{lab11,lab15,src,config} "$d/"
cd "$d"
gzip -dc lab11/camera_bag/camera_bag_0.db3.gz > lab11/camera_bag/camera_bag_0.db3
python3 src/evaluate_bag.py
python3 src/summary.py
python3 src/brightness.py
python3 - "$src" <<'PY'
from pathlib import Path
from statistics import mean,stdev
import sys,csv
def rows(p,skip=None):
    with open(p,encoding='utf-8-sig') as f:
        return [{k:v for k,v in row.items() if k!=skip} for row in csv.DictReader(f)]
for file,skip in [('lab11/指标.csv','mean_ms'),('lab11/逐帧评测.csv','ms'),('lab15/分组结果.csv',None),('lab15/亮度评测.csv',None)]:
    if rows(file,skip)!=rows(Path(sys.argv[1])/file,skip):
        raise ValueError(file+' 复算结果与原始记录不一致')
for group in ('full','ablated'):
    ts=[sum(float(r['sim_seconds']) for r in rows(f'lab15/{group}_{i}/goals.csv')) for i in (1,2,3)]
    print(group, '三段航点用时之和', [round(t,2) for t in ts], f'均值 ± 样本标准差 {mean(ts):.2f} ± {stdev(ts):.2f} s')
print('逐帧结果、六档亮度、检测指标与六轮导航统计一致。CPU 处理时间不作相等约束。')
PY
