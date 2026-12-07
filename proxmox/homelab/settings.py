"""Typed settings for the single Proxmox homelab stack."""

from __future__ import annotations

from dataclasses import dataclass, field
from ipaddress import IPv4Address
from typing import TYPE_CHECKING

from .adguard import AdGuardConfig, AdGuardInstanceConfig, LxcRuntimeConfig
from .adguard_config import (
    AdGuardAllowRule,
    AdGuardDnsConfig,
    AdGuardFilteringConfig,
    AdGuardHttpConfig,
    AdGuardHttpDohConfig,
    AdGuardLogConfig,
    AdGuardTlsConfig,
    FilterListConfig,
)
from .foundation import BridgeConfig, ProxmoxNodeConfig, UserConfig
from .models import Datastore, LxcPerformanceConfig, VmPerformanceConfig
from .portainer import PortainerVmConfig
from .templates import DebianLxcTemplateConfig
from .vms import GuestOS

if TYPE_CHECKING:
    import pulumi

ALL_INTERFACES = IPv4Address(0).compressed
UBUNTU_CLOUD_IMAGE_RELEASE = "20260801"
UBUNTU_CLOUD_IMAGE_SHA256 = (
    "0533b0655c32e68b31d792ecd6ccfca95abdbc536c4446874fe0513bd4140ffe"
)
DEBIAN_LXC_IMAGE_VERSION = "13.6-1"
DEBIAN_LXC_IMAGE_SHA512 = "4c0c27ca6ceab5ef0b84db57825a00f26157ef1854bafe97297813e1cbe8ecb8cc9c453cab6b3b0efe1ba193a50c47ece1e41d950e411b8730b835b71e9e754b"


@dataclass
class AcmeSettings:
    """ACME issuance settings."""

    cloudflare_api_token: pulumi.Input[str]
    email_address: pulumi.Input[str]


@dataclass
class PoolSpec:
    """First-class Proxmox pool settings."""

    resource_name: str
    pool_id: str
    comment: str = "Managed by Pulumi; Resource pool"


@dataclass
class DownloadedImageSpec:
    """First-class downloadable datastore image settings."""

    resource_name: str
    content_type: str
    datastore_id: Datastore
    file_name: str
    url: str
    checksum: str | None = None
    checksum_algorithm: str | None = None
    overwrite: bool | None = None
    overwrite_unmanaged: bool = True
    upload_timeout: int | None = None
    verify: bool | None = None


@dataclass
class LxcTemplateSpec:
    """First-class reusable LXC template settings."""

    resource_name: str
    image_name: str
    settings: DebianLxcTemplateConfig


@dataclass
class VmIsoRef:
    """Attachment of a first-class downloaded image to a VM."""

    image_name: str
    interface: str


@dataclass
class VmSpec:
    """First-class generic Proxmox VM settings."""

    resource_name: str
    vm_name: str
    os: GuestOS
    iso_attachments: list[VmIsoRef]
    cpu_cores: int
    memory_mb: int
    disk_size_gb: int
    description: str
    tags: list[str]
    pool_name: str | None = None
    performance: VmPerformanceConfig = field(default_factory=VmPerformanceConfig)


@dataclass
class PortainerSpec:
    """Portainer workload settings referencing first-class resources."""

    image_name: str
    pool_name: str
    settings: PortainerVmConfig


@dataclass
class AdGuardSpec:
    """AdGuard workload settings referencing first-class resources."""

    template_name: str
    settings: AdGuardConfig


@dataclass
class HomelabSettings:
    """Complete settings for the homelab stack."""

    acme: AcmeSettings
    adguard: AdGuardSpec
    bridges: list[BridgeConfig]
    foundation_users: list[UserConfig]
    images: list[DownloadedImageSpec]
    lxc_templates: list[LxcTemplateSpec]
    node: ProxmoxNodeConfig
    pools: list[PoolSpec]
    portainer: PortainerSpec
    vms: list[VmSpec]


