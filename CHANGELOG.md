## 1.1.2

- Upstream HTTP errors (400 etc.) pass through with status and reason
  unchanged (already the case; now covered by tests). Only connection
  failures become 502, and the message names the exception type.

## 1.1.1

- `kb_status` responses now carry `integration_version`, so clients
  can tell whether the running integration is current.

# Changelog

## 1.1.0

- Relay attachment operations (`kb_attach`, `kb_attachments`,
  `kb_fetch`) for add-on v1.0.6 file attachments. Request body cap
  raised to 15 MiB and upstream timeout to 120 s so a 10 MiB file
  (base64) fits. Attachment deletion is not relayed (Ingress only).

## 1.0.0

- Initial release: authenticated relay view `POST /api/family_kb/{op}`
  to the Family KB add-on, HA user -> actor (codename + API key)
  mapping, allowlist of 10 operations, approval operations not relayed.
