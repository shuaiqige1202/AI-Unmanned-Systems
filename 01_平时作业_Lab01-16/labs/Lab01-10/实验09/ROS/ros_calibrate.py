"""通过 ROS 2 回放等分辨率实拍照片，以官方 Humble 标定器复核。"""
import sys,time
from pathlib import Path
import cv2
import rclpy
from sensor_msgs.msg import Image
from cv_bridge import CvBridge
from camera_calibration.camera_calibrator import OpenCVCalibrationNode
from camera_calibration.calibrator import ChessboardInfo
photos=sorted(Path(sys.argv[1]).glob('*.png'))
assert len(photos)>=3
rclpy.init(args=['--ros-args','-r','image:=/image_raw'])
gui=OpenCVCalibrationNode('lab09_checker',[ChessboardInfo(n_cols=9,n_rows=6,dim=1.)],
    service_check=False,camera_name='lab09_replay')
publisher=rclpy.create_node('lab09_camera_replay')
pub=publisher.create_publisher(Image,'/image_raw',5)
bridge=CvBridge()
def send(im):
    m=bridge.cv2_to_imgmsg(im,'mono8')
    m.header.stamp=publisher.get_clock().now().to_msg()
    m.header.frame_id='replay'
    end=time.monotonic()+12
    pub.publish(m)
    while gui.queue_display.empty():
        rclpy.spin_once(gui,timeout_sec=.05)
        if time.monotonic()>end: raise TimeoutError('未收到标定视图')
    display=gui.queue_display.get()
    cv2.imshow('display',display)
    cv2.waitKey(100)
    return display
time.sleep(1)
for path in photos:
    image=cv2.imread(str(path),0)
    assert image.shape==(1440,1920)
    screen=send(image)
    print(path.name,'samples',len(gui.c.db),flush=True)
print('GUI coverage ready:', gui.c.goodenough,'accepted:',len(gui.c.db),flush=True)
cv2.imwrite('coverage.png',screen)
assert len(gui.c.db)>=3
import numpy as np
np.savez_compressed("accepted.npz",corners=np.stack([x[0] for x in gui.c.good_corners]))
gui.c.do_calibration()
Path('camera_ros.yaml').write_text(gui.c.yaml())
gui.c.report()
screen=send(image)
cv2.imwrite('rectified.png',screen)
cv2.waitKey(4500)
cv2.destroyAllWindows()
publisher.destroy_node()
gui.destroy_node()
rclpy.shutdown()
