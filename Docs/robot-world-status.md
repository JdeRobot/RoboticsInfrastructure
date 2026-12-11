# Table of robots, scenes and worlds

## Robots

"Real driver" = a working ROS2 integration against the physical robot, not just a codebase that could theoretically support one. None of RI's robots have one today.

| Robot ID           |                                         Launch path                                          |       Entity name        |                   Configs available                    | Sensors                | Actuators                                         | Real driver | URDF/SDF | Notes                                |
| ------------------- | :--------------------------------------------------------------------------------------------: | :-----------------------: | :------------------------------------------------------: | ----------------------- | -------------------------------------------------- | :---------: | :--------: | -------------------------------------- |
| Ur5                |                      CustomRobots/ur5/launch/ur5.launch.py                      |       ur5_robotiq        |                                                        | camera (optional)      | 6-DOF arm + Robotiq 2F-85 gripper                 |             |   URDF   | Broken Reset                         |
| Ur3                |               CustomRobots/robot_arms/launch/ur3.launch.py                      |       ur3_robotiq        |                      sensor=(camera)                    | camera (optional)      | 6-DOF arm + Robotiq 2F-85 gripper                 |             |   URDF   |                                       |
| Ur10 Suction       |            CustomRobots/robot_arms/launch/ur10_suction.launch.py                |       ur10_suction       |                                                        | suction contact sensor | 6-DOF arm + suction gripper                       |             |   URDF   |                                       |
| Dobot Magician     |           CustomRobots/robot_arms/launch/dobot_magician.launch.py               |  dobot_magician_gripper  |                                                        | none                    | 4-DOF arm + parallel gripper                      |             |   URDF   | Branch `dobot-magician`, not merged  |
| F1 car             |                       CustomRobots/f1/launch/f1.launch.py                       |            f1            |      mode=(holo/ackermann) sensor=(camera/laser)       | camera or laser        | ackermann or holonomic steering                   |             |   URDF   |                                       |
| Autonomous car     |           CustomRobots/autonomous_car/launch/autonomous_car.launch.py           |      autonomous_car      | mode=(holonomic/ackermann) sensor=(camera/laser/lidar) | camera, lidar or laser | ackermann or holonomic steering                   |             |   URDF   |                                       |
| Vacuum cleaner     |           CustomRobots/vacuum_cleaner/launch/vacuum_cleaner.launch.py           |      vacuum_cleaner      |                 sensor=(camera/laser)                  | camera or laser        | differential drive                                |             | URDF/SDF | Broken bumper in URDF                |
| Quadrotor          |                CustomRobots/quadrotor/launch/quadrotor.launch.py                |        drone0         |               sensor=(camera) namespace                | camera(s), IMU         | multirotor (4 motors), optional magnetic gripper  |             | URDF |                                           |
| Rover 4wd          |                CustomRobots/quadrotor/launch/rover_4wd.launch.py                |        rover_4wd         |               noise=(none/low/med/high)                | laser, IMU             | differential drive                                |             |   URDF   |                                       |
| Logistic Holonomic | CustomRobots/logistic_holonomic_robot/launch/logistic_holonomic_robot.launch.py | logistic_holonomic_robot |                                                        | none                    | holonomic drive                                   |             | URDF/SDF | Ball joint fails in URDF             |
| Logistic Ackermann | CustomRobots/logistic_ackermann_robot/launch/logistic_ackermann_robot.launch.py | logistic_ackermann_robot |                                                        | none                    | ackermann steering                                |             |   URDF   |                                       |
| TurtleBot 2        |               CustomRobots/Turtlebot2/launch/turtlebot2.launch.py               |        turtlebot2        |                 sensor=(camera/stereo)                 | camera or stereo, laser, IMU | differential drive                          |             |   URDF   |                                       |
| TurtleBot 3        |               CustomRobots/Turtlebot2/launch/turtlebot2.launch.py               |        turtlebot3        |               noise=(none/low/med/high)                | camera or laser, IMU   | differential drive                                |             |   URDF   |                                       |
| Dingo              |                    CustomRobots/dingo/launch/dingo.launch.py                    |          do150           |               noise=(none/low/med/high)                | laser, IMU             | mecanum drive (omnidirectional)                   |             |   URDF   |                                       |
| MiR100             |                   CustomRobots/mir100/launch/mir100.launch.py                   |          mir100          |     noise=(none/low/med/high) basket=(true/false)      | 2x laser, IMU          | differential drive                                |             |   URDF   | Branch `mir100-robot`, not merged    |
| TurtleBot 4        |               CustomRobots/turtlebot4/launch/turtlebot4.launch.py               |        turtlebot4        |               noise=(none/low/med/high)                | laser, IMU             | differential drive                                |     ok      |   URDF   |                                       |

## Scenes

"Robot included" means that the scene launcher only launches the scene and not the robot.

