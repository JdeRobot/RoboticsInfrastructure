cmake_minimum_required(VERSION 4.2.3)
project(custom_robots)

# Define project root directory
set(RI_ROOT_DIR ${CMAKE_CURRENT_SOURCE_DIR}/..)

# Default to C99
if(NOT CMAKE_C_STANDARD)
  set(CMAKE_C_STANDARD 99)
endif()

# Default to C++14
if(NOT CMAKE_CXX_STANDARD)
  set(CMAKE_CXX_STANDARD 14)
endif()

if(CMAKE_COMPILER_IS_GNUCXX OR CMAKE_CXX_COMPILER_ID MATCHES "Clang")
  add_compile_options(-Wall -Wextra -Wpedantic)
endif()

# ===========================================================================
# find dependencies
set(PROJECT_DEPENDENCIES
    ament_cmake
    sensor_msgs
    rclcpp
    rclpy
    urdf
    xacro
    ament_cmake_ros
    pluginlib
    Threads)

foreach(dependency ${PROJECT_DEPENDENCIES})
  find_package(${dependency} REQUIRED)
endforeach()

# add_subdirectory(follow_person_harmonic)
add_subdirectory(warehouse_delivery)

# ============================================================================
# Person plugin
if(CMAKE_USE_PTHREADS_INIT)
  set(CMAKE_C_FLAGS ${CMAKE_C_FLAGS} "-pthread")
endif()

include_directories(${GAZEBO_INCLUDE_DIRS})

# ============================================================================
# Hooks
ament_environment_hooks("hooks/resource_paths.dsv.in")
ament_environment_hooks("hooks/resource_paths.sh")

# ============================================================================
# Resources
install(
  DIRECTORY
    follow_person_harmonic/models
    
    f1/models
    f1/launch

    autonomous_car/models
    autonomous_car/launch

    vacuum_cleaner/models
    vacuum_cleaner/launch

    quadrotor/models
    quadrotor/launch

    dingo/model
    dingo/launch

    mir100/models
    mir100/launch

    rover_4wd/model
    rover_4wd/launch

    Turtlebot2/model
    Turtlebot2/launch

    turtlebot3/models
    turtlebot3/launch

    turtlebot4/models
    turtlebot4/launch

    unitree_g1/models
    unitree_g1/launch

    grid_world/models

    laser_slam/models

    logistic_holonomic_robot/models
    logistic_holonomic_robot/launch

    logistic_ackermann_robot/models
    logistic_ackermann_robot/launch

    robot_arms/launch
    robot_arms/models
    robot_arms/config

    roomba_robot/models

    car_junction/models
    car_junction/scripts

    amazon_warehouse_harmonic/models

    package_delivery/models

    # AMAZON HOSPITAL
    amazon_hospital/models

    aws_small_house/models

    autopark_harmonic/models

    drone_assets/models
    drone_assets/bridges

    # drone cat-mouse city model (my_city_v3); its bridge yaml lives in
    # drone_assets/bridges above
    drone_cat_mouse/models

    city_assets/models
    
    3d_reconstruction/models
    
    marker_visual_loc/models

    turtlebot3/urdf
    turtlebot3/config

    laser_mapping/models

    restaurant/models
    
    pick_place/models

    palletizing/models
    palletizing/launch
    palletizing/params
    palletizing/config

    xlerobot/models
    xlerobot/launch

    mmo500/models
    mmo500/launch

    myagv_mycobot/models
    myagv_mycobot/launch

    myagv_mecharm/models
    myagv_mecharm/launch

    warehouse_delivery/models

    tomato_greenhouse/models

  DESTINATION share/${PROJECT_NAME})

# Palletizing box feeder node (ament_cmake package: install python node explicitly)
install(PROGRAMS
    palletizing/scripts/box_spawner.py
  DESTINATION lib/${PROJECT_NAME}
  RENAME box_spawner)

install(
  DIRECTORY palletizing/scripts/feeder
  DESTINATION lib/${PROJECT_NAME})

# Palletizing planning-scene publisher (injects conveyor + pallet as MoveIt
# collision objects so the planner routes around them; not student-facing).
install(PROGRAMS
    palletizing/scripts/palletizing_scene.py
  DESTINATION lib/${PROJECT_NAME}
  RENAME palletizing_scene)

# Real TurtleBot3 Burger cmd_vel watchdog
install(PROGRAMS
    turtlebot3/scripts/cmd_vel_watchdog.py
  DESTINATION lib/${PROJECT_NAME}
  RENAME cmd_vel_watchdog)

# install(
#   FILES ${RI_ROOT_DIR}/Launchers/follow_road.launch.py
#         ${RI_ROOT_DIR}/Launchers/rescue_people.launch.py
#   DESTINATION share/${PROJECT_NAME}/launch)

if(BUILD_TESTING)
  find_package(launch_testing_ament_cmake QUIET)
  if(launch_testing_ament_cmake_FOUND)
    # Use file(GLOB...) to find all test files matching the pattern
    file(GLOB TEST_FILES "${RI_ROOT_DIR}/test/test*.py")
    # Loop through each test file and add it as a launch test
    foreach(test_file ${TEST_FILES})
      add_launch_test(${test_file} TIMEOUT 90)
    endforeach()
  else()
    message(STATUS "launch_testing_ament_cmake not found, skipping launch tests.")
  endif()
endif()

ament_package()