# Family KB (Home Assistant integration)

Authenticated relay between Home Assistant's HTTPS API and the
[Family KB add-on](https://github.com/papadenkilab/home-assistant-family-kb).

AI agents that can call the Home Assistant REST API with a long-lived
access token can use the family knowledge DB through this integration,
without exposing the add-on API port and without a separate credential
channel:

```text
POST https://<your-ha>/api/family_kb/kb_search
Authorization: Bearer <Home Assistant long-lived access token>
Content-Type: application/json

{"query": "memory"}
```

## How it works

- The view requires Home Assistant authentication. The calling HA user
  is mapped to an actor (codename + Family KB API key) in the
  integration options.
- The request is relayed to the add-on (default `http://127.0.0.1:8768`)
  with that actor's Family KB key. The HA token is never forwarded.
- Only an allowlist of operations is relayed: `kb_search`, `kb_get`,
  `kb_list_recent`, `kb_projects`, `kb_project_get`, `kb_activity`,
  `kb_status`, `kb_propose`, `kb_project_upsert`, `kb_activity_add`,
  `kb_attach`, `kb_attachments`, `kb_fetch` (file attachments up to
  10 MiB, base64 in JSON), `kb_proposals_pending`, `kb_approve`,
  `kb_reject`, `kb_deprecate`. Approval operations are relayed but the add-on requires
  the `kb:approve` scope, granted by an admin to one designated key
  only (approval substitution); everyone else gets `403` from the
  add-on. Attachment deletion and permission changes are not relayed;
  they stay in the add-on Ingress UI. Unmapped HA users get `403`.
- Request bodies are capped at 15 MiB (sized for a 10 MiB attachment);
  the upstream timeout is 120 s.

## Setup

1. Install and start the Family KB add-on. In its Ingress UI, register
   each actor (codename only) and issue an API key per actor
   (`kb:read` / `kb:propose` / `kb:report`).
2. Create one Home Assistant user per agent (non-admin is fine) and
   issue a long-lived access token for each from its profile page.
3. Install this integration via HACS (custom repository) or by copying
   `custom_components/family_kb` into your HA `config/custom_components/`,
   then restart Home Assistant.
4. Add the integration: set the add-on URL (default
   `http://127.0.0.1:8768`) and the first actor mapping
   (HA user, codename, Family KB API key). Add more actors from the
   integration's Configure (options) menu.

Keys are stored in the config entry (`.storage`) and are never logged.
To revoke an actor, revoke its key in the add-on Ingress UI and remove
the mapping here.

## Notes

- One agent = one HA user: sharing an HA user makes actors
  indistinguishable.
- If `127.0.0.1:8768` does not reach the add-on on your install, set
  the add-on URL option to the add-on container hostname or the HA host
  LAN address.
- Once the relay works, you may close the add-on's published 8768 port
  if nothing else needs direct access.

## License

MIT
