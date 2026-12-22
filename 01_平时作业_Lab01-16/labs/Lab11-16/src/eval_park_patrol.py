#!/usr/bin/env python3
"""园区巡检 —— 导航指标评估脚本。

作用：自动向 Nav2 依次下发航点，测量「到达率、单点平均时延、P95 时延」，
      并把结果输出为 Markdown 表格（可粘贴进技术报告）。

前置：
  1) 已启动 park_patrol.launch.py（Nav2 已激活）；
  2) 已在 RViz 中定好初始位姿（2D Pose Estimate）；
  3) **不要**同时运行 park_patrol 决策节点（两者会争抢 Nav2 目标）。

用法：
  python3 tools/eval_park_patrol.py                       # 用 config 里的航点，跑 3 轮
  python3 tools/eval_park_patrol.py --rounds 5
  python3 tools/eval_park_patrol.py --config src/course_ugv/config/park_patrol.yaml --out park_eval.md
  python3 tools/eval_park_patrol.py --reports ~/park_patrol_reports.csv   # 顺带统计上报

  # 不想跑 Nav2、只看上报统计：
  python3 tools/eval_park_patrol.py --nav 0 --reports ~/park_patrol_reports.csv
"""

import argparse
import csv
import json
import math
import os
import statistics
import sys
import time

DEFAULT_CONFIG = os.path.join(
    os.path.dirname(os.path.dirname(os.path.abspath(__file__))),
    'src', 'course_ugv', 'config', 'park_patrol.yaml')


def parse_args():
    p = argparse.ArgumentParser(description='园区巡检导航指标评估')
    p.add_argument('--config', default=DEFAULT_CONFIG, help='任务配置 yaml（读取 waypoints）')
    p.add_argument('--rounds', type=int, default=3, help='每个航点重复次数（默认 3）')
    p.add_argument('--nav', type=int, default=1, help='是否执行导航测量：1=是，0=只统计上报')
    p.add_argument('--timeout', type=float, default=90.0, help='单点超时（秒）')
    p.add_argument('--reports', default=None, help='上报 CSV 路径（可选，用于统计检测）')
    p.add_argument('--out', default=None, help='结果输出 Markdown 文件（可选）')
    return p.parse_args()


def load_waypoints(config_path):
    """从 config yaml 的 /park_patrol/ros__parameters/waypoints 读取航点。"""
    fallback = [(0.0, 6.0, 0.0), (6.0, 0.0, -1.5708),
                (0.0, -6.0, 3.1416), (-6.0, 0.0, 1.5708)]
    try:
        import yaml  # noqa: WPS433 (运行时导入，PyYAML 随 ROS 2 提供)
    except ImportError:
        print('[warn] 未安装 PyYAML，使用内置默认航点')
        return fallback
    try:
        with open(config_path, 'r', encoding='utf-8') as f:
            data = yaml.safe_load(f) or {}
        raw = data['/park_patrol']['ros__parameters']['waypoints']
        raw = [float(v) for v in raw]
        if len(raw) >= 3 and len(raw) % 3 == 0:
            return [(raw[i], raw[i + 1], raw[i + 2]) for i in range(0, len(raw), 3)]
    except Exception as exc:  # noqa: BLE001
        print(f'[warn] 读取 {config_path} 失败（{exc}），使用内置默认航点')
    return fallback


def run_nav_eval(waypoints, rounds, timeout):
    """向 Nav2 下发航点并统计指标，返回 (records, navigator)。"""
    import rclpy
    from geometry_msgs.msg import PoseStamped
    from nav2_simple_commander.robot_navigator import BasicNavigator, TaskResult

    rclpy.init()
    nav = BasicNavigator('park_eval')
    print('等待 Nav2 激活...')
    nav.waitUntilNav2Active()
    print('Nav2 已激活，开始评测（请确保已在 RViz 中定好初始位姿）')

    def make_goal(x, y, yaw):
        goal = PoseStamped()
        goal.header.frame_id = 'map'
        goal.header.stamp = nav.get_clock().now().to_msg()
        goal.pose.position.x = float(x)
        goal.pose.position.y = float(y)
        goal.pose.orientation.z = math.sin(yaw / 2.0)
        goal.pose.orientation.w = math.cos(yaw / 2.0)
        return goal

    records = []
    for r in range(rounds):
        for idx, (x, y, yaw) in enumerate(waypoints):
            print(f'[round {r + 1}/{rounds}] 航点 {idx + 1}/{len(waypoints)} -> ({x:.1f}, {y:.1f})')
            t0 = time.time()
            nav.goToPose(make_goal(x, y, yaw))
            ok = False
            while not nav.isTaskComplete():
                if time.time() - t0 > timeout:
                    nav.cancelTask()
                    break
            dt = time.time() - t0
            if nav.isTaskComplete():
                ok = nav.getResult() == TaskResult.SUCCEEDED
            records.append({'round': r + 1, 'waypoint': idx + 1,
                            'target': f'({x:.1f}, {y:.1f})',
                            'success': ok, 'latency': round(dt, 2)})
    return records, nav


def summarize_nav(records):
    if not records:
        return None
    total = len(records)
    ok = sum(1 for r in records if r['success'])
    lat_ok = sorted(r['latency'] for r in records if r['success'])
    def pct(v, q):
        if not v:
            return float('nan')
        k = max(0, min(len(v) - 1, int(round(q * (len(v) - 1)))))
        return v[k]
    return {
        'total': total, 'success': ok,
        'arrival_rate': ok / total * 100.0,
        'mean': statistics.mean(lat_ok) if lat_ok else float('nan'),
        'p95': pct(lat_ok, 0.95),
        'max': max(lat_ok) if lat_ok else float('nan'),
    }


def summarize_reports(csv_path):
    path = os.path.abspath(os.path.expanduser(csv_path))
    if not os.path.exists(path):
        print(f'[warn] 上报 CSV 不存在：{path}')
        return None
    per_class = {}
    n = 0
    with open(path, 'r', newline='', encoding='utf-8') as f:
        for row in csv.DictReader(f):
            n += 1
            for c in str(row.get('classes', '')).split('/'):
                if c:
                    per_class[c] = per_class.get(c, 0) + 1
    return {'path': path, 'reports': n, 'per_class': per_class}


def render_markdown(nav_sum, rep_sum, rounds, records):
    lines = ['# 园区巡检 —— 系统指标评估', '']
    lines.append(f'- 评测轮数：{rounds}，航点总数：{len(records) if records else 0} 次尝试')
    if nav_sum:
        lines += ['', '## 导航指标', '',
                  '| 指标 | 数值 |', '|---|---|',
                  f"| 到达率 | {nav_sum['arrival_rate']:.1f}%（{nav_sum['success']}/{nav_sum['total']}） |",
                  f"| 单点平均时延 | {nav_sum['mean']:.2f} s |",
                  f"| P95 时延 | {nav_sum['p95']:.2f} s |",
                  f"| 最长时延 | {nav_sum['max']:.2f} s |"]
        lines += ['', '### 逐次明细', '',
                  '| 轮次 | 航点 | 目标 | 是否到达 | 时延(s) |', '|---|---|---|---|---|']
        for r in records:
            lines.append(f"| {r['round']} | {r['waypoint']} | {r['target']} | "
                         f"{'是' if r['success'] else '否'} | {r['latency']:.2f} |")
    if rep_sum:
        lines += ['', '## 感知与上报', '',
                  f"- 上报记录文件：`{rep_sum['path']}`",
                  f"- 上报次数：{rep_sum['reports']}"]
        if rep_sum['per_class']:
            lines += ['', '| 类别 | 上报次数 |', '|---|---|']
            for k, v in sorted(rep_sum['per_class'].items(), key=lambda kv: -kv[1]):
                lines.append(f'| {k} | {v} |')
    return '\n'.join(lines) + '\n'


def main():
    args = parse_args()
    waypoints = load_waypoints(args.config)
    print(f'航点数：{len(waypoints)}（来自 {args.config}）')

    records, nav = [], None
    if args.nav:
        records, nav = run_nav_eval(waypoints, args.rounds, args.timeout)
        nav_sum = summarize_nav(records)
    else:
        nav_sum = None
        print('[info] --nav 0：跳过导航测量')

    rep_sum = summarize_reports(args.reports) if args.reports else None
    md = render_markdown(nav_sum, rep_sum, args.rounds, records)
    print('\n' + md)

    if args.out:
        with open(args.out, 'w', encoding='utf-8') as f:
            f.write(md)
        print(f'结果已写入：{args.out}')

    if nav is not None:
        try:
            import rclpy
            nav.destroy_node()
            rclpy.shutdown()
        except Exception:
            pass
    return 0


if __name__ == '__main__':
    sys.exit(main())
