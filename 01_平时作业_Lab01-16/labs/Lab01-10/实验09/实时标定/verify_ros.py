"""重新计算各姿态的覆盖率，使用原始 ROS 接受条件。"""
from pathlib import Path
import numpy as np
from camera_calibration.calibrator import ChessboardInfo, MonoCalibrator
root=Path(__file__).resolve().parent
with np.load(root/'live_corners.npz') as a:
    pts=a['corners']
    size=tuple(map(int,a['size']))
board=ChessboardInfo(n_cols=9,n_rows=6,dim=1.)
c=MonoCalibrator([board], name='lab09_webcam')
c.size=size
for q in pts:
    params=c.get_parameters(q,None,board,size)
    assert c.is_good_sample(params,q,None,None,None)
    c.db.append((params,None))
    c.good_corners.append((q,None,board))
print(len(pts),[(name,round(progress*100,1)) for name,_,_,progress in c.compute_goodenough()])
print('ROS ready:',c.goodenough)
if c.goodenough:
    c.cal_fromcorners(c.good_corners)
    if (root/'live.yaml').exists():
        assert (root/'live.yaml').read_text()==c.yaml()
    else:
        (root/'live.yaml').write_text(c.yaml())
