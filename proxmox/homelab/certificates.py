"""ACME certificate resource composition."""

from __future__ import annotations

from typing import TYPE_CHECKING

import pulumi
import pulumiverse_acme as acme

if TYPE_CHECKING:
    from .settings import AcmeSettings


def create_wildcard_certificate(settings: AcmeSettings) -> acme.Certificate:
    """Issue the wildcard certificate shared by homelab services."""
    provider = acme.Provider(
        "acme",
        server_url="https://acme-v02.api.letsencrypt.org/directory",
    )
    registration = acme.Registration(
        "registration",
        email_address=settings.email_address,
        opts=pulumi.ResourceOptions(provider=provider),
    )
    return acme.Certificate(
        "thedodo",
        account_key_pem=registration.account_key_pem,
        common_name="*.thedodo.xyz",
        pre_check_delay=30,
        disable_authoritative_propagation=True,
        recursive_nameservers=[
            "1.1.1.1:53",
            "1.0.0.1:53",
            "8.8.8.8:53",
        ],
        dns_challenges=[
            acme.CertificateDnsChallengeArgs(
                provider="cloudflare",
                config={"CF_DNS_API_TOKEN": settings.cloudflare_api_token},
            ),
        ],
        opts=pulumi.ResourceOptions(provider=provider),
    )
