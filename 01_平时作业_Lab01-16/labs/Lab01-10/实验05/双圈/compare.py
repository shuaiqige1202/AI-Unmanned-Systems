"""以地图原点换算各占据格中心，比较两圈的空间重合度。"""
from pathlib import Path
import numpy as np
import yaml, cv2

def points(name, base=Path(__file__).parent):
    meta = yaml.safe_load((base / (name + '.yaml')).read_text())
    assert meta['origin'][2] == 0 and meta['resolution'] == .05
    im = cv2.imread(str(base / meta['image']), 0)
    y, x = np.where(im < 65)
    return np.column_stack((x+.5, im.shape[0]-y-.5))*.05 + meta['origin'][:2]

def distances(a, b):
    return np.linalg.norm(a[:,None,:]-b[None,:,:], axis=2).min(axis=1)

if __name__ == '__main__':
    import sys
    folder = Path(sys.argv[1]) if len(sys.argv) > 1 else Path(__file__).parent
    a, b = points("lap1", folder), points("lap2", folder)
    for name, d in [('1→2', distances(a,b)), ('2→1', distances(b,a))]:
        print(f'{name}  占据格 {len(d)}  5 cm 内 {np.mean(d<=.050001):.2%}  '
              f'10 cm 内 {np.mean(d<=.100001):.2%}  P95 {np.percentile(d,95)*100:.2f} cm')
