"""Who may use which door.

Who is asking comes from a token the institution's own sign-in issued,
verified before this module sees it (etal.resource): its signature, its
issuer, its expiry and its audience.  This module reads one claim from the
verified token, `email` by default, folded to lower case, and decides what
that person may do, and only when the token also says `email_verified`.
Nothing else a client sends says who is asking: a header naming an email
is ignored.  The identity claim is safe only where a
person can't edit it at the issuer.

What they may do comes from a role source, asked on every call:
  * the Groups API (Globus at work, Fauxbus at home; same code, different
    base URL), asked with the service's own client credentials and cached
    five minutes.  If it can't be reached and there is no fresh answer, the
    call is refused (researchnet-spec.md, "Who may use it").  The default.
  * a claim on the token (ETAL_ROLE_CLAIM), for an issuer that puts groups
    or roles there.
The faculty door asks neither: every active roster member may open it, and
it only ever answers about the caller.

Matching: a membership's `username` is compared with the identity claim,
folded to lower case.  That holds when the institution's sign-in username
is the email; where it isn't, this is the line to change.

This module is part of the pattern, not the application: it imports nothing
from the modules that are Et Al's own (tests/test_contract.py).
"""

import time
from typing import Callable

import httpx

GROUPS_SCOPE = "urn:globus:auth:scope:groups.api.globus.org:all"
TTL = 300.0

# The order a person with two roles is seen in: the narrower view first is
# wrong here, because compliance's door is a superset of the library's.
ROLE_ORDER = ("compliance", "library")


class Refused(Exception):
    """A refusal a person reads.  Says what to do, never which check failed."""


class GroupsUnavailable(Exception):
    pass


class Groups:
    def __init__(self, base_url: str, auth_url: str, client_id: str, client_secret: str,
                 client: httpx.Client | None = None, ttl: float = TTL, clock: Callable = time.monotonic):
        self.base, self.auth = base_url.rstrip("/"), auth_url.rstrip("/")
        self.cid, self.secret = client_id, client_secret
        self.client = client or httpx.Client(timeout=10.0)
        self.ttl, self.clock = ttl, clock
        self._cache: dict[str, tuple[float, frozenset]] = {}
        self._token: tuple[float, str] | None = None

    def _bearer(self) -> str:
        if self._token and self._token[0] > self.clock():
            return self._token[1]
        r = self.client.post(f"{self.auth}/v2/oauth2/token", auth=(self.cid, self.secret),
                             data={"grant_type": "client_credentials", "scope": GROUPS_SCOPE})
        r.raise_for_status()
        body = r.json()
        tokens = [body] + list(body.get("other_tokens") or [])
        tok = next((t for t in tokens if t.get("resource_server") == "groups.api.globus.org"), body)
        self._token = (self.clock() + min(float(tok.get("expires_in", 600)), 3600) - 30,
                       tok["access_token"])
        return self._token[1]

    def members(self, group_id: str) -> frozenset:
        hit = self._cache.get(group_id)
        if hit and hit[0] > self.clock():
            return hit[1]
        try:
            r = self.client.get(f"{self.base}/v2/groups/{group_id}",
                                params={"include": "memberships"},
                                headers={"Authorization": f"Bearer {self._bearer()}"})
            r.raise_for_status()
            ms = r.json().get("memberships") or []
        except (httpx.HTTPError, ValueError, KeyError) as e:
            raise GroupsUnavailable(type(e).__name__) from None
        users = frozenset(str(m.get("username") or "").strip().lower()
                          for m in ms if m.get("status") == "active" and m.get("username"))
        self._cache[group_id] = (self.clock() + self.ttl, users)
        return users


class Gate:
    """roles: {role: {"group": <group id>, "doors": [door, ...], "claim": <value>}}.
    `group` is asked of the Groups API; `claim` (the role's name if unset) is
    looked for in the token's role claim when the role source is `claim`."""

    def __init__(self, roles: dict, groups, on_roster: Callable[[str], bool], contact: str = "",
                 identity_claim: str = "email", role_source: str = "groups-api", role_claim: str = "roles"):
        if role_source not in ("groups-api", "claim"):
            raise ValueError("role source must be groups-api or claim")
        self.roles, self.groups, self.on_roster = roles, groups, on_roster
        self.identity_claim, self.role_source, self.role_claim = identity_claim, role_source, role_claim
        # Where a refused person goes next (ETAL_CONTACT), so a refusal
        # is never a dead end.  Empty: the office is named without an address.
        self.office = f"research compliance ({contact})" if contact else "research compliance"

    def identity(self, claims: dict | None) -> str:
        claims = claims or {}
        # An address the issuer hasn't verified is no identity: everything a
        # door answers or logs is keyed on it (Vex, 2026-11-19).  Only for the
        # email claim; another identity claim is the deployment's to vouch for.
        if self.identity_claim == "email" and claims.get("email_verified") is not True:
            return ""
        v = claims.get(self.identity_claim)
        return v.strip().lower() if isinstance(v, str) else ""

    def _claimed(self, claims: dict) -> set[str]:
        v = claims.get(self.role_claim)
        if isinstance(v, str):
            v = v.replace(",", " ").split()
        return {str(x).strip().lower() for x in (v or []) if str(x).strip()}

    def _holds(self, role: str, cfg: dict, email: str, claims: dict) -> bool:
        if self.role_source == "claim":
            return str(cfg.get("claim") or role).lower() in self._claimed(claims)
        try:
            return email in self.groups.members(str(cfg["group"]))
        except GroupsUnavailable:
            raise Refused("I can't check who is allowed in right now, so I'm not answering.  "
                          "Try again in a few minutes; if it persists, tell the platform admins.")

    def check(self, door: str, claims: dict | None) -> tuple[str, str]:
        """(identity, role) for a verified token's claims, or Refused."""
        claims = claims or {}
        email = self.identity(claims)
        if not email:
            raise Refused("I couldn't tell who is asking.  These tools answer a person signed in through "
                          "the institution's sign-in; sign in again, and if this persists, tell the "
                          "platform admins.")
        if door == "faculty":
            if self.on_roster(email):
                return email, "faculty"
            raise Refused("My Et Al shows a record to the person it describes, and the roster "
                          f"doesn't list you.  {self.office[0].upper() + self.office[1:]} can say why.")
        ordered = [r for r in ROLE_ORDER if r in self.roles] + sorted(set(self.roles) - set(ROLE_ORDER))
        for role in ordered:
            cfg = self.roles[role]
            if door in (cfg.get("doors") or []) and self._holds(role, cfg, email, claims):
                return email, role
        if door == "owner":
            raise Refused("This door opens the lookup log for the program owner, and your account isn't "
                          f"the owner's.  For anything else, contact {self.office}.")
        raise Refused("Et Al's staff tools answer research compliance and the library, and "
                      "your account isn't in either group.  Your own record is in My Et Al; "
                      f"for anything else, contact {self.office}.")
