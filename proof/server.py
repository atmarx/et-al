"""Step 0's throwaway server (docs/remote-mcp-contract.md): one tool that
says who the verified token says is calling, and nothing else.  Not Et Al,
and not for keeping: it exists to measure the platform's chat signing a
person in to a tool server, and is deleted with the realm's proof objects.

    PROOF_ISSUER=...  PROOF_JWKS_URI=...  PROOF_PUBLIC_URL=http://etal-proof:8000 \\
        python proof/server.py

PROOF_AUDIENCE defaults to PROOF_PUBLIC_URL + "/mcp", the value the realm's
audience scope adds.  The token itself is never printed or logged.
"""

import os
import time

from fastmcp import FastMCP
from fastmcp.server.auth import RemoteAuthProvider
from fastmcp.server.auth.providers.jwt import JWTVerifier
from fastmcp.server.dependencies import get_access_token

issuer = os.environ["PROOF_ISSUER"]
public = os.environ["PROOF_PUBLIC_URL"].rstrip("/")
audience = os.environ.get("PROOF_AUDIENCE") or public + "/mcp"
verifier = JWTVerifier(jwks_uri=os.environ["PROOF_JWKS_URI"], issuer=issuer, audience=audience)
mcp = FastMCP("etal-proof", auth=RemoteAuthProvider(token_verifier=verifier, authorization_servers=[issuer],
                                                      base_url=public))


@mcp.tool(annotations={"readOnlyHint": True, "destructiveHint": False, "idempotentHint": True,
                       "openWorldHint": False})
def whoami() -> str:
    """Who the server believes is calling, from the verified token: the
    email, the subject, which client asked for the token, its audiences and
    how long it has left.  Call it to test signing in; it does nothing else."""
    c = dict(getattr(get_access_token(), "claims", None) or {})
    aud = c.get("aud")
    left = int(c.get("exp", 0) - time.time()) if c.get("exp") else None
    return (f"email: {c.get('email', '(none)')}\nsubject: {c.get('sub', '(none)')}\n"
            f"client that asked for the token (azp): {c.get('azp', '(none)')}\n"
            f"audiences: {aud if isinstance(aud, list) else [aud]}\n"
            f"this door's audience is among them: {audience in (aud if isinstance(aud, list) else [aud])}\n"
            f"seconds left on the token: {left}")


if __name__ == "__main__":
    mcp.run(transport="http", host="0.0.0.0", port=int(os.environ.get("PROOF_PORT", "8000")), path="/mcp")
