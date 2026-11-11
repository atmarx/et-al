"""Who may use which door.

The portal is one LibreChat instance, so it holds every door's token
(docs/staff-portal.md, departure 2).  A token proves the call came from
LibreChat; it does not bind the person, because whoever holds it can name
any email.  So the per-call group check below is the whole boundary, and
the tests treat every token as already leaked: a valid token plus an email
that isn't in the right group is refused, every time.

Group membership comes from the Groups API (Globus at work, Fauxbus at
home; same code, different base URL), asked with the service's own client
credentials, cached five minutes.  If the API can't be reached and there is
no fresh answer, the call is refused (researchnet-spec.md, "Who may use it").

Matching: a membership's `username` is compared with the email LibreChat
sends, folded to lower case.  That holds when the institution's sign-in
username is the email; where it isn't, this is the line to change.
"""

import hmac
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
    """roles: {role: {"group": <group id>, "doors": [door, ...]}}.
    The faculty door needs no group: every active roster member may open
    it, and it only ever answers about the caller."""

    def __init__(self, tokens: dict[str, str], roles: dict, groups, on_roster: Callable[[str], bool],
                 contact: str = ""):
        self.tokens, self.roles, self.groups, self.on_roster = tokens, roles, groups, on_roster
        # Where a refused person goes next (RESEARCHNET_CONTACT), so a refusal
        # is never a dead end.  Empty: the office is named without an address.
        self.office = f"research compliance ({contact})" if contact else "research compliance"

    def check(self, door: str, headers: dict) -> tuple[str, str]:
        auth = headers.get("authorization", "")
        supplied = auth[7:] if auth[:7].lower() == "bearer " else ""
        expected = self.tokens.get(door, "")
        if not expected or not hmac.compare_digest(supplied.encode(), expected.encode()):
            raise Refused("This service only answers the portal's own chat.")
        email = headers.get("x-user-email", "").strip().lower()
        if not email or email.startswith("{{"):
            raise Refused("I couldn't tell who is asking.  These tools only work from inside "
                          "the portal's chat, where signing in identifies you.")
        if door == "faculty":
            if self.on_roster(email):
                return email, "faculty"
            raise Refused("My Researchnet shows a record to the person it describes, and the roster "
                          f"doesn't list you.  {self.office[0].upper() + self.office[1:]} can say why.")
        ordered = [r for r in ROLE_ORDER if r in self.roles] + sorted(set(self.roles) - set(ROLE_ORDER))
        for role in ordered:
            cfg = self.roles[role]
            if door not in (cfg.get("doors") or []):
                continue
            try:
                if email in self.groups.members(str(cfg["group"])):
                    return email, role
            except GroupsUnavailable:
                raise Refused("I can't check who is allowed in right now, so I'm not answering.  "
                              "Try again in a few minutes; if it persists, tell the platform admins.")
        if door == "owner":
            raise Refused("This door opens the lookup log for the program owner, and your account isn't "
                          f"the owner's.  For anything else, contact {self.office}.")
        raise Refused("Researchnet's staff tools answer research compliance and the library, and "
                      "your account isn't in either group.  Your own record is in My Researchnet; "
                      f"for anything else, contact {self.office}.")
