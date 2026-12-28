#!/bin/bash
# Generates the clangd configuration used by the C++ LSP for the user code.
# It has to run after building the workspaces, as it lists the installed headers.
# It is saved as user configuration because /workspace/code is deleted in each execution.

config_dir="${XDG_CONFIG_HOME:-$HOME/.config}/clangd"
ros_include="/opt/ros/${ROS_DISTRO:-lyrical}/include"

# ROS packages install their headers in include/<package>/<package>
package_includes() {
  local dir
  for dir in "$1"/*/; do
    dir="${dir%/}"
    if [ -d "$dir/$(basename "$dir")" ] || [ -d "$dir/moveit" ] || [ -d "$dir/ompl" ] || \
       [ -d "$dir/urdf_model" ] || [ -d "$dir/urdf_parser" ]; then
      echo "$dir"
    fi
  done
}

# The order matters: OpenCV 5 and its cv_bridge go before the ones from ROS and Ubuntu
list_includes() {
  local workspace dir
  echo /opt/opencv5/include/opencv5
  package_includes /opt/opencv5/include
  for workspace in ws drones_ws drivers_ws; do
    for dir in /home/$workspace/install/*/include; do
      [ -d "$dir" ] || continue
      package_includes "$dir"
      echo "$dir"
    done
  done
  package_includes "$ros_include"
  echo "$ros_include"
  echo /usr/include/eigen3
}

mkdir -p "$config_dir"
{
  echo "If:"
  echo "  PathMatch: /workspace/.*"
  echo "CompileFlags:"
  echo "  Add:"
  # Same standard that rclcpp sets when compiling the exercises
  echo "    - -std=gnu++20"
  # Exercise headers (HAL, WebGUI, Frequency), available once the code has been run
  echo "    - -I/workspace/code"
  echo "    - -I/workspace/code/libs/include"
  list_includes | while read -r dir; do
    echo "    - -isystem$dir"
  done
  # Headers like rclcpp.hpp or opencv.hpp only include others, so clangd reports them as unused
  echo "Diagnostics:"
  echo "  UnusedIncludes: None"
} > "$config_dir/config.yaml"
