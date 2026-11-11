# Step 0: the proof

A throwaway server for step 0 of [the contract](../docs/remote-mcp-contract.md): does the platform's pinned chat sign a person in to a tool server, as that person?  It is not Et Al and nothing imports it.  It goes away with the realm's proof objects once the result is written down.

## The server

`server.py`, one tool, `whoami`, which reports the verified token's `email`, `sub`, `azp`, audiences and time left.  It reads:

| Setting | Value |
|---|---|
| `PROOF_ISSUER` | The realm's issuer URL, the public string the tokens carry |
| `PROOF_JWKS_URI` | The realm's key set at an address the server can reach (inside the network, if the public host's certificate isn't trusted there) |
| `PROOF_PUBLIC_URL` | Where the chat reaches the server, e.g. `http://etal-proof:8000` |
| `PROOF_AUDIENCE` | Unset: `PROOF_PUBLIC_URL` + `/mcp`, which must be what the realm's audience scope adds |

It runs in the same pinned image as Et Al (`python:3.12-slim` plus `requirements.txt`): `python proof/server.py`, port 8000, path `/mcp`.

## The chat's entry

An `mcpServers` entry named for the realm's redirect URI, which requires OAuth and requests the audience scope.  The keys below are LibreChat's `mcpServers` OAuth keys as its documentation gives them; check them against the pinned version before relying on them.

```yaml
mcpServers:
  etal-proof:
    type: streamable-http
    url: http://etal-proof:8000/mcp
    requiresOAuth: true
    oauth:
      authorization_url: <issuer>/protocol/openid-connect/auth
      token_url: <issuer>/protocol/openid-connect/token
      client_id: ${ETAL_PROOF_CLIENT_ID}
      client_secret: ${ETAL_PROOF_CLIENT_SECRET}
      scope: "openid etal-proof-audience"
```

The server's host also goes on `mcpSettings.allowedDomains`, which lifts the private-address block.

## The checks

From the contract, plus one from the realm:

1. A signed-in person calls `whoami` and comes back from the realm without being asked for a password again.
2. `whoami` says this door's audience is among the token's audiences.
3. Two people each get their own email.
4. **An agent built by the seeder and used by someone else reports the person chatting, not the seeder.**
5. A token without the audience gets a 401 (`curl` with a token from the plain `openid` scope).
6. A conversation that outlasts the token (`seconds left` reaches zero) keeps working, or fails with a message a person can act on.
7. Whether the chat sends a PKCE challenge, so the realm can require it.

The result goes into the platform's `docs/design-walls.md`, pass or fail.
