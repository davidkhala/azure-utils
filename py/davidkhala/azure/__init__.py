from typing import Any, Protocol, runtime_checkable

from azure.core.credentials import AccessToken, TokenCredential as AzTokenCredential


@runtime_checkable
class TokenProvider(Protocol):
    """Duck typing for e.g. azure.identity credentials."""

    def get_token(
            self,
            *scopes: str,
            claims: str | None = None,
            tenant_id: str | None = None,
            enable_cae: bool = False,
            **kwargs: Any,
    ) -> AccessToken: ...


default_scopes = [
    'https://management.azure.com/.default'  # for Azure Resource Manager
]


class TokenCredential(AzTokenCredential):
    def __init__(self, credential: TokenProvider):
        self.credential = credential

    def get_token(
            self,
            *scopes: str,
            claims: str | None = None,
            tenant_id: str | None = None,
            enable_cae: bool = False,
            **kwargs: Any,
    ) -> AccessToken:
        if not scopes:
            scopes = default_scopes
        return self.credential.get_token(
            *scopes,
            claims=claims, tenant_id=tenant_id, enable_cae=enable_cae,
            **kwargs)

    def __getattr__(self, item):
        # Delegate unknown attributes/methods to the wrapped instance
        return getattr(self.credential, item)
