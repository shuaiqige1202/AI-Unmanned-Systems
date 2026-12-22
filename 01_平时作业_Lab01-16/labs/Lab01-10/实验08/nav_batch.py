# 根据课程实验手册改编。
import rclpy, time, csv, sys
from nav2_simple_commander.robot_navigator import BasicNavigator, TaskResult
from geometry_msgs.msg import PoseStamped

def run(waypoints, csv_path):
    rclpy.init()
    nav = BasicNavigator('nav_batch')
    nav.set_parameters([rclpy.parameter.Parameter('use_sim_time', value=True)])
    nav.nav_to_pose_client.wait_for_server()
    while nav.get_clock().now().nanoseconds == 0:
        rclpy.spin_once(nav, timeout_sec=0.2)
    rows = []
    for i, (x, y) in enumerate(waypoints):
        g = PoseStamped()
        g.header.frame_id = 'map'
        g.header.stamp = nav.get_clock().now().to_msg()
        g.pose.position.x, g.pose.position.y = float(x), float(y)
        g.pose.orientation.w = 1.0
        t0 = nav.get_clock().now()
        nav.goToPose(g)
        while not nav.isTaskComplete():
            if (nav.get_clock().now() - t0).nanoseconds > 90e9:
                nav.cancelTask()
                break
        ok = nav.getResult() == TaskResult.SUCCEEDED
        rows.append([i, x, y, ok, round((nav.get_clock().now() - t0).nanoseconds / 1e9, 1)])
        print(f'G{i+1} ok={ok} t={(nav.get_clock().now()-t0).nanoseconds / 1e9:.1f}s')
    with open(csv_path, 'w', newline='') as f:
        csv.writer(f).writerows([['goal', 'x', 'y', 'reached', 'time_s']] + rows)

if __name__ == '__main__':
    pts = [(float(a), float(b)) for a, b in
           (p.split(',') for p in sys.argv[2:])]        # 用法: 脚本 输出.csv "1.5,1.0" "2.0,-0.5" ...
    run(pts, sys.argv[1])
