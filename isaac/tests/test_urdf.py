"""Test that the URDF keeps the names and axes the rest of the code relies on."""

import xml.etree.ElementTree as ET
from pathlib import Path

import pytest

REPO_ROOT = Path(__file__).resolve().parents[2]
URDFS = {
    "bench": REPO_ROOT / "isaac" / "src" / "sbal_isaac" / "assets" / "disk_rod.urdf",
    "test_rig": REPO_ROOT / "cad" / "urdf" / "disk_rod.urdf",
}


@pytest.mark.parametrize("model", list(URDFS))
def test_urdf_contract(model: str) -> None:
    """Links, joints, their order and their axes must match the contract in make_urdf.py."""
    robot = ET.parse(URDFS[model]).getroot()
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


def test_test_rig_meshes_exist() -> None:
    """Every mesh the test-rig URDF refers to must be in the repository."""
    urdf = URDFS["test_rig"]
    meshes = [mesh.get("filename") for mesh in ET.parse(urdf).getroot().iter("mesh")]
    assert meshes
    for filename in meshes:
        assert (urdf.parent / filename).is_file(), filename
