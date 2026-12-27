# Vercel (Home Assistant)

Your Vercel deployments in Home Assistant: latest deployment state,
building/failed sensors, and events when a deployment lands — so a
failed production deploy can buzz your phone instead of sitting in a
tab. Polls the Vercel REST API with an access token (default every
2 minutes).

Domain is `vercel_hass`, not `vercel` — avoids colliding with any
future core integration.

## Entities

One **Vercel** device:

| Entity | What |
|---|---|
| `sensor.vercel_latest_deployment` | State of the newest deployment; project/URL/commit in attributes |
| `sensor.vercel_deployments_building` | In-progress count |
| `sensor.vercel_failed_deployments_24h` | Failed in the last 24h |
| `sensor.vercel_projects` | Project count; framework + latest state/URL in attributes |
| `binary_sensor.vercel_deployment_building` | Running class |
| `binary_sensor.vercel_recent_deployment_failed` | Problem class |

## Events & services

- `vercel_hass_deployment_ready` / `vercel_hass_deployment_failed` —
  fire when a deployment reaches that state (project, target, URL,
  inspector URL, commit message/ref). First poll after startup seeds
  silently, no history replay.
- `vercel_hass.redeploy` — deployment ID, or a project name to
  redeploy its latest
- `vercel_hass.cancel_deployment` — same addressing
- `vercel_hass.refresh` — poll now

```yaml
automation:
  - alias: Vercel production deploy failed
    trigger:
      - platform: event
        event_type: vercel_hass_deployment_failed
        event_data:
          target: production
    action:
      - action: notify.mobile_app_phone
        data:
          title: "Deploy failed: {{ trigger.event.data.project }}"
          message: "{{ trigger.event.data.commit_message }}"
          data:
            url: "{{ trigger.event.data.inspector_url }}"
```

## Setup

1. Vercel → Account Settings → Tokens → create one (scope it to the
   team if your projects live under a team)
2. Install via HACS custom repository, or copy
   `custom_components/vercel_hass` into HA `custom_components/`
3. Add the integration, paste the token. Team ID only if needed
   (Team Settings → General). Optional project filter
   (comma-separated names); editable later in options with the poll
   interval.

## Status

v0.1.0 (2026-12-27). Parsing/filtering/transitions unit-tested
standalone (`tests/`, no HA imports in `models.py`); live verification
needs a token in the config flow.
