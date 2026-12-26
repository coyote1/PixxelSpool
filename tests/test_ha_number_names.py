"""A switch or sensor of Home Assistant whose name is a number (customize.yaml, friendly_name: 2024): the lists for the options
still come, and with them the climate and everything else of that poll."""
from helper import done, ok
from filament_tool import energy, homeassistant


def state(entity, name, **a):
    return {"entity_id": entity, "state": "21", "attributes": {"friendly_name": name, **a}}


STATES = [state("switch.a", 2024), state("switch.b", "Plug"),
          state("sensor.a", 1.5, device_class="temperature"), state("sensor.b", "Room", device_class="temperature"),
          state("sensor.c", 7, device_class="energy", unit_of_measurement="kWh"),
          state("sensor.d", "Meter", device_class="energy", unit_of_measurement="kWh")]


def names(f, *a):
    try:
        got = f(*a)
        return [x["name"] for x in (got.values() if isinstance(got, dict) else got)]
    except Exception as e:
        return repr(e)


for what, got, want in (("switches", names(homeassistant.switches, STATES), ["2024", "Plug"]),
                        ("sensors", names(homeassistant.sensors, STATES), ["1.5", "Room"]),
                        ("meters", names(energy.meters, STATES), ["7", "Meter"]),
                        ("plugs", names(homeassistant.plugs, {s["entity_id"]: s for s in STATES}, {"p1": "switch.a"}), ["2024"])):
    ok(what, got == want, got)
done()
