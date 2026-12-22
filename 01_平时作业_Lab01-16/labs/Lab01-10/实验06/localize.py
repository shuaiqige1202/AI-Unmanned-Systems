import subprocess as sp, sys, time, math,csv
from pathlib import Path
import numpy as np
import matplotlib.pyplot as plt
import rclpy
from nav2_simple_commander.robot_navigator import BasicNavigator, TaskResult
from geometry_msgs.msg import PoseStamped, PoseWithCovarianceStamped
from nav2_msgs.msg import ParticleCloud
from std_srvs.srv import Empty
from rclpy.qos import qos_profile_sensor_data
from rclpy.parameter import Parameter
out=Path(__file__).resolve().parent
rclpy.init()
n=BasicNavigator('localization_survey')
n.set_parameters([Parameter('use_sim_time',value=True)])
cloud=[]; estimates=[]
n.create_subscription(ParticleCloud,'/particle_cloud',cloud.append,qos_profile_sensor_data)
n.create_subscription(PoseWithCovarianceStamped,'/amcl_pose',estimates.append,10)
client=n.create_client(Empty,'/request_nomotion_update')
def spin(sec):
    end=time.monotonic()+sec
    while time.monotonic()<end:rclpy.spin_once(n,timeout_sec=.1)
def particles(label):
    if not cloud:return
    dots=cloud[-1].particles
    xy=np.array([(p.pose.position.x,p.pose.position.y) for p in dots])
    plt.figure();plt.scatter(*xy.T,s=3,alpha=.4);plt.axis('equal');plt.xlabel('map x (m)');plt.ylabel('map y (m)');plt.title(f'AMCL particles, n={len(dots)}');plt.savefig(out/(label+'.png'));plt.close()
for limit in [2000,5000]:
    if limit != 2000:
        try:
            sp.run(['ros2','param','set','/amcl','max_particles',str(limit)],check=True,timeout=8)
        except sp.TimeoutExpired:
            pass
    actual=sp.check_output(['ros2','param','get','/amcl','max_particles'],text=True,timeout=10)
    if int(actual.split()[-1])!=limit:raise RuntimeError(actual)
    sp.run(['gz','model','-m','waffle_pi','-x','-2','-y','-.5','-z','.01','-Y','0'],check=True)
    p=PoseWithCovarianceStamped();p.header.frame_id='map';p.pose.pose.position.x=-1.8;p.pose.pose.position.y=-.45;p.pose.pose.orientation.w=1.
    p.pose.covariance[0]=p.pose.covariance[7]=.055;p.pose.covariance[35]=.08
    pub=n.create_publisher(PoseWithCovarianceStamped,'/initialpose',10);spin(1);pub.publish(p);spin(2)
    if limit==2000:particles('初始粒子')
    with (out/f'定位{limit}.csv').open('w') as f:
        w=csv.writer(f);w.writerow(['point','gz_x','gz_y','gz_yaw','amcl_x','amcl_y','amcl_yaw','error_m','error_deg','reached'])
        for i,(x,y) in enumerate([(-1.5,-.5),(-1.45,.1),(-1.5,.65),(-2,.5),(-2,-.5)]):
            g=PoseStamped();g.header.frame_id='map';g.pose.position.x=float(x);g.pose.position.y=float(y);g.pose.orientation.w=1.
            n.goToPose(g)
            while not n.isTaskComplete(): pass
            spin(.8);estimates.clear()
            for attempt in range(8):
                client.call_async(Empty.Request());spin(.4)
                if estimates:break
            if not estimates:raise RuntimeError('no fresh AMCL pose')
            tx,ty,_,_,_,ta=map(float,sp.check_output(['gz','model','-m','waffle_pi','-p'],text=True).split())
            e=estimates[-1].pose.pose;q=e.orientation;a=2*math.atan2(q.z,q.w)
            w.writerow([i+1,tx,ty,ta,e.position.x,e.position.y,a,math.hypot(tx-e.position.x,ty-e.position.y),abs(math.degrees(math.remainder(ta-a,2*math.pi))),n.getResult()==TaskResult.SUCCEEDED]);f.flush()
            if i==4 and limit==2000:particles('巡航后粒子')
