"""Pulumi entrypoint and resource composition for the Proxmox homelab."""

from dataclasses import replace

import pulumi

from homelab.adguard import create_adguard
from homelab.certificates import create_wildcard_certificate
from homelab.foundation import create_foundation
from homelab.images import create_downloaded_resources
from homelab.portainer import create_portainer
from homelab.provider import create_proxmox_provider_options
from homelab.settings import build_settings
from homelab.vms import GuestOS, IsoAttachment, create_vm


def deploy() -> None:
    """Compose the single homelab stack."""
    config = pulumi.Config("proxmox-homelab")
    settings = build_settings(config)
    provider = create_proxmox_provider_options(config)

    foundation = create_foundation(
        "foundation",
        bridges=settings.bridges,
        host_connection=provider.host_connection,
        node=settings.node,
        resource_opts=provider.resource,
        users=settings.foundation_users,
    )
    downloaded = create_downloaded_resources(settings, provider)
    certificate = create_wildcard_certificate(settings.acme)

    portainer_pool = downloaded.pools[settings.portainer.pool_name]
    create_portainer(
        "portainer",
        certificate_pem=certificate.certificate_pem,
        image_file_id=downloaded.images[settings.portainer.image_name].id,
        issuer_pem=certificate.issuer_pem,
        network_bridge=foundation.default_network_name,
        node_name=settings.node.name,
        private_key_pem=certificate.private_key_pem,
        resource_opts=provider.resource,
        settings=replace(
            settings.portainer.settings,
            pool_id=portainer_pool.pool_id,
        ),
    )

    adguard_template = downloaded.lxc_templates[settings.adguard.template_name]
    create_adguard(
        "adguard",
        certificate_pem=certificate.certificate_pem,
        default_network_name=foundation.default_network_name,
        node_name=settings.node.name,
        private_key_pem=certificate.private_key_pem,
        resource_opts=provider.resource,
        settings=settings.adguard.settings,
        ssh_private_key=adguard_template.ssh_private_key,
        template_vm_id=adguard_template.vm_id,
    )

    for vm in settings.vms:
        pool_id = downloaded.pools[vm.pool_name].pool_id if vm.pool_name else None
        create_vm(
            vm.resource_name,
            cpu_cores=vm.cpu_cores,
            description=vm.description,
            disk_size_gb=vm.disk_size_gb,
            isos=[
                IsoAttachment(
                    file_id=downloaded.images[attachment.image_name].id,
                    interface=attachment.interface,
                )
                for attachment in vm.iso_attachments
            ],
            memory_mb=vm.memory_mb,
            network_bridge=foundation.default_network_name,
            node_name=settings.node.name,
            os=GuestOS(vm.os),
            performance=vm.performance,
            pool_id=pool_id,
            proxmox_host_connection=provider.host_connection,
            resource_opts=provider.resource,
            tags=vm.tags,
            vm_name=vm.vm_name,
        )


deploy()
