"""Tests for devices_for_connections, the connection lookup that replaces async_get_device."""

from __future__ import annotations

from types import SimpleNamespace
from unittest.mock import MagicMock

import pytest
from homeassistant.core import HomeAssistant
from homeassistant.helpers import device_registry as dr
from pytest_homeassistant_custom_component.common import MockConfigEntry

from custom_components.bermuda.const import DOMAIN
from custom_components.bermuda.util import devices_for_connections


def _device(device_id: str) -> SimpleNamespace:
    return SimpleNamespace(id=device_id)


def test_uses_async_get_devices_when_available() -> None:
    """Current HA: every device sharing the connection comes back, once each."""
    esphome, unifi = _device("esphome"), _device("unifi")
    registry = MagicMock()
    registry.async_get_devices.return_value = [esphome, unifi, esphome]
    connections = {(dr.CONNECTION_NETWORK_MAC, "aa:bb:cc:dd:ee:ff")}

    assert devices_for_connections(registry, connections) == [esphome, unifi]
    registry.async_get_devices.assert_called_once_with(connections=connections)
    registry.async_get_device.assert_not_called()


def test_falls_back_to_container_lookup_on_older_ha() -> None:
    """Older HA has no async_get_devices: use devices.get_entries and drop its repeats."""
    device = _device("bt")

    class OldItems:
        def get_entries(self, identifiers, connections):
            assert identifiers is None
            for _ in connections:
                yield device  # the old container yields once per matching connection

    registry = SimpleNamespace(devices=OldItems())
    connections = {("bluetooth", "aa:bb:cc:dd:ee:ff"), ("bluetooth", "AA:BB:CC:DD:EE:FF")}

    assert devices_for_connections(registry, connections) == [device]


@pytest.mark.asyncio
async def test_real_registry_lookup(hass: HomeAssistant, mock_bermuda_entry: MockConfigEntry) -> None:
    """Against the installed HA's registry: the device comes back once, by any of its connections."""
    registry = dr.async_get(hass)
    device = registry.async_get_or_create(
        config_entry_id=mock_bermuda_entry.entry_id,
        identifiers={(DOMAIN, "scanner")},
        connections={
            (dr.CONNECTION_BLUETOOTH, "aa:bb:cc:dd:ee:ff"),
            (dr.CONNECTION_NETWORK_MAC, "aa:bb:cc:dd:ee:ff"),
        },
    )

    found = devices_for_connections(
        registry,
        {
            (dr.CONNECTION_BLUETOOTH, "aa:bb:cc:dd:ee:ff"),
            (dr.CONNECTION_NETWORK_MAC, "aa:bb:cc:dd:ee:ff"),
            (dr.CONNECTION_NETWORK_MAC, "AA:BB:CC:DD:EE:FF"),
        },
    )

    assert [d.id for d in found] == [device.id]
    assert devices_for_connections(registry, {(dr.CONNECTION_NETWORK_MAC, "11:22:33:44:55:66")}) == []
