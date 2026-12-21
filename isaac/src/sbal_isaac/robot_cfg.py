"""The disk-rod robot: URDF model plus everything the URDF does not know.

Geometry, mass and inertia come from ``assets/disk_rod.urdf``. Joint friction
and the motor's rotor inertia are set here, with values from the system config.
"""

from pathlib import Path

import isaaclab.sim as sim_utils
import yaml
from isaaclab.actuators import ImplicitActuatorCfg
from isaaclab.assets import ArticulationCfg
from isaaclab.sim.converters import UrdfConverter, UrdfConverterCfg

ASSETS_DIR = Path(__file__).resolve().parent / "assets"
SYSTEM_CONFIG_PATH = Path(__file__).resolve().parents[3] / "configs" / "system" / "disk_rod_bench.yml"

DISK_JOINT = "base_to_disk"
"""Name of the joint with angle alpha."""
ROD_JOINT = "disk_to_rod"
"""Name of the joint with angle beta."""

with open(SYSTEM_CONFIG_PATH) as _file:
    SYSTEM_CONFIG: dict = yaml.safe_load(_file)

# Convert the URDF to USD, the format Isaac Lab loads. This runs when this file is imported,
# because the converter only works before the simulation has started. It is skipped when the
# URDF has not changed since the last conversion.
_usd_path = UrdfConverter(
    UrdfConverterCfg(
        asset_path=str(ASSETS_DIR / "disk_rod.urdf"),
        usd_dir=str(ASSETS_DIR / "usd"),
        fix_base=True,
        merge_fixed_joints=False,
        joint_drive=UrdfConverterCfg.JointDriveCfg(target_type="none"),
    )
).usd_path

DISK_ROD_CFG = ArticulationCfg(
    spawn=sim_utils.UsdFileCfg(usd_path=_usd_path),
    # disk center 0.5 m above the ground, so the rod never touches it
    init_state=ArticulationCfg.InitialStateCfg(pos=(0.0, 0.0, 0.5), joint_pos={DISK_JOINT: 0.0, ROD_JOINT: 0.0}),
    # stiffness = damping = 0: no built-in controller, the joint only feels the torque we command
    actuators={
        "motor": ImplicitActuatorCfg(
            joint_names_expr=[DISK_JOINT],
            stiffness=0.0,
            damping=0.0,
            viscous_friction=SYSTEM_CONFIG["disk"]["friction_alpha"],
            friction=SYSTEM_CONFIG["disk"]["friction_coulomb_alpha"],
            armature=SYSTEM_CONFIG["disk"]["rotor_inertia"],
        ),
        "bearing": ImplicitActuatorCfg(
            joint_names_expr=[ROD_JOINT],
            stiffness=0.0,
            damping=0.0,
            viscous_friction=SYSTEM_CONFIG["rod"]["friction_beta"],
            friction=SYSTEM_CONFIG["rod"]["friction_coulomb_beta"],
        ),
    },
)
"""Configuration of the disk-rod robot."""
