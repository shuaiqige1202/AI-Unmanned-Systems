import math, subprocess, time, csv
import rclpy
from rclpy.node import Node
from geometry_msgs.msg import PoseWithCovarianceStamped, Twist

rclpy.init()
n = Node("relocalization_probe")
reset = n.create_publisher(PoseWithCovarianceStamped, "/initialpose", 10)
drive = n.create_publisher(Twist, "/cmd_vel", 10)
estimates = []
n.create_subscription(PoseWithCovarianceStamped, "/amcl_pose", estimates.append, 10)


def truth():
    return list(
        map(
            float,
            subprocess.check_output(
                ["gz", "model", "-m", "waffle_pi", "-p"], text=True
            ).split(),
        )
    )[:2]


def spin(sec):
    deadline = time.monotonic() + sec
    while time.monotonic() < deadline:
        rclpy.spin_once(n, timeout_sec=0.1)


spin(1)
x, y = truth()
p = PoseWithCovarianceStamped()
p.header.frame_id = "map"
p.pose.pose.position.x = x + 1.0
p.pose.pose.position.y = y + 0.5
p.pose.pose.orientation.w = 1.0
p.pose.covariance[0] = p.pose.covariance[7] = 0.36
p.pose.covariance[35] = 0.15
reset.publish(p)
spin(0.5)
m = Twist()
m.angular.z = 0.8
try:
    for _ in range(158):
        drive.publish(m)
        spin(0.1)
finally:
    drive.publish(Twist())
spin(0.5)
with open("lab15/faults/重定位.csv", "w") as f:
    w = csv.writer(f)
    w.writerow(["phase", "truth_x", "truth_y", "estimated_x", "estimated_y", "error_m"])
    w.writerow(
        [
            "input",
            x,
            y,
            p.pose.pose.position.x,
            p.pose.pose.position.y,
            math.hypot(1, 0.5),
        ]
    )
    x, y = truth()
    e = estimates[-1].pose.pose.position
    w.writerow(["after_rotation", x, y, e.x, e.y, math.hypot(x - e.x, y - e.y)])
