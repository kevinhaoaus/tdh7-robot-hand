from setuptools import setup
pkg = "tdh7_driver"
setup(
    name=pkg, version="1.0.0", packages=[pkg],
    data_files=[("share/ament_index/resource_index/packages", ["resource/" + pkg]),
                ("share/" + pkg, ["package.xml"]),
                ("share/" + pkg + "/launch", ["launch/tdh7.launch.py"]),
                ("share/" + pkg + "/config", ["config/tdh7.yaml"])],
    install_requires=["setuptools", "pyserial"], zip_safe=True,
    entry_points={"console_scripts": ["tdh7_node = tdh7_driver.tdh7_node:main"]},
)
