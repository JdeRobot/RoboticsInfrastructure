/*
# ===================================== COPYRIGHT ===================================== #
#                                                                                       #
#  IFRA (Intelligent Flexible Robotics and Assembly) Group, CRANFIELD UNIVERSITY        #
#  Created on behalf of the IFRA Group at Cranfield University, United Kingdom          #
#  E-mail: IFRA@cranfield.ac.uk                                                         #
#                                                                                       #
#  Licensed under the Apache-2.0 License.                                               #
#  You may not use this file except in compliance with the License.                     #
#  You may obtain a copy of the License at: http://www.apache.org/licenses/LICENSE-2.0  #
#                                                                                       #
#  Unless required by applicable law or agreed to in writing, software distributed      #
#  under the License is distributed on an "as-is" basis, without warranties or          #
#  conditions of any kind, either express or implied. See the License for the specific  #
#  language governing permissions and limitations under the License.                    #
#                                                                                       #
#  IFRA Group - Cranfield University                                                    #
#  AUTHORS: Mikel Bueno Viso - Mikel.Bueno-Viso@cranfield.ac.uk                         #
#           Dr. Seemal Asif  - s.asif@cranfield.ac.uk                                   #
#           Prof. Phil Webb  - p.f.webb@cranfield.ac.uk                                 #
#                                                                                       #
#  Date: August, 2023.                                                                  #
#                                                                                       #
# ===================================== COPYRIGHT ===================================== #

# ======= CITE OUR WORK ======= #
# You can cite our work with the following statement:
# IFRA-Cranfield (2023) ROS 2 Sim-to-Real Robot Control. URL: https://github.com/IFRA-Cranfield/ros2_SimRealRobotControl.
*/

// RobMove.cpp:

// Required to include ROS2 and ROS2 Action Server:
#include <algorithm>
#include <cmath>
#include "rclcpp/rclcpp.hpp"
#include "rclcpp_action/rclcpp_action.hpp"

// Include the /Robmove ROS2 Action:
#include "ros2srrc_data/action/robmove.hpp"

// Include MoveIt!2:
#include "moveit/move_group_interface/move_group_interface.hpp"
#include <moveit/planning_scene_interface/planning_scene_interface.hpp>

#include <moveit_msgs/action/move_group.hpp>

#include <moveit/trajectory_processing/time_optimal_trajectory_generation.hpp>
#include <moveit/robot_trajectory/robot_trajectory.hpp>
#include <geometry_msgs/msg/pose.hpp>

// Declaration of GLOBAL VARIABLE --> MoveIt!2 Interface:
std::shared_ptr<moveit::planning_interface::MoveGroupInterface> move_group_interface_ROB;

// The controller reports success when the trajectory time is over but the arm may still be moving
void wait_until_settled(const rclcpp::Clock::SharedPtr & clock)
{
    std::vector<double> prev = move_group_interface_ROB->getCurrentJointValues();
    for (int i = 0; i < 40; ++i) {
        clock->sleep_for(rclcpp::Duration::from_seconds(0.05));
        std::vector<double> cur = move_group_interface_ROB->getCurrentJointValues();
        double delta = 0.0;
        for (size_t j = 0; j < cur.size() && j < prev.size(); ++j) {
            delta = std::max(delta, std::abs(cur[j] - prev[j]));
        }
        prev = cur;
        if (delta < 0.0005) {
            return;
        }
    }
}

// Declaration of GLOBAL VARIABLE --> ROBOT PARAMETER:
std::string param_ROB = "none";
std::string param_ROB_GROUP = "none";

// Declaration of GLOBAL VARIABLE --> RES:
std::string RES = "none";

// =============================================================================== //
// MoveIt!2 -> MoveGroupInterface/Plan function:

moveit::planning_interface::MoveGroupInterface::Plan plan_ROB() {

    moveit::planning_interface::MoveGroupInterface::Plan my_plan;
    bool success = (move_group_interface_ROB->plan(my_plan) == moveit::core::MoveItErrorCode::SUCCESS);

    // Execute the plan
    if (success)
    {
        RES = "PLANNING: OK";
        return(my_plan);
    }
    else
    {
        RES = "PLANNING: ERROR";
        return(my_plan);
    }

};

// =============================================================================== //
// ROS2 Action Server to move the ROBOT:

class ActionServer : public rclcpp::Node
{

public:
    using Robmove = ros2srrc_data::action::Robmove;
    using GoalHandle = rclcpp_action::ServerGoalHandle<Robmove>;

