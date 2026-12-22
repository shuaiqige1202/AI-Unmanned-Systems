import csv, time
from pathlib import Path
import numpy as np
import rosbag2_py
from rclpy.serialization import deserialize_message
from sensor_msgs.msg import Image
from cv_bridge import CvBridge
from detector_tracker import detect, Tracker, CFG


def evaluate():
    out = Path("lab11")
    labels = {
        int(r["frame_ns"]): r for r in csv.DictReader((out / "场景标注.csv").open())
    }
    reader = rosbag2_py.SequentialReader()
    reader.open(
        rosbag2_py.StorageOptions(uri=str(out / "camera_bag"), storage_id="sqlite3"),
        rosbag2_py.ConverterOptions("", ""),
    )
    bridge = CvBridge()
    tracks = {0: Tracker(), CFG["min_area"]: Tracker()}
    rows = []
    while reader.has_next():
        _, data, ns = reader.read_next()
        msg = deserialize_message(data, Image)
        label = labels[ns]
        for area, tracker in tracks.items():
            start = time.perf_counter()
            boxes = [
                b
                for b in detect(bridge.imgmsg_to_cv2(msg, "bgr8"))
                if b[2] * b[3] >= area
            ]
            ids = tracker.update(boxes)
            elapsed = (time.perf_counter() - start) * 1000
            largest = max(
                range(len(boxes)), key=lambda i: boxes[i][2] * boxes[i][3], default=None
            )
            rows.append(
                [
                    ns,
                    label["seq_s"],
                    int(label["station_visible"]),
                    int(label["include"]),
                    area,
                    len(boxes),
                    ids[largest] if largest is not None else "",
                    elapsed,
                ]
            )
    with (out / "逐帧评测.csv").open("w") as f:
        w = csv.writer(f)
        w.writerow(["stamp", "t", "truth", "use", "area", "count", "largest_id", "ms"])
        w.writerows(rows)
    with (out / "指标.csv").open("w") as f:
        w = csv.writer(f)
        w.writerow(
            [
                "min_area",
                "positive_frames",
                "negative_frames",
                "recall",
                "fp_rate",
                "id_switches",
                "mean_ms",
                "input_hz",
            ]
        )
        for area in tracks:
            rr = [r for r in rows if r[3] and r[4] == area]
            pos = [r for r in rr if r[2]]
            neg = [r for r in rr if not r[2]]
            ids = [r[6] for r in pos if r[5]]
            w.writerow(
                [
                    area,
                    len(pos),
                    len(neg),
                    round(sum(bool(r[5]) for r in pos) / len(pos), 3),
                    round(sum(bool(r[5]) for r in neg) / len(neg), 3),
                    sum(a != b for a, b in zip(ids, ids[1:])),
                    round(np.mean([r[7] for r in rr]), 3),
                    round((len(labels) - 1) / (max(labels) - min(labels)) * 1e9, 2),
                ]
            )


if __name__ == "__main__":
    evaluate()
