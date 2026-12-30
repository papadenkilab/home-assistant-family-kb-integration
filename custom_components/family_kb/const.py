"""Constants for the Family KB integration."""

DOMAIN = "family_kb"

CONF_ADDON_URL = "addon_url"
CONF_ACTORS = "actors"
CONF_HA_USER_ID = "ha_user_id"
CONF_CODENAME = "codename"
CONF_KB_KEY = "kb_key"

DEFAULT_ADDON_URL = "http://127.0.0.1:8768"

# Only these add-on operations are relayed. Approval and sync operations
# are deliberately absent: approval happens in the add-on Ingress UI.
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
    }
)

MAX_BODY_BYTES = 1024 * 1024
UPSTREAM_TIMEOUT_SECONDS = 30
