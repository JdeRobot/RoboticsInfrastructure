import os

from ament_index_python.packages import get_package_share_directory
from launch import LaunchDescription
from launch.actions import IncludeLaunchDescription
from launch.launch_description_sources import PythonLaunchDescriptionSource
from launch_ros.actions import Node


def generate_launch_description():
    ros_gz_sim = get_package_share_directory("ros_gz_sim")
    nav2_bringup = get_package_share_directory("nav2_bringup")
    package_dir = get_package_share_directory("custom_robots")

    world_file_name = "basic_city.world"
    worlds_dir = "/opt/jderobot/Scenes"
    world_path = os.path.join(worlds_dir, world_file_name)

    params_file = os.path.join(
        package_dir,
        "models",
        "autonomous_car",
        "params",
        "nav2_config.yaml",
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

    # Nav2 publishes on /cmd_vel while the car listens on its namespaced topic
    cmd_vel_bridge = Node(
        package="ros_gz_bridge",
        executable="parameter_bridge",
        arguments=["/autonomous_car/cmd_vel@geometry_msgs/msg/Twist]gz.msgs.Twist"],
        remappings=[("/autonomous_car/cmd_vel", "/cmd_vel")],
        output="screen",
    )

    # odom -> base_link from the car's odometry plugin (spawned with nav2:=true)
    odom_tf_bridge = Node(
        package="ros_gz_bridge",
        executable="parameter_bridge",
        arguments=["/model/autonomous_car/pose@tf2_msgs/msg/TFMessage[gz.msgs.Pose_V"],
        remappings=[("/model/autonomous_car/pose", "/tf")],
        output="screen",
    )

    # The car's odometry is measured from the world origin, so map and odom
    # coincide whatever the spawn pose.
    map_to_odom = Node(
        package="tf2_ros",
        executable="static_transform_publisher",
        arguments=["--frame-id", "map", "--child-frame-id", "odom"],
        output="screen",
    )

    # Map server only: the car has no sensors, so there is no AMCL.
    map_server = Node(
        package="nav2_map_server",
        executable="map_server",
        name="map_server",
        parameters=[params_file],
        output="screen",
    )

    map_server_lifecycle = Node(
        package="nav2_lifecycle_manager",
        executable="lifecycle_manager",
        name="lifecycle_manager_localization",
        parameters=[
            {"use_sim_time": True},
            {"autostart": True},
            {"node_names": ["map_server"]},
        ],
        output="screen",
    )

    navigation_cmd = IncludeLaunchDescription(
        PythonLaunchDescriptionSource(
            os.path.join(nav2_bringup, "launch", "navigation_launch.py")
        ),
        launch_arguments={
            "use_sim_time": "true",
            "params_file": params_file,
        }.items(),
    )

    ld = LaunchDescription()
    ld.add_action(gazebo_server)
    ld.add_action(world_entity_cmd)
    ld.add_action(gz_ros2_bridge)
    ld.add_action(cmd_vel_bridge)
    ld.add_action(odom_tf_bridge)
    ld.add_action(map_to_odom)
    ld.add_action(map_server)
    ld.add_action(map_server_lifecycle)
    ld.add_action(navigation_cmd)
    return ld
