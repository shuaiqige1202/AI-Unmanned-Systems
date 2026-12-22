"""在官方 Gazebo 世界的四条走廊内，以里程计闭环走三次 2 m 方形。"""
import csv
import math
from pathlib import Path
import subprocess
import time
import rclpy
from rclpy.node import Node
from nav_msgs.msg import Odometry
from geometry_msgs.msg import Twist
from rclpy.qos import qos_profile_sensor_data
out=Path(__file__).parent
rclpy.init()
n=Node('square_odometry')
state=[]
def receive(msg):
    p=msg.pose.pose
    state[:]=[p.position.x,p.position.y,2*math.atan2(p.orientation.z,p.orientation.w)]
n.create_subscription(Odometry,'/odom',receive,qos_profile_sensor_data)
pub=n.create_publisher(Twist,'/cmd_vel',10)
def drive(v,w):
    m=Twist();m.linear.x=v;m.angular.z=w;pub.publish(m)
def truth():
    return list(map(float,subprocess.check_output(['gz','model','-m','waffle_pi','-p'],text=True).split()))[:2]
while not state:rclpy.spin_once(n)
with (out/'方形漂移.csv').open('w') as f:
    w=csv.writer(f)
    w.writerow(['trial','start_gz_x','start_gz_y','start_odom_x','start_odom_y','end_gz_x','end_gz_y','end_odom_x','end_odom_y','closure_m','odom_displacement_error_m'])
    try:
        for lap in range(1,4):
            start=truth(); odom=state[:2]
            for x,y in [(.5,-1.5),(.5,.5),(-1.5,.5),(-1.5,-1.5)]:
                deadline=time.monotonic()+100
                while True:
                    rclpy.spin_once(n,timeout_sec=.2)
                    dx,dy=x-state[0],y-state[1]
                    distance=math.hypot(dx,dy)
                    if distance<.045:break
                    if time.monotonic()>deadline:raise RuntimeError(f'无法到达 {(x,y)} 位姿 {state}')
                    angle=math.remainder(math.atan2(dy,dx)-state[2],2*math.pi)
                    drive(min(.25,distance*.9) if abs(angle)<.3 else 0.,max(-1.,min(1.,angle*2)))
                drive(0.,0.)
            time.sleep(.3);rclpy.spin_once(n);end=truth();ex,ey=state[:2]
            err=math.hypot((ex-odom[0])-(end[0]-start[0]),(ey-odom[1])-(end[1]-start[1]))
            w.writerow([lap,*start,*odom,*end,ex,ey,math.dist(start,end),err]);f.flush()
    finally:drive(0.,0.)
