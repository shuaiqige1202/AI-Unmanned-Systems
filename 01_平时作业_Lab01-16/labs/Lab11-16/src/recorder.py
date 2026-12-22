"""录制本次 ROS 任务画面：左侧原始相机图像，右侧现场状态和里程计轨迹。"""

import argparse, json, time
import cv2, numpy as np, rclpy
from cv_bridge import CvBridge
from sensor_msgs.msg import Image
from nav_msgs.msg import Odometry
from std_msgs.msg import String
from vision_msgs.msg import Detection2DArray
from rclpy.qos import qos_profile_sensor_data


def main():
    p = argparse.ArgumentParser()
    p.add_argument("path")
    p.add_argument("--seconds", type=int, default=210)
    a = p.parse_args()
    rclpy.init()
    node = rclpy.create_node("mission_recorder")
    bridge = CvBridge()
    view = {
        "img": None,
        "boxes": [],
        "event": "Waiting for mission",
        "report": "",
        "pts": [],
    }

    def tracks(m):
        view["boxes"] = [
            (
                d.id,
                d.bbox.center.position.x,
                d.bbox.center.position.y,
                d.bbox.size_x,
                d.bbox.size_y,
            )
            for d in m.detections
        ]

    def odom(m):
        pt = m.pose.pose.position
        view["pts"].append((int(650 + (pt.x + 2.5) * 140), int(415 - (pt.y + 1) * 140)))
        view["pts"] = view["pts"][-1000:]

    node.create_subscription(
        Image,
        "/camera/image_raw",
        lambda m: view.update(img=bridge.imgmsg_to_cv2(m, "bgr8")),
        qos_profile_sensor_data,
    )
    node.create_subscription(Detection2DArray, "/tracks", tracks, 5)
    node.create_subscription(Odometry, "/odom", odom, 10)
    node.create_subscription(
        String, "/mission_event", lambda m: view.update(event=m.data), 10
    )
    node.create_subscription(
        String, "/report", lambda m: view.update(report=m.data), 10
    )
    writer = cv2.VideoWriter(a.path, cv2.VideoWriter_fourcc(*"mp4v"), 8, (1024, 480))
    if not writer.isOpened():
        raise RuntimeError("VideoWriter")
    start = time.monotonic()
    count = 0
    try:
        while time.monotonic() - start < a.seconds:
            rclpy.spin_once(node, timeout_sec=0.01)
            if view["img"] is None or count > (time.monotonic() - start) * 8:
                continue
            canvas = np.full((480, 1024, 3), 32, np.uint8)
            canvas[:, :640] = view["img"]
            for k, x, y, w, h in view["boxes"]:
                cv2.rectangle(
                    canvas,
                    (int(x - w / 2), int(y - h / 2)),
                    (int(x + w / 2), int(y + h / 2)),
                    (0, 250, 180),
                    2,
                )
                cv2.putText(
                    canvas,
                    f"station #{k}",
                    (int(x - w / 2), int(y)),
                    0,
                    0.55,
                    (0, 250, 180),
                    1,
                )
            for i, s in enumerate(
                [
                    "PARK INSPECTION | ROS 2",
                    f"Elapsed {count/8:.1f}s",
                    view["event"][:49],
                    "Last report: " + view["report"][:32],
                    "Odometry trail (x,y)",
                ]
            ):
                cv2.putText(
                    canvas,
                    s,
                    (649, 30 + i * 28),
                    0,
                    0.47,
                    (230, 230, 230),
                    1,
                    cv2.LINE_AA,
                )
            if len(view["pts"]) > 1:
                cv2.polylines(
                    canvas, [np.array(view["pts"])], False, (120, 215, 245), 2
                )
            writer.write(canvas)
            count += 1
    finally:
        writer.release()


if __name__ == "__main__":
    main()
