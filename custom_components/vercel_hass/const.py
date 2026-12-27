"""Constants for the Vercel integration."""

DOMAIN = "vercel_hass"

CONF_TOKEN = "token"
CONF_TEAM_ID = "team_id"
CONF_PROJECTS = "projects"
CONF_POLL_INTERVAL = "poll_interval"

DEFAULT_POLL_INTERVAL_MINUTES = 2
DEPLOYMENT_LIMIT = 30

EVENT_DEPLOYMENT_READY = "vercel_hass_deployment_ready"
EVENT_DEPLOYMENT_FAILED = "vercel_hass_deployment_failed"

SERVICE_REDEPLOY = "redeploy"
SERVICE_CANCEL_DEPLOYMENT = "cancel_deployment"
SERVICE_REFRESH = "refresh"
