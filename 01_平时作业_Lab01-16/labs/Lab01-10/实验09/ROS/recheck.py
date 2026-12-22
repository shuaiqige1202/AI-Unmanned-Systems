"""从 ROS 标定器接受的角点独立复算，无须原始浏览器画面。"""
from pathlib import Path
import cv2
import numpy as np
import yaml

base = Path(__file__).parent
p = np.load(base / 'accepted.npz')['corners']
if p.shape != (8, 54, 1, 2):
    raise ValueError(p.shape)
q = np.zeros((54, 3), np.float32)
q[:, :2] = np.mgrid[:9, :6].T.reshape(-1, 2)
rms, k, d, *_ = cv2.calibrateCamera([q]*len(p), list(p), (1920, 1440), None, None)
saved = yaml.safe_load((base / 'camera_ros.yaml').read_text())
np.testing.assert_allclose(k.flatten(), saved['camera_matrix']['data'], atol=.001)
np.testing.assert_allclose(d.flatten(), saved['distortion_coefficients']['data'], atol=.00001)
print(f'ROS replay: {len(p)} views, RMS {rms:.4f} px')
