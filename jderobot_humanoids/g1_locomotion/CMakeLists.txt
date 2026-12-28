cmake_minimum_required(VERSION 3.12)
project(g1_locomotion)

set(CMAKE_CXX_STANDARD 20)
set(CMAKE_CXX_STANDARD_REQUIRED ON)
set(CMAKE_CXX_EXTENSIONS OFF)

if(CMAKE_COMPILER_IS_GNUCXX OR CMAKE_CXX_COMPILER_ID MATCHES "Clang")
  add_compile_options(-Wall -Wextra -Wpedantic)
endif()

find_package(ament_cmake REQUIRED)
find_package(rclcpp REQUIRED)
find_package(geometry_msgs REQUIRED)
find_package(sensor_msgs REQUIRED)
find_package(nav_msgs REQUIRED)
find_package(std_msgs REQUIRED)
find_package(ament_index_cpp REQUIRED)
find_package(rosidl_default_generators REQUIRED)
find_package(yaml-cpp REQUIRED)
find_package(onnxruntime_vendor REQUIRED)
find_package(Threads REQUIRED)

rosidl_generate_interfaces(${PROJECT_NAME}_interfaces
  "msg/PolicyList.msg"
  LIBRARY_NAME ${PROJECT_NAME}
)

rosidl_get_typesupport_target(policy_typesupport_target
  ${PROJECT_NAME}_interfaces
  "rosidl_typesupport_cpp"
)

# Active locomotion library, free of ROS so any C++ program can use it
add_library(${PROJECT_NAME} SHARED src/locomotion.cpp)

target_include_directories(${PROJECT_NAME} PUBLIC
  $<BUILD_INTERFACE:${CMAKE_CURRENT_SOURCE_DIR}/include>
  $<INSTALL_INTERFACE:include>
)

target_link_libraries(${PROJECT_NAME} PUBLIC
  onnxruntime::onnxruntime
  yaml-cpp::yaml-cpp
  Threads::Threads
)

# ROS 2 node that feeds the library and publishes its joint targets
add_executable(policy_manager_main src/policy_manager_node.cpp)

target_link_libraries(policy_manager_main
  ${PROJECT_NAME}
  rclcpp::rclcpp
  ${geometry_msgs_TARGETS}
  ${sensor_msgs_TARGETS}
  ${nav_msgs_TARGETS}
  ${std_msgs_TARGETS}
  ament_index_cpp::ament_index_cpp
  "${policy_typesupport_target}"
)

install(DIRECTORY include/
  DESTINATION include
)

install(TARGETS ${PROJECT_NAME}
  EXPORT export_${PROJECT_NAME}
  ARCHIVE DESTINATION lib
  LIBRARY DESTINATION lib
  RUNTIME DESTINATION bin
)

install(TARGETS policy_manager_main
  DESTINATION lib/${PROJECT_NAME}
)

install(DIRECTORY policies launch config
  DESTINATION share/${PROJECT_NAME}
)

install(PROGRAMS scripts/policy_selector.py
  DESTINATION lib/${PROJECT_NAME}
)

ament_export_targets(export_${PROJECT_NAME} HAS_LIBRARY_TARGET)
ament_export_dependencies(onnxruntime_vendor yaml-cpp rosidl_default_runtime)

ament_package()
