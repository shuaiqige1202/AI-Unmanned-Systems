#!/usr/bin/env python3
"""感知节点：订阅相机图像，使用 YOLOv8 检测目标，发布检测框与标注图。

话题：
  sub : <image_topic> (sensor_msgs/Image)            默认 /camera/image_raw
  pub : /detections      (vision_msgs/Detection2DArray)
  pub : /detections_image (sensor_msgs/Image)         画了框的图，可用 rqt_image_view 看

依赖：ultralytics, opencv-python, cv_bridge, vision_msgs
（ultralytics 未安装时自动降级为"空检测"，节点仍可运行，便于先跑通管线。）
"""
import rclpy
from rclpy.node import Node
from sensor_msgs.msg import Image
from vision_msgs.msg import (
    Detection2DArray, Detection2D, ObjectHypothesisWithPose, BoundingBox2D)
from cv_bridge import CvBridge

try:
    from ultralytics import YOLO
    HAVE_YOLO = True
except Exception:
    HAVE_YOLO = False


class Perception(Node):
    def __init__(self):
        super().__init__('perception')
        self.bridge = CvBridge()
        self.declare_parameter('model', 'yolov8n.pt')
        self.declare_parameter('image_topic', '/camera/image_raw')
        self.declare_parameter('conf', 0.5)
        self.declare_parameter('publish_image', True)

        img_topic = self.get_parameter('image_topic').value
        self.pub_dets = self.create_publisher(Detection2DArray, '/detections', 10)
        self.pub_img = self.create_publisher(Image, '/detections_image', 10)
        self.model = None
        if HAVE_YOLO:
            self.model = YOLO(self.get_parameter('model').value)
            self.get_logger().info(f'YOLOv8 loaded: {self.get_parameter("model").value}')
        else:
            self.get_logger().warn('ultralytics 未安装，降级为无检测模式（仅转发图像）。')

        self.sub = self.create_subscription(Image, img_topic, self.cb, 10)
        self.get_logger().info(f'订阅图像话题: {img_topic}')

    def cb(self, msg: Image):
        try:
            frame = self.bridge.imgmsg_to_cv2(msg, 'bgr8')
        except Exception as e:
            self.get_logger().debug(f'图像转换失败: {e}')
            return

        dets = Detection2DArray()
        dets.header = msg.header
        annotated = frame.copy()

        if self.model is not None:
            conf = float(self.get_parameter('conf').value)
            results = self.model.predict(frame, conf=conf, verbose=False)
            for r in results:
                for b in r.boxes:
                    x1, y1, x2, y2 = [float(v) for v in b.xyxy[0].tolist()]
                    cls = int(b.cls[0])
                    name = self.model.names[cls]
                    score = float(b.conf[0])
                    d = Detection2D()
                    d.header = msg.header
                    bb = BoundingBox2D()
                    bb.center.position.x = (x1 + x2) / 2.0
                    bb.center.position.y = (y1 + y2) / 2.0
                    bb.size_x = x2 - x1
                    bb.size_y = y2 - y1
                    d.bbox = bb
                    hyp = ObjectHypothesisWithPose()
                    hyp.hypothesis.class_id = str(name)
                    hyp.hypothesis.score = score
                    d.results.append(hyp)
                    dets.detections.append(d)
                    # 画框 + 标签
                    import cv2
                    cv2.rectangle(annotated, (int(x1), int(y1)), (int(x2), int(y2)),
                                  (0, 255, 0), 2)
                    cv2.putText(annotated, f'{name} {score:.2f}',
                                (int(x1), max(0, int(y1) - 5)),
                                cv2.FONT_HERSHEY_SIMPLEX, 0.5, (0, 255, 0), 1)

        self.pub_dets.publish(dets)
        if self.get_parameter('publish_image').value:
            try:
                self.pub_img.publish(self.bridge.cv2_to_imgmsg(annotated, 'bgr8'))
            except Exception:
                pass


def main(args=None):
    rclpy.init(args=args)
    node = Perception()
    try:
        rclpy.spin(node)
    except KeyboardInterrupt:
        pass
    node.destroy_node()
    rclpy.shutdown()


if __name__ == '__main__':
    main()
