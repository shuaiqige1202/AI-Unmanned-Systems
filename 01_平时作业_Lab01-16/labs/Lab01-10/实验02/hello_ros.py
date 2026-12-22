# 根据课程实验手册改编。
import rclpy
from rclpy.node import Node
from std_msgs.msg import String

class Greeter(Node):
    def __init__(self):
        super().__init__('greeter')
        self.pub = self.create_publisher(String, '/greet', 10)
        self.timer = self.create_timer(1.0, self.cb)
    def cb(self):
        msg = String()
        msg.data = 'hello from lab02'
        self.pub.publish(msg)
        self.get_logger().info('published /greet')

def main():
    rclpy.init()
    rclpy.spin(Greeter())
    rclpy.shutdown()

if __name__ == '__main__':
    main()
