# Policy Configuration

This directory contains the robot's general configuration and the configuration for each locomotion policy. ONNX models are stored in `../policies`.

## Robot Configuration

`robot.yaml` defines the parameters shared by all policies:

| Parameter | Description |
| --- | --- |
| `default_policy` | Default policy name. Must match the `name` field of an available policy. |
| `sensor_timeout_ms` | Sensor timeout, in milliseconds. |
| `default_positions` | Reference positions, indexed by joint name. |
| `action_scales` | Action scaling factors, indexed by joint name. |

When changing reference positions or action scales, check their compatibility with the policies that use them.

## Policy Configuration

Each policy has the following configuration parameters:

| Parameter | Description |
| --- | --- |
| `name` | Policy identifier. |
| `model` | Path to the ONNX model used by the policy. |
| `frequency_hz` | Execution frequency, in hertz. |
| `input_name` | Model input name, such as `obs`. |
| `output_name` | Model output name, such as `actions`. |
| `controlled_joints` | Ordered list of joints controlled by the policy. |
| `observed_joints` | Optional list of joints whose positions are included in the observation. |
| `observation_order` | Order of the observation blocks that form the model input. |

Input and output names must match those defined in the model. The number and order of controlled joints must match the actions returned by the network.

### Observed Joints

Observed joints are selected as follows:

- If `observed_joints` is omitted, the joints listed in `controlled_joints` are observed.
- If `observed_joints` is provided, only the listed joints are observed, regardless of whether they are controlled.

Example:

```yaml
controlled_joints:
  - left_hip_pitch_joint
  - right_hip_pitch_joint

observed_joints:
  - left_hip_pitch_joint
  - waist_yaw_joint
```

In this example, the policy controls both hip joints but observes the positions of the left hip and waist joints. The right hip position is excluded from the observation.

Keep joints in the order expected by the network. `observed_joints` replaces the default selection; it does not extend `controlled_joints`.

### Observation Order

`observation_order` defines which information blocks are included in the input and their order. For example:

```yaml
observation_order:
  - base_linear_velocity
  - base_angular_velocity
  - projected_gravity
  - relative_joint_positions
  - joint_velocities
  - previous_actions
  - velocity_command
```

| Block | Information |
| --- | --- |
| `base_linear_velocity` | Base linear velocity. |
| `base_angular_velocity` | Base angular velocity. |
| `projected_gravity` | Projected gravity. |
| `relative_joint_positions` | Relative joint positions. |
| `joint_velocities` | Joint velocities. |
| `previous_actions` | Actions from the previous step. |
| `velocity_command` | Velocity command. |

You may remove blocks from `observation_order`, but you cannot add blocks outside the supported list above. The selected blocks, their dimensions, and their order must match the model's expected input. Changing the configuration does not automatically adapt the model to a different input.

### Model Output

The network output must always contain one command for each joint listed in `controlled_joints`, in exactly the same order. Output element `i` corresponds to the command sent to `controlled_joints[i]`.

The number of output commands must therefore equal the number of entries in `controlled_joints`.

## Adding or Modifying a Policy

1. Store the ONNX model in `../policies` and set `model` according to the node's path resolution rules.
2. Set `name`, `frequency_hz`, `input_name`, and `output_name`.
3. Configure `controlled_joints` to match the number and order of model actions.
4. Define `observation_order`. Set `observed_joints` if joint positions must be observed independently of the controlled joints.
5. Check the required reference positions and action scales in `robot.yaml`. Update `default_policy` if the new policy should be selected by default.

Before using the policy, verify that the node loads its configuration and model, and that the input and output dimensions match.