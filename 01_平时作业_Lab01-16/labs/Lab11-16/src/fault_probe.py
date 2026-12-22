"""独立启动可中断的感知链，订阅真实相机；仅操纵本脚本创建的子进程。"""

import csv, json, subprocess, sys, time, signal
from pathlib import Path
import rclpy
from rclpy.node import Node
from vision_msgs.msg import Detection2DArray
from std_msgs.msg import String


def main():
    out = Path("lab15/faults")
    out.mkdir(parents=True, exist_ok=True)
    rclpy.init()
    n = Node("fault_probe")
    pub = n.create_publisher(Detection2DArray, "/fault_tracks", 10)
    state = {"delay": False, "frames": 0, "reports": 0, "events": []}

    def forward(m):
        if state["delay"]:
            m.header.stamp.sec = max(0, m.header.stamp.sec - 2)
        state["frames"] += 1
        pub.publish(m)

    n.create_subscription(Detection2DArray, "/probe_tracks", forward, 5)
    n.create_subscription(
        String, "/mission_event", lambda m: state["events"].append(m.data), 20
    )
    n.create_subscription(
        String, "/report", lambda m: state.update(reports=state["reports"] + 1), 10
    )

    def spin(seconds):
        end = time.monotonic() + seconds
        while time.monotonic() < end:
            rclpy.spin_once(n, timeout_sec=0.05)

    def process(args):
        return subprocess.Popen(
            [sys.executable, *args], stdout=log, stderr=subprocess.STDOUT
        )

    def stop(p):
        if p.poll() is None:
            p.send_signal(signal.SIGINT)
            try:
                p.wait(timeout=4)
            except subprocess.TimeoutExpired:
                p.kill()
                p.wait()

    def detector():
        return process(
            [
                "src/detector_tracker.py",
                "station_detector",
                "--ros-args",
                "-r",
                "/detections:=/probe_detections",
                "-r",
                "__node:=probe_detector",
            ]
        )

    with (out / "process.log").open("w") as log, (out / "windows.csv").open("w") as f:
        w = csv.writer(f)
        w.writerow(
            ["stage", "seconds", "frames", "reports", "mission_alive", "last_event"]
        )

        def window(label, seconds):
            frames = state["frames"]
            reports = state["reports"]
            spin(seconds)
            w.writerow(
                [
                    label,
                    seconds,
                    state["frames"] - frames,
                    state["reports"] - reports,
                    mission.poll() is None,
                    (state["events"] or [""])[-1],
                ]
            )
            f.flush()

        tracker = process(
            [
                "src/detector_tracker.py",
                "station_tracker",
                "--ros-args",
                "-r",
                "/detections:=/probe_detections",
                "-r",
                "/tracks:=/probe_tracks",
                "-r",
                "__node:=probe_tracker",
            ]
        )
        det = detector()
        state["delay"] = True
        mission = process(
            [
                "src/patrol_system.py",
                str(out / "mission"),
                "--ros-args",
                "--params-file",
                "config/patrol.yaml",
                "-r",
                "/tracks:=/fault_tracks",
            ]
        )
        try:
            window("backdated_2s", 6)
            stop(det)
            spin(0.6)
            window("detector_stopped", 4)
            state["delay"] = False
            det = detector()
            window("detector_restarted_fresh", 8)
            limit = time.monotonic() + 200
            while mission.poll() is None and time.monotonic() < limit:
                spin(0.3)
        finally:
            for p in [mission, det, tracker]:
                stop(p)


if __name__ == "__main__":
    main()
