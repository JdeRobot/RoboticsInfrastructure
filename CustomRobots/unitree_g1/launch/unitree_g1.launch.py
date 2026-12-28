import os

from ament_index_python.packages import get_package_share_directory
from launch import LaunchDescription
from launch.actions import DeclareLaunchArgument, IncludeLaunchDescription, TimerAction
from launch.launch_description_sources import PythonLaunchDescriptionSource
from launch.substitutions import LaunchConfiguration
from launch_ros.actions import Node

JOINTS = [
    "left_hip_pitch_joint",
    "left_hip_roll_joint",
    "left_hip_yaw_joint",
    "left_knee_joint",
    "left_ankle_pitch_joint",
    "left_ankle_roll_joint",
    "right_hip_pitch_joint",
    "right_hip_roll_joint",
    "right_hip_yaw_joint",
    "right_knee_joint",
    "right_ankle_pitch_joint",
    "right_ankle_roll_joint",
    "waist_yaw_joint",
    "waist_roll_joint",
    "waist_pitch_joint",
    "left_shoulder_pitch_joint",
    "left_shoulder_roll_joint",
    "left_shoulder_yaw_joint",
    "left_elbow_joint",
    "left_wrist_roll_joint",
    "left_wrist_pitch_joint",
    "left_wrist_yaw_joint",
    "right_shoulder_pitch_joint",
    "right_shoulder_roll_joint",
    "right_shoulder_yaw_joint",
    "right_elbow_joint",
    "right_wrist_roll_joint",
    "right_wrist_pitch_joint",
    "right_wrist_yaw_joint",
]


def generate_launch_description():
    model_file = os.path.join(
        get_package_share_directory("custom_robots"),
        "models",
        "unitree_g1",
        "model.sdf",
    )

    # The policy manager must be running before the robot appears or it falls
    locomotion = IncludeLaunchDescription(
        PythonLaunchDescriptionSource(
            os.path.join(
                get_package_share_directory("g1_locomotion"),
                "launch",
                "policy_manager.launch.py",
            )
        )
    )

    bridge_args = [
        "/g1/joint_states@sensor_msgs/msg/JointState[gz.msgs.Model",
        "/g1/imu/pelvis@sensor_msgs/msg/Imu[gz.msgs.IMU",
        "/g1/imu/torso@sensor_msgs/msg/Imu[gz.msgs.IMU",
        "/g1/pelvis/odometry@nav_msgs/msg/Odometry[gz.msgs.Odometry",
        "/g1/camera/image_raw@sensor_msgs/msg/Image[gz.msgs.Image",
        "/g1/camera/camera_info@sensor_msgs/msg/CameraInfo[gz.msgs.CameraInfo",
    ] + [f"/g1/cmd_pos/{joint}@std_msgs/msg/Float64]gz.msgs.Double" for joint in JOINTS]

    gz_ros2_bridge = Node(
        package="ros_gz_bridge",
        executable="parameter_bridge",
        arguments=bridge_args,
        output="screen",
    )

    gz_spawn_entity = Node(
        package="ros_gz_sim",
        executable="create",
        arguments=[
            "-file",
            model_file,
            "-name",
            LaunchConfiguration("entity"),
            "-allow_renaming",
            "true",
            "-x",
            LaunchConfiguration("x"),
            "-y",
            LaunchConfiguration("y"),
            "-z",
            LaunchConfiguration("z"),
            "-R",
            LaunchConfiguration("R"),
            "-P",
            LaunchConfiguration("P"),
            "-Y",
            LaunchConfiguration("Y"),
        ],
        output="screen",
    )

    return LaunchDescription(
        [
            DeclareLaunchArgument("x", default_value="0"),
            DeclareLaunchArgument("y", default_value="0"),
            DeclareLaunchArgument("z", default_value="0.8"),
            DeclareLaunchArgument("R", default_value="0"),
            DeclareLaunchArgument("P", default_value="0"),
            DeclareLaunchArgument("Y", default_value="0"),
            DeclareLaunchArgument("entity", default_value="g1"),
            locomotion,
            gz_ros2_bridge,
            TimerAction(period=2.0, actions=[gz_spawn_entity]),
        ]
    )
