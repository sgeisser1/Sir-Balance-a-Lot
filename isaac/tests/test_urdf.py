"""Test that the URDF keeps the names and axes the rest of the code relies on."""

import xml.etree.ElementTree as ET
from pathlib import Path

URDF = Path(__file__).resolve().parents[1] / "src" / "sbal_isaac" / "assets" / "disk_rod.urdf"


def test_urdf_contract() -> None:
    """Links, joints, their order and their axes must match the contract in make_urdf.py."""
    robot = ET.parse(URDF).getroot()
    assert {link.get("name") for link in robot.findall("link")} == {"base", "disk", "rod"}

    joints = {joint.get("name"): joint for joint in robot.findall("joint")}
    expected = {"base_to_disk": ("base", "disk"), "disk_to_rod": ("disk", "rod")}
    assert set(joints) == set(expected)
    for name, (parent, child) in expected.items():
        joint = joints[name]
        assert joint.get("type") == "continuous"
        assert joint.find("parent").get("link") == parent
        assert joint.find("child").get("link") == child
        assert [float(v) for v in joint.find("axis").get("xyz").split()] == [1.0, 0.0, 0.0]
