import pytest

from app.hardware import DeviceHardware, SimulatedHardware


def test_simulated_readings_are_labelled_simulated():
    s = SimulatedHardware().status()
    assert s["source"] == "simulated"
    assert s["wifi"]["connected"] is True


def test_update_merges_nested_and_rejects_unknown_keys():
    hw = SimulatedHardware()
    s = hw.update({"display": {"brightness_pct": 40}, "storage_free_gb": 0.5})
    assert s["display"]["brightness_pct"] == 40
    assert s["display"]["power"] == "on"  # untouched sibling kept
    assert s["storage_free_gb"] == 0.5
    with pytest.raises(ValueError):
        hw.update({"rm_rf": True})
    with pytest.raises(ValueError):
        hw.update({"display": {"colour": "red"}})
    with pytest.raises(ValueError):
        hw.update({"power": "shut_down"})  # only via power_action


def test_wifi_disconnect_drops_internet_and_tailscale():
    s = SimulatedHardware().update({"wifi": {"connected": False}})
    assert s["internet"] is False
    assert s["tailscale"]["connected"] is False


def test_wifi_connect_success_and_failures():
    hw = SimulatedHardware()
    hw.update({"wifi": {"connected": False}})
    assert hw.wifi_connect("Nope")["ok"] is False
    assert hw.wifi_connect("SimulatedHome", "")["error"] == "authentication failed"
    hw.update({"wifi_next_connect_fails": True})
    assert hw.wifi_connect("SimulatedHome", "pw")["ok"] is False
    assert hw.wifi_connect("SimulatedHome", "pw")["ok"] is True  # failure flag is one-shot
    assert hw.status()["internet"] is True
    assert hw.wifi_connect("SimulatedCafeOpen")["ok"] is True  # open network, no password


def test_power_actions_only_change_simulated_state():
    hw = SimulatedHardware()
    assert hw.power_action("shutdown")["display"]["power"] == "off"
    assert hw.power_action("power_on")["power"] == "running"
    assert hw.power_action("reboot")["uptime_s"] < 5
    with pytest.raises(ValueError):
        hw.power_action("format_disk")


def test_reset_restores_defaults():
    hw = SimulatedHardware()
    hw.update({"cpu_temp_c": 85})
    hw.reset()
    assert hw.status()["cpu_temp_c"] == 48.5


def test_device_adapter_never_guesses(tmp_path):
    s = DeviceHardware(data_dir=tmp_path).status()
    assert s["source"] == "device"
    # Not measured by design: must be None, never a made-up value.
    for key in ("internet", "tailscale", "display", "capabilities"):
        assert s[key] is None
    assert s["storage_total_gb"] > 0
