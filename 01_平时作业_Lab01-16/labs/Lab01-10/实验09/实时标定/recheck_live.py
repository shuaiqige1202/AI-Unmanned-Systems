"""从本机前置摄像头角点复核内参与畸变。"""
from pathlib import Path
import numpy as np
import cv2
import yaml

base = Path(__file__).resolve().parent
with np.load(base/'live_corners.npz',allow_pickle=False) as data:
    points = data['corners']
    size = tuple(map(int,data['size']))
assert points.shape[1:]==(54,1,2) and len(points)>=8 and np.isfinite(points).all()
obj = np.zeros((54,1,3),np.float32)
obj[:,0,:2] = np.mgrid[:6,:9].reshape(2,-1).T
rms,K,D,R,T,std,_,errors = cv2.calibrateCameraExtended([obj]*len(points),list(points),size,None,None)
print('size',size,'views',len(points),'RMS',round(rms,4),'px')
print('K',K.round(4),'D',D.round(6))
print('std fx fy cx cy',std.ravel()[:4].round(3))
print('per-view RMS',errors.round(3).flatten())
if (base/'live.yaml').exists():
    doc=yaml.safe_load((base/'live.yaml').read_text())
    assert (doc['image_width'],doc['image_height'])==size
    np.testing.assert_allclose(K.ravel(),doc['camera_matrix']['data'],atol=.001)
    np.testing.assert_allclose(D.ravel(),doc['distortion_coefficients']['data'],atol=.0001)
    print('ROS K, D verified')
