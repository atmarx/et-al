"""A door as an OAuth 2.1 resource server (docs/remote-mcp-contract.md).

A call with no token gets a 401 whose WWW-Authenticate header points at this
server's protected-resource metadata, which names the issuer.  A token is
checked for its signature against the issuer's keys, its issuer, its expiry
and its audience, by fastmcp's JWTVerifier, before any tool runs.  A tool
then reads the verified claims with `claims()`.  The token is never passed
on, and never written anywhere.

Settings: ETAL_ISSUER (its keys are found from its metadata, or
ETAL_JWKS_URI), ETAL_PUBLIC_URL (the HTTPS address clients reach it at) and
ETAL_AUDIENCE (the one audience this door accepts; its own resource URL,
ETAL_PUBLIC_URL + "/mcp", unless set).  There is no
unauthenticated mode: a door without them refuses to start.

Part of the pattern, not the application: it imports nothing from the
modules that are Et Al's own (tests/test_contract.py).
"""

import os

import httpx


def discover_jwks(issuer: str, client: httpx.Client | None = None) -> str:
    """The issuer's key set address, from its OpenID or OAuth metadata."""
    c = client or httpx.Client(timeout=10.0)
    base = issuer.rstrip("/")
    for path in ("/.well-known/openid-configuration", "/.well-known/oauth-authorization-server"):
        try:
            r = c.get(base + path)
            if r.status_code == 200 and r.json().get("jwks_uri"):
                return r.json()["jwks_uri"]
        except (httpx.HTTPError, ValueError):
            continue
    raise RuntimeError(f"no jwks_uri in the metadata of {issuer}; set ETAL_JWKS_URI")


def provider(issuer: str, audience: str, public_url: str, jwks_uri: str | None = None,
             public_key: str | None = None, algorithm: str = "RS256"):
    """The fastmcp auth provider for one door.  `public_key` is for tests,
    which sign their own tokens; a deployment uses the issuer's keys."""
    from fastmcp.server.auth import RemoteAuthProvider
    from fastmcp.server.auth.providers.jwt import JWTVerifier
    if not (issuer and public_url):
        raise ValueError("a door needs ETAL_ISSUER and ETAL_PUBLIC_URL; it has no unauthenticated mode")
    # The audience is this door's own resource URL unless set: the metadata's
    # `resource` and the token's `aud` then match, which outside hosts check.
    # One per door (@geordi, 11-11).  The verifier asks whether this value is
    # IN `aud`; a realm can add other audiences, and `aud[0]` means nothing.
    audience = audience or resource_url(public_url)
    verifier = (JWTVerifier(public_key=public_key, issuer=issuer, audience=audience, algorithm=algorithm)
                if public_key else
                JWTVerifier(jwks_uri=jwks_uri or discover_jwks(issuer), issuer=issuer, audience=audience,
                            algorithm=algorithm))
    return RemoteAuthProvider(token_verifier=verifier, authorization_servers=[issuer], base_url=public_url)


def resource_url(public_url: str) -> str:
    return public_url.rstrip("/") + "/mcp"


def provider_from_env():
    return provider(os.environ.get("ETAL_ISSUER", ""), os.environ.get("ETAL_AUDIENCE", ""),
                    os.environ.get("ETAL_PUBLIC_URL", ""), os.environ.get("ETAL_JWKS_URI") or None)


def claims() -> dict:
    """The verified token's claims for the call in progress, or {} (which the
    Gate refuses).  Never the Authorization header: get_http_headers()
    strips it, and a header is not a verified token."""
    from fastmcp.server.dependencies import get_access_token
    tok = get_access_token()
    return dict(getattr(tok, "claims", None) or {}) if tok is not None else {}
