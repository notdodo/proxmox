# Proxmox Homelab

Pulumi Python project for a single Proxmox homelab stack.

## Organization

The top-level resource graph is intentionally visible in
[`__main__.py`](/Users/dodo/Desktop/Projects/Homelab/proxmox/proxmox/__main__.py).
It loads typed settings, configures the provider, and composes foundation resources,
downloads, certificates, workloads, and generic VMs.

Focused modules under [`homelab/`](/Users/dodo/Desktop/Projects/Homelab/proxmox/proxmox/homelab)
contain resource-building functions and typed inputs:

- `settings.py`: the single stack's desired values and Pulumi configuration
- `provider.py`: Proxmox provider and host SSH connection
- `foundation.py`: bridges, APT repositories, users, ACLs, and host maintenance
- `images.py`: datastore downloads, pools, and LXC-template composition
- `templates.py`: reusable Debian LXC template resources
- `certificates.py`: wildcard ACME certificate
- `vms.py`: native Proxmox VM resource composition
- `portainer.py`: Portainer VM and in-guest provisioning
- `adguard.py`: AdGuard LXCs and in-guest provisioning
- `adguard_config.py`: deterministic AdGuard configuration rendering
- `maintenance.py`: managed systemd maintenance policy rendering
- `models.py`: shared storage and performance models

There is no environment router and no internal `ComponentResource` abstraction.
Composition functions return either native Pulumi resources or small output dataclasses.

## Managed Infrastructure

The stack declares:

- Proxmox provider configuration
- Linux bridges and APT repository policy
- Proxmox roles, users, and dedicated ACL resources
- weekly host package updates without automatic hypervisor reboots
- Ubuntu 24.04 and Debian 13 bootstrap images pinned by official checksums
- Windows and VirtIO installation media
- a reusable Debian LXC template
- a wildcard ACME certificate for `*.thedodo.xyz`
- two AdGuard LXCs with managed TLS and configuration
- a Portainer VM with managed TLS and administrator credentials
- a generic Windows 11 evaluation VM

Portainer checks for its configured container image daily. Ubuntu and managed Debian
guests install operating-system updates weekly and reboot only when the guest reports
that a reboot is required.

## Configuration

The stack uses the `proxmox-homelab` Pulumi config namespace. Required keys are
documented in [`AGENTS.md`](/Users/dodo/Desktop/Projects/Homelab/proxmox/proxmox/AGENTS.md).
Secrets must remain Pulumi secrets; `portainer_admin_password` is optional and is
generated when unset.

## Validation and Deployment

```bash
uv sync
pulumi stack select production
task format
task check
pulumi preview --diff
pulumi up
```

Review previews carefully. Reject unexpected replacement of VMID `110`, `500`,
`501`, or `8000`.
