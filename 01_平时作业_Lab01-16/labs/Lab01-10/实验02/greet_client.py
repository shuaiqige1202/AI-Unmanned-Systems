import rclpy
from rclpy.node import Node
from example_interfaces.srv import AddTwoInts
from std_msgs.msg import String


class GreetClient(Node):
    def __init__(self):
        super().__init__('greet_client')
        self.count = 0
        self.client = self.create_client(AddTwoInts, '/add_two_ints')
        self.create_subscription(String, '/greet', self.receive, 10)

    def receive(self, message):
        self.count += 1
        count = self.count
        if self.client.service_is_ready():
            request = AddTwoInts.Request(a=3, b=4)
            future = self.client.call_async(request)
            future.add_done_callback(lambda result: self.get_logger().info(
                f'{message.data}, count={count}, sum={result.result().sum}'))


if __name__ == '__main__':
    rclpy.init()
    rclpy.spin(GreetClient())
