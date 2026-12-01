from lan_pulse.identity import derive_device_id


def test_device_id_is_deterministic():
    assert derive_device_id("ABC-123") == derive_device_id("abc-123")


def test_device_id_is_namespaced_and_not_raw_identifier():
    result = derive_device_id("sensitive-machine-id")
    assert result.startswith("dev_")
    assert "sensitive-machine-id" not in result


def test_different_installations_have_different_ids():
    assert derive_device_id("machine-a") != derive_device_id("machine-b")
