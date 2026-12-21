#ifndef G1_LOCOMOTION__LOCOMOTION_HPP_
#define G1_LOCOMOTION__LOCOMOTION_HPP_

#include <array>
#include <atomic>
#include <chrono>
#include <cstddef>
#include <functional>
#include <memory>
#include <mutex>
#include <string>
#include <thread>
#include <unordered_map>
#include <vector>

#include <onnxruntime_cxx_api.h>

namespace g1_locomotion
{

// Active locomotion library for the Unitree G1.
//
// It owns a control thread that runs the active neural network policy at its
// configured rate. The caller feeds sensor data and velocity commands at any
// rate and receives the joint position targets of every cycle. It has no ROS
// dependency, so the same core runs in a ROS node or in any C++ program.
class Locomotion
{
public:
    enum class LogLevel { Info, Warn, Error };

    // Returns the current time in seconds. Simulation time keeps the policy
    // rate tied to the physics when the simulator runs slower than real time.
    using Clock = std::function<double()>;
    // Receives the controlled joint names and their position targets.
    using TargetsCallback = std::function<void(
        const std::vector<std::string>&, const std::vector<double>&)>;
    using PolicyCallback = std::function<void(const std::string&)>;
    using LogCallback = std::function<void(LogLevel, const std::string&)>;

    // Loads config/robot.yaml, every policy YAML in config/ and its ONNX model.
    // Relative model paths are resolved from share_directory.
    explicit Locomotion(const std::string& share_directory);
    ~Locomotion();

    Locomotion(const Locomotion&) = delete;
    Locomotion& operator=(const Locomotion&) = delete;

    // Hooks, set them before start()
    void set_clock(Clock clock);
    void set_targets_callback(TargetsCallback callback);
    void set_policy_callback(PolicyCallback callback);
    void set_log_callback(LogCallback callback);

    // Starts the control thread with the default policy requested
    void start();
    void stop();
    bool running() const;

    // Sensor inputs, thread safe
    void update_joints(
        const std::vector<std::string>& names,
        const std::vector<double>& positions,
        const std::vector<double>& velocities);
    // Angular velocity in the base frame and base orientation as x y z w
    void update_imu(
        const std::array<double, 3>& angular_velocity,
        const std::array<double, 4>& orientation);
    // Linear velocity of the base in the base frame
    void update_base_velocity(const std::array<double, 3>& linear_velocity);

    // Commands, thread safe
    void set_velocity(double vx, double vy, double wz);
    // Returns false for unknown policies. The switch happens at the next cycle
    // and resets the velocity command to zero.
    bool request_policy(const std::string& name);

    std::string active_policy() const;
    const std::vector<std::string>& available_policies() const;
    // Every joint driven by at least one policy
    std::vector<std::string> joint_names() const;

private:
    struct PolicyConfig
    {
        std::string name;
        std::string model_path;
        double frequency_hz{50.0};
        std::vector<std::string> controlled_joints;
        std::vector<std::string> observed_joints;
        std::string input_name{"obs"};
        std::string output_name{"actions"};
        std::vector<std::string> observation_order;
        std::size_t observation_size{0};
    };

    struct RobotConfig
    {
        std::string default_policy;
        double sensor_timeout{0.2};
        std::unordered_map<std::string, float> default_positions;
        std::unordered_map<std::string, float> action_scales;
    };

    struct PolicyRuntime
    {
        std::shared_ptr<Ort::Session> session;
        std::vector<float> previous_actions;
        std::vector<float> observation;
        std::vector<float> actions;
        std::vector<double> position_targets;
    };

    struct JointMeasurement
    {
        double position{0.0};
        double velocity{0.0};
        bool valid{false};
        double updated_at{0.0};
    };

    struct ImuMeasurement
    {
        std::array<float, 3> angular_velocity{};
        std::array<float, 3> projected_gravity{};
        bool angular_velocity_valid{false};
        bool projected_gravity_valid{false};
        double angular_velocity_updated_at{0.0};
        double projected_gravity_updated_at{0.0};
    };

    struct BaseVelocityMeasurement
    {
        std::array<float, 3> linear_velocity{};
        bool valid{false};
        double updated_at{0.0};
    };

    // Copy of the inputs taken once per cycle
    struct Inputs
    {
        std::unordered_map<std::string, JointMeasurement> joints;
        ImuMeasurement imu;
        BaseVelocityMeasurement base_velocity;
        std::array<float, 3> command{};
        std::string requested_policy;
    };

    // Configuration loading and validation
    void load_robot_config(const std::string& path);
    void load_policies(const std::string& share_directory);
    PolicyConfig load_policy_config(const std::string& path) const;
    void validate_policy_joints(const PolicyConfig& policy) const;
    void validate_observation_order(const PolicyConfig& policy) const;
    std::size_t calculate_observation_size(const PolicyConfig& policy) const;
    void load_policy_models();

    // Control thread
    void control_loop();
    void control_cycle(double now);
    Inputs capture_inputs();
    void switch_policy(const std::string& name, Inputs& inputs, double now);
    bool observations_ready(
        const PolicyConfig& policy, const Inputs& inputs, double now) const;
    void build_observation(
        const PolicyConfig& policy, PolicyRuntime& runtime,
        const Inputs& inputs, const std::array<float, 3>& command) const;
    void compute_actions(
        const PolicyConfig& policy, PolicyRuntime& runtime,
        const Inputs& inputs, const std::array<float, 3>& command) const;
    void prepare_joint_targets(
        const PolicyConfig& policy, PolicyRuntime& runtime) const;
    void reset_policy_runtime(
        const PolicyConfig& policy, PolicyRuntime& runtime) const;

    void log(LogLevel level, const std::string& message) const;
    void log_throttled(LogLevel level, const std::string& message);
    double now() const;

    // Immutable after construction
    RobotConfig robot_config_;
    std::unordered_map<std::string, PolicyConfig> policies_;
    std::vector<std::string> available_policy_names_;

    Ort::Env ort_env_{ORT_LOGGING_LEVEL_WARNING, "g1_locomotion"};
    Ort::SessionOptions session_options_;

    // Owned by the control thread
    std::unordered_map<std::string, PolicyRuntime> policy_runtimes_;
    std::string active_policy_name_;
    // Policy kept to roll back to if the new one fails its first cycle
    std::string previous_policy_name_;
    std::array<float, 3> previous_command_{};
    bool first_cycle_{false};
    std::chrono::steady_clock::time_point last_throttled_log_{};

    // Shared between the caller and the control thread
    mutable std::mutex input_mutex_;
    std::unordered_map<std::string, JointMeasurement> joint_measurements_;
    ImuMeasurement imu_measurement_;
    BaseVelocityMeasurement base_velocity_measurement_;
    std::array<float, 3> velocity_command_{0.0f, 0.0f, 0.0f};
    std::string requested_policy_;
    std::string active_policy_shared_;

    Clock clock_;
    TargetsCallback targets_callback_;
    PolicyCallback policy_callback_;
    LogCallback log_callback_;

    std::atomic<bool> running_{false};
    std::thread thread_;
};

}  // namespace g1_locomotion

#endif  // G1_LOCOMOTION__LOCOMOTION_HPP_
