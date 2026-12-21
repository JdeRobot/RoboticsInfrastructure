#include "g1_locomotion/locomotion.hpp"

#include <yaml-cpp/yaml.h>

#include <algorithm>
#include <cmath>
#include <filesystem>
#include <iostream>
#include <limits>
#include <stdexcept>
#include <unordered_set>
#include <utility>

namespace g1_locomotion
{

namespace
{

bool representable_as_float(double value)
{
    return std::isfinite(value) &&
           std::abs(value) <= std::numeric_limits<float>::max();
}

double steady_seconds()
{
    return std::chrono::duration<double>(
        std::chrono::steady_clock::now().time_since_epoch()).count();
}

// Sleep between clock polls, small against the 16.7 ms period of 60 Hz
constexpr std::chrono::microseconds kPollInterval{250};

}  // namespace

Locomotion::Locomotion(const std::string& share_directory)
    : clock_(steady_seconds)
{
    namespace fs = std::filesystem;

    load_robot_config(
        (fs::path(share_directory) / "config" / "robot.yaml").string());

    for (const auto& entry : robot_config_.default_positions) {
        joint_measurements_.try_emplace(entry.first);
    }

    load_policies(share_directory);

    if (policies_.find(robot_config_.default_policy) == policies_.end()) {
        throw std::runtime_error(
            "Default policy is not available: " +
            robot_config_.default_policy);
    }

    load_policy_models();
}

Locomotion::~Locomotion()
{
    stop();
}

void Locomotion::set_clock(Clock clock)
{
    clock_ = clock ? std::move(clock) : Clock(steady_seconds);
}

void Locomotion::set_targets_callback(TargetsCallback callback)
{
    targets_callback_ = std::move(callback);
}

void Locomotion::set_policy_callback(PolicyCallback callback)
{
    policy_callback_ = std::move(callback);
}

void Locomotion::set_log_callback(LogCallback callback)
{
    log_callback_ = std::move(callback);
}

void Locomotion::start()
{
    if (running_.exchange(true)) {
        return;
    }

    {
        std::lock_guard<std::mutex> lock(input_mutex_);
        requested_policy_ = robot_config_.default_policy;
    }

    thread_ = std::thread(&Locomotion::control_loop, this);
}

void Locomotion::stop()
{
    running_ = false;

    if (thread_.joinable()) {
        thread_.join();
    }
}

bool Locomotion::running() const
{
    return running_;
}

double Locomotion::now() const
{
    return clock_();
}

void Locomotion::log(LogLevel level, const std::string& message) const
{
    if (log_callback_) {
        log_callback_(level, message);
        return;
    }

    static const char* const prefixes[]{"[INFO] ", "[WARN] ", "[ERROR] "};
    std::cerr << prefixes[static_cast<int>(level)] << message << std::endl;
}

void Locomotion::log_throttled(LogLevel level, const std::string& message)
{
    const auto current = std::chrono::steady_clock::now();

    if (current - last_throttled_log_ < std::chrono::seconds(2)) {
        return;
    }

    last_throttled_log_ = current;
    log(level, message);
}

// ===========================================================================
// Configuration

void Locomotion::load_robot_config(const std::string& path)
{
    const YAML::Node config = YAML::LoadFile(path);

    if (!config.IsMap()) {
        throw std::runtime_error("Robot configuration must be a map: " + path);
    }

    const YAML::Node robot = config["robot"];

    if (!robot.IsMap()) {
        throw std::runtime_error("Missing or invalid 'robot' section: " + path);
    }

    RobotConfig loaded_config;

    loaded_config.default_policy = robot["default_policy"].as<std::string>();

    if (loaded_config.default_policy.empty()) {
        throw std::runtime_error("Default policy name must not be empty");
    }

    if (robot["sensor_timeout_ms"].IsDefined()) {
        const int timeout_ms = robot["sensor_timeout_ms"].as<int>();

        if (timeout_ms <= 0) {
            throw std::runtime_error(
                "sensor_timeout_ms must be a positive integer");
        }

        loaded_config.sensor_timeout = timeout_ms / 1000.0;
    }

    const auto read_joint_map =
        [](const YAML::Node& section,
           const std::string& section_name,
           std::unordered_map<std::string, float>& destination)
        {
            if (!section.IsMap() || section.size() == 0) {
                throw std::runtime_error(
                    "Expected a non-empty map: " + section_name);
            }

            for (const auto& entry : section) {
                const std::string joint = entry.first.as<std::string>();
                const float value = entry.second.as<float>();

                if (joint.empty() || !std::isfinite(value)) {
                    throw std::runtime_error(
                        "Invalid joint or value in " + section_name);
                }

                if (!destination.emplace(joint, value).second) {
                    throw std::runtime_error(
                        "Duplicate joint in " + section_name + ": " + joint);
                }
            }
        };

    read_joint_map(
        robot["default_positions"],
        "default_positions",
        loaded_config.default_positions);

    read_joint_map(
        robot["action_scales"],
        "action_scales",
        loaded_config.action_scales);

    if (loaded_config.default_positions.size() !=
        loaded_config.action_scales.size())
    {
        throw std::runtime_error(
            "Default positions and action scales must cover the same joints");
    }

    for (const auto& entry : loaded_config.default_positions) {
        if (loaded_config.action_scales.find(entry.first) ==
            loaded_config.action_scales.end())
        {
            throw std::runtime_error(
                "Missing action scale for joint: " + entry.first);
        }
    }

    robot_config_ = std::move(loaded_config);

    log(LogLevel::Info,
        "Loaded shared configuration for " +
        std::to_string(robot_config_.default_positions.size()) + " joints");
}

Locomotion::PolicyConfig
Locomotion::load_policy_config(const std::string& path) const
{
    const YAML::Node config = YAML::LoadFile(path);

    if (!config.IsMap()) {
        throw std::runtime_error("Policy configuration must be a map: " + path);
    }

    PolicyConfig policy;

    policy.name = config["name"].as<std::string>();
    policy.model_path = config["model"].as<std::string>();
    policy.controlled_joints =
        config["controlled_joints"].as<std::vector<std::string>>();
    policy.observation_order =
        config["observation_order"].as<std::vector<std::string>>();

    if (config["frequency_hz"].IsDefined()) {
        policy.frequency_hz = config["frequency_hz"].as<double>();
    }

    if (config["input_name"].IsDefined()) {
        policy.input_name = config["input_name"].as<std::string>();
    }

    if (config["output_name"].IsDefined()) {
        policy.output_name = config["output_name"].as<std::string>();
    }

    // Observe the controlled joints unless an explicit list is given
    if (config["observed_joints"].IsDefined()) {
        policy.observed_joints =
            config["observed_joints"].as<std::vector<std::string>>();
    } else {
        policy.observed_joints = policy.controlled_joints;
    }

    if (policy.name.empty() ||
        policy.model_path.empty() ||
        policy.input_name.empty() ||
        policy.output_name.empty() ||
        policy.controlled_joints.empty() ||
        policy.observed_joints.empty() ||
        policy.observation_order.empty())
    {
        throw std::runtime_error(
            "Policy configuration contains empty fields: " + path);
    }

    if (!std::isfinite(policy.frequency_hz) || policy.frequency_hz <= 0.0) {
        throw std::runtime_error(
            "Policy frequency must be finite and positive: " + path);
    }

    return policy;
}

void Locomotion::load_policies(const std::string& share_directory)
{
    namespace fs = std::filesystem;

    const fs::path share_path(share_directory);
    const fs::path config_directory = share_path / "config";

    if (!fs::is_directory(config_directory)) {
        throw std::runtime_error(
            "Policy configuration directory not found: " +
            config_directory.string());
    }

    // Every YAML except robot.yaml describes one policy
    std::vector<fs::path> yaml_files;

    for (const auto& entry : fs::directory_iterator(config_directory)) {
        if (!entry.is_regular_file()) {
            continue;
        }

        const auto& path = entry.path();
        const std::string extension = path.extension().string();

        if ((extension == ".yaml" || extension == ".yml") &&
            path.filename() != "robot.yaml")
        {
            yaml_files.push_back(path);
        }
    }

    std::sort(yaml_files.begin(), yaml_files.end());

    for (const auto& yaml_path : yaml_files) {
        PolicyConfig policy = load_policy_config(yaml_path.string());
        validate_policy_joints(policy);
        validate_observation_order(policy);

        policy.observation_size = calculate_observation_size(policy);

        fs::path model_path(policy.model_path);
        if (model_path.is_relative()) {
            model_path = share_path / model_path;
        }

        if (!fs::is_regular_file(model_path)) {
            throw std::runtime_error(
                "Policy model file not found: " + model_path.string());
        }

        policy.model_path = model_path.string();

        if (policies_.find(policy.name) != policies_.end()) {
            throw std::runtime_error(
                "Duplicate policy name in: " + yaml_path.string());
        }

        available_policy_names_.push_back(policy.name);
        log(LogLevel::Info,
            "Loaded policy configuration: '" + policy.name + "'");
        policies_.emplace(policy.name, std::move(policy));
    }

    if (policies_.empty()) {
        throw std::runtime_error("No policy configurations found");
    }
}

void Locomotion::validate_policy_joints(const PolicyConfig& policy) const
{
    const auto validate_list =
        [this, &policy](
            const std::vector<std::string>& joints,
            const std::string& list_name,
            bool requires_action_scale)
        {
            std::unordered_set<std::string> seen;

            for (const auto& joint : joints) {
                if (!seen.insert(joint).second) {
                    throw std::runtime_error(
                        "Policy '" + policy.name + "': duplicate joint in " +
                        list_name + ": " + joint);
                }

                if (robot_config_.default_positions.find(joint) ==
                    robot_config_.default_positions.end())
                {
                    throw std::runtime_error(
                        "Policy '" + policy.name +
                        "': missing default position for joint: " + joint);
                }

                if (requires_action_scale &&
                    robot_config_.action_scales.find(joint) ==
                    robot_config_.action_scales.end())
                {
                    throw std::runtime_error(
                        "Policy '" + policy.name +
                        "': missing action scale for joint: " + joint);
                }
            }
        };

    validate_list(policy.observed_joints, "observed_joints", false);
    validate_list(policy.controlled_joints, "controlled_joints", true);
}

void Locomotion::validate_observation_order(const PolicyConfig& policy) const
{
    static const std::unordered_set<std::string> supported_blocks{
        "base_linear_velocity",
        "base_angular_velocity",
        "projected_gravity",
        "relative_joint_positions",
        "joint_velocities",
        "previous_actions",
        "velocity_command"
    };

    std::unordered_set<std::string> seen;

    for (const auto& block : policy.observation_order) {
        if (supported_blocks.find(block) == supported_blocks.end()) {
            throw std::runtime_error(
                "Policy '" + policy.name +
                "': unsupported observation block: " + block);
        }

        if (!seen.insert(block).second) {
            throw std::runtime_error(
                "Policy '" + policy.name +
                "': duplicate observation block: " + block);
        }
    }
}

std::size_t
Locomotion::calculate_observation_size(const PolicyConfig& policy) const
{
    std::size_t size = 0;

    for (const auto& block : policy.observation_order) {
        if (block == "relative_joint_positions" || block == "joint_velocities") {
            size += policy.observed_joints.size();
        } else if (block == "previous_actions") {
            size += policy.controlled_joints.size();
        } else {
            size += 3;
        }
    }

    return size;
}

void Locomotion::load_policy_models()
{
    session_options_.SetIntraOpNumThreads(1);
    session_options_.SetGraphOptimizationLevel(
        GraphOptimizationLevel::ORT_ENABLE_ALL);

    Ort::AllocatorWithDefaultOptions allocator;

    for (const auto& name : available_policy_names_) {
        const PolicyConfig& policy = policies_.at(name);

        try {
            PolicyRuntime runtime;

            runtime.session = std::make_shared<Ort::Session>(
                ort_env_, policy.model_path.c_str(), session_options_);

            auto& session = *runtime.session;

            if (session.GetInputCount() != 1 || session.GetOutputCount() != 1) {
                throw std::runtime_error(
                    "Expected exactly one input and one output");
            }

            const auto input_name = session.GetInputNameAllocated(0, allocator);
            const auto output_name =
                session.GetOutputNameAllocated(0, allocator);

            if (policy.input_name != input_name.get() ||
                policy.output_name != output_name.get())
            {
                throw std::runtime_error(
                    "Input/output names do not match the YAML configuration");
            }

            const auto validate_tensor =
                [](const Ort::TypeInfo& type_info,
                   std::size_t expected_size,
                   const std::string& label)
                {
                    if (type_info.GetONNXType() != ONNX_TYPE_TENSOR) {
                        throw std::runtime_error(label + " must be a tensor");
                    }

                    const auto tensor_info =
                        type_info.GetTensorTypeAndShapeInfo();

                    if (tensor_info.GetElementType() !=
                        ONNX_TENSOR_ELEMENT_DATA_TYPE_FLOAT)
                    {
                        throw std::runtime_error(label + " must use float32");
                    }

                    const auto shape = tensor_info.GetShape();

                    if (shape.size() != 2) {
                        throw std::runtime_error(
                            label + " must have shape [batch, size]");
                    }

                    if ((shape[0] != 1 && shape[0] != -1) ||
                        shape[1] != static_cast<int64_t>(expected_size))
                    {
                        throw std::runtime_error(
                            label + " dimensions do not match the policy");
                    }
                };

            validate_tensor(
                session.GetInputTypeInfo(0), policy.observation_size, "Input");
            validate_tensor(
                session.GetOutputTypeInfo(0),
                policy.controlled_joints.size(),
                "Output");

            reset_policy_runtime(policy, runtime);
            policy_runtimes_.emplace(name, std::move(runtime));

            log(LogLevel::Info, "Loaded ONNX policy: '" + name + "'");
        }
        catch (const std::exception& error) {
            throw std::runtime_error(
                "Failed to load policy '" + name + "': " + error.what());
        }
    }
}

// ===========================================================================
// Inputs

void Locomotion::update_joints(
    const std::vector<std::string>& names,
    const std::vector<double>& positions,
    const std::vector<double>& velocities)
{
    const double received_at = now();
    std::lock_guard<std::mutex> lock(input_mutex_);

    // Every listed joint needs both position and velocity
    if (positions.size() != names.size() || velocities.size() != names.size()) {
        for (auto& entry : joint_measurements_) {
            entry.second.valid = false;
        }
        return;
    }

    std::unordered_set<std::string> seen;
    for (const auto& name : names) {
        if (!seen.insert(name).second) {
            for (auto& entry : joint_measurements_) {
                entry.second.valid = false;
            }
            return;
        }
    }

    for (std::size_t i = 0; i < names.size(); ++i) {
        auto it = joint_measurements_.find(names[i]);

        // Joints outside the robot configuration are ignored
        if (it == joint_measurements_.end()) {
            continue;
        }

        auto& measurement = it->second;

        if (!std::isfinite(positions[i]) || !std::isfinite(velocities[i])) {
            measurement.valid = false;
            continue;
        }

        measurement.position = positions[i];
        measurement.velocity = velocities[i];
        measurement.updated_at = received_at;
        measurement.valid = true;
    }
}

void Locomotion::update_imu(
    const std::array<double, 3>& angular_velocity,
    const std::array<double, 4>& orientation)
{
    const double received_at = now();
    std::lock_guard<std::mutex> lock(input_mutex_);

    imu_measurement_.angular_velocity_valid = false;
    imu_measurement_.projected_gravity_valid = false;

    if (std::all_of(
            angular_velocity.begin(), angular_velocity.end(),
            representable_as_float))
    {
        for (std::size_t i = 0; i < 3; ++i) {
            imu_measurement_.angular_velocity[i] =
                static_cast<float>(angular_velocity[i]);
        }

        imu_measurement_.angular_velocity_updated_at = received_at;
        imu_measurement_.angular_velocity_valid = true;
    }

    const double norm = std::hypot(
        std::hypot(orientation[0], orientation[1]),
        std::hypot(orientation[2], orientation[3]));

    if (std::isfinite(norm) && norm > 1e-12) {
        const double x = orientation[0] / norm;
        const double y = orientation[1] / norm;
        const double z = orientation[2] / norm;
        const double w = orientation[3] / norm;

        // World gravity (0, 0, -1) in the base frame is minus the last row of R
        imu_measurement_.projected_gravity = {
            static_cast<float>(-2.0 * (x * z - w * y)),
            static_cast<float>(-2.0 * (y * z + w * x)),
            static_cast<float>(-(1.0 - 2.0 * (x * x + y * y)))
        };

        imu_measurement_.projected_gravity_updated_at = received_at;
        imu_measurement_.projected_gravity_valid = true;
    }
}

void Locomotion::update_base_velocity(
    const std::array<double, 3>& linear_velocity)
{
    const double received_at = now();
    std::lock_guard<std::mutex> lock(input_mutex_);

    base_velocity_measurement_.valid = false;

    if (!std::all_of(
            linear_velocity.begin(), linear_velocity.end(),
            representable_as_float))
    {
        return;
    }

    for (std::size_t i = 0; i < 3; ++i) {
        base_velocity_measurement_.linear_velocity[i] =
            static_cast<float>(linear_velocity[i]);
    }

    base_velocity_measurement_.updated_at = received_at;
    base_velocity_measurement_.valid = true;
}

void Locomotion::set_velocity(double vx, double vy, double wz)
{
    // Invalid commands keep the previous one
    if (!representable_as_float(vx) ||
        !representable_as_float(vy) ||
        !representable_as_float(wz))
    {
        return;
    }

    std::lock_guard<std::mutex> lock(input_mutex_);
    velocity_command_ = {
        static_cast<float>(vx), static_cast<float>(vy), static_cast<float>(wz)};
}

bool Locomotion::request_policy(const std::string& name)
{
    if (policies_.find(name) == policies_.end()) {
        log(LogLevel::Warn, "Unknown policy requested: '" + name + "'");
        return false;
    }

    std::lock_guard<std::mutex> lock(input_mutex_);
    requested_policy_ = name;
    return true;
}

std::string Locomotion::active_policy() const
{
    std::lock_guard<std::mutex> lock(input_mutex_);
    return active_policy_shared_;
}

const std::vector<std::string>& Locomotion::available_policies() const
{
    return available_policy_names_;
}

std::vector<std::string> Locomotion::joint_names() const
{
    std::vector<std::string> joints;
    std::unordered_set<std::string> seen;

    for (const auto& name : available_policy_names_) {
        for (const auto& joint : policies_.at(name).controlled_joints) {
            if (seen.insert(joint).second) {
                joints.push_back(joint);
            }
        }
    }

    return joints;
}

// ===========================================================================
// Control thread

void Locomotion::control_loop()
{
    double next_cycle = -1.0;

    while (running_) {
        const double current = now();

        const std::string& rate_policy = active_policy_name_.empty()
            ? robot_config_.default_policy
            : active_policy_name_;
        const double period = 1.0 / policies_.at(rate_policy).frequency_hz;

        // First cycle, or the clock went back (simulation reset)
        if (next_cycle < 0.0 || next_cycle - current > 2.0 * period) {
            next_cycle = current;
        }

        // Wait for the clock, a paused simulation keeps the loop waiting
        if (current < next_cycle) {
            std::this_thread::sleep_for(kPollInterval);
            continue;
        }

        control_cycle(current);

        next_cycle += period;

        // Skip missed cycles instead of running them in a burst
        if (current - next_cycle > period) {
            next_cycle = current + period;
        }
    }
}

Locomotion::Inputs Locomotion::capture_inputs()
{
    std::lock_guard<std::mutex> lock(input_mutex_);

    Inputs inputs;
    inputs.joints = joint_measurements_;
    inputs.imu = imu_measurement_;
    inputs.base_velocity = base_velocity_measurement_;
    inputs.command = velocity_command_;
    inputs.requested_policy = requested_policy_;

    return inputs;
}

void Locomotion::control_cycle(double current)
{
    Inputs inputs = capture_inputs();

    if (!inputs.requested_policy.empty()) {
        if (inputs.requested_policy == active_policy_name_) {
            std::lock_guard<std::mutex> lock(input_mutex_);
            if (requested_policy_ == inputs.requested_policy) {
                requested_policy_.clear();
            }
        } else {
            switch_policy(inputs.requested_policy, inputs, current);
        }
    }

    if (active_policy_name_.empty()) {
        return;
    }

    const auto& policy = policies_.at(active_policy_name_);
    auto& runtime = policy_runtimes_.at(active_policy_name_);

    try {
        if (!observations_ready(policy, inputs, current)) {
            throw std::runtime_error(
                "Required sensor observations are invalid or outdated");
        }

        compute_actions(policy, runtime, inputs, inputs.command);
        prepare_joint_targets(policy, runtime);

        if (targets_callback_) {
            targets_callback_(policy.controlled_joints, runtime.position_targets);
        }

        // Store the raw action only after the targets went out
        std::copy(
            runtime.actions.begin(),
            runtime.actions.end(),
            runtime.previous_actions.begin());

        first_cycle_ = false;
    }
    catch (const std::exception& error) {
        log_throttled(
            LogLevel::Error,
            "Control cycle failed for policy '" + active_policy_name_ +
            "': " + error.what());

        // A new policy that fails its first cycle gives way to the previous one
        if (first_cycle_ && !previous_policy_name_.empty()) {
            active_policy_name_ = previous_policy_name_;
            first_cycle_ = false;

            {
                std::lock_guard<std::mutex> lock(input_mutex_);
                velocity_command_ = previous_command_;
                active_policy_shared_ = active_policy_name_;
            }

            log(LogLevel::Warn,
                "Restored previous policy '" + active_policy_name_ + "'");

            if (policy_callback_) {
                policy_callback_(active_policy_name_);
            }
        }
    }
}

void Locomotion::switch_policy(
    const std::string& name, Inputs& inputs, double current)
{
    const auto& policy = policies_.at(name);

    // Keep the request until the sensors needed by the new policy are ready
    if (!observations_ready(policy, inputs, current)) {
        return;
    }

    auto& runtime = policy_runtimes_.at(name);
    reset_policy_runtime(policy, runtime);

    // Dry run with a zero command to validate the policy before using it
    try {
        const std::array<float, 3> zero_command{0.0f, 0.0f, 0.0f};
        compute_actions(policy, runtime, inputs, zero_command);
        prepare_joint_targets(policy, runtime);
        reset_policy_runtime(policy, runtime);
    }
    catch (const std::exception& error) {
        log(LogLevel::Error,
            "Policy '" + name + "' could not be activated: " + error.what());

        std::lock_guard<std::mutex> lock(input_mutex_);
        if (requested_policy_ == name) {
            requested_policy_.clear();
        }
        return;
    }

    previous_policy_name_ = active_policy_name_;
    previous_command_ = inputs.command;
    first_cycle_ = !previous_policy_name_.empty();
    active_policy_name_ = name;

    {
        std::lock_guard<std::mutex> lock(input_mutex_);
        velocity_command_.fill(0.0f);
        if (requested_policy_ == name) {
            requested_policy_.clear();
        }
        active_policy_shared_ = name;
    }

    // The policy starts standing still, as after any switch
    inputs.command.fill(0.0f);

    log(LogLevel::Info, "Activated policy '" + name + "'");

    if (policy_callback_) {
        policy_callback_(name);
    }
}

bool Locomotion::observations_ready(
    const PolicyConfig& policy, const Inputs& inputs, double current) const
{
    const double max_age = robot_config_.sensor_timeout;

    const auto is_recent =
        [current, max_age](bool valid, double updated_at)
        {
            return valid &&
                   updated_at <= current &&
                   current - updated_at <= max_age;
        };

    for (const auto& block : policy.observation_order) {
        if (block == "base_linear_velocity") {
            if (!is_recent(
                    inputs.base_velocity.valid, inputs.base_velocity.updated_at))
            {
                return false;
            }
        } else if (block == "base_angular_velocity") {
            if (!is_recent(
                    inputs.imu.angular_velocity_valid,
                    inputs.imu.angular_velocity_updated_at))
            {
                return false;
            }
        } else if (block == "projected_gravity") {
            if (!is_recent(
                    inputs.imu.projected_gravity_valid,
                    inputs.imu.projected_gravity_updated_at))
            {
                return false;
            }
        } else if (block == "relative_joint_positions" ||
                   block == "joint_velocities")
        {
            for (const auto& joint : policy.observed_joints) {
                const auto& measurement = inputs.joints.at(joint);

                if (!is_recent(measurement.valid, measurement.updated_at)) {
                    return false;
                }
            }
        }
    }

    return true;
}

void Locomotion::build_observation(
    const PolicyConfig& policy, PolicyRuntime& runtime,
    const Inputs& inputs, const std::array<float, 3>& command) const
{
    auto& observation = runtime.observation;
    observation.clear();

    const auto append_value =
        [&observation](double value)
        {
            if (!representable_as_float(value)) {
                throw std::runtime_error(
                    "Observation contains a value not representable as float32");
            }

            observation.push_back(static_cast<float>(value));
        };

    const auto append_values =
        [&append_value](const auto& values)
        {
            for (const auto value : values) {
                append_value(value);
            }
        };

    for (const auto& block : policy.observation_order) {
        if (block == "base_linear_velocity") {
            append_values(inputs.base_velocity.linear_velocity);
        } else if (block == "base_angular_velocity") {
            append_values(inputs.imu.angular_velocity);
        } else if (block == "projected_gravity") {
            append_values(inputs.imu.projected_gravity);
        } else if (block == "relative_joint_positions") {
            for (const auto& joint : policy.observed_joints) {
                append_value(
                    inputs.joints.at(joint).position -
                    robot_config_.default_positions.at(joint));
            }
        } else if (block == "joint_velocities") {
            for (const auto& joint : policy.observed_joints) {
                append_value(inputs.joints.at(joint).velocity);
            }
        } else if (block == "previous_actions") {
            append_values(runtime.previous_actions);
        } else if (block == "velocity_command") {
            append_values(command);
        }
    }

    if (observation.size() != policy.observation_size) {
        throw std::runtime_error(
            "Observation size mismatch for policy: " + policy.name);
    }
}

void Locomotion::compute_actions(
    const PolicyConfig& policy, PolicyRuntime& runtime,
    const Inputs& inputs, const std::array<float, 3>& command) const
{
    build_observation(policy, runtime, inputs, command);

    const std::array<int64_t, 2> input_shape{
        1, static_cast<int64_t>(runtime.observation.size())};

    const auto memory_info =
        Ort::MemoryInfo::CreateCpu(OrtArenaAllocator, OrtMemTypeDefault);

    auto input_tensor = Ort::Value::CreateTensor<float>(
        memory_info,
        runtime.observation.data(),
        runtime.observation.size(),
        input_shape.data(),
        input_shape.size());

    const char* input_names[]{policy.input_name.c_str()};
    const char* output_names[]{policy.output_name.c_str()};

    auto outputs = runtime.session->Run(
        Ort::RunOptions{nullptr},
        input_names, &input_tensor, 1,
        output_names, 1);

    if (outputs.size() != 1 || !outputs[0].IsTensor()) {
        throw std::runtime_error(
            "Expected one output tensor for policy: " + policy.name);
    }

    const auto output_shape = outputs[0].GetTensorTypeAndShapeInfo().GetShape();
    const auto action_count = policy.controlled_joints.size();

    if (output_shape.size() != 2 ||
        output_shape[0] != 1 ||
        output_shape[1] != static_cast<int64_t>(action_count))
    {
        throw std::runtime_error(
            "Unexpected action tensor shape for policy: " + policy.name);
    }

    const float* actions = outputs[0].GetTensorData<float>();

    for (std::size_t i = 0; i < action_count; ++i) {
        if (!std::isfinite(actions[i])) {
            throw std::runtime_error(
                "Non-finite action returned by policy: " + policy.name);
        }
    }

    std::copy(actions, actions + action_count, runtime.actions.begin());
}

void Locomotion::prepare_joint_targets(
    const PolicyConfig& policy, PolicyRuntime& runtime) const
{
    for (std::size_t i = 0; i < policy.controlled_joints.size(); ++i) {
        const auto& joint = policy.controlled_joints[i];

        // Target = standing pose + scaled network action
        const double target =
            robot_config_.default_positions.at(joint) +
            static_cast<double>(runtime.actions[i]) *
            robot_config_.action_scales.at(joint);

        if (!std::isfinite(target)) {
            throw std::runtime_error(
                "Non-finite position target for joint: " + joint);
        }

        runtime.position_targets[i] = target;
    }
}

void Locomotion::reset_policy_runtime(
    const PolicyConfig& policy, PolicyRuntime& runtime) const
{
    const auto action_count = policy.controlled_joints.size();

    runtime.previous_actions.assign(action_count, 0.0f);
    runtime.actions.assign(action_count, 0.0f);
    runtime.observation.assign(policy.observation_size, 0.0f);
    runtime.position_targets.assign(action_count, 0.0);
}

}  // namespace g1_locomotion
