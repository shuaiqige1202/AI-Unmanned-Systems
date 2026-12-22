# 根据课程实验手册改编。
import rclpy, time
from rclpy.node import Node
from rclpy.action import ActionServer
from rclpy.callback_groups import ReentrantCallbackGroup
from rclpy.executors import MultiThreadedExecutor
from example_interfaces.action import Fibonacci

class CountServer(Node):
    def __init__(self):
        super().__init__('count_server')
        self._as = ActionServer(
            self, Fibonacci, 'count', self.execute,
            callback_group=ReentrantCallbackGroup())

    def execute(self, goal):
        self.get_logger().info(f'收到目标: 算 {goal.request.order} 项')
        fb = Fibonacci.Feedback()
        result = Fibonacci.Result()
        seq = [0, 1][:max(0, goal.request.order)]
        for i in range(2, goal.request.order):
            seq.append(seq[-1] + seq[-2])
            fb.sequence = seq
            goal.publish_feedback(fb)   # 边算边反馈
            time.sleep(1.0)
        result.sequence = seq
        goal.succeed()
        return result

def main():
    rclpy.init()
    node = CountServer()
    executor = MultiThreadedExecutor()   # 允许执行与反馈并行
    rclpy.spin(node, executor=executor)
    rclpy.shutdown()

if __name__ == '__main__':
    main()
