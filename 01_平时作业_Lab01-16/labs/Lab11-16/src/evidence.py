"""给每条 ROS 上报匹配最近的一帧，保存图像与巡检记录；过期图像不归档。"""

import csv, json, time
from collections import deque
from pathlib import Path
import cv2, rclpy
from rclpy.executors import ExternalShutdownException
from cv_bridge import CvBridge
from sensor_msgs.msg import Image
from std_msgs.msg import String
from rclpy.qos import qos_profile_sensor_data
from rclpy.node import Node


class Evidence(Node):
    def __init__(self, folder):
        super().__init__("station_evidence")
        self.frames = deque(maxlen=36)
        self.bridge = CvBridge()
        self.folder = folder
        self.folder.mkdir(exist_ok=True, parents=True)
        path = folder / "index.csv"
        new = not path.exists()
        self.stream = path.open("a", buffering=1)
        self.log = csv.writer(self.stream)
        if new:
            self.log.writerow(
                [
                    "stamp_sim",
                    "class",
                    "track_id",
                    "robot_x",
                    "robot_y",
                    "image",
                    "offset_ms",
                    "write_ms",
                    "status",
                ]
            )
        self.create_subscription(
            Image, "/camera/image_raw", self.frame, qos_profile_sensor_data
        )
        self.create_subscription(String, "/report", self.report, 10)

    def frame(self, msg):
        self.frames.append((msg.header.stamp.sec + msg.header.stamp.nanosec / 1e9, msg))

    def report(self, msg):
        p = json.loads(msg.data)
        t = p["stamp_sim"]
        start = time.perf_counter()
        row = [t, p["class"], p["track_id"], *p["robot_map_xy"]]
        if not self.frames:
            self.log.writerow(row + ["", "", "", "empty"])
            return
        stamp, img = min(self.frames, key=lambda pair: abs(t - pair[0]))
        delta = 1000 * (stamp - t)
        if abs(delta) > 500:
            self.log.writerow(row + ["", delta, "", "stale"])
            return
        name = f'frame_{t:.3f}_{p["track_id"]}.jpg'
        ok = cv2.imwrite(
            str(self.folder / name), self.bridge.imgmsg_to_cv2(img, "bgr8")
        )
        self.log.writerow(
            row
            + [
                name,
                round(delta, 2),
                round(1000 * (time.perf_counter() - start), 2),
                "saved" if ok else "error",
            ]
        )


if __name__ == "__main__":
    import argparse

    parser = argparse.ArgumentParser()
    parser.add_argument("folder", type=Path)
    args = parser.parse_args()
    rclpy.init()
    n = Evidence(args.folder)
    try:
        rclpy.spin(n)
    except (KeyboardInterrupt, ExternalShutdownException):
        pass
    finally:
        n.stream.close()
