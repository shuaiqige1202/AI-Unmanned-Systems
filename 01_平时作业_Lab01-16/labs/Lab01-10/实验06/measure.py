"""运动中记录 AMCL 与紧随回调读取的 Gazebo 位姿。仅接收时间偏差较小的样本。"""
import csv
import math
import subprocess
import sys
from pathlib import Path
import rclpy
from rclpy.node import Node
from geometry_msgs.msg import PoseWithCovarianceStamped
from rclpy.parameter import Parameter

rclpy.init()
node = Node('localization_measure')
node.set_parameters([Parameter('use_sim_time',value=True)])
rows = []
def collect(msg):
    stamp = msg.header.stamp.sec + msg.header.stamp.nanosec * 1e-9
    values = subprocess.check_output(['gz','model','-m','waffle_pi','-p'],timeout=3,text=True)
    x,y,_,_,_,yaw = map(float,values.split())
    age = node.get_clock().now().nanoseconds * 1e-9 - stamp
    if abs(age) > .25 or any(math.hypot(x-r[1],y-r[2])<.23 for r in rows):
        return
    pose = msg.pose.pose
    q = pose.orientation
    angle = math.atan2(2*(q.w*q.z+q.x*q.y),1-2*(q.y*q.y+q.z*q.z))
    dx,dy = pose.position.x-x,pose.position.y-y
    err = math.atan2(math.sin(angle-yaw),math.cos(angle-yaw))
    rows.append([stamp,x,y,yaw,pose.position.x,pose.position.y,angle,math.hypot(dx,dy),abs(math.degrees(err)),age])
    print(rows[-1],flush=True)
node.create_subscription(PoseWithCovarianceStamped,'/amcl_pose',collect,10)
while len(rows)<5:
    rclpy.spin_once(node)
with Path(sys.argv[1]).open('w') as stream:
    writer=csv.writer(stream)
    writer.writerow(['sim_s','gz_x','gz_y','gz_yaw_rad','amcl_x','amcl_y','amcl_yaw_rad','position_error_m','heading_error_deg','clock_offset_s'])
    writer.writerows(rows)
node.destroy_node()
rclpy.shutdown()
