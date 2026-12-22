# 根据课程实验手册改编。
import rclpy
from rclpy.node import Node
from tf2_ros import Buffer, TransformListener

class TFWatcher(Node):
    def __init__(self):
        super().__init__('tf_watcher')
        self.buf = Buffer()
        self.tl = TransformListener(self.buf, self)
        self.timer = self.create_timer(1.0, self.tick)

    def tick(self):
        try:
            t = self.buf.lookup_transform('odom', 'my_sensor', rclpy.time.Time())
            tr = t.transform.translation
            self.get_logger().info(
                f'my_sensor in odom: x={tr.x:.2f} y={tr.y:.2f} z={tr.z:.2f}')
        except Exception as e:
            self.get_logger().warn(f'查询失败: {e}')

def main():
    rclpy.init()
    rclpy.spin(TFWatcher())
    rclpy.shutdown()

if __name__ == '__main__':
    main()