| World ID                             |           Launch path (/opt/jderobot/Launchers)           |          Spawn point           | Robot included | 🟧 Gazebo Harmonic | Notes        |
| ------------------------------------ | :-------------------------------------------------------: | :----------------------------: | :------------: | :----------------: | ------------ |
| 3d Reconstruction                    |                3d_reconstruction.launch.py                |          0,0,0,0,0,0           |       No       |         ok         |              |
| City Large                           |                   basic_city.launch.py                    |     0,0,0.1,0,0,-1.5529944     |       No       |         ok         |              |
| Autopark_line                        |                  autopark_line.launch.py                  |       -7,2.5,0.004,0,0,0       |       No       |         ok         |              |
| Autopark_battery                     |                autopark_battery.launch.py                 |       -7,2.5,0.004,0,0,0       |       No       |         ok         |              |
| Autopark_sideways                    |                autopark_sideways.launch.py                |       -7,2.5,0.004,0,0,0       |       No       |         ok         |              |
| Autoparking Gas Station: In battery  |          gas_station_battery_ackermann.launch.py          |                                |      Yes       |                    |              |
| Autoparking Gas Station: In line     |           gas_station_line_ackermann.launch.py            |                                |      Yes       |                    |              |
| Autoparking Gas Station: Parking lot |          gas_station_parking_ackermann.launch.py          |                                |      Yes       |                    |              |
| Follow Person                        |             follow_person_harmonic.launch.py              |      -1.0,10.0,0.1,0,0,0       |       No       |         ok         |              |
| Follow Person Teleop                 |          follow_person_teleop_harmonic.launch.py          |      -1.0,10.0,0.1,0,0,0       |       No       |         ok         |              |
| Laser Mapping Warehouse              |                  laser_mapping.launch.py                  |   14.25,-10.75,0.1,0,-0,3.14   |       No       |         ok         |              |
| Small Laser Mapping Warehouse        |               small_laser_mapping.launch.py               |          0,0,0,0,0,0           |       No       |         ok         |              |
| UDC Lab Grid World                   |                     udc_lab.launch.py                     |     -0.2,1.8,0,0,0,-1.5708     |       No       |         ok         |              |
| Simple Circuit                       |                 simple_circuit.launch.py                  | 53.462,-10.734,0.004,0,0,-1.57 |       No       |         ok         |              |
| Montmelo Circuit                     |                montmelo_circuit.launch.py                 |  27.18,-31.55,0,0,0.01,-3.12   |       No       |         ok         |              |
| Montreal Circuit                     |                montreal_circuit.launch.py                 |   -200.88,-90.72,0,0,0,-2.83   |       No       |         ok         |              |
| Nurburgring Circuit                  |               nurburgring_circuit.launch.py               |    -74.29,37.74,0,0,0,-0.51    |       No       |         ok         |              |
| Monaco Circuit                       |                 monaco_circuit.launch.py                  | -105.223,-70.77,-1.8,0,0,1.69  |       No       |         ok         |              |
| Spa Circuit                          |                   spa_circuit.launch.py                   |                                |      No       |                    |              |
| Obstacle Avoidance                   |              obstacle_avoidance_h.launch.py               |     0.04,0.68,0,0,0,-1.57      |       No       |         ok         |              |
| Rescue People                        |                  rescue_people.launch.py                  |         0,0,1.45,0,0,0         |       No       |         ok         |              |
| Warehouse 1                          |                   warehouse1.launch.py                    |         0,0,0.1,0,0,0          |       No       |         ok         |              |
| Warehouse 2                          |                   warehouse2.launch.py                    |         0,0,0.1,0,0,0          |       No       |         ok         |              |
| Restaurant                           |                   restaurant.launch.py                    |                                |      Yes       |                    |              |
| Small House                          |                   small_house.launch.py                   |         -1,1.5,0,0,0,0         |       No       |         ok         |              |
| Vacuums House Markers                |                 detailed_house.launch.py                  |       1,-1.5,0.43,0,0,0        |       No       |         ok         |              |
| Small House Roof                     |                small_house_roof.launch.py                 |         -1,1.5,0,0,0,0         |       No       |         ok         |              |
| Follow Road                          |                   follow_road.launch.py                   |     17.96,0.0,0.3,0,0,-2.0     |       No       |         ok         |              |
| Car Junction                         |                  car_junction.launch.py                   |      2.5,-30,0.1,0,0,1.57      |       No       |         ok         |              |
| Drone Gymkhana                       |                 drone_gymkhana.launch.py                  |    0.0,0.0,1.0,0.0,0.0,0.0     |       No       |         ok         |              |
| Tower Inspection                     |             power_tower_inspection.launch.py              |     -21.0,-4.0,1.45,0,0,0      |       No       |         ok         |              |
| Labyrinth Escape                     |                labyrinth_escape.launch.py                 |       -18,-8.5,0.3,0,0,0       |       No       |         ok         |              |
| Package delivery world               |                package_delivery.launch.py                 |    -1.0,-4.0,0.3,0,0,1.5729    |       No       |         ok         |              |
| Rover 4wd Warehouse                  |               rover_4wd_warehouse.launch.py               |         0,0,0.15,0,0,0         |       No       |         ok         |              |
| Pick And Place                       |                   pick_place.launch.py                    |         0,0,0.9,0,0,0          |       No       |         ok         | Reset broken |
| Machine Vision                       | machine_vision_harmonic/machine_vision_harmonic.launch.py |         0,0,0.9,0,0,0          |      No       | ok | Reset broken |
