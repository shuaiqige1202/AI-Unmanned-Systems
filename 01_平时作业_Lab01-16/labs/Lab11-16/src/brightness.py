"""同一段 ROS bag 的亮度敏感性测试。仅在内存中改变输入，不写回图像。"""
from pathlib import Path
import csv
import cv2
import yaml
import rosbag2_py
from cv_bridge import CvBridge
from rclpy.serialization import deserialize_message
from sensor_msgs.msg import Image
from detector_tracker import CFG, detect

root = Path(__file__).resolve().parents[1]
folder = root / 'lab11'
gains = yaml.safe_load((root/'config/brightness.yaml').read_text())['gains']
with (folder/'场景标注.csv').open() as f:
    labels = {int(r['frame_ns']): r for r in csv.DictReader(f)}
reader = rosbag2_py.SequentialReader()
reader.open(rosbag2_py.StorageOptions(uri=str(folder/'camera_bag'), storage_id='sqlite3'),
            rosbag2_py.ConverterOptions('', ''))
bridge = CvBridge()
counts = {g: [0, 0, 0, 0] for g in gains}
seen = set()
while reader.has_next():
    _, raw, stamp = reader.read_next()
    assert stamp not in seen
    seen.add(stamp)
    row = labels[stamp]
    if not int(row['include']):
        continue
    pos = int(row['station_visible'])
    frame = bridge.imgmsg_to_cv2(deserialize_message(raw, Image), 'bgr8')
    for gain in gains:
        adjusted = cv2.convertScaleAbs(frame, alpha=gain)
        hit = any(w*h >= CFG['min_area'] for x,y,w,h in detect(adjusted))
        counts[gain][2*pos+int(hit)] += 1
assert seen == set(labels)
with (root/'lab15/亮度评测.csv').open('w',newline='') as f:
    writer = csv.writer(f,lineterminator='\n')
    writer.writerow(['gain','TP','FN','FP','TN','recall','false_positive_rate'])
    for g,(tn,fp,fn,tp) in counts.items():
        writer.writerow([g,tp,fn,fp,tn,round(tp/(tp+fn),4),round(fp/(fp+tn),4)])
