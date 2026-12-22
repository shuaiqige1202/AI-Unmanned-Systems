# 根据课程实验手册改编。
import rclpy
from rclpy.node import Node
from tf2_ros import StaticTransformBroadcaster
from geometry_msgs.msg import TransformStamped
import math

class VirtualSensorTF(Node):
    def __init__(self):
        super().__init__('virtual_sensor_tf')
        self.br = StaticTransformBroadcaster(self)
        t = TransformStamped()
        t.header.stamp = self.get_clock().now().to_msg()
        t.header.frame_id = 'base_footprint'
        t.child_frame_id = 'my_sensor'
        t.transform.translation.x = 0.2
        t.transform.translation.z = 0.15
        q = (0.0, math.sin(math.radians(7.5)), 0.0, math.cos(math.radians(7.5)))   # 前倾 15°
        t.transform.rotation.x, t.transform.rotation.y = q[0], q[1]
        t.transform.rotation.z, t.transform.rotation.w = q[2], q[3]
        self.br.sendTransform(t)
        self.get_logger().info('已广播 my_sensor 坐标系')

def main():
    rclpy.init()
    rclpy.spin(VirtualSensorTF())
    rclpy.shutdown()

if __name__ == '__main__':
    main()
