"""用十张照片估计内参，只对留出的照片求外参并计算重投影 RMS。"""
from pathlib import Path
import cv2
import numpy as np

grid = np.zeros((54, 3), np.float32)
grid[:, :2] = np.mgrid[:9, :6].T.reshape(-1, 2)
with np.load(Path(__file__).with_name('observations.npz')) as obs:
    data = {name: obs[name].reshape(-1, 1, 2) for name in sorted(obs.files)}
errors = []
for name, pts in data.items():
    train = [v for k,v in data.items() if k != name]
    _, k, d, *_ = cv2.calibrateCamera([grid]*len(train), train, (1920,1440), None, None)
    ok, r, t = cv2.solvePnP(grid, pts, k, d)
    if not ok:
        raise ValueError(name)
    pred = cv2.projectPoints(grid, r, t, k, d)[0]
    rms = np.sqrt(np.mean(np.sum((pred-pts)**2, axis=-1)))
    errors.append(rms)
    print(f'{name}  fx={k[0,0]:.2f}  fy={k[1,1]:.2f}  RMS={rms:.3f} px')
print(f'Median={np.median(errors):.3f} px   Max={max(errors):.3f} px')
