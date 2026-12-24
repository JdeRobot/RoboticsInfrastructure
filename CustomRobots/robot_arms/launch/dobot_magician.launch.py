from launch.actions import (
    DeclareLaunchArgument,
    OpaqueFunction,
)
from launch.substitutions import LaunchConfiguration
from launch import LaunchDescription
from launch_ros.actions import Node

import os
import xacro
import yaml
from ament_index_python.packages import get_package_share_directory


def load_file(package_name, file_path):
    pkg_path = get_package_share_directory(package_name)
    with open(os.path.join(pkg_path, file_path), "r") as f:
        return f.read()


def load_yaml(package_name, file_path):
    pkg_path = get_package_share_directory(package_name)
    with open(os.path.join(pkg_path, file_path), "r") as f:
        return yaml.safe_load(f)


def launch_setup(context):
    x = LaunchConfiguration("x")
    y = LaunchConfiguration("y")
    z = LaunchConfiguration("z")
    R = LaunchConfiguration("R")
    P = LaunchConfiguration("P")
    Y = LaunchConfiguration("Y")
    end_effector = LaunchConfiguration("end_effector").perform(context)
    has_gripper = end_effector == "gripper"

    package_dir = get_package_share_directory("custom_robots")

    nodes = []

    # =========================
    # ROBOT DESCRIPTION (URDF)
    # =========================
    xacro_file = os.path.join(
        package_dir,
        "models",
        "dobot_magician",
        "dobot_magician.urdf.xacro",
    )

    controllers_file = os.path.join(
        package_dir,
        "config",
        (
            "dobot_magician_controllers.yaml"
            if has_gripper
            else f"dobot_magician_{end_effector}_controllers.yaml"
        ),
    )

    robot_description_content = xacro.process_file(
        xacro_file,
        mappings={
            "name": "dobot_magician",
            "prefix": "",
            "use_fake_hardware": "false",
            "sim_gazebo": "false",
            "sim_gz": "true",
            "simulation_controllers": controllers_file,
            "end_effector": end_effector,
        },
    ).toxml()

    robot_description = {"robot_description": robot_description_content}

    # =========================
    # SRDF (SEMANTIC)
    # =========================
    robot_description_semantic = {
        "robot_description_semantic": load_file(
            "ros2srrc_dobot_magician_moveit2",
            f"config/dobot_magician_{end_effector}.srdf",
        )
    }

    # =========================
    # KINEMATICS
    # =========================
    kinematics_yaml = load_yaml(
        "dobot_magician_gripper_moveit_config", "config/kinematics.yaml"
    )

    kinematics_yaml = {
        "robot_description_kinematics": kinematics_yaml["/**"]["ros__parameters"]
    }

    # =========================
    # CONTROLLERS (MoveIt)
    # =========================
    moveit_controllers = load_yaml(
        "dobot_magician_gripper_moveit_config",
        (
            "config/moveit_controllers.yaml"
            if has_gripper
            else f"config/moveit_controllers_{end_effector}.yaml"
        ),
    )

    ompl_planning = load_yaml(
        "dobot_magician_gripper_moveit_config", "config/ompl_planning.yaml"
    )

    ompl_planning = ompl_planning["/**"]["ros__parameters"]

    moveit_controllers = moveit_controllers["/**"]["ros__parameters"]

    planning_pipelines_config = {
        "planning_pipelines": ["ompl", "pilz_industrial_motion_planner"],
        # Pilz needs an IK solver and the Dobot arm only plans in joint space
        "default_planning_pipeline": "ompl",
        "ompl": {
            "planning_plugins": ["ompl_interface/OMPLPlanner"],
            "request_adapters": [
                "default_planning_request_adapters/ResolveConstraintFrames",
                "default_planning_request_adapters/ValidateWorkspaceBounds",
                "default_planning_request_adapters/CheckStartStateBounds",
                "default_planning_request_adapters/CheckStartStateCollision",
            ],
            "response_adapters": [
                "default_planning_response_adapters/AddTimeOptimalParameterization",
            ],
            "start_state_max_bounds_error": 0.1,
        },
        "pilz_industrial_motion_planner": {
            "planning_plugins": ["pilz_industrial_motion_planner/CommandPlanner"],
            "start_state_max_bounds_error": 0.1,
            "default_planner_config": "PTP",
        },
    }

    move_group_capabilities = {
        "capabilities": "pilz_industrial_motion_planner/MoveGroupSequenceAction "
        "pilz_industrial_motion_planner/MoveGroupSequenceService"
    }

    pilz_cartesian_limits = load_yaml(
        "ros2srrc_robots", "dobot_magician/config/pilz_cartesian_limits.yaml"
    )

    joint_limits_yaml = load_yaml(
        "ros2srrc_robots", "dobot_magician/config/joint_limits.yaml"
    )

    combined_planning = {
        "robot_description_planning": {**joint_limits_yaml, **pilz_cartesian_limits}
    }

    # =========================
    # NODES
    # =========================

    move = Node(
        package="ros2srrc_execution",
        executable="move",
        name="move_action_server",
        output="screen",
        parameters=[
            robot_description,
            combined_planning,
            robot_description_semantic,
            kinematics_yaml,
            moveit_controllers,
            ompl_planning,
            {
                "moveit_controller_manager": "moveit_simple_controller_manager/MoveItSimpleControllerManager"
            },
            {"use_sim_time": True},
            {"ROB_PARAM": "dobot_magician"},
            {"EE_PARAM": "dobot_gripper" if has_gripper else "none"},
            {"ROB_GROUP": "dobot_magician_arm"},
        ],
    )

    robmove = Node(
        package="ros2srrc_execution",
        executable="robmove",
        name="Robmove",
        output="screen",
        parameters=[
            robot_description,
            combined_planning,
            robot_description_semantic,
            kinematics_yaml,
            moveit_controllers,
            ompl_planning,
            {
                "moveit_controller_manager": "moveit_simple_controller_manager/MoveItSimpleControllerManager"
            },
            {"use_sim_time": True},
            {"ROB_PARAM": "dobot_magician"},
            {"ROB_GROUP": "dobot_magician_arm"},
        ],
    )

    robpose = Node(
        package="ros2srrc_execution",
        executable="robpose",
        name="robpose",
        output="screen",
        parameters=[
            robot_description,
            robot_description_semantic,
            kinematics_yaml,
            ompl_planning,
            {"use_sim_time": True},
            {"ROB_PARAM": "dobot_magician"},
            {"ROB_GROUP": "dobot_magician_arm"},
        ],
    )

    nodes.append(move)
    nodes.append(robmove)
    nodes.append(robpose)

    # =========================
    # CORE NODES
    # =========================

    robot_state_publisher = Node(
        package="robot_state_publisher",
        executable="robot_state_publisher",
        parameters=[robot_description, {"use_sim_time": True}],
        output="screen",
    )

    static_tf = Node(
        package="tf2_ros",
        executable="static_transform_publisher",
        arguments=[
            "--x",
            x,
            "--y",
            y,
            "--z",
            z,
            "--roll",
            R,
            "--pitch",
            P,
            "--yaw",
            Y,
            "--frame-id",
            "world",
            "--child-frame-id",
            "base_link",
        ],
    )

    spawn_robot = Node(
        package="ros_gz_sim",
        executable="create",
        arguments=[
            "-topic",
            "robot_description",
            "-name",
            f"dobot_magician_{end_effector}",
            "-x",
            x,
            "-y",
            y,
            "-z",
            z,
            "-R",
            R,
            "-P",
            P,
            "-Y",
            Y,
        ],
        output="screen",
    )

    clock_bridge = Node(
        package="ros_gz_bridge",
        executable="parameter_bridge",
        arguments=["/clock@rosgraph_msgs/msg/Clock[gz.msgs.Clock]"],
        parameters=[{"use_sim_time": True}],
    )

    nodes.append(robot_state_publisher)
    nodes.append(static_tf)
    nodes.append(spawn_robot)
    nodes.append(clock_bridge)

    # =========================
    # CONTROLLERS
    # =========================

    def controller_spawner(controller_name):
        return Node(
            package="controller_manager",
            executable="spawner",
            # Long timeouts because the simulation stays paused after a reset
            arguments=[
                controller_name,
                "--param-file",
                controllers_file,
                "--switch-timeout",
                "3600",
                "--controller-manager-timeout",
                "3600",
                "--service-call-timeout",
                "3660",
            ],
        )

    joint_state_broadcaster = controller_spawner("joint_state_broadcaster")
    joint_trajectory_controller = controller_spawner("joint_trajectory_controller")
    gripper_controller = controller_spawner("gripper_controller")

    nodes.append(joint_state_broadcaster)
    nodes.append(joint_trajectory_controller)
    if has_gripper:
        nodes.append(gripper_controller)

    # =========================
    # MOVEIT
    # =========================

    move_group = Node(
        package="moveit_ros_move_group",
        executable="move_group",
        output="screen",
        parameters=[
            robot_description,
            robot_description_semantic,
            kinematics_yaml,
            planning_pipelines_config,
            move_group_capabilities,
            moveit_controllers,
            combined_planning,
            {"use_sim_time": True},
        ],
    )

    nodes.append(move_group)

    # =========================
    # LAUNCH
    # =========================

    return nodes


def generate_launch_description():
    declared_arguments = [
        DeclareLaunchArgument("x", default_value="0"),
        DeclareLaunchArgument("y", default_value="0"),
        DeclareLaunchArgument("z", default_value="0.9"),
        DeclareLaunchArgument("R", default_value="0"),
        DeclareLaunchArgument("P", default_value="0"),
        DeclareLaunchArgument("Y", default_value="0"),
        DeclareLaunchArgument("end_effector", default_value="gripper"),
    ]

    return LaunchDescription(
        declared_arguments + [OpaqueFunction(function=launch_setup)]
    )
