"""Snapshot diffing for live refresh (SPEC 6.2, FR5, FR6).

Pure Python, no Qt: unit-testable without a display.
"""

from __future__ import annotations

from dataclasses import dataclass, field

from .model import Topology


@dataclass
class TopologyDelta:
    """What changed between two topology snapshots."""

    added: list[str] = field(default_factory=list)
    removed: list[str] = field(default_factory=list)
    changed: list[str] = field(default_factory=list)

    def is_empty(self) -> bool:
        return not (self.added or self.removed or self.changed)


def diff_snapshots(before: Topology, after: Topology) -> TopologyDelta:
    """Compare two topology snapshots.

    A device is "changed" when any rendered attribute differs. Removed
    devices also remove their whole subtree (FR6).
    """
    delta = TopologyDelta()

    before_names = set(before.devices)
    after_names = set(after.devices)

    delta.added = sorted(after_names - before_names)
    delta.removed = sorted(before_names - after_names)

    for name in sorted(before_names & after_names):
        b = before.devices[name]
        a = after.devices[name]
        if _device_signature(b) != _device_signature(a):
            delta.changed.append(name)

    return delta


def _device_signature(dev) -> tuple:
    """Hashable signature of everything the UI renders."""
    return (
        dev.parent,
        dev.product,
        dev.manufacturer,
        dev.id_vendor,
        dev.id_product,
        dev.speed,
        dev.bcd_usb,
        dev.device_class,
        dev.device_subclass,
        dev.device_protocol,
        dev.max_power,
        dev.devnum,
        dev.removable,
        dev.port,
        dev.driver,
        dev.authorized,
        dev.serial,
        dev.usb_type,
        dev.kind,
    )


def affected_subtree(delta: TopologyDelta, topo: Topology) -> set[str]:
    """Every node whose rendering may change, including descendants.

    Used to repaint only what changed, and to drop subtrees of removed
    devices (FR6).
    """
    affected: set[str] = set()

    def add_subtree(name: str) -> None:
        affected.add(name)
        for child in topo.children_of(name):
            if child not in affected:
                add_subtree(child)

    for name in delta.added:
        add_subtree(name)
    for name in delta.removed:
        add_subtree(name)
    for name in delta.changed:
        add_subtree(name)

    return affected