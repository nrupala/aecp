"""Launcher unit rendering tests: kernel-primitive isolation contract (ADR-0003)."""

from aecp.launcher.units import Paths, render_units
from aecp.spec import deployment_components


def test_all_components_render():
    """Check render_units produces a unit for every deployed component plus the slice and the target."""
    units = render_units()
    comps = deployment_components()
    for name, comp in comps.items():
        assert comp.unit in units, f"missing unit {comp.unit} for {name}"
    assert "aecp.slice" in units
    assert "aecp.target" in units


def test_slice_contract():
    """Check the slice unit contains a Slice section with CPU and memory accounting enabled."""
    slice_unit = render_units()["aecp.slice"]
    assert "[Slice]" in slice_unit
    assert "MemoryAccounting=yes" in slice_unit
    assert "CPUAccounting=yes" in slice_unit


def test_no_docker_anywhere():
    """Check no rendered unit mentions docker, podman or containerd."""
    units = render_units()
    joined = "\n".join(units.values()).lower()
    for forbidden in ("docker", "podman", "containerd"):
        assert forbidden not in joined


def test_every_service_uses_aecp_slice_and_restart():
    """Check every service unit uses aecp.slice, sets a memory maximum and Restart=on-failure, and runs as the aecp user."""
    units = render_units()
    for name, text in units.items():
        if name in ("aecp.slice", "aecp.target"):
            continue
        assert "Slice=aecp.slice" in text, name
        assert "MemoryMax=" in text, name
        assert "Restart=on-failure" in text, name
        assert "User=aecp" in text, name


def test_service_dependencies():
    """Check rendered units declare the expected dependencies: task manager on job manager, S3 gateway on Ozone OM, gateway on Solr, and Guacamole on guacd."""
    units = render_units()
    tm = units["aecp-flink-taskmanager.service"]
    assert "aecp-flink-jobmanager.service" in tm
    s3g = units["aecp-ozone-s3g.service"]
    assert "aecp-ozone-om.service" in s3g
    gw = units["aecp-gateway.service"]
    assert "aecp-solr.service" in gw
    guac = units["aecp-guacamole.service"]
    assert "aecp-guacd.service" in guac


def test_target_wants_all_services():
    """Check the aecp.target unit wants every deployed component's unit."""
    units = render_units()
    target = units["aecp.target"]
    comps = deployment_components()
    for comp in comps.values():
        assert comp.unit in target, comp.unit


def test_zeppelin_port_8083_env():
    """Check the Zeppelin unit sets ZEPPELIN_PORT=8083 and the Pulsar unit does not mention 8083."""
    units = render_units()
    assert "ZEPPELIN_PORT=8083" in units["aecp-zeppelin.service"]
    assert "8083" not in units["aecp-pulsar.service"]


def test_flight_and_gateway_ports():
    """Check the Flight unit passes port 8815 and the gateway unit passes port 8847."""
    units = render_units()
    assert "--port 8815" in units["aecp-arrow-flight.service"]
    assert "--port 8847" in units["aecp-gateway.service"]


def test_custom_paths():
    """Check rendering with custom Paths puts the custom apps path in the Pulsar unit and the custom venv path in the Flight unit."""
    p = Paths(apps="/x/apps", data="/x/data", venv="/x/venv", java_home="/x/jdk")
    units = render_units(paths=p)
    assert "/x/apps/pulsar/bin/pulsar" in units["aecp-pulsar.service"]
    assert "/x/venv/bin/python" in units["aecp-arrow-flight.service"]
