# AWS Small House

This static model packages the [AWS RoboMaker house used in the FPGA demo](https://github.com/JdeRobot/FPGA-robotics/tree/b197ad9418f10182829ff914d83fb3b3e7be8e52/sim_fpga/paper-FPGA_Robotics-sim-FPGA/paper_ros_ws/aws-robomaker-small-house-world-ros1).
The original model placements become links in a single model. The meshes use
local texture paths. The robot, person and ROS 1 plugins are excluded.

After building and sourcing the custom_robots package, include the house in a world with:

```xml
<include>
  <uri>model://aws_small_house</uri>
</include>
```

The floor is part of the model. Avoid adding another ground plane at the same height.