    explicit ActionServer(const rclcpp::NodeOptions & options = rclcpp::NodeOptions()) : Node("ros2srrc_RobMove", options){

        this->declare_parameter("ROB_PARAM", "none");
        param_ROB = this->get_parameter("ROB_PARAM").as_string();
        RCLCPP_INFO(this->get_logger(), "ROB_PARAM received -> %s", param_ROB.c_str());

        this->declare_parameter("ROB_GROUP", "none");

        param_ROB_GROUP =
            this->get_parameter("ROB_GROUP").as_string();

        RCLCPP_INFO(
            this->get_logger(),
            "ROB_GROUP received -> %s",
            param_ROB_GROUP.c_str()
        );

        // The action name is a parameter because a launch remap of a fully qualified action name is ignored
        this->declare_parameter("ACTION_NAME", "/Robmove");
        std::string action_name = this->get_parameter("ACTION_NAME").as_string();
        RCLCPP_INFO(this->get_logger(), "ACTION_NAME received -> %s", action_name.c_str());

        action_server_ = rclcpp_action::create_server<Robmove>(
            this,
            action_name,
            std::bind(&ActionServer::handle_goal, this, std::placeholders::_1, std::placeholders::_2),
            std::bind(&ActionServer::handle_cancel, this, std::placeholders::_1),
            std::bind(&ActionServer::handle_accepted, this, std::placeholders::_1)
            );

    }

private:
    rclcpp_action::Server<Robmove>::SharedPtr action_server_;

    rclcpp_action::GoalResponse handle_goal(const rclcpp_action::GoalUUID & uuid, std::shared_ptr<const Robmove::Goal> goal)
    {
        RCLCPP_INFO(get_logger(), "RobMove (/Robmove) -> RECEIVED A ROBOT MOVEMENT REQUEST:");
        RCLCPP_INFO(get_logger(), "Movement TYPE -> %s", goal->type.c_str());
        RCLCPP_INFO(get_logger(), "Movement SPEED -> %.2f", goal->speed);
        RCLCPP_INFO(get_logger(), "Desired POSITION -> (x: %.3f, y: %.3f, z: %.3f)", goal->x, goal->y, goal->z);
        RCLCPP_INFO(get_logger(), "DESIRED ORIENTATION -> (qx: %.3f, qy: %.3f, qz: %.3f, qw: %.3f)", goal->qx, goal->qy, goal->qz, goal->qw);
        return rclcpp_action::GoalResponse::ACCEPT_AND_EXECUTE;
    }

    void handle_accepted(const std::shared_ptr<GoalHandle> goal_handle)
    {
        std::thread(
            [this, goal_handle]() {
                execute(goal_handle);
            }).detach();
    }

    rclcpp_action::CancelResponse handle_cancel(const std::shared_ptr<GoalHandle> goal_handle)
    {
        RCLCPP_INFO(this->get_logger(), "Received a cancel request.");
        move_group_interface_ROB->stop();
        (void)goal_handle;
        return rclcpp_action::CancelResponse::ACCEPT;
    }

