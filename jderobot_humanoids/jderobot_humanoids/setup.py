from setuptools import setup

package_name = "jderobot_humanoids"

setup(
    name=package_name,
    version="0.1.0",
    packages=[package_name],
    data_files=[
        ("share/ament_index/resource_index/packages", ["resource/" + package_name]),
        ("share/" + package_name, ["package.xml"]),
    ],
    install_requires=["setuptools"],
    zip_safe=True,
    maintainer="Diego López Municio",
    maintainer_email="d.lopezm.2022@alumnos.urjc.es",
    description="Wrapper to command humanoid robots by velocity in Robotics Academy",
    license="GPL-3.0-only",
    entry_points={
        "console_scripts": [],
    },
)
