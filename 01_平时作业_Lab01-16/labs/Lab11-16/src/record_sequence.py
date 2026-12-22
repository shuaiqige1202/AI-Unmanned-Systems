"""采集运动相机序列，按模拟器场景切换记录独立时间标签。"""

import csv, math, subprocess, time
from pathlib import Path
import cv2
from cv_bridge import CvBridge
import rclpy, rosbag2_py
from rclpy.serialization import serialize_message
from rclpy.qos import qos_profile_sensor_data
from sensor_msgs.msg import Image
from geometry_msgs.msg import Twist


def station(z):
    subprocess.run(
        ["gz", "model", "-m", "station", "-x", "-.90", "-y", "-.55", "-z", str(z)],
        check=True,
    )


def main():
    out = Path("lab11")
    rclpy.init()
    node = rclpy.create_node("record_fixture")
    drive = node.create_publisher(Twist, "/cmd_vel", 10)
    writer = rosbag2_py.SequentialWriter()
    writer.open(
        rosbag2_py.StorageOptions(uri=str(out / "camera_bag"), storage_id="sqlite3"),
        rosbag2_py.ConverterOptions("", ""),
    )
    writer.create_topic(
        rosbag2_py.TopicMetadata(
            name="/camera/image_raw",
            type="sensor_msgs/msg/Image",
            serialization_format="cdr",
        )
    )
    station(-3)
    start = None
    last = -1.0
    bridge = CvBridge()
    with (out / "场景标注.csv").open("w") as stream:
        labels = csv.writer(stream)
        labels.writerow(["frame_ns", "seq_s", "station_visible", "include"])

        def sample(msg):
            nonlocal start, last
            ns = msg.header.stamp.sec * 10**9 + msg.header.stamp.nanosec
            if start is None:
                start = ns
            t = (ns - start) / 1e9
            if t - last < 0.19:
                return
            prior = last
            last = t
            if prior < 7 <= t:
                station(0.28)
            if prior < 23 <= t:
                station(-3)
            cmd = Twist()
            cmd.angular.z = 0.085 * math.cos(t * 0.5)
            drive.publish(cmd)
            writer.write("/camera/image_raw", serialize_message(msg), ns)
            labels.writerow(
                [
                    ns,
                    round(t, 3),
                    int(7 < t < 23),
                    int(min(abs(t - 7), abs(t - 23)) > 1),
                ]
            )
            for point in [3, 12, 19, 27]:
                if prior < point <= t:
                    cv2.imwrite(
                        str(out / f"相机{point}s.jpg"),
                        bridge.imgmsg_to_cv2(msg, "bgr8"),
                    )

        node.create_subscription(
            Image, "/camera/image_raw", sample, qos_profile_sensor_data
        )
        try:
            until = time.monotonic() + 100
            while last < 30:
                if time.monotonic() > until:
                    raise RuntimeError("采集超时")
                rclpy.spin_once(node, timeout_sec=0.2)
        finally:
            drive.publish(Twist())
            station(0.28)
    del writer
    node.destroy_node()
    rclpy.shutdown()


if __name__ == "__main__":
    main()
