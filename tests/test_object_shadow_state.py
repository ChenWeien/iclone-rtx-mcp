import importlib
import sys
import types
from pathlib import Path

import pytest


PLUGIN_DIR = Path(__file__).resolve().parents[1] / "plugin"
sys.path.insert(0, str(PLUGIN_DIR))

RLPy = sys.modules.setdefault("RLPy", types.ModuleType("RLPy"))
for _name in ("Object", "Avatar", "Prop", "Camera", "Light", "Particle", "Path", "LensFlare"):
    setattr(RLPy, "EObjectType_" + _name, 1)
RLPy.RStatus = types.SimpleNamespace(Success=0)

commands = importlib.import_module("iclone_mcp_commands")
scene = importlib.import_module("iclone_mcp_tool_scene")


class ShadowObject:
    def __init__(self):
        self.cast_shadow = False
        self.receive_shadow = True
        self.setter_args = None

    def GetID(self):
        return 23

    def GetName(self):
        return "Shadowed prop"


@pytest.fixture
def shadow_scene(monkeypatch):
    obj = ShadowObject()
    rlpy = types.ModuleType("RLPy")
    for name in ("Object", "Avatar", "Prop", "Camera", "Light", "Particle", "Path", "LensFlare"):
        setattr(rlpy, "EObjectType_" + name, 1)
    rlpy.RStatus = types.SimpleNamespace(Success=0)
    rlpy.RScene = types.SimpleNamespace(QueryObjectByID=lambda object_id: obj if object_id == "23" else None)
    monkeypatch.setattr(commands, "RLPy", rlpy)
    monkeypatch.setattr(scene, "RLPy", rlpy)

    def set_shadow_state(handle, cast_shadow, receive_shadow, all_levels, record_undo):
        assert handle == 23
        obj.cast_shadow = cast_shadow
        obj.receive_shadow = receive_shadow
        obj.setter_args = (all_levels, record_undo)

    rlp2 = types.SimpleNamespace(
        System=types.SimpleNamespace(GetInterface=lambda: types.SimpleNamespace(ToHandle=int)),
        Query=types.SimpleNamespace(GetInterface=lambda: types.SimpleNamespace(
            ShadowState=lambda handle: (obj.cast_shadow, obj.receive_shadow)
        )),
        Edit=types.SimpleNamespace(GetInterface=lambda: types.SimpleNamespace(
            SetShadowState=set_shadow_state
        )),
    )
    monkeypatch.setitem(sys.modules, "RLPy2", rlp2)
    return obj


def test_cast_only_preserves_receive_and_reads_back(shadow_scene):
    result = scene.set_object_state({"object_id": "23", "cast_shadow": True})

    assert shadow_scene.cast_shadow is True
    assert shadow_scene.receive_shadow is True
    assert shadow_scene.setter_args == (False, True)
    assert result["shadow_state"] == {"cast_shadow": True, "receive_shadow": True}


def test_all_shadows_sets_cast_and_receive(shadow_scene):
    result = scene.set_object_state(
        {"object_id": "23", "cast_shadow": True, "receive_shadow": True, "all_levels": True}
    )

    assert shadow_scene.setter_args == (True, True)
    assert result["shadow_state"] == {"cast_shadow": True, "receive_shadow": True}


def test_requires_a_shadow_setting_and_one_object_target(shadow_scene):
    with pytest.raises(ValueError, match="Provide visible, static, cast_shadow, or receive_shadow"):
        scene.set_object_state({"object_id": "23"})
    with pytest.raises(ValueError, match="either object_id or name"):
        scene.set_object_state({"object_id": "23", "name": "Shadowed prop", "cast_shadow": True})
