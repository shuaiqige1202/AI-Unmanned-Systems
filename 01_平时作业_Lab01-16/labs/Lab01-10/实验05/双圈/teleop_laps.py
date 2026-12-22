import time,math,pexpect,subprocess,sys
import rclpy
from nav_msgs.msg import Odometry
from rclpy.qos import qos_profile_sensor_data
rclpy.init()
n=rclpy.create_node("teleop_monitor")
state=[]
def cb(m):
 p=m.pose.pose
 state[:]=[p.position.x,p.position.y,2*math.atan2(p.orientation.z,p.orientation.w)]
n.create_subscription(Odometry,'/odom',cb,qos_profile_sensor_data)
def wait(dt):
 end=time.monotonic()+dt
 while time.monotonic()<end:rclpy.spin_once(n,timeout_sec=.04)
proc=pexpect.spawn('ros2',['run','turtlebot3_teleop','teleop_keyboard'],encoding='utf-8',timeout=14)
proc.expect('CTRL-C')
proc.delaybeforesend=.008
import threading
def drain():
 while True:
  try: proc.read_nonblocking(4096,timeout=0.1)
  except pexpect.TIMEOUT: pass
  except (pexpect.EOF, OSError): break
reader=threading.Thread(target=drain,daemon=True);reader.start()
def keys(s):
 for k in s:proc.send(k)
def save(k):
 keys('s');wait(1.5)
 print('map',k,state,flush=True)
 subprocess.run(['ros2','run','nav2_map_server','map_saver_cli','-f',k,'--ros-args','-p','save_map_timeout:=10.0'],check=True)
 wait(.4)
try:
 wait(1);assert state and math.hypot(state[0]+1.58,state[1]+1.58)<.18, 'Check odometry and spawn pose';print('start',state,flush=True)
 for lap in (1,2):
  for x,y in [(1.58,-1.58),(1.58,1.58),(-1.58,1.58),(-1.58,-1.58)]:
   end=time.monotonic()+120
   moving=False
   while time.monotonic()<end:
    wait(.035)
    dx=x-state[0];dy=y-state[1];dist=math.hypot(dx,dy)
    if dist<.068:break
    err=math.remainder(math.atan2(dy,dx)-state[2],2*math.pi)
    if abs(err)>.10:
     if moving:keys('s');moving=False;wait(.2);continue
     keys('s'+('a' if err>0 else 'd')*9+'.'*10)
     wait(min(.75,max(.04,abs(err)*.72)));keys('s');wait(.16)
    elif not moving or time.monotonic()-last>3:
     keys('w'*26+'.'*26);moving=True;last=time.monotonic();wait(.08)
   else:raise RuntimeError(state)
   keys('s');wait(.3);print('corner',lap,state,flush=True)
  save('lap'+str(lap))
finally:
 keys('s');proc.sendcontrol('c');reader.join(timeout=3);proc.close(force=True);n.destroy_node();rclpy.shutdown()
