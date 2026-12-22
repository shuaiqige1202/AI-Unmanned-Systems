from pathlib import Path
import time,sys,cv2 as cv,numpy as np,rclpy
from cv_bridge import CvBridge
from sensor_msgs.msg import Image
from camera_calibration.calibrator import ChessboardInfo, MonoCalibrator
out=Path(__file__).resolve().parent
if (out/"live.yaml").exists() or ((out/"live_corners.npz").exists() and "--resume" not in sys.argv):
    raise SystemExit("请在新目录采集，避免覆盖已有标定数据")
v=cv.VideoCapture('pipewiresrc path='+str(int(sys.argv[1]))+' ! video/x-raw,format=YUY2,width=640,height=480,framerate=30/1 ! videoconvert ! video/x-raw,format=BGR ! appsink max-buffers=1 drop=true sync=false',cv.CAP_GSTREAMER)
assert v.isOpened()
rclpy.init()
node=rclpy.create_node('lab9_live_local')
bridge=CvBridge()
p=node.create_publisher(Image,'/image_raw',1)
msgs=[]
sub=node.create_subscription(Image,'/image_raw',msgs.append,1)
board=ChessboardInfo(n_cols=9,n_rows=6,dim=1.)
c=MonoCalibrator([board],name='lab09_webcam')
if '--resume' in sys.argv and (out/'live_corners.npz').exists():
    with np.load(out/'live_corners.npz') as data:
        assert tuple(data['size'])==(640,480)
        for corners in data['corners']:
            params=c.get_parameters(corners,None,board,(640,480))
            c.db.append((params,None))
            c.good_corners.append((corners,None,board))
cv.namedWindow('Lab 9 - Live calibration',cv.WINDOW_NORMAL)
cv.resizeWindow('Lab 9 - Live calibration',800,600)
start=time.monotonic();last=-10;count=len(c.db);det=0
try:
 while time.monotonic()-start<140:
    ok,f=v.read()
    if not ok:raise RuntimeError('empty stream')
    g=cv.cvtColor(f,cv.COLOR_BGR2GRAY)
    msg=bridge.cv2_to_imgmsg(g,'mono8')
    msg.header.stamp=node.get_clock().now().to_msg()
    p.publish(msg)
    rclpy.spin_once(node,timeout_sec=.15)
    if not msgs: continue
    res=c.handle_msg(msgs.pop())
    seen=c.last_frame_corners is not None
    det+=int(seen)
    im=res.scrib
    if len(c.db)>count:
        count=len(c.db)
        np.savez_compressed(out/'live_corners.npz',corners=np.stack([a[0] for a in c.good_corners]),size=g.shape[::-1])
    label=('FOUND' if seen else 'Show full 9 x 6 inner corners')+' | Samples: '+str(count)
    cv.rectangle(im,(0,0),(640,31),(30,30,30),-1)
    cv.putText(im,label,(8,21),cv.FONT_HERSHEY_SIMPLEX,.57,(60,255,120) if seen else (50,210,255),1,cv.LINE_AA)
    progress='  '.join('%s %d%%'%(x[0],x[3]*100) for x in (res.params or []))
    cv.putText(im,progress,(8,467),cv.FONT_HERSHEY_SIMPLEX,.5,(0,255,0),1)
    cv.imshow('Lab 9 - Live calibration',im)
    if cv.waitKey(40) in (27,113):break
    if time.monotonic()-last>5:
        last=time.monotonic();print(round(last-start),'frames with corners:',det,'samples:',count,progress,flush=True)
    if c.goodenough and count>=8:
        c.size=(640,480)
        c.cal_fromcorners(c.good_corners)
        if np.isfinite(c.intrinsics).all() and np.isfinite(c.distortion).all():
            (out/'live.yaml').write_text(c.yaml())
            print('CALIBRATED')
        break
finally:
 v.release();cv.destroyAllWindows();node.destroy_node();rclpy.shutdown()
