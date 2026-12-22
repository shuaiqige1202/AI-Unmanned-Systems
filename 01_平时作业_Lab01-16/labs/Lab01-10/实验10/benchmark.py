"""用 Ultralytics 自带的 bus.jpg 重放同一帧，对比模型与阈值。"""
import csv
from pathlib import Path
from time import perf_counter
import sys
import cv2
import numpy as np
from ultralytics.utils import ASSETS
import rclpy
from rclpy.parameter import Parameter
from cv_bridge import CvBridge
from sensor_msgs.msg import Image
from vision_msgs.msg import Detection2DArray
from perception import Perception

out = Path(__file__).parent
frame = cv2.imread(str(ASSETS / 'bus.jpg'))
with (out / '模型与阈值.csv').open('w') as stream:
    writer = csv.writer(stream)
    writer.writerow(['model','conf','detections','labels','processed_fps','input'])
    for path in sys.argv[1:]:
        rclpy.init(args=['--ros-args','-p',f'model:={path}'])
        node = Perception()
        observer = rclpy.create_node('benchmark_observer')
        images, detections = [], []
        observer.create_subscription(Image,'/detections_image',images.append,10)
        observer.create_subscription(Detection2DArray,'/detections',detections.append,10)
        bridge = CvBridge()
        msg = bridge.cv2_to_imgmsg(frame,'bgr8')
        source = observer.create_publisher(Image,'/camera/image_raw',10)
        def replay():
            source.publish(msg)
            rclpy.spin_once(node,timeout_sec=3)
        deadline = perf_counter() + 10
        while source.get_subscription_count() == 0:
            if perf_counter() > deadline:
                raise RuntimeError('图像订阅未连接')
            rclpy.spin_once(observer,timeout_sec=.1)
        for conf in [.3,.5,.7]:
            node.set_parameters([Parameter('conf',value=conf)])
            replay()
            for _ in range(4):
                rclpy.spin_once(observer,timeout_sec=.2)
            elapsed=[]
            for _ in range(4):
                images.clear()
                detections.clear()
                start=perf_counter()
                replay()
                deadline=perf_counter()+10
                while not images or not detections:
                    if perf_counter() > deadline:
                        raise RuntimeError('ROS 消息未到达')
                    rclpy.spin_once(observer,timeout_sec=.1)
                elapsed.append(perf_counter()-start)
            labels=[d.results[0].hypothesis.class_id for d in detections[-1].detections]
            name=Path(path).stem
            writer.writerow([name,conf,len(labels),' '.join(labels),round(1/np.mean(elapsed),2),'bus.jpg'])
            stream.flush()
            cv2.imwrite(str(out/f'{name}-{conf}.jpg'), bridge.imgmsg_to_cv2(images[-1],'bgr8'))
        node.destroy_node()
        observer.destroy_node()
        rclpy.shutdown()
