"""Constants for the Family KB integration."""

DOMAIN = "family_kb"

# Keep in sync with manifest.json version (checked by tests).
INTEGRATION_VERSION = "1.1.4"

CONF_ADDON_URL = "addon_url"
CONF_ACTORS = "actors"
CONF_HA_USER_ID = "ha_user_id"
CONF_CODENAME = "codename"
CONF_KB_KEY = "kb_key"

DEFAULT_ADDON_URL = "http://127.0.0.1:8768"

# Only these add-on operations are relayed. Approval operations are
# relayed but the add-on requires the kb:approve scope, which an admin
# grants to one designated key only (approval substitution); everyone
# else gets 403 from the add-on. Permission changes and sync are
# deliberately absent.
ALLOWED_OPS = frozenset(
    {
        "kb_search",
        "kb_get",
        "kb_list_recent",
        "kb_projects",
        "kb_project_get",
        "kb_activity",
        "kb_status",
        "kb_propose",
        "kb_project_upsert",
        "kb_activity_add",
        "kb_attach",
        "kb_attachments",
        "kb_fetch",
        "kb_proposals_pending",
        "kb_approve",
        "kb_reject",
        "kb_deprecate",
    }
)

# Sized for kb_attach: a 10 MiB file is ~13.4 MiB of base64 JSON.
MAX_BODY_BYTES = 15 * 1024 * 1024
UPSTREAM_TIMEOUT_SECONDS = 120
