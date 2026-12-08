import time
from typing import Any

from davidkhala.utils.http_request import Request

from davidkhala.azure import AccessToken, AzTokenCredential, default_scopes

TOKEN_URL_TEMPLATE = "https://login.microsoftonline.com/{tenant_id}/oauth2/v2.0/token"


def request_token(tenant_id: str, client_id: str, client_secret: str, *scopes: str,
                  client: Request | None = None) -> AccessToken:
    """OAuth 2.0 client credentials flow over plain HTTP."""
    resolved_scopes = scopes or tuple(default_scopes)
    r = (client or Request()).request(
        TOKEN_URL_TEMPLATE.format(tenant_id=tenant_id),
        method="POST",
        data={
            "grant_type": "client_credentials",
            "client_id": client_id,
            "client_secret": client_secret,
            "scope": " ".join(resolved_scopes),
        },
    )
    expires_on = int(time.time()) + int(r.get("expires_in", 0))
    return AccessToken(r["access_token"], expires_on)


class HttpClientSecretCredential(AzTokenCredential):
    _EXPIRY_BUFFER_SECONDS = 60

    def __init__(self, tenant_id: str, client_id: str, client_secret: str, *, client: Request | None = None):
        self.tenant_id = tenant_id
        self.client_id = client_id
        self.client_secret = client_secret
        self._client = client
        self._cache: dict[tuple[str, tuple[str, ...]], AccessToken] = {}

    def get_token(
            self,
            *scopes: str,
            claims: str | None = None,
            enable_cae: bool = False,
            **kwargs: Any,
    ) -> AccessToken:
        resolved_scopes = tuple(scopes) if scopes else tuple(default_scopes)
        key = (self.tenant_id, resolved_scopes)
        cached = self._cache.get(key)
        if claims is None and cached is not None and cached.expires_on - self._EXPIRY_BUFFER_SECONDS > time.time():
            return cached
        token = request_token(self.tenant_id, self.client_id, self.client_secret, *resolved_scopes,
                              client=self._client)
        self._cache[key] = token
        return token
