cmake_minimum_required(VERSION 4.2.3)
project(jderobot_drones_cpp)

if(NOT CMAKE_CXX_STANDARD)
  set(CMAKE_CXX_STANDARD 17)
endif()

set(CMAKE_POSITION_INDEPENDENT_CODE ON)

list(APPEND CMAKE_PREFIX_PATH "/home/drones_ws/install")

find_package(ament_cmake REQUIRED)
find_package(rclcpp REQUIRED)
find_package(as2_core REQUIRED)
find_package(as2_msgs REQUIRED)
find_package(as2_motion_reference_handlers REQUIRED)
find_package(geometry_msgs REQUIRED)
find_package(sensor_msgs REQUIRED)
find_package(cv_bridge REQUIRED)
find_package(image_transport REQUIRED)
find_package(OpenCV REQUIRED)
find_package(std_srvs REQUIRED)
find_package(tf2 REQUIRED)

include_directories(include)

add_library(drone_lib_cpp SHARED src/drone_wrapper.cpp)

target_link_libraries(drone_lib_cpp 
  rclcpp::rclcpp 
  tf2::tf2
  as2_core::as2_core
  as2_msgs::as2_msgs
  as2_motion_reference_handlers::as2_motion_reference_handlers
  geometry_msgs::geometry_msgs
  sensor_msgs::sensor_msgs
  std_srvs::std_srvs
  cv_bridge::cv_bridge
  image_transport::image_transport
)

install(TARGETS drone_lib_cpp
  ARCHIVE DESTINATION lib
  LIBRARY DESTINATION lib
  RUNTIME DESTINATION bin
)

install(DIRECTORY include/ DESTINATION include)

ament_export_include_directories(include)
ament_export_libraries(drone_lib_cpp)
ament_export_dependencies(
  rclcpp
  tf2
  as2_core
  as2_msgs
  as2_motion_reference_handlers
  geometry_msgs
  sensor_msgs
  std_srvs
  cv_bridge
  image_transport
  OpenCV 
)
ament_package()