def build_settings(config: pulumi.Config) -> HomelabSettings:
    """Build stack settings from Pulumi config and defaults."""
    node_name = config.require("proxmox_node_name")
    return HomelabSettings(
        node=ProxmoxNodeConfig(
            name=node_name,
            management_cidr=config.require("proxmox_node_cidr"),
            default_bridge_name="vmbr0",
            default_gateway="192.168.178.1",
            uplink_ports=["nic0"],
        ),
        bridges=[
            BridgeConfig(
                resource_name="default",
                name="vmbr0",
                address=config.require("proxmox_node_cidr"),
                gateway="192.168.178.1",
                uplink_ports=["nic0"],
                comment="Managed by Pulumi; Primary LAN bridge",
            ),
            BridgeConfig(
                resource_name="services",
                name="vmbr100",
                address="10.0.100.0/24",
                uplink_ports=None,
                comment="Managed by Pulumi; Services network bridge",
                import_id=f"{node_name}:vmbr100",
            ),
        ],
        foundation_users=[
            UserConfig(
                username="operations-automation",
                role_id="Operations",
                pam_enabled=False,
            )
        ],
        acme=AcmeSettings(
            cloudflare_api_token=config.require_secret("cf_api_token"),
            email_address=config.require_secret("acme_email_address"),
        ),
        pools=[
            PoolSpec(
                resource_name="workload-pool",
                pool_id="portainer",
                comment="Managed by Pulumi; Shared workload pool",
            ),
        ],
        images=[
            DownloadedImageSpec(
                resource_name="ubuntu-cloud-image",
                content_type="import",
                datastore_id=Datastore.LOCAL,
                file_name=(
                    "ubuntu-24.04-server-cloudimg-amd64-"
                    f"{UBUNTU_CLOUD_IMAGE_RELEASE}.qcow2"
                ),
                url=(
                    "https://cloud-images.ubuntu.com/releases/noble/"
                    f"release-{UBUNTU_CLOUD_IMAGE_RELEASE}/"
                    "ubuntu-24.04-server-cloudimg-amd64.img"
                ),
                checksum=UBUNTU_CLOUD_IMAGE_SHA256,
                checksum_algorithm="sha256",
                upload_timeout=1800,
            ),
            DownloadedImageSpec(
                resource_name="windows-iso",
                content_type="iso",
                datastore_id=Datastore.LOCAL,
                file_name="win11-enterprise.iso",
                url="https://software-static.download.prss.microsoft.com/dbazure/888969d5-f34g-4e03-ac9d-1f9786c66749/26100.1742.240906-0331.ge_release_svc_refresh_CLIENTENTERPRISEEVAL_OEMRET_x64FRE_en-us.iso",
                upload_timeout=7200,
            ),
            DownloadedImageSpec(
                resource_name="virtio-iso",
                content_type="iso",
                datastore_id=Datastore.LOCAL,
                file_name="virtio-win.iso",
                url="https://fedorapeople.org/groups/virt/virtio-win/direct-downloads/stable-virtio/virtio-win.iso",
                overwrite=False,
                upload_timeout=3600,
            ),
            DownloadedImageSpec(
                resource_name="debian-13-lxc-image",
                content_type="vztmpl",
                datastore_id=Datastore.LOCAL,
                file_name=(
                    f"debian-13-standard_{DEBIAN_LXC_IMAGE_VERSION}_amd64.tar.zst"
                ),
                url=(
                    "http://download.proxmox.com/images/system/"
                    f"debian-13-standard_{DEBIAN_LXC_IMAGE_VERSION}_amd64.tar.zst"
                ),
                checksum=DEBIAN_LXC_IMAGE_SHA512,
                checksum_algorithm="sha512",
                upload_timeout=1800,
            ),
        ],
        lxc_templates=[
            LxcTemplateSpec(
                resource_name="debian-template",
                image_name="debian-13-lxc-image",
                settings=DebianLxcTemplateConfig(
                    vm_id=8000,
                    hostname="debian-template",
                    description="Managed by Pulumi; Debian 13 standard LXC template (SSH enabled)",
                    rootfs_datastore_id=Datastore.LOCAL_LVM,
                    rootfs_size_gb=2,
                    start_on_boot=False,
                    started=False,
                    unprivileged=True,
                    nesting=True,
                    tags=["debian", "lxc"],
                ),
            )
        ],
        vms=[
            VmSpec(
                resource_name="win11",
                vm_name="Win11",
                os=GuestOS.WIN11,
                iso_attachments=[
                    VmIsoRef(image_name="windows-iso", interface="ide2"),
                    VmIsoRef(image_name="virtio-iso", interface="ide0"),
                ],
                cpu_cores=4,
                memory_mb=1024 * 6,
                disk_size_gb=64,
                description="Managed by Pulumi; Generic Win11 evaluation VM",
                tags=["win11"],
                pool_name="workload-pool",
                performance=VmPerformanceConfig(
                    cpu_units=256,
                    disk_cache="writeback",
                    network_queues=2,
                ),
            )
        ],
        portainer=PortainerSpec(
            image_name="ubuntu-cloud-image",
            pool_name="workload-pool",
            settings=PortainerVmConfig(
                vm_id=110,
                vm_name="Portainer",
                hostname="portainer",
                fqdn="portainer.thedodo.xyz",
                ip_address="192.168.178.210/24",
                gateway="192.168.178.1",
                dns_servers=["1.1.1.1", "8.8.8.8"],
                disk_datastore_id=Datastore.LOCAL_LVM,
                admin_username="notdodo",
                admin_password=config.get_secret("portainer_admin_password"),
                cpu_cores=1,
                memory_mb=2048,
                performance=VmPerformanceConfig(cpu_units=512),
                pool_id=None,
            ),
        ),
        adguard=AdGuardSpec(
            template_name="debian-template",
            settings=AdGuardConfig(
                version="v1.0.1",
                admin_username="notdodo",
                http=AdGuardHttpConfig(
                    bind_host=ALL_INTERFACES,
                    port=80,
                    session_ttl="720h",
                    auth_attempts=5,
                    block_auth_min=15,
                ),
                http_doh=AdGuardHttpDohConfig(
                    insecure_enabled=False,
                    routes=[
                        "GET /dns-query",
                        "POST /dns-query",
                        "GET /dns-query/{ClientID}",
                        "POST /dns-query/{ClientID}",
                    ],
                ),
                dns=AdGuardDnsConfig(
                    bind_hosts=[ALL_INTERFACES],
                    port=53,
                    cache_enabled=True,
                    blocked_hosts=["version.bind", "id.server", "hostname.bind"],
                    blocked_response_ttl=10,
                    blocking_mode="default",
                    bootstrap_dns=[
                        "9.9.9.10",
                        "149.112.112.10",
                        "2620:fe::10",
                        "2620:fe::fe:10",
                    ],
                    cache_optimistic=True,
                    cache_optimistic_answer_ttl="30s",
                    cache_optimistic_max_age="12h",
                    cache_size=16777216,
                    cache_ttl_max=0,
                    cache_ttl_min=60,
                    dnssec_enabled=True,
                    protection_enabled=True,
                    rate_limit=50,
                    rate_limit_subnet_len_ipv4=24,
                    rate_limit_subnet_len_ipv6=56,
                    resolve_clients=True,
                    upstream_dns=[
                        "https://unfiltered.adguard-dns.com/dns-query",
                        "tls://unfiltered.adguard-dns.com",
                        "https://dns10.quad9.net/dns-query",
                    ],
                    upstream_mode="load_balance",
                    upstream_timeout="2s",
                    use_private_ptr_resolvers=False,
                ),
                filtering=AdGuardFilteringConfig(
                    protection_enabled=True,
                    filtering_enabled=True,
                    blocking_mode="default",
                    filters_update_interval=24,
                    parental_enabled=False,
                    safebrowsing_enabled=True,
                ),
                query_log=AdGuardLogConfig(
                    enabled=True,
                    interval="24h",
                    ignored=[],
                    ignored_enabled=False,
                ),
                statistics=AdGuardLogConfig(
                    enabled=True,
                    interval="168h",
                    ignored=[],
                    ignored_enabled=False,
                ),
                tls=AdGuardTlsConfig(
                    enabled=True,
                    force_https=True,
                    port_https=443,
                    port_dns_over_tls=853,
                    port_dns_over_quic=853,
                    serve_plain_dns=True,
                ),
                blocked_services=[
                    "betano",
                    "betfair",
                    "betway",
                    "blaze",
                    "deepseek",
                    "temu",
                    "xiaohongshu",
                ],
                filter_lists=[
                    FilterListConfig(
                        name="AdGuard DNS filter",
                        enabled=True,
                        url="https://adguardteam.github.io/HostlistsRegistry/assets/filter_1.txt",
                    ),
                    FilterListConfig(
                        name="AdAway Default Blocklist",
                        enabled=True,
                        url="https://adguardteam.github.io/HostlistsRegistry/assets/filter_2.txt",
                    ),
                    FilterListConfig(
                        name="Dan Pollock's List",
                        enabled=True,
                        url="https://adguardteam.github.io/HostlistsRegistry/assets/filter_4.txt",
                    ),
                    FilterListConfig(
                        name="HaGeZi's Ultimate Blocklist",
                        enabled=True,
                        url="https://adguardteam.github.io/HostlistsRegistry/assets/filter_49.txt",
                    ),
                    FilterListConfig(
                        name="AdGuard DNS Popup Hosts filter",
                        enabled=True,
                        url="https://adguardteam.github.io/HostlistsRegistry/assets/filter_59.txt",
                    ),
                    FilterListConfig(
                        name="uBlock0 filters - Badware risks",
                        enabled=True,
                        url="https://adguardteam.github.io/HostlistsRegistry/assets/filter_50.txt",
                    ),
                    FilterListConfig(
                        name="Malicious URL Blocklist (URLHaus)",
                        enabled=True,
                        url="https://adguardteam.github.io/HostlistsRegistry/assets/filter_11.txt",
                    ),
                ],
                allow_rules=[
                    AdGuardAllowRule(domain="graph.facebook.com", important=True),
                    AdGuardAllowRule(domain="mask-h2.icloud.com", important=True),
                    AdGuardAllowRule(domain="mask.icloud.com", important=True),
                    AdGuardAllowRule(domain="metrics.icloud.com", important=True),
                    AdGuardAllowRule(
                        domain="o4505093097586688.ingest.us.sentry.io",
                        important=True,
                    ),
                    AdGuardAllowRule(domain="teamsystem.musvc2.net", important=True),
                    AdGuardAllowRule(domain="web.facebook.com", important=True),
                    AdGuardAllowRule(domain="events.rainfocus.com", important=True),
                    AdGuardAllowRule(
                        domain="events.eu-west-1.amazonaws.com", important=True
                    ),
                ],
                user_rules=[],
                lxc_runtime=LxcRuntimeConfig(
                    rootfs_datastore_id=Datastore.LOCAL_LVM,
                    rootfs_size_gb=2,
                    start_on_boot=True,
                    started=True,
                    unprivileged=True,
                    nesting=True,
                    tags=["adguard", "lxc"],
                    timeout_clone=1800,
                    timeout_create=1800,
                    timeout_delete=60,
                    timeout_update=1800,
                    performance=LxcPerformanceConfig(cpu_units=2048),
                ),
                instances=[
                    AdGuardInstanceConfig(
                        hostname="adguard",
                        server_name="adguard.thedodo.xyz",
                        vm_id=500,
                        ip_address="192.168.178.200/24",
                        gateway="192.168.178.1",
                    ),
                    AdGuardInstanceConfig(
                        hostname="adguard2",
                        server_name="adguard2.thedodo.xyz",
                        vm_id=501,
                        ip_address="192.168.178.201/24",
                        gateway="192.168.178.1",
                    ),
                ],
            ),
        ),
    )
