"""Proxmox node foundation resource composition."""

from __future__ import annotations

from dataclasses import dataclass

import pulumi
import pulumi_random as random
from pulumi_command.remote import Command, ConnectionArgs
from pulumi_proxmoxve.acl import Acl
from pulumi_proxmoxve.apt.repository import Repository
from pulumi_proxmoxve.apt.standard.repository import Repository as StandardRepository
from pulumi_proxmoxve.network.linux.bridge import Bridge
from pulumi_proxmoxve.role_legacy import RoleLegacy
from pulumi_proxmoxve.user_legacy import UserLegacy

from .maintenance import system_update_timer_command


@dataclass(frozen=True)
class ProxmoxNodeConfig:
    """Physical Proxmox node settings shared by multiple workloads."""

    name: str
    management_cidr: str
    default_bridge_name: str
    default_gateway: str
    uplink_ports: list[str]


@dataclass(frozen=True)
class BridgeConfig:
    """Single managed Linux bridge definition."""

    resource_name: str
    name: str
    address: str
    gateway: str | None = None
    uplink_ports: list[str] | None = None
    autostart: bool = True
    comment: str = "Managed by Pulumi; Linux bridge"
    import_id: str | None = None


@dataclass(frozen=True)
class UserConfig:
    """Single Proxmox user definition."""

    username: str
    role_id: str
    pam_enabled: bool


@dataclass
class FoundationResources:
    """Outputs from composing the node foundation resources."""

    default_network_name: pulumi.Output[str]
    generated_passwords: dict[str, pulumi.Output[str]]


@dataclass(frozen=True)
class AptRepositorySpec:
    """Single apt repository toggle managed on a node."""

    resource_name: str
    handle: str
    enabled: bool


APT_REPOSITORY_SPECS = [
    AptRepositorySpec("pve-no-subscription", "no-subscription", True),
    AptRepositorySpec("pve-enterprise", "enterprise", False),
    AptRepositorySpec("ceph-squid-no-subscription", "ceph-squid-no-subscription", True),
    AptRepositorySpec("ceph-squid-enterprise", "ceph-squid-enterprise", False),
]

OPERATIONS_ROLE_ID = "Operations"
OPERATIONS_PRIVILEGES = [
    "Datastore.Allocate",
    "Datastore.AllocateSpace",
    "Datastore.AllocateTemplate",
    "Datastore.Audit",
    "Group.Allocate",
    "Mapping.Audit",
    "Mapping.Use",
    "Pool.Allocate",
    "Pool.Audit",
    "Realm.AllocateUser",
    "SDN.Allocate",
    "SDN.Audit",
    "SDN.Use",
    "Sys.Audit",
    "Sys.Console",
    "Sys.Modify",
    "Sys.Syslog",
    "User.Modify",
    "VM.Allocate",
    "VM.Audit",
    "VM.Backup",
    "VM.Clone",
    "VM.Config.CDROM",
    "VM.Config.CPU",
    "VM.Config.Cloudinit",
    "VM.Config.Disk",
    "VM.Config.HWType",
    "VM.Config.Memory",
    "VM.Config.Network",
    "VM.Config.Options",
    "VM.Console",
    "VM.Migrate",
    "VM.PowerMgmt",
    "VM.Snapshot",
    "VM.Snapshot.Rollback",
]


def create_foundation(
    name: str,
    *,
    bridges: list[BridgeConfig],
    host_connection: ConnectionArgs,
    node: ProxmoxNodeConfig,
    resource_opts: pulumi.ResourceOptions,
    users: list[UserConfig],
) -> FoundationResources:
    """Compose network, repositories, maintenance, roles, and users."""
    default_network_name = _create_network(
        name,
        bridges=bridges,
        default_bridge_name=node.default_bridge_name,
        node_name=node.name,
        resource_opts=resource_opts,
    )
    apt_repositories = _create_apt_repositories(
        name,
        node_name=node.name,
        resource_opts=resource_opts,
    )
    generated_passwords = _create_users(
        name,
        resource_opts=resource_opts,
        users=users,
    )

    system_updates = system_update_timer_command(reboot_if_required=False)
    Command(
        f"{name}-system-updates",
        connection=host_connection,
        create=system_updates,
        update=system_updates,
        triggers=[system_updates],
        opts=pulumi.ResourceOptions(depends_on=apt_repositories),
    )
    return FoundationResources(
        default_network_name=default_network_name,
        generated_passwords=generated_passwords,
    )


def _create_network(
    name: str,
    *,
    bridges: list[BridgeConfig],
    default_bridge_name: str,
    node_name: str,
    resource_opts: pulumi.ResourceOptions,
) -> pulumi.Output[str]:
    resources: dict[str, Bridge] = {}
    for bridge in bridges:
        resources[bridge.name] = Bridge(
            f"{name}-network-{bridge.resource_name}",
            node_name=node_name,
            name=bridge.name,
            address=bridge.address,
            gateway=bridge.gateway,
            autostart=bridge.autostart,
            comment=bridge.comment,
            ports=bridge.uplink_ports or [],
            opts=pulumi.ResourceOptions.merge(
                resource_opts,
                pulumi.ResourceOptions(import_=bridge.import_id),
            ),
        )
    return resources[default_bridge_name].name


def _create_apt_repositories(
    name: str,
    *,
    node_name: str,
    resource_opts: pulumi.ResourceOptions,
) -> list[Repository]:
    resource_prefix = f"{name}-apt"
    resources: list[Repository] = []
    for repository in APT_REPOSITORY_SPECS:
        standard = StandardRepository(
            f"{resource_prefix}-{repository.resource_name}-source",
            handle=repository.handle,
            node=node_name,
            opts=resource_opts,
        )
        resources.append(
            Repository(
                f"{resource_prefix}-{repository.resource_name}-config",
                enabled=repository.enabled,
                file_path=standard.file_path,
                index=standard.index,
                node=standard.node,
                opts=resource_opts,
            )
        )
    return resources


def _create_users(
    name: str,
    *,
    resource_opts: pulumi.ResourceOptions,
    users: list[UserConfig],
) -> dict[str, pulumi.Output[str]]:
    resource_prefix = f"{name}-users"
    operations_role = RoleLegacy(
        f"{resource_prefix}-operations-role",
        role_id=OPERATIONS_ROLE_ID,
        privileges=OPERATIONS_PRIVILEGES,
        opts=resource_opts,
    )

    generated_passwords: dict[str, pulumi.Output[str]] = {}
    for user in users:
        password = random.RandomPassword(
            f"{resource_prefix}-{user.username}-password",
            length=20,
            special=True,
            min_lower=1,
            min_numeric=1,
            min_special=1,
            min_upper=1,
            override_special="!#$%?-_",
        )
        managed_user = UserLegacy(
            f"{resource_prefix}-{user.username}",
            comment=f"Managed by Pulumi; Proxmox user {user.username}",
            user_id=(
                f"{user.username}@pam" if user.pam_enabled else f"{user.username}@pve"
            ),
            groups=[],
            password=password.result,
            opts=resource_opts,
        )
        Acl(
            f"{resource_prefix}-{user.username}-root-acl",
            path="/",
            propagate=True,
            role_id=user.role_id,
            user_id=managed_user.user_id,
            opts=pulumi.ResourceOptions.merge(
                resource_opts,
                pulumi.ResourceOptions(depends_on=[managed_user, operations_role]),
            ),
        )
        generated_passwords[user.username] = pulumi.Output.secret(password.result)
    return generated_passwords
