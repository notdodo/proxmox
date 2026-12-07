"""Managed systemd maintenance policies for homelab hosts and guests."""

from __future__ import annotations

import shlex
from dataclasses import dataclass


@dataclass(frozen=True)
class MaintenanceSchedule:
    """A persistent systemd calendar schedule with randomized staggering."""

    on_calendar: str
    randomized_delay: str


SYSTEM_UPDATE_SCHEDULE = MaintenanceSchedule(
    on_calendar="Sun *-*-* 04:00:00",
    randomized_delay="2h",
)
PORTAINER_UPDATE_SCHEDULE = MaintenanceSchedule(
    on_calendar="*-*-* 03:15:00",
    randomized_delay="45m",
)


def system_update_timer_command(
    *,
    reboot_if_required: bool,
    use_sudo: bool = False,
    schedule: MaintenanceSchedule = SYSTEM_UPDATE_SCHEDULE,
) -> str:
    """Render an idempotent installer for a weekly Debian-family update timer."""
    reboot_action = (
        "systemd-run --unit=homelab-system-reboot --on-active=2m "
        "/usr/bin/systemctl reboot"
        if reboot_if_required
        else (
            "logger -p daemon.notice -t homelab-system-update "
            '"A reboot is required to finish installing updates"'
        )
    )
    update_script = f"""#!/bin/sh
set -eu

exec 9>/run/lock/homelab-system-update.lock
flock -n 9 || exit 0

export DEBIAN_FRONTEND=noninteractive
apt-get update
apt-get -o Dpkg::Options::=--force-confold full-upgrade -y
apt-get clean

if [ -f /var/run/reboot-required ]; then
    {reboot_action}
fi
"""
    service = """[Unit]
Description=Install managed operating-system updates
Documentation=man:apt-get(8)
Wants=network-online.target
After=network-online.target

[Service]
Type=oneshot
ExecStart=/usr/local/sbin/homelab-system-update
Nice=10
IOSchedulingClass=best-effort
IOSchedulingPriority=7
TimeoutStartSec=2h
"""
    timer = _timer_unit(
        description="Install managed operating-system updates",
        schedule=schedule,
        unit="homelab-system-update.service",
    )
    return _install_timer_command(
        unit_name="homelab-system-update",
        executable=update_script,
        service=service,
        timer=timer,
        use_sudo=use_sudo,
    )


def portainer_update_timer_command(
    *,
    use_sudo: bool = False,
    schedule: MaintenanceSchedule = PORTAINER_UPDATE_SCHEDULE,
) -> str:
    """Render an idempotent installer for a daily Portainer image refresh timer."""
    update_script = """#!/bin/sh
set -eu

exec 9>/run/lock/homelab-portainer-update.lock
flock -n 9 || exit 0

docker compose -f /opt/portainer/compose.yaml pull
docker compose -f /opt/portainer/compose.yaml up -d --remove-orphans
docker image prune --force --filter until=168h
"""
    service = """[Unit]
Description=Pull and deploy the configured Portainer image
Requires=docker.service
After=docker.service network-online.target
Wants=network-online.target

[Service]
Type=oneshot
ExecStart=/usr/local/sbin/homelab-portainer-update
TimeoutStartSec=20m
"""
    timer = _timer_unit(
        description="Pull and deploy the configured Portainer image",
        schedule=schedule,
        unit="homelab-portainer-update.service",
    )
    return _install_timer_command(
        unit_name="homelab-portainer-update",
        executable=update_script,
        service=service,
        timer=timer,
        use_sudo=use_sudo,
    )


def _timer_unit(
    *,
    description: str,
    schedule: MaintenanceSchedule,
    unit: str,
) -> str:
    return f"""[Unit]
Description={description}

[Timer]
OnCalendar={schedule.on_calendar}
RandomizedDelaySec={schedule.randomized_delay}
Persistent=true
AccuracySec=1m
Unit={unit}

[Install]
WantedBy=timers.target
"""


def _install_timer_command(
    *,
    unit_name: str,
    executable: str,
    service: str,
    timer: str,
    use_sudo: bool,
) -> str:
    script = "\n".join(
        [
            "set -eu",
            _install_file(
                f"/usr/local/sbin/{unit_name}",
                executable,
                mode="0755",
            ),
            _install_file(
                f"/etc/systemd/system/{unit_name}.service",
                service,
                mode="0644",
            ),
            _install_file(
                f"/etc/systemd/system/{unit_name}.timer",
                timer,
                mode="0644",
            ),
            "systemctl daemon-reload",
            f"systemctl enable --now {shlex.quote(f'{unit_name}.timer')}",
        ]
    )
    return f"sudo sh -c {shlex.quote(script)}" if use_sudo else script


def _install_file(path: str, content: str, *, mode: str) -> str:
    quoted_path = shlex.quote(path)
    return "\n".join(
        [
            f"install -D -m {mode} /dev/null {quoted_path}",
            f"printf %s {shlex.quote(content)} > {quoted_path}",
        ]
    )
