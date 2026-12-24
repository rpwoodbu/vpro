"""Platform for Davis Vantage Pro integration."""
from __future__ import annotations

from datetime import (
    datetime,
    timedelta,
)
from homeassistant.components.sensor import (
    SensorDeviceClass,
    SensorEntity,
    SensorStateClass,
)
from homeassistant.components.weather import WeatherEntity
from homeassistant.const import (
    PERCENTAGE,
    UnitOfLength,
    UnitOfPressure,
    UnitOfTemperature,
)
from homeassistant.core import HomeAssistant
from homeassistant.helpers.entity_platform import AddEntitiesCallback
from homeassistant.helpers.typing import ConfigType, DiscoveryInfoType
import subprocess


VPRO_BIN = "/opt/vpro/vproweather.real"
VPRO_FLAGS = ["-x"]
VPRO_DEV = "/dev/weather-console"
VPRO_LOCK = "/opt/vpro/vproweather.lock"

SCAN_INTERVAL = timedelta(seconds=60)


def setup_platform(
    hass: HomeAssistant,
    config: ConfigType,
    add_entities: AddEntitiesCallback,
    discovery_info: DiscoveryInfoType | None = None
) -> None:
  entities = []

  entities.append(WeatherSensor())

  entities.extend([FloatingPointSensor(
      key = k,
      native_unit_of_measure = UnitOfTemperature.FAHRENHEIT,
      device_class = SensorDeviceClass.TEMPERATURE,
  ) for k in ("rtOutsideTemp", "rtInsideTemp")])

  entities.extend([FloatingPointSensor(
      key = k,
      native_unit_of_measure = PERCENTAGE,
      device_class = SensorDeviceClass.HUMIDITY,
  ) for k in ("rtOutsideHum", "rtInsideHum")])

  entities.append(FloatingPointSensor(
      key = "rtBaroCurr",
      native_unit_of_measure = UnitOfPressure.INHG,
      device_class = SensorDeviceClass.PRESSURE,
  ))

  entities.append(FloatingPointSensor(
      key = "rtRainRate",
      native_unit_of_measure = "in/h",
      device_class = SensorDeviceClass.SPEED,
  ))

  entities.extend([FloatingPointSensor(
      key = k,
      native_unit_of_measure = UnitOfLength.INCHES,
      device_class = SensorDeviceClass.DISTANCE,
  ) for k in ("rtRainStorm", "rtDayRain", "rtMonthRain", "rtYearRain")])

  add_entities(entities)


class VantagePro:

  def __init__(self):
    self._last = datetime.min
    self._parsed = {}

  def update_and_get_all(self) -> dict[str, str]:
    now = datetime.now()
    if now - SCAN_INTERVAL < self._last:
      return self._parsed

    result = subprocess.run(
        ["flock", VPRO_LOCK, VPRO_BIN] + VPRO_FLAGS + [VPRO_DEV],
        capture_output=True,
        check=True,
        text=True,
    )
    parsed = {}
    for line in result.stdout.splitlines():
      k, v = line.split(" = ")
      parsed[k] = v

    self._last = datetime.now()
    self._parsed = parsed
    return self._parsed

  def update_and_get(self, metric_name: str) -> str:
    return self.update_and_get_all()[metric_name]


# Singleton instance.
vpro = VantagePro()


class WeatherSensor(WeatherEntity):

  _attr_has_entity_name = True
  _attr_name = "vpro"
  _attr_native_temperature_unit = "°F"

  def update(self) -> None:
    metrics = vpro.update_and_get_all()
    self._attr_condition = metrics["rtForecast"]
    self._attr_native_temperature = float(metrics["rtOutsideTemp"])
    self._attr_humidity = float(metrics["rtOutsideHum"])


class FloatingPointSensor(SensorEntity):

  _attr_has_entity_name = True

  def __init__(self, key: str, native_unit_of_measure, device_class):
    self._attr_name = "vpro_{}".format(key)
    self._attr_unique_id = self._attr_name
    self._attr_native_unit_of_measurement = native_unit_of_measure
    self._attr_device_class = device_class
    self._key = key

  def update(self) -> None:
    self._attr_native_value = float(vpro.update_and_get(self._key))
