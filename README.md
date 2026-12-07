# Temperature Curve for Home Assistant

A virtual "device" that holds a 24h target temperature schedule. You place points on a timeline, and the integration draws a smooth curve through them and outputs the current value as a sensor for your automations. It only produces a number and never controls heating itself.

![card](docs/card.png)

## What you get per device

| Entity | Example ID | Purpose |
|---|---|---|
| Sensor | `sensor.living_room_target_temperature` | Current target = curve + offset, clamped to min/max, rounded to the precision. Recalculated every minute. |
| Select | `select.living_room_preset` | Active preset. Options = saved presets. |
| Number | `number.living_room_offset` | Shifts the whole curve, -5 to +5 °C in 0.5 steps. |

Sensor attributes: `active_preset`, `base_temperature` (without offset), `offset`, `next_point_time`, `next_point_temperature`, `points`, `min_temp`, `max_temp`, `precision`. `points` and the limits are excluded from the recorder.

## How the curve behaves

- It's a periodic monotone cubic (PCHIP), so it passes exactly through every point, never overshoots or undershoots between two points, and wraps smoothly over midnight.
- The transition takes up the whole gap between two points. "21 °C at 06:30" with the previous point at 22:30 means a slow ramp all night. To hold a temperature and then ramp, use two points:
  `05:30 18.5` + `06:30 21.0` gives you 18.5 all night, then a one-hour S-shaped ramp to 21.
- The new default preset is set up this way: 18.5 overnight, 21 from 06:30 to 21:30.

## Install

**HACS:** add this repo as a custom repository (type *Integration*) and install it, then restart Home Assistant.

**Manual:** copy `custom_components/temperature_curve` to `/config/custom_components/` and restart.

The card is bundled with the integration. It registers itself on every dashboard, so you don't need to add a Lovelace resource. After an update, hard-refresh the browser (the URL carries `?v=<version>`).

## Create a device

Go to *Settings > Devices & services > Helpers > Create helper > Temperature Curve* (or *Add integration*), then enter:

- **Name**: this becomes the device name and the entity ID prefix
- **Min / max temperature**: the limits for points, and the clamp applied to the output
- **Output precision**: 0.1 / 0.5 / 1

Min, max and precision can be changed later under *Configure*.

> Tip: for Zigbee TRVs, use precision 0.5. At 0.1 the sensor changes every couple of minutes during a ramp, and each change becomes a `climate.set_temperature` call sent over the radio.

## Card

```yaml
type: custom:temperature-curve-card
entity: sensor.living_room_target_temperature
# optional
title: Living room
time_step: 15        # minutes, snapping for added/dragged points
temp_step: 0.5       # °C, snapping
y_min: 16            # fixed chart range, auto otherwise
y_max: 24
preset_entity: select.living_room_preset   # auto-detected from the device
offset_entity: number.living_room_offset   # auto-detected from the device
```

- **Tap the empty chart** to add a point (snapped to time_step / temp_step).
- **Drag a point** to move it. It can't pass its neighbours.
- **Select a point** to type an exact time and temperature, or remove it.
- Edits are a draft until you press **Save** (writes the active preset) or **Discard**.
- **Preset dropdown** switches presets. It's locked while you have unsaved changes.
- **Save as...** saves the current draft as a new preset (or overwrites one with the same name) and activates it.
- **Delete** removes the active preset. Click it twice to confirm. The last preset can't be deleted.
- **- / +** changes the offset. A dashed line shows the shifted curve, and the orange marker shows "now" on the effective curve.

## Services

All of them accept any entity of the device as `entity_id`.

```yaml
action: temperature_curve.set_points      # replaces the points of a preset (active by default)
data:
  entity_id: sensor.living_room_target_temperature
  preset: Default                           # optional
  points:
    - { time: "05:30", temperature: 18.5 }
    - { time: "06:30", temperature: 21 }
    - { time: "22:00", temperature: 18.5 }

action: temperature_curve.save_preset     # create/overwrite, copies the active preset if no points
data:
  entity_id: sensor.living_room_target_temperature
  name: Holiday
  activate: true

action: temperature_curve.delete_preset
data:
  entity_id: sensor.living_room_target_temperature
  name: Holiday
```

Switching presets is a standard `select.select_option` call, and the offset is `number.set_value`. Both work in automations (for example, "Holiday" preset when everyone is away for more than a day).

## Example: drive a thermostat

```yaml
alias: Living room - follow temperature curve
mode: restart
triggers:
  - trigger: state
    entity_id: sensor.living_room_target_temperature
    not_to: [unavailable, unknown]
conditions:
  - condition: state
    entity_id: input_boolean.toggle_smart_home_master
    state: "on"
actions:
  - action: climate.set_temperature
    target:
      entity_id: climate.living_room
    data:
      temperature: "{{ trigger.to_state.state | float }}"
```

## Storage

Presets, the active preset and the offset are stored in `.storage/temperature_curve.<entry_id>`, so they are included in normal HA backups. The file is deleted when you delete the device.

## Development

```bash
pip install pytest-homeassistant-custom-component
pytest tests/
```

`tests/test_curve.py` covers the curve math. `tests/test_integration.py` runs the config flow, entities, services, presets, offset and options reload against a real HA core. The JS curve in the card is a 1:1 port of `curve.py`, so keep both in sync.
