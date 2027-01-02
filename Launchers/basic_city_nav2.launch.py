import os

from ament_index_python.packages import get_package_share_directory
from launch import LaunchDescription
from launch.actions import IncludeLaunchDescription
from launch.launch_description_sources import PythonLaunchDescriptionSource
from launch_ros.actions import Node


def generate_launch_description():
    ros_gz_sim = get_package_share_directory("ros_gz_sim")

    world_file_name = "basic_city.world"
    worlds_dir = "/opt/jderobot/Scenes"
    world_path = os.path.join(worlds_dir, world_file_name)

    params_file = "/resources/exercises/global_navigation/nav2_config.yaml"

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
        arguments=[
            "/autonomous_car/cmd_vel@geometry_msgs/msg/TwistStamped]gz.msgs.Twist"
        ],
        remappings=[("/autonomous_car/cmd_vel", "/cmd_vel")],
        output="screen",
    )

    # The car's odometry plugin publishes odom -> chassis_link on its own Gazebo topic
    odom_tf_bridge = Node(
        package="ros_gz_bridge",
        executable="parameter_bridge",
        arguments=["/model/autonomous_car/pose@tf2_msgs/msg/TFMessage[gz.msgs.Pose_V"],
        remappings=[("/model/autonomous_car/pose", "/tf")],
        output="screen",
    )

    # Same frame: the car's odometry counts from the world origin
    map_to_odom = Node(
        package="tf2_ros",
        executable="static_transform_publisher",
        arguments=["--frame-id", "map", "--child-frame-id", "odom"],
        output="screen",
    )

    # Map server and navigation. The car has no sensors, so there is no AMCL.
    nav2 = IncludeLaunchDescription(
        PythonLaunchDescriptionSource(
            os.path.join(
                get_package_share_directory("nav2_bringup"),
                "launch",
                "bringup_launch.py",
            )
        ),
        launch_arguments={
            "use_sim_time": "True",
            "map": "/resources/exercises/global_navigation/maps/map.yaml",
            "params_file": params_file,
            "use_localization": "False",
            "serve_static_map": "True",
            "use_keepout_zones": "False",
            "use_speed_zones": "False",
        }.items(),
    )

    ld = LaunchDescription()
    ld.add_action(gazebo_server)
    ld.add_action(world_entity_cmd)
    ld.add_action(gz_ros2_bridge)
    ld.add_action(cmd_vel_bridge)
    ld.add_action(odom_tf_bridge)
    ld.add_action(map_to_odom)
    ld.add_action(nav2)
    return ld
