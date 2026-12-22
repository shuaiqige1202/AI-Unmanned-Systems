"""园区色标检测与同类最近邻关联；/tracks 保留相机时间戳和连续目标 ID。"""

from pathlib import Path
import yaml
import argparse
import math
import cv2
import rclpy
from rclpy.executors import ExternalShutdownException
from cv_bridge import CvBridge
from rclpy.node import Node
from rclpy.qos import qos_profile_sensor_data
from sensor_msgs.msg import Image
from vision_msgs.msg import Detection2DArray, Detection2D, ObjectHypothesisWithPose

CFG = yaml.safe_load(
    (Path(__file__).resolve().parents[1] / "config/vision.yaml").read_text()
)


def detect(frame):
    hsv = cv2.cvtColor(frame, cv2.COLOR_BGR2HSV)
    mask = cv2.inRange(hsv, tuple(CFG["hsv_low"]), tuple(CFG["hsv_high"]))
    contours, _ = cv2.findContours(mask, cv2.RETR_EXTERNAL, cv2.CHAIN_APPROX_SIMPLE)
    return [
        cv2.boundingRect(c)
        for c in contours
        if cv2.contourArea(c) > CFG["contour_area"]
    ]


class Tracker:
    def __init__(self):
        self.objects = {}
        self.next_id = 1

    def update(self, boxes):
        centers = [(x + w / 2, y + h / 2) for x, y, w, h in boxes]
        pairs = sorted(
            (math.dist(p, previous), i, k)
            for i, p in enumerate(centers)
            for k, (previous, misses) in self.objects.items()
        )
        matches = {}
        used = set()
        for distance, i, k in pairs:
            if distance <= CFG["max_distance"] and i not in matches and k not in used:
                matches[i] = k
                used.add(k)
        self.objects = {
            k: (p, miss + 1)
            for k, (p, miss) in self.objects.items()
            if miss < CFG["max_misses"]
        }
        result = []
        for i, p in enumerate(centers):
            k = matches.get(i)
            if k is None:
                k = self.next_id
                self.next_id += 1
            self.objects[k] = (p, 0)
            result.append(k)
        return result


class Vision(Node):
    def __init__(self, role, min_area):
        super().__init__(role)
        self.bridge = CvBridge()
        self.min_area = min_area
        self.tracker = Tracker()
        if role == "station_detector":
            self.pub = self.create_publisher(Detection2DArray, "/detections", 10)
            self.create_subscription(
                Image, "/camera/image_raw", self.image, qos_profile_sensor_data
            )
        else:
            self.pub = self.create_publisher(Detection2DArray, "/tracks", 10)
            self.create_subscription(Detection2DArray, "/detections", self.track, 10)

    def image(self, msg):
        result = Detection2DArray()
        result.header = msg.header
        for x, y, w, h in detect(self.bridge.imgmsg_to_cv2(msg, "bgr8")):
            d = Detection2D()
            d.header = msg.header
            d.bbox.center.position.x = x + w / 2
            d.bbox.center.position.y = y + h / 2
            d.bbox.size_x = float(w)
            d.bbox.size_y = float(h)
            hyp = ObjectHypothesisWithPose()
            hyp.hypothesis.class_id = "station"
            hyp.hypothesis.score = 1.0
            d.results = [hyp]
            result.detections.append(d)
        self.pub.publish(result)

    def track(self, msg):
        keep = []
        boxes = []
        for d in msg.detections:
            w, h = d.bbox.size_x, d.bbox.size_y
            if w * h < self.min_area:
                continue
            keep.append(d)
            boxes.append(
                (
                    d.bbox.center.position.x - w / 2,
                    d.bbox.center.position.y - h / 2,
                    w,
                    h,
                )
            )
        for d, k in zip(keep, self.tracker.update(boxes)):
            d.id = str(k)
        msg.detections = keep
        self.pub.publish(msg)


def main():
    p = argparse.ArgumentParser()
    p.add_argument("role", choices=["station_detector", "station_tracker"])
    p.add_argument("--min-area", type=float, default=CFG["min_area"])
    args, ros = p.parse_known_args()
    rclpy.init(args=ros)
    n = Vision(args.role, args.min_area)
    try:
        rclpy.spin(n)
    except (KeyboardInterrupt, ExternalShutdownException):
        pass


if __name__ == "__main__":
    main()
