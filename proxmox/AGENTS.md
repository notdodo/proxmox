# AGENTS.md

## Project Overview

- Pulumi Python project for one Proxmox homelab stack.
- `__main__.py` contains the complete top-level resource composition.
- `homelab/` contains typed settings and focused resource-building functions.
- Do not introduce environment routing or local `ComponentResource` abstractions.
- Keep resource names, imported resources, and physical IDs stable unless a planned
  state transition is explicit.

## Repository Map

- `__main__.py`: provider initialization and complete resource graph composition.
- `homelab/settings.py`: typed settings and current desired values.
- `homelab/provider.py`: provider and Proxmox host SSH configuration.
- `homelab/foundation.py`: node network, repositories, users, ACLs, and maintenance.
- `homelab/images.py`: datastore files, pools, and template composition.
- `homelab/templates.py`: reusable Debian template resources.
- `homelab/vms.py`: native VM construction helpers.
- `homelab/portainer.py`: Portainer workload composition.
- `homelab/adguard.py`: AdGuard workload composition.

## Pulumi Rules

- Compose native provider resources through typed functions; do not wrap them in
  `pulumi.ComponentResource`.
- Keep the top-level dependency graph visible in `__main__.py`.
- Pass `pulumi.Input[...]` and `pulumi.Output[...]` values directly between resources.
- Do not create resources inside `apply()` callbacks.
- Use `apply()` only to transform values.
- Preserve parent relationships between native workload resources and their remote
  commands.
- Preview every parent, name, provider, import, and immutable-input change.

## Config and Secrets

- Use the existing `proxmox-homelab:*` config namespace.
- Use `require_secret(...)` for sensitive values.
- Do not hardcode secrets in code or stack config.
- Existing secret/config keys must remain stable:
  - `proxmox_endpoint`
  - `proxmox_insecure`
  - `proxmox_automation_user`
  - `proxmox_password`
  - `proxmox_node_name`
  - `proxmox_node_cidr`
  - `proxmox_ssh_username`
  - `cf_api_token`
  - `acme_email_address`
- Optional provider authentication and SSH keys remain defined in `provider.py`.
- `portainer_admin_password` is optional and secret.

## Local Workflow

1. Install dependencies: `uv sync`.
2. Select the existing stack: `pulumi stack select production`.
3. Run `task format`.
4. Run `task check`.
5. Run `pulumi preview --diff` and reject unexpected physical replacements.
6. Apply only after reviewing the preview.

## Design Notes

- Keep the homelab explicit; do not turn settings into a generic inventory DSL.
- Small typed spec lists are appropriate for repeated native resources.
- Pin downloaded datastore files with official checksums when available.
- Prefer CPU shares over hard CPU limits unless a workload needs a hard cap.
- Do not shrink existing disks as routine right-sizing.
- The Proxmox host installs updates automatically but never reboots automatically.
