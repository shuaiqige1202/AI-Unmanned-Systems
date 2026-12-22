"""加载外置航点参数，选择 FSM 或行为树决策。"""

from pathlib import Path
from launch import LaunchDescription
from launch.actions import DeclareLaunchArgument, ExecuteProcess
from launch.substitutions import LaunchConfiguration
import sys


def generate_launch_description():
    root = Path(__file__).resolve().parent.parent
    return LaunchDescription(
        [
            DeclareLaunchArgument("controller", default_value="src/patrol_system.py"),
            DeclareLaunchArgument("output", default_value="runs/manual"),
            ExecuteProcess(
                cwd=str(root),
                output="screen",
                cmd=[
                    sys.executable,
                    LaunchConfiguration("controller"),
                    LaunchConfiguration("output"),
                    "--ros-args",
                    "--params-file",
                    str(root / "config/patrol.yaml"),
                ],
            ),
        ]
    )
