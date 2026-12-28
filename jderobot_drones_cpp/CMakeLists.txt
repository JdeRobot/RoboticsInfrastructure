cmake_minimum_required(VERSION 4.2.3)
set(PROJECT_NAME jderobot_drones_cpp)
project(${PROJECT_NAME})

if(NOT CMAKE_CXX_STANDARD)
  set(CMAKE_CXX_STANDARD 17)
endif()

set(CMAKE_POSITION_INDEPENDENT_CODE ON)

list(APPEND CMAKE_PREFIX_PATH "/home/drones_ws/install")

# find dependencies
set(PROJECT_DEPENDENCIES
  ament_cmake
  rclcpp
  as2_core
  as2_msgs
  as2_motion_reference_handlers
  geometry_msgs
  sensor_msgs
  cv_bridge
  image_transport
  OpenCV
  std_srvs
  tf2
)

foreach(DEPENDENCY ${PROJECT_DEPENDENCIES})
  find_package(${DEPENDENCY} REQUIRED)
endforeach()

include_directories(include)

add_library(${PROJECT_NAME} SHARED src/drone_wrapper.cpp)

target_link_libraries(${PROJECT_NAME} 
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
  ${OpenCV_LIBS}
)

install(DIRECTORY include/ DESTINATION include)

install(TARGETS ${PROJECT_NAME}
  EXPORT jderobot_drones_cpp
  ARCHIVE DESTINATION lib
  LIBRARY DESTINATION lib
  RUNTIME DESTINATION bin
)

ament_export_include_directories(include)
ament_export_libraries(${PROJECT_NAME})
ament_export_dependencies(${PROJECT_DEPENDENCIES})
ament_package()