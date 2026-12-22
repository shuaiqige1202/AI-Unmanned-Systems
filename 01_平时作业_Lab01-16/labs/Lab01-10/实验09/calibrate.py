"""在本目录执行 PYTHONNOUSERSITE=1 python3 calibrate.py"""

from pathlib import Path
import argparse
import cv2 as cv
import numpy as np
import yaml

parser = argparse.ArgumentParser(description="等边方格平面标定")
parser.add_argument(
    "--use-recorded", action="store_true", help="使用已保存的实测角点复核全部十一张"
)
parser.add_argument("--size", type=int, nargs=2, default=(9, 6))
parser.add_argument("--square", type=float, help="如已实测，可指定单格边长（米）")
parser.add_argument("--output", type=Path, default=Path("实拍相机.yaml"))
parser.add_argument("images", nargs="*", default=[])
args = parser.parse_args()
if args.images and args.use_recorded:
    parser.error("指定新照片时，请去掉 --use-recorded")
if not args.images and Path("observations.npz").is_file():
    args.use_recorded = True
if not args.images and not args.use_recorded:
    args.images = sorted(Path("photos").glob("*.png"))
cols, rows = args.size
if args.square is not None and args.square <= 0:
    parser.error("方格边长必须为正")
grid = np.zeros((cols * rows, 3), np.float32)
grid[:, :2] = np.mgrid[:cols, :rows].T.reshape(-1, 2) * (args.square or 1)
names, corners, size = [], [], None
if args.use_recorded:
    if (cols, rows) != (9, 6):
        parser.error("已保存的是 9 × 6 内角点")
    size = (1920, 1440)
    with np.load("observations.npz", allow_pickle=False) as obs:
        names = sorted(obs.files)
        corners = [obs[n] for n in names]
for path in ([] if args.use_recorded else args.images):
    gray = cv.imread(str(path), cv.IMREAD_GRAYSCALE)
    if gray is None or (size and size != gray.shape[::-1]):
        raise ValueError(f"图片缺失或尺寸不一致 {path}")
    size = gray.shape[::-1]
    ok, pts = cv.findChessboardCornersSB(gray, (cols, rows))
    if not ok:
        print("未找到完整棋盘", path)
        continue
    names.append(str(path))
    corners.append(pts)
if len(names) < 3:
    raise ValueError("至少需要三个有效视角")
rms, K, D, rotations, translations = cv.calibrateCamera(
    [grid] * len(names), corners, size, None, None
)
errors = {}
out = Path("corners")
out.mkdir(exist_ok=True)
for name, observed, rot, trans in zip(names, corners, rotations, translations):
    predicted = cv.projectPoints(grid, rot, trans, K, D)[0]
    errors[name] = float(np.linalg.norm(observed - predicted) / np.sqrt(len(grid)))
    if args.use_recorded:
        continue
    frame = cv.imread(name)
    cv.drawChessboardCorners(frame, (cols, rows), observed, True)
    assert cv.imwrite(
        str(out / (Path(name).stem + ".jpg")),
        cv.resize(frame, None, fx=0.5, fy=0.5, interpolation=cv.INTER_AREA),
    )
assert np.isclose(rms, np.sqrt(np.mean(np.square(list(errors.values())))))
data = dict(
    width=size[0],
    height=size[1],
    opencv=cv.__version__,
    inner_corners=[cols, rows],
    square_m=args.square,
    distortion_model="plumb_bob",
    K=K.tolist(),
    D=D.flatten().tolist(),
    rms_px=float(rms),
    images=names,
    per_view_rms_px=errors,
)
args.output.write_text(yaml.safe_dump(data, sort_keys=False, allow_unicode=True))
print(args.output, len(names), "views, RMS", rms, "px")
