from glob import glob
from setuptools import setup

setup(
    name='amr_bringup',
    version='0.1.0',
    packages=['amr_bringup', 'amr_bringup.web_control'],
    data_files=[
        ('share/ament_index/resource_index/packages', ['resource/amr_bringup']),
        ('share/amr_bringup', ['package.xml']),
        ('share/amr_bringup/launch', glob('launch/*.launch.py')),
        ('share/amr_bringup/config', glob('config/*')),
        ('share/amr_bringup/web_static', glob('web_static/*')),
    ],
    install_requires=['setuptools'],
    zip_safe=True,
    maintainer='AMR contributors',
    maintainer_email='maintainers@example.com',
    description='Manual driving and mapping simulation bringup',
    license='Apache-2.0',
    entry_points={
        'console_scripts': [
            'command_gate = amr_bringup.command_gate_node:main',
            'hardware_feedback = amr_bringup.hardware_feedback_node:main',
            'simulation_profile = amr_bringup.simulation_profile_node:main',
            'simulation_operator = amr_bringup.simulation_operator:main',
            'laptop_mapping = amr_bringup.laptop_mapping_node:main',
            'physical_mapping = amr_bringup.physical_mapping_node:main',
            'laptop_mapping_operator = amr_bringup.laptop_mapping_operator:main',
            'amr_web_gateway = amr_bringup.web_control.server:main',
        ]
    },
)
