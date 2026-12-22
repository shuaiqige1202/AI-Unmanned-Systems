# 根据课程实验手册改编。
import rclpy
from rclpy.node import Node
from sensor_msgs.msg import Image
from cv_bridge import CvBridge
import cv2
import numpy as np

LOWER = np.array([35, 80, 60])    # HSV 下界（绿色示例，可换成项目目标色）
UPPER = np.array([85, 255, 255])  # HSV 上界

class ColorSeg(Node):
    def __init__(self):
        super().__init__('color_seg')
        self.bridge = CvBridge()
        self.pub_img = self.create_publisher(Image, '/seg_image', 10)
        self.sub = self.create_subscription(Image, '/camera/image_raw', self.cb, 10)

    def cb(self, msg):
        frame = self.bridge.imgmsg_to_cv2(msg, 'bgr8')
        hsv = cv2.cvtColor(frame, cv2.COLOR_BGR2HSV)
        mask = cv2.inRange(hsv, LOWER, UPPER)
        mask = cv2.morphologyEx(mask, cv2.MORPH_OPEN,
                                np.ones((5, 5), np.uint8))   # 去小噪点
        cnts, _ = cv2.findContours(mask, cv2.RETR_EXTERNAL,
                                   cv2.CHAIN_APPROX_SIMPLE)
        out = frame.copy()
        for c in cnts:
            if cv2.contourArea(c) < 200:      # 面积过滤
                continue
            x, y, w, h = cv2.boundingRect(c)
            cv2.rectangle(out, (x, y), (x + w, y + h), (0, 0, 255), 2)
            self.get_logger().info(f'目标中心: ({x + w // 2}, {y + h // 2})')
        self.pub_img.publish(self.bridge.cv2_to_imgmsg(out, 'bgr8'))

def main():
    rclpy.init()
    rclpy.spin(ColorSeg())
    rclpy.shutdown()

if __name__ == '__main__':
    main()