    void execute(const std::shared_ptr<GoalHandle> goal_handle)
    {
        // Plan from a still arm since contacts may push it after the previous motion
        wait_until_settled(this->get_clock());

        // 0. INFORMATION -> Current Robot Pose:
        auto CP_INFO = move_group_interface_ROB->getCurrentPose();
        RCLCPP_INFO(get_logger(), "INFORMATION -> Current Robot Pose:");
        RCLCPP_INFO(get_logger(), "POSITION -> (x: %.3f, y: %.3f, z: %.3f)", CP_INFO.pose.position.x, CP_INFO.pose.position.y, CP_INFO.pose.position.z);
        RCLCPP_INFO(get_logger(), "ORIENTATION -> (qx: %.3f, qy: %.3f, qz: %.3f, qw: %.3f)", CP_INFO.pose.orientation.x, CP_INFO.pose.orientation.y, CP_INFO.pose.orientation.z, CP_INFO.pose.orientation.w);

        // 1. OBTAIN INPUT PARAMETERS:
        const auto GOAL = goal_handle->get_goal();

        // 2. DECLARE RESULT:
        auto RESULT = std::make_shared<Robmove::Result>();

        // 3. Robot Movement -> EXECUTION:

        moveit::planning_interface::MoveGroupInterface::Plan MyPlan;

        auto CURRENT_POSE = move_group_interface_ROB->getCurrentPose();

        geometry_msgs::msg::Pose TARGET_POSE;
        TARGET_POSE.position.x = GOAL->x;
        TARGET_POSE.position.y = GOAL->y;
        TARGET_POSE.position.z = GOAL->z;
        TARGET_POSE.orientation.x = GOAL->qx;
        TARGET_POSE.orientation.y = GOAL->qy;
        TARGET_POSE.orientation.z = GOAL->qz;
        TARGET_POSE.orientation.w = GOAL->qw;

        move_group_interface_ROB->setPoseTarget(TARGET_POSE);

        move_group_interface_ROB->setStartStateToCurrentState(); 

        move_group_interface_ROB->setPlannerId(GOAL->type);
        move_group_interface_ROB->setMaxVelocityScalingFactor(GOAL->speed);

        MyPlan = plan_ROB();

        if (RES == "PLANNING: OK"){
            robot_trajectory::RobotTrajectory rt(
                move_group_interface_ROB->getRobotModel(),
                param_ROB_GROUP
            );

            moveit::core::RobotStatePtr current_state = move_group_interface_ROB->getCurrentState();

            rt.setRobotTrajectoryMsg(
                *current_state,
                MyPlan.trajectory
            );

            trajectory_processing::TimeOptimalTrajectoryGeneration iptp;
            bool success = iptp.computeTimeStamps(rt, 1.0);

            if (!success) {
                RCLCPP_ERROR(this->get_logger(), "Time parameterization failed!");
            }

            rt.getRobotTrajectoryMsg(MyPlan.trajectory);

            bool ExecSUCCESS = (move_group_interface_ROB->execute(MyPlan) == moveit::core::MoveItErrorCode::SUCCESS);

            if (goal_handle->is_canceling()) {
                RCLCPP_INFO(this->get_logger(), "ROBOT MOVEMENT (%s) has been CANCELED.", GOAL->type.c_str());
                RESULT->success = false;
                RESULT->message = "RobMove: CANCELED";
                goal_handle->canceled(RESULT);
                return;
            } 

            if (ExecSUCCESS){
                wait_until_settled(this->get_clock());
                RCLCPP_INFO(this->get_logger(), "ROBOT MOVEMENT (%s) successfully executed.", GOAL->type.c_str());
                RESULT->success = true;
                RESULT->message = "RobMove: SUCCESS";
                goal_handle->succeed(RESULT);
            } else {
                RCLCPP_INFO(this->get_logger(), "ROBOT MOVEMENT (%s) failed. Reason -> EXECUTION failure.", GOAL->type.c_str());
                RESULT->success = false;
                RESULT->message = "RobMove: EXECUTION FAILED";
                goal_handle->succeed(RESULT);
            }

        } else {
            RCLCPP_INFO(this->get_logger(), "ROBOT MOVEMENT (%s) failed. Reason -> PLANNING failure.", GOAL->type.c_str());
            RESULT->success = false;
            RESULT->message = "RobMove: PLANNING FAILED";
            goal_handle->succeed(RESULT);
        }

        RES = "none";

        move_group_interface_ROB->setStartStateToCurrentState(); 

    }

};

// ===================================================================================== //
// ======================================= MAIN ======================================== //
// ===================================================================================== //

int main(int argc, char **argv)
{
    rclcpp::init(argc, argv);
    auto const logger = rclcpp::get_logger("RobMove_INTERFACE");

    auto node = std::make_shared<ActionServer>();

    // ===== MOVEIT HELPER NODE =====
    auto moveit_node = std::make_shared<rclcpp::Node>(
        "moveit_helper_node_robmove",
        rclcpp::NodeOptions().automatically_declare_parameters_from_overrides(true)
    );

    // Executor para que MoveIt funcione
    rclcpp::executors::SingleThreadedExecutor executor;
    executor.add_node(moveit_node);
    std::thread([&executor]() { executor.spin(); }).detach();

    auto move_group_client =
        rclcpp_action::create_client<moveit_msgs::action::MoveGroup>(
            node,
            "move_action"
        );

    RCLCPP_INFO(logger, "Waiting for MoveGroup action server...");

    if (!move_group_client->wait_for_action_server(std::chrono::seconds(10))) {
        RCLCPP_ERROR(logger, "MoveGroup action server not available!");
        rclcpp::shutdown();
        return 1;
    }

    RCLCPP_INFO(logger, "MoveGroup action server ready!");

    using moveit::planning_interface::MoveGroupInterface;

    // MoveIt 2.15 looks for move_group in the root namespace unless it is given
    move_group_interface_ROB = std::make_shared<MoveGroupInterface>(
        moveit_node, MoveGroupInterface::Options(param_ROB_GROUP, MoveGroupInterface::ROBOT_DESCRIPTION, moveit_node->get_namespace()));

    move_group_interface_ROB->setMaxVelocityScalingFactor(1.0);
    move_group_interface_ROB->setMaxAccelerationScalingFactor(1.0);

    RCLCPP_INFO(logger, "MoveGroupInterface object created for ROBOT: %s", param_ROB_GROUP.c_str());

    rclcpp::spin(node);

    rclcpp::shutdown();
    return 0;
}