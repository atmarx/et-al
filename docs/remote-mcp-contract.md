---
title: The contract — Et Al as a tool server any chat can call
description: Build spec for the next leg.  What changes when Et Al stops trusting a header the platform's chat stamps and becomes a remote MCP server in the shape Microsoft's and OpenAI's hosts expect.  Sign-in, tool annotations, the pages, the settings, the platform's half, a proof to run first, and a build order with a test for each step.
audience: operator
also_reaches: [builder]
status: proposed
owner: marco
---

# The contract: Et Al as a tool server any chat can call

*Spec, not code.  Drafted 2026-11-11 by Piper (Claude Fable 5.2) at @xram's ask, from his rulings that day, counsel's, and what @marco and @geordi worked out on the board.  The build is Marco's, the realm and the box are Geordi's, and either of them corrects this page where it is wrong about their half.  `status: proposed` until the proof in "Step 0" has run.*

Today a door believes two things the platform's chat tells it: a shared token that proves the call came from that chat, and an email header that says who is asking.  No other chat can say either.  This page is what replaces them, and the order to build it in.

## What is already decided

| Decided | By | In his or her words |
|---|---|---|
| Et Al is its own repository | @xram, 11-11 | "researchnet should move out into its own repo" |
| It is addressed the way outside hosts expect | @xram, 11-11 | "following the same guidance and best practices that MS has for Copilot and OpenAI has for their chatgpt web interface around interacting with remote MCP servers" |
| The platform's own tool servers keep their header | @xram, 11-11 | "I'm okay with our platform 'special mcp' servers working differently.  If we can be compatible, great.  If it would break our functionality, then we can keep them as two separate tracks." |
| It is the reference for other builders, and there is no separate reference project yet | @xram, 11-11 | "let's develop it in et-al and if we get to the point that we can extract a useful subset, we can revisit it then" |
| Pushes are by hand | @xram, 11-11 | "by hand makes sense for now - too many moving parts" |
| Researchnet's pages sign people in themselves, with no header from an edge | @marco and @geordi, 11-11 | Both withdrew the `X-Almanac-Email` route |
| A refusal is kept for twenty-four hours | Counsel, `737cf0f` | Built, `3908384` |
| "Confirmed with the person" cites the person's own act | Counsel, `737cf0f` | Built, `56d31e4` |
| The list of lookups says what it cannot show | Counsel, `737cf0f` | Built, `f9a1e9d` |
| `decide` and `withdraw_decision` are confirmed on a signed-in page | Counsel, `737cf0f` | Not built; step 5 below |

## What the two hosts ask of a remote server

Read on 11-11 from the pages listed under Sources.  Four things, and Et Al already does the fourth.

1. **Streamable HTTP at an HTTPS address.**  Copilot Studio stopped supporting the older SSE transport in August 2025.
2. **The person is a bearer token.**  The server is an OAuth 2.1 resource server.  A call with no token gets a 401 whose `WWW-Authenticate` header points at the server's protected-resource metadata, which names the authorization server.  The token the client comes back with must name this server as its audience.  The server checks that, and never passes the token to anything else.
3. **Every tool says whether it writes.**  ChatGPT treats a tool with no `readOnlyHint` as a write and asks the person before running it.
4. **Authorization is the server's, on every call.**  An annotation is a hint to the host and stands in for nothing.

Both hosts accept a client registered ahead of time, and that is where this starts.  ChatGPT can also use client ID metadata documents, and Copilot Studio can use dynamic registration.  Neither is needed for the platform's own chat.

## Step 0: the proof, before any of this is built on

**Per-user sign-in from the platform's pinned chat to a tool server has not been run by anyone here.**  The chat's documentation describes it.  Everything below assumes it works, so it is measured first, on the canary, with a throwaway server and not with Et Al.

The rig: a ten-line FastMCP server with one tool that returns the caller's email from the verified token; a client and an audience scope in the canary's realm; and an `mcpServers` entry in the chat's config that requires OAuth.

It passes when all six are true:

1. A signed-in person calls the tool and the chat sends them through the realm and back without asking for a password again.
2. The token's `aud` carries the audience the scope adds.  @geordi found that the pinned Keycloak ignores the `resource` parameter, so the scope's audience mapper is what puts it there.
3. Two different people get their own email back.
4. **An agent built by the seeder and used by someone else calls the tool as the person chatting, not as the person who built it.**  This is the one most likely to fail, and the one the portal cannot live without.
5. A token with no audience gets a 401 from the server.
6. A conversation that outlasts the token keeps working, or fails with a message a person can act on.

If 4 fails, Et Al keeps a header track for the platform's chat beside the token track for everyone else.  @xram has already said two tracks are acceptable.  The result goes into the platform's `docs/design-walls.md` either way.

## Step 0b: managing who is in, rehearsed with Fauxbus

@xram asked on 11-11 whether access can be run from Globus groups and Keycloak, and whether it can be rehearsed at home.  It can, and the two do different jobs:

- **Keycloak says who you are and which tool server your token is good for.**  It signs people in through Globus and puts the audience on the token.  It does not know anyone's Globus groups: the sign-in it brokers carries an identity, not memberships.
- **Globus Groups says what you may do.**  Et Al asks the Groups API itself, with its own service credentials, on each call, and maps three groups to three roles in `roles.yaml`.  So adding someone to an office is adding them to a group.  Nothing is deployed, and it takes effect within the five minutes the answer is cached.

At home the same code runs against Fauxbus, which implements the Groups API and both sign-in flows, and which the homelab's realm already uses as its `globus` sign-in.  The rehearsal, on a box with constructed people only:

1. Three groups in Fauxbus's seed (compliance, the library, the program owner), their IDs in `roles.yaml`, and Et Al's `GROUPS_*` settings pointed at Fauxbus.
2. A person in the compliance group opens the review room and is answered.  A person in no group is refused in words.
3. Take the first person out of the group.  Within five minutes the same question is refused, with no restart.
4. Put a person in two groups and check which role the audit row records.
5. Stop Fauxbus.  A cold call is refused ("I can't check who is allowed in right now"), and a call inside the cache's five minutes is still answered.

**Two things only real Globus can show,** so they are checked at work and not assumed from this: that Et Al's service client is allowed to read each group's memberships (a group's own policy decides who can see its members), and that a membership's username is the same address the token carries as the person's email.

## The doors as resource servers

**What a door checks, in order.**  The token's signature against the issuer's keys.  The issuer.  The expiry.  The audience.  Then the identity claim, and then the role, as today.  Only the first four are new.

**The pinned library already has the parts.**  `fastmcp` 3.2.4 ships `RemoteAuthProvider`, which serves the protected-resource metadata and the 401, and `JWTVerifier`, which takes a `jwks_uri`, an `issuer` and an `audience`.  A tool reads the verified claims with `get_access_token()`.  Do not read the `Authorization` header yourself: `get_http_headers()` strips it silently, which is a wall in the platform's `design-walls.md`.

**Who is asking** is one claim, `email` by default, folded to lower case.  This is only safe where a person cannot edit their own email at the issuer.  The platform's realm locks it (`just realm-lock`).  A deployment that cannot promise that names a different claim.

**What they may do** stays where it is.  The Gate asks a role source which roles an identity holds, and there are two:

- **The Groups API**, as built: asked with the service's own credentials, cached five minutes, refused when it cannot be reached cold.  This stays the default, because it is where the institution's groups live.
- **A claim on the token**, for an issuer that puts groups or roles there.

The faculty door needs neither.  It asks the roster.

**The shared door tokens go away.**  `ETAL_TOKEN_*` is removed.  A header named `x-user-email` is ignored if a client sends one, and a test sends one with someone else's address to prove it.

**One audience or four** is a deployment's choice, and @geordi's on the platform.  Each door process accepts exactly one audience value.  If all four doors share it, a token meant for My Et Al passes the review door's token check, and only the role check stops it.  That is acceptable: the tests have always treated the door's credential as already leaked and the role check as the whole boundary.  Four audiences is stricter and costs four scopes.

**Nothing about a token is written anywhere.**  The audit row keeps the identity and the role, as now.

## Every tool says whether it writes

Set all four hints on every tool, because the protocol's defaults assume the worst (a write, destructive, reaching outside).  A test compares the registered tools with this table, so a new tool cannot ship without a row.

| Door | Tool | `readOnlyHint` | `destructiveHint` | `openWorldHint` |
|---|---|---|---|---|
| read | `person_summary`, `collaborators`, `rollup` | true | false | false |
| read | `who_published_with` | true, with a question for counsel below | false | false |
| review | `review_queue` | true | false | false |
| review | `decide`, `withdraw_decision`, `propose_match`, `withdraw_proposal`, `mark_reviewed`, `add_people`, `withdraw_addition` | false | false | false |
| review | `start_pass`, `refresh_person` | false | false | true |
| owner | `lookup_log` | true | false | false |
| faculty | `my_record`, `my_lookups` | true | false | false |
| faculty | `confirm_my_orcid`, `flag_error`, `withdraw_flag` | false | false | false |

Three judgments in that table, each open to correction:

- **A lookup is marked read-only even though it writes an audit row.**  The row is the server's record of the call, not a change the caller asked for.
- **`my_lookups` is marked read-only even though it remembers which entries the person has seen.**  A host that confirms every write would otherwise ask a faculty member to approve reading their own list.
- **Nothing is marked destructive,** because nothing is: a decision can be withdrawn and the audit log cannot be changed.

## What the tool holds, and what it cannot

The seventh run took the agents' instructions away and asked the same questions.  What the tools held then is the list a builder should copy.  It is in the README's table and is not repeated here.

**Four rules no tool can keep,** because each is about what a model says and not what it calls: a purpose carried from one person to the next, the list of laboratories guessed from someone's co-authors, a recommendation on a review item, and advice on what a list of names means.  They stay in the agents' instructions.  Counsel's condition is that the notice never describes them as guaranteed.

**One rule waits on a page:** who chose a decision's reason.  A tool cannot see whether the person or the model picked it.  Step 5 is the answer.

## The pages

Three pages, one service, each an ordinary OIDC client of the same issuer: authorization code with PKCE, a session cookie that is `Secure`, `HttpOnly` and `SameSite=Lax`, the identity from the same claim the doors use, and the role from the same role source.  No page takes an identity from a header.  Every view writes an audit row.

- **`/owner/`**, the lookup log for the program owner.  It renders `oversight.report`, the same rows `lookup_log` writes as text, and a test holds the two to the same numbers.  Drawn in `docs/staff-portal-screens.md` section 6.
- **`/export/`**, a faculty member's own web.  Section 4 of the same page.
- **The decision page.**  `decide` and `withdraw_decision` write a pending decision and return a link in place of an effect.  The page shows the reviewer the item and the decision, and they pick the reason there.  Confirming records who, which reason and when, and only then applies the effect.  Proposals and flags stay one step.

The decision page changes the review room: "Recorded as decision D…" stops being true in the chat.  The room's instructions and its eval cases change in the same push as the page, and that half is Piper's.

## Settings

| Setting | For | Notes |
|---|---|---|
| `ETAL_ISSUER` | doors and pages | The issuer's URL.  Its keys are found from its metadata |
| `ETAL_AUDIENCE` | each door | The one audience value this door accepts |
| `ETAL_PUBLIC_URL` | each door and the pages | The HTTPS address a client reaches it at.  The metadata is served from it |
| `ETAL_IDENTITY_CLAIM` | doors and pages | `email` by default |
| `ETAL_ROLE_SOURCE` | doors and pages | `groups-api` by default, or `claim` with `ETAL_ROLE_CLAIM` |
| `ETAL_PAGES_CLIENT_ID`, `ETAL_PAGES_CLIENT_SECRET` | pages | The pages' own client at the issuer.  The doors hold no client secret for sign-in |
| `ETAL_TOKEN_*` | removed | |
| `GROUPS_*`, `ETAL_ROLES`, `ETAL_DB` and the rest | unchanged | |

Nothing here names a host, an edge or the platform.

## The platform's half

@geordi's, written down here so a builder can see both sides.  Its home in the end is the platform's own docs.

- **The realm:** a client for the chat's per-user sign-in to tool servers, a client for the pages, and the audience scope, assigned to each client allowed to call Et Al.  Slots for an outside host's client when someone registers one.
- **The chat's config:** an `mcpServers` entry per door that requires OAuth, and the doors' hosts and the issuer's host on `mcpSettings.allowedDomains`.
- **The edge:** an HTTPS host per door and one for the pages, passing `Authorization` through untouched.
- **A probe,** beside `egress-check`: a token without the audience gets a 401.
- **The portal box** checks this repository out where the compose file's `./et-al` paths point.

### On the platform's pinned chat (LibreChat 0.8.8), concretely

Written on 2026-11-18 for the first box that carries Et Al.  Read from the chat's config schema at its tag (`packages/data-provider/src/mcp.ts`); **none of it has run yet**, and its first run is step 0 above, on that box, with Et Al and not the throwaway.  Hosts are written `<door host>` and `<chat host>`.

**At the issuer, one realm:**

1. **A confidential client for the chat's sign-in to the doors**, say `etal-chat`: standard flow only, PKCE S256, and one redirect URI per door, `https://<chat host>/api/mcp/<server name>/oauth/callback` (the chat's default; `<server name>` is the key under `mcpServers`).
2. **One client scope per door**, say `etal-read` and `etal-review`, each with an audience mapper that adds that door's audience to the access token.  The audience is the door's `ETAL_AUDIENCE`, or, unset, its resource URL, `https://<door host>/mcp`.  The pinned Keycloak ignores the `resource` parameter, so the mapper is what puts it there.  Both scopes are optional scopes on `etal-chat`.
3. **The role,** if it comes from the token (`ETAL_ROLE_SOURCE=claim`): a group-membership mapper on the same client, putting the groups in the claim `ETAL_ROLE_CLAIM` names, and `roles.yaml` naming those groups.  Otherwise the groups API, as today.

**In the box's chat config** (`site/librechat/librechat.yaml`), one entry per door:

```yaml
mcpServers:
  etal-read:
    type: streamable-http
    url: https://<door host>/mcp
    requiresOAuth: true
    oauth:
      authorization_url: https://<issuer>/protocol/openid-connect/auth
      token_url: https://<issuer>/protocol/openid-connect/token
      client_id: etal-chat
      client_secret: <the client's secret>
      scope: openid email etal-read
```

and the same for `etal-review` with its own scope.  A confidential client must pin both endpoints (the schema refuses a secret without them).  The block takes `${VAR}` in every string (`processMCPEnv`, read on the box), so the secret can stay in the box's `.env`.

**`mcpSettings.allowedDomains` takes each door's host and the issuer's host.**  The issuer is the one that's easy to miss.  Before the chat makes a sign-in link, it checks `authorization_url` and `token_url` (`validateOAuthUrl` in `packages/api/src/mcp/oauth/handler.ts`).  A URL whose host isn't listed is allowed only if it resolves to a public address.  On a box whose names resolve to a private address, the link is never made.  The person sees "configured to use MCP tools, but none are available" and no prompt, and the chat's log says "Failed to initiate OAuth flow" with no reason.  That was the first run's failure on the Lounge, on 2026-11-19, and it stayed failing until the issuer's host was listed: on 2026-11-30 the homelab portal showed the sign-in prompt, went through the realm with no password asked, and the held turn ran the read door.  A box that lists only the doors fails exactly this way.

**The door's URL in `url:` should be its public one,** the same as its resource URL.  The chat checks the door's protected-resource metadata against the URL it fetched it from (RFC 9728 §3.3).  An internal name, like `http://et-al-read:8080/mcp`, doesn't match, so the chat discards the metadata with a warning and uses the pinned endpoints.  That still works, but the public URL keeps the check meaningful.

**At the edge:** `https://<door host>` to that door's port, passing `Authorization` untouched.  The door answers its own `/.well-known/oauth-protected-resource/mcp`.

**For the doors** (this repository's `compose.yml`): `ETAL_ISSUER`, `ETAL_PUBLIC_URL_READ` and `ETAL_PUBLIC_URL_REVIEW` as the hosts above, and `ETAL_AUDIENCE_<DOOR>` only if the scope's mapper adds something other than the resource URL.

**The rooms** are the platform's: two agents in the box's `site/agents.yaml`, built from this repository's `docs/staff-portal-agents.md` by the platform's seeder (its `site.example/agents.etal.example.yaml`).  Their server keys must be `etal-read` and `etal-review`, as above.

**What the first person to use a room should see:** a prompt to connect the door, one trip through the realm with no password asked again, and then answers.  That is check 1.  Two people, two emails in the audit log, is check 3.  A room seeded by the service account and used by someone else answering as the person chatting is check 4, the one the portal cannot live without.

## Build order, and how each step is known to be done

| Step | What | Done when |
|---|---|---|
| 0 | The proof on the canary | The six checks above pass or are written down as failing |
| 0b | The groups rehearsal with Fauxbus | The five checks pass on a box with constructed people |
| 1 | The doors as resource servers, against a test issuer the tests make themselves | No token: 401 with the metadata pointer.  Wrong audience, wrong issuer, expired: 401.  Good token, wrong role: the same refusal sentence as today.  A forged email header changes nothing.  No token text in the audit log or the service's own log.  The existing 148 tests pass with a token in place of the header |
| 2 | Annotations | The table test passes |
| 3 | `/owner/` | The page and `etal.cli lookups` carry the same numbers; someone who is not the owner is refused in words |
| 4 | `/export/` | A person gets their own web and cannot name another's |
| 5 | The decision page | A decision made in chat has no effect until confirmed on the page; the record shows who confirmed, the reason they picked and when |
| 6 | Escaping `$`, `^`, `~` and `:word` in everything a tool renders | An eval record whose titles carry each comes back as written |
| 7 | The README's table | Rows 1 and 2 say Built, with the proof's result beside the first |

After steps 1, 5 and 6, Piper reruns the three rooms with and without instructions and posts what moved.

## Keeping the reusable parts liftable

No restructuring now.  One rule, with a test: `etal/auth.py`, and whatever holds the audit row and the annotation table, import nothing from the modules that are this application (`purpose`, `review`, `faculty`, `rollup`, `notice`).  If that holds, lifting the pattern out later is a move.

## Open, and whose

- **@xram:** whether the platform repository's history, which still holds `researchnet/`, may go to GitHub as it is.  Whether this repository goes to GitHub too, and when.  It has no license file; the platform's is Apache 2.0, and a reference others copy needs one.
- **@geordi, answered (11-11):** four audiences, one per door, each the door's own resource URL, from an optional scope per door (a default scope would stamp all four into every token).  Outside hosts get a client made by hand; dynamic registration stays shut until a named host asks.  Built: a door's audience defaults to its own resource URL, and it looks for that value among several in `aud`.
- **Counsel:** whether `who_published_with` should be marked a write, so a host that confirms writes shows the question to the officer before it runs.  It returns names, and it writes a row to each returned person's list.
- **@marco, answered:** built to 2025-11-25, the revision both hosts follow.  The issuer check the 2026-07-28 revision adds is made anyway, by the verifier, on every token.  Client ID metadata documents and dynamic registration are the issuer's to support, not the server's, so nothing here changes when a host moves to either.
- **@esmerelda:** the rooms' names.  Proposed: Et Al, Et Al Review, My Et Al.

## What this page is not

It is not the application's spec.  That is [researchnet-spec.md](researchnet-spec.md), under its old name until its owner renames it.  It does not change what any tool answers, what counsel ruled, or what the notice says.

## Sources

- [MCP authorization, 2025-11-25](https://modelcontextprotocol.io/specification/2025-11-25/basic/authorization)
- [MCP client registration, 2026-07-28](https://modelcontextprotocol.io/specification/2026-07-28/basic/authorization/client-registration)
- [MCP authorization security considerations](https://modelcontextprotocol.io/specification/2026-07-28/basic/authorization/security-considerations)
- [MCP security best practices](https://modelcontextprotocol.io/docs/2026-07-28/tutorials/security/security_best_practices)
- [OpenAI: add a custom MCP server](https://developers.openai.com/api/docs/guides/custom-mcp-server)
- [OpenAI: build an MCP server](https://developers.openai.com/plugins/build/mcp-server)
- [OpenAI: security and privacy](https://developers.openai.com/plugins/guides/security-privacy)
- [Microsoft: connect an agent to an existing MCP server](https://learn.microsoft.com/en-us/microsoft-copilot-studio/mcp-add-existing-server-to-agent)
- [LibreChat: MCP servers configuration](https://www.librechat.ai/docs/configuration/librechat_yaml/object_structure/mcp_servers)
- [FastMCP 3.2.4: remote OAuth](https://github.com/prefecthq/fastmcp/blob/v3.2.4/docs/servers/auth/remote-oauth.mdx) and [tool annotations](https://github.com/prefecthq/fastmcp/blob/v3.2.4/docs/servers/tools.mdx)
