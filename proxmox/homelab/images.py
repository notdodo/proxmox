"""Downloaded images, pools, and reusable template composition."""

from __future__ import annotations

from dataclasses import dataclass
from typing import TYPE_CHECKING

from pulumi_proxmoxve.download.file import File
from pulumi_proxmoxve.pool_legacy import PoolLegacy

from .templates import DebianLxcTemplateResources, create_debian_lxc_template

if TYPE_CHECKING:
    from .provider import ProxmoxProviderOptions
    from .settings import HomelabSettings


@dataclass
class DownloadedResources:
    """Downloaded and derived resources keyed by their settings names."""

    images: dict[str, File]
    lxc_templates: dict[str, DebianLxcTemplateResources]
    pools: dict[str, PoolLegacy]


def create_downloaded_resources(
    settings: HomelabSettings,
    provider: ProxmoxProviderOptions,
) -> DownloadedResources:
    """Create datastore files, pools, and LXC templates."""
    images = {
        image.resource_name: File(
            image.resource_name,
            checksum=image.checksum,
            checksum_algorithm=image.checksum_algorithm,
            content_type=image.content_type,
            datastore_id=image.datastore_id,
            file_name=image.file_name,
            node_name=settings.node.name,
            overwrite=image.overwrite,
            overwrite_unmanaged=image.overwrite_unmanaged,
            upload_timeout=image.upload_timeout,
            url=image.url,
            verify=image.verify,
            opts=provider.resource,
        )
        for image in settings.images
    }
    pools = {
        pool.resource_name: PoolLegacy(
            pool.resource_name,
            pool_id=pool.pool_id,
            comment=pool.comment,
            opts=provider.resource,
        )
        for pool in settings.pools
    }
    lxc_templates = {
        template.resource_name: create_debian_lxc_template(
            template.resource_name,
            image_file_id=images[template.image_name].id,
            node_name=settings.node.name,
            resource_opts=provider.resource,
            settings=template.settings,
        )
        for template in settings.lxc_templates
    }
    return DownloadedResources(
        images=images,
        lxc_templates=lxc_templates,
        pools=pools,
    )
