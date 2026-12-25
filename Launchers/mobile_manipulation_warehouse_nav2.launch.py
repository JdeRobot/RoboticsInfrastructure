import os

from ament_index_python.packages import get_package_share_directory
from launch import LaunchDescription
from launch.actions import (
    ExecuteProcess,
    IncludeLaunchDescription,
    SetEnvironmentVariable,
    AppendEnvironmentVariable,
)
from launch.launch_description_sources import PythonLaunchDescriptionSource
from launch_ros.actions import Node


def generate_launch_description():
    ros_gz_sim = get_package_share_directory("ros_gz_sim")
    package_dir = get_package_share_directory("custom_robots")

    world_file_name = "mobile_manipulation_warehouse.world"
    worlds_dir = "/opt/jderobot/Scenes"
    world_path = os.path.join(worlds_dir, world_file_name)

    # The Robotiq gripper meshes use package:// URIs
    robotiq_resource_path = AppendEnvironmentVariable(
        name="GZ_SIM_RESOURCE_PATH",
        value=os.path.dirname(get_package_share_directory("robotiq_description")),
    )

    gazebo_server = IncludeLaunchDescription(
        PythonLaunchDescriptionSource(
            os.path.join(ros_gz_sim, "launch", "gz_sim.launch.py")
        ),
        launch_arguments={
            "gz_args": ["-s -v4 ", world_path],
            "on_exit_shutdown": "true",
        }.items(),
    )

    world_entity_cmd = Node(
        package="ros_gz_sim",
        executable="create",
        arguments=["-name", "world", "-file", world_path],
        output="screen",
    )

    gz_ros2_bridge = Node(
        package="ros_gz_bridge",
        executable="parameter_bridge",
        arguments=[
            "/clock@rosgraph_msgs/msg/Clock[gz.msgs.Clock",
        ],
        output="screen",
    )

    # Nav2 publishes on /cmd_vel while the robot listens on its namespaced topic
    cmd_vel_bridge = Node(
        package="ros_gz_bridge",
        executable="parameter_bridge",
        arguments=["/mmo500/cmd_vel@geometry_msgs/msg/TwistStamped]gz.msgs.Twist"],
        remappings=[("/mmo500/cmd_vel", "/cmd_vel")],
        output="screen",
    )

    params_file = os.path.join(
        package_dir,
        "models",
        "mmo500",
        "params",
        "nav2_config.yaml",
    )

    # Localization and navigation, started again after every reset of the simulation
    nav2 = ExecuteProcess(
        cmd=[
            "python3",
            "/home/ws/src/CustomRobots/mmo500/scripts/nav2_bringup.py",
            "use_sim_time:=True",
            "map:=/resources/exercises/mobile_manipulation/maps/map.yaml",
            f"params_file:={params_file}",
            "use_keepout_zones:=False",
            "use_speed_zones:=False",
        ],
        output="screen",
    )

    ld = LaunchDescription()
    ld.add_action(robotiq_resource_path)
    ld.add_action(gazebo_server)
    ld.add_action(world_entity_cmd)
    ld.add_action(gz_ros2_bridge)
    ld.add_action(cmd_vel_bridge)
    ld.add_action(nav2)

    return ld
