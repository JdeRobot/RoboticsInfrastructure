// ROS 2 front end of the g1_locomotion library.
//
// The library runs the policies in its own thread. This node only feeds it the
// sensor topics and commands, and publishes the joint targets it computes.

#include <memory>
#include <string>
#include <unordered_map>

#include "ament_index_cpp/get_package_share_directory.hpp"
#include "geometry_msgs/msg/twist.hpp"
#include "nav_msgs/msg/odometry.hpp"
#include "rclcpp/rclcpp.hpp"
#include "sensor_msgs/msg/imu.hpp"
#include "sensor_msgs/msg/joint_state.hpp"
#include "std_msgs/msg/float64.hpp"
#include "std_msgs/msg/string.hpp"

#include "g1_locomotion/locomotion.hpp"
#include "g1_locomotion/msg/policy_list.hpp"

namespace g1_locomotion
{

class PolicyManagerNode : public rclcpp::Node
{
public:
    PolicyManagerNode()
        : Node("policy_manager"),
          locomotion_(ament_index_cpp::get_package_share_directory("g1_locomotion"))
    {
        // Keep the latest catalog and active policy for late subscribers
        const auto latched_qos =
            rclcpp::QoS(rclcpp::KeepLast(1)).reliable().transient_local();

        available_policies_pub_ = create_publisher<msg::PolicyList>(
            "/g1/locomotion/available_policies", latched_qos);
        active_policy_pub_ = create_publisher<std_msgs::msg::String>(
            "/g1/locomotion/active_policy", latched_qos);

        for (const auto& joint : locomotion_.joint_names()) {
            joint_publishers_.emplace(
                joint,
                create_publisher<std_msgs::msg::Float64>(
                    "/g1/cmd_pos/" + joint,
                    rclcpp::QoS(1).reliable().durability_volatile()));
        }

        locomotion_.set_log_callback(
            [this](Locomotion::LogLevel level, const std::string& message)
            {
                switch (level) {
                    case Locomotion::LogLevel::Info:
                        RCLCPP_INFO(get_logger(), "%s", message.c_str());
                        break;
                    case Locomotion::LogLevel::Warn:
                        RCLCPP_WARN(get_logger(), "%s", message.c_str());
                        break;
                    case Locomotion::LogLevel::Error:
                        RCLCPP_ERROR(get_logger(), "%s", message.c_str());
                        break;
                }
            });

        // The node clock follows /clock when use_sim_time is set
        locomotion_.set_clock([this]() { return now().seconds(); });

        locomotion_.set_targets_callback(
            [this](const std::vector<std::string>& joints,
                   const std::vector<double>& targets)
            {
                for (std::size_t i = 0; i < joints.size(); ++i) {
                    std_msgs::msg::Float64 msg;
                    msg.data = targets[i];
                    joint_publishers_.at(joints[i])->publish(msg);
                }
            });

        locomotion_.set_policy_callback(
            [this](const std::string& name)
            {
                std_msgs::msg::String msg;
                msg.data = name;
                active_policy_pub_->publish(msg);
            });

        msg::PolicyList catalog;
        catalog.names = locomotion_.available_policies();
        available_policies_pub_->publish(catalog);

        std_msgs::msg::String no_policy;
        active_policy_pub_->publish(no_policy);

        policy_sub_ = create_subscription<std_msgs::msg::String>(
            "/g1/locomotion/set_policy",
            rclcpp::QoS(1).reliable().durability_volatile(),
            [this](const std_msgs::msg::String::ConstSharedPtr msg)
            {
                locomotion_.request_policy(msg->data);
            });

        joint_state_sub_ = create_subscription<sensor_msgs::msg::JointState>(
            "/g1/joint_states",
            rclcpp::QoS(1).best_effort(),
            [this](const sensor_msgs::msg::JointState::ConstSharedPtr msg)
            {
                locomotion_.update_joints(msg->name, msg->position, msg->velocity);
            });

        imu_sub_ = create_subscription<sensor_msgs::msg::Imu>(
            "/g1/imu/pelvis",
            rclcpp::QoS(1).best_effort(),
            [this](const sensor_msgs::msg::Imu::ConstSharedPtr msg)
            {
                // A covariance of -1 marks a field the IMU does not provide
                if (msg->angular_velocity_covariance[0] == -1.0 ||
                    msg->orientation_covariance[0] == -1.0)
                {
                    return;
                }

                locomotion_.update_imu(
                    {msg->angular_velocity.x,
                     msg->angular_velocity.y,
                     msg->angular_velocity.z},
                    {msg->orientation.x,
                     msg->orientation.y,
                     msg->orientation.z,
                     msg->orientation.w});
            });

        odometry_sub_ = create_subscription<nav_msgs::msg::Odometry>(
            "/g1/pelvis/odometry",
            rclcpp::QoS(1).best_effort(),
            [this](const nav_msgs::msg::Odometry::ConstSharedPtr msg)
            {
                const auto& linear = msg->twist.twist.linear;
                locomotion_.update_base_velocity({linear.x, linear.y, linear.z});
            });

        twist_sub_ = create_subscription<geometry_msgs::msg::Twist>(
            "/g1/cmd_vel",
            rclcpp::QoS(1).reliable().durability_volatile(),
            [this](const geometry_msgs::msg::Twist::ConstSharedPtr msg)
            {
                locomotion_.set_velocity(msg->linear.x, msg->linear.y, msg->angular.z);
            });

        locomotion_.start();
    }

    ~PolicyManagerNode() override
    {
        // Stop the control thread before the publishers it uses go away
        locomotion_.stop();
    }

private:
    Locomotion locomotion_;

    rclcpp::Publisher<msg::PolicyList>::SharedPtr available_policies_pub_;
    rclcpp::Publisher<std_msgs::msg::String>::SharedPtr active_policy_pub_;
    std::unordered_map<std::string, rclcpp::Publisher<std_msgs::msg::Float64>::SharedPtr>
        joint_publishers_;

    rclcpp::Subscription<std_msgs::msg::String>::SharedPtr policy_sub_;
    rclcpp::Subscription<sensor_msgs::msg::JointState>::SharedPtr joint_state_sub_;
    rclcpp::Subscription<sensor_msgs::msg::Imu>::SharedPtr imu_sub_;
    rclcpp::Subscription<nav_msgs::msg::Odometry>::SharedPtr odometry_sub_;
    rclcpp::Subscription<geometry_msgs::msg::Twist>::SharedPtr twist_sub_;
};

}  // namespace g1_locomotion

int main(int argc, char* argv[])
{
    rclcpp::init(argc, argv);
    rclcpp::spin(std::make_shared<g1_locomotion::PolicyManagerNode>());
    rclcpp::shutdown();
    return 0;
}
