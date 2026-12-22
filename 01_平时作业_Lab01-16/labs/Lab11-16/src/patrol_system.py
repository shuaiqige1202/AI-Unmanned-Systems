"""园区巡检 FSM。Nav2 处理运动，本站点上报仅记录机器人在 map 中的位姿。"""

import argparse, csv, json, math, time
from pathlib import Path
import rclpy
from rclpy.qos import QoSProfile, DurabilityPolicy
from std_msgs.msg import String
from geometry_msgs.msg import PoseStamped, PoseWithCovarianceStamped
from vision_msgs.msg import Detection2DArray
from nav2_simple_commander.robot_navigator import BasicNavigator, TaskResult


class Mission:
    def __init__(self, folder, merge=True):
        self.nav = BasicNavigator("park_mission")
        defaults = {
            "waypoints": [-1.48, -0.5, -1.52, 0.35],
            "home": [-2.0, -0.5],
            "target_classes": ["station"],
            "max_age": 0.8,
            "pause_seconds": 3.0,
            "timeout": 75.0,
            "merge_radius": 1.5,
        }
        for key, value in defaults.items():
            self.nav.declare_parameter(key, value)
        self.cfg = {key: self.nav.get_parameter(key).value for key in defaults}
        points = self.cfg["waypoints"]
        if not points or len(points) % 2:
            raise ValueError("航点必须是成对的 x、y")
        self.points = list(zip(points[::2], points[1::2])) + [tuple(self.cfg["home"])]
        self.merge = merge
        self.seen = []
        self.handled = set()
        self.pending = None
        self.active = False
        self.pose = None
        self.index = 0
        self.paused_until = 0.0
        self.started = None
        self.reports = 0
        self.stale = 0
        self.merged = 0
        self.pub = self.nav.create_publisher(String, "/report", 10)
        self.events = self.nav.create_publisher(String, "/mission_event", 10)
        self.nav.create_subscription(Detection2DArray, "/tracks", self.observe, 5)
        qos = QoSProfile(depth=1, durability=DurabilityPolicy.TRANSIENT_LOCAL)
        self.nav.create_subscription(
            PoseWithCovarianceStamped, "/amcl_pose", self.locate, qos
        )
        folder.mkdir(parents=True, exist_ok=False)
        self.logfile = (folder / "events.jsonl").open("w", buffering=1)
        self.table = (folder / "goals.csv").open("w", buffering=1)
        self.rows = csv.writer(self.table)
        self.rows.writerow(["index", "x", "y", "result", "sim_seconds"])

    def now(self):
        return self.nav.get_clock().now().nanoseconds / 1e9

    def locate(self, m):
        self.pose = (m.pose.pose.position.x, m.pose.pose.position.y)

    def event(self, name, **data):
        rec = {"t": round(self.now(), 3), "event": name, **data}
        print(json.dumps(rec), flush=True)
        self.logfile.write(json.dumps(rec) + "\n")
        self.events.publish(
            String(data=f"[{name}] waypoint {self.index+1} | reports {self.reports}")
        )

    def observe(self, m):
        age = self.now() - (m.header.stamp.sec + m.header.stamp.nanosec / 1e9)
        if age < -0.1 or age > self.cfg["max_age"]:
            self.stale += 1
            return
        if self.pose is None or self.started is None or self.pending:
            return
        for det in m.detections:
            if not det.results:
                continue
            kind = det.results[0].hypothesis.class_id
            if kind not in self.cfg["target_classes"] or det.id in self.handled:
                continue
            self.handled.add(det.id)
            if self.merge and any(
                kind == c and math.dist(self.pose, p) < self.cfg["merge_radius"]
                for c, p in self.seen
            ):
                self.merged += 1
                continue
            self.pending = (kind, det.id, self.pose, self.now())
            break

    def react(self):
        kind, k, xy, stamp = self.pending
        if self.active:
            self.nav.cancelTask()
            self.active = False
        payload = {"class": kind, "track_id": k, "robot_map_xy": xy, "stamp_sim": stamp}
        self.pub.publish(String(data=json.dumps(payload)))
        self.reports += 1
        self.seen.append((kind, xy))
        self.pending = None
        self.event("REACT", **payload)
        self.paused_until = self.now() + self.cfg["pause_seconds"]

    def move(self):
        if self.index >= len(self.points):
            return
        x, y = self.points[self.index]
        if self.started is None:
            self.started = self.now()
        if not self.active:
            g = PoseStamped()
            g.header.frame_id = "map"
            g.header.stamp = self.nav.get_clock().now().to_msg()
            g.pose.position.x = x
            g.pose.position.y = y
            g.pose.orientation.w = 1.0
            self.event(
                "RETURN" if self.index == len(self.points) - 1 else "PATROL", x=x, y=y
            )
            self.active = self.nav.goToPose(g)
            if not self.active:
                self.finish("rejected")
        elif self.nav.isTaskComplete():
            self.finish(
                "arrived" if self.nav.getResult() == TaskResult.SUCCEEDED else "failed"
            )
        elif self.now() - self.started > self.cfg["timeout"]:
            self.nav.cancelTask()
            self.finish("timeout")

    def finish(self, result):
        t = round(self.now() - self.started, 3)
        self.rows.writerow([self.index + 1, *self.points[self.index], result, t])
        self.event("GOAL", result=result, duration=t)
        self.index += 1
        self.active = False
        self.started = None

    def tick(self):
        if self.pending:
            self.react()
        elif self.now() >= self.paused_until:
            self.move()

    def run(self):
        self.nav.nav_to_pose_client.wait_for_server(timeout_sec=30)
        deadline = time.monotonic() + 25
        while self.pose is None or self.now() <= 0:
            if time.monotonic() > deadline:
                raise RuntimeError("缺少 AMCL 位姿或仿真时钟")
            rclpy.spin_once(self.nav, timeout_sec=0.1)
        while self.index < len(self.points) and rclpy.ok():
            rclpy.spin_once(self.nav, timeout_sec=0.02)
            self.tick()
        self.event("DONE", reports=self.reports, merged=self.merged, stale=self.stale)

    def close(self):
        if self.active:
            self.nav.cancelTask()
        self.nav.destroy_node()
        self.table.close()
        self.logfile.close()


def entry(cls=Mission):
    p = argparse.ArgumentParser()
    p.add_argument("folder", type=Path)
    p.add_argument("--no-merge", action="store_true")
    args, ros = p.parse_known_args()
    rclpy.init(args=ros)
    mission = cls(args.folder, not args.no_merge)
    try:
        mission.run()
    finally:
        mission.close()
        rclpy.shutdown()


if __name__ == "__main__":
    entry()
