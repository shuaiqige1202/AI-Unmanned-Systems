"""把同一帧的图像和控制数据一起交给本机控制台。"""
import os, json
from pathlib import Path
import cv2

def publish(frame, row):
    folder = os.environ.get("NAV_PANEL_DIR")  # 普通命令行仍使用原有显示窗口
    if not folder:
        return False
    tmp = Path(folder) / "frame.tmp"
    ok, jpg = cv2.imencode(".jpg", frame, [cv2.IMWRITE_JPEG_QUALITY, 90])
    if ok:
        tmp.write_bytes(json.dumps(row).encode() + b"\n" + jpg.tobytes())
        tmp.replace(tmp.with_name("live"))  # 原子替换，避免读取半张图
    return True
