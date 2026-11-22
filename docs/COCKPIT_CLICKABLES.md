# Клик-зоны 3D-кабины (этап 1)

Источник — мышиные зоны ВК из `IL-18.mdl` (BGL 0xBF/0xC0). Назначение каждой зоны определено по коду события FS, по ключу анимации в DICT и по положению детали в кабине. Все зоны лежат в `il-18_cockpit.obj`: X-Plane допускает манипуляторы только в объектах кабины.

Тумблеры и АЗС, которые в FS рисовали 2D-приборы (165 мест на панельных текстурах, `gauges_panel_map.csv`), станут компонентами SASL3 (`switch`, `clickable`, `rotary`) на панели 2048. Так же сделано у Ан-24, это этап 4.

| Орган | Манипулятор | Датареф / команда | Деталей |
|---|---|---|---|
| Кран шасси | `command` | `sim/flight_controls/landing_gear_toggle` | 3 |
| Питание радиооборудования | `toggle` | `sim/cockpit2/switches/avionics_power_on` | 2 |
| Стеклоочиститель | `toggle` | `il-18/cockpit/wiper_switch` | 1 |
| АНО | `toggle` | `sim/cockpit2/switches/navigation_lights_on` | 1 |
| Маяк | `toggle` | `sim/cockpit2/switches/beacon_on` | 1 |
| Стоп-кран двигателя 4 | `toggle` | `sim/cockpit2/engine/actuators/mixture_ratio[3]` | 1 |
| Стоп-кран двигателя 3 | `toggle` | `sim/cockpit2/engine/actuators/mixture_ratio[2]` | 1 |
| Стоп-кран двигателя 2 | `toggle` | `sim/cockpit2/engine/actuators/mixture_ratio[1]` | 1 |
| Стоп-кран двигателя 1 | `toggle` | `sim/cockpit2/engine/actuators/mixture_ratio[0]` | 1 |
| Топливный насос двигателя 1 | `toggle` | `sim/cockpit2/engine/actuators/fuel_pump_on[0]` | 1 |
| Топливный насос двигателя 2 | `toggle` | `sim/cockpit2/engine/actuators/fuel_pump_on[1]` | 1 |
| Топливный насос двигателя 3 | `toggle` | `sim/cockpit2/engine/actuators/fuel_pump_on[2]` | 1 |
| Топливный насос двигателя 4 | `toggle` | `sim/cockpit2/engine/actuators/fuel_pump_on[3]` | 1 |
| Створки маслорадиатора 1 | `toggle` | `il-18/engine/oil_radiator_1` | 2 |
| Створки маслорадиатора 2 | `toggle` | `il-18/engine/oil_radiator_2` | 2 |
| Створки маслорадиатора 3 | `toggle` | `il-18/engine/oil_radiator_3` | 2 |
| Створки маслорадиатора 4 | `toggle` | `il-18/engine/oil_radiator_4` | 2 |
| Триммер руля направления | `command_knob` | `sim/flight_controls/rudder_trim_right, sim/flight_controls/rudder_trim_left` | 1 |
| Триммер элеронов | `command_knob` | `sim/flight_controls/aileron_trim_right, sim/flight_controls/aileron_trim_left` | 2 |
| Шторка левая | `toggle` | `il-18/cockpit/curtain_left` | 24 |
| Выпуск фар в крыле | `toggle` | `il-18/lights/wing_light_extend` | 3 |
| Выпуск фар фюзеляжа | `toggle` | `il-18/lights/fuselage_light_extend` | 1 |
| Дверь кабины экипажа | `toggle` | `il-18/doors/cabin_door` | 2 |
| Фары посадочные | `toggle` | `sim/cockpit2/switches/landing_lights_on` | 1 |
| Фары рулёжные | `toggle` | `sim/cockpit2/switches/taxi_light_on` | 1 |
| Трап | `toggle` | `il-18/doors/ladder` | 1 |
| Задняя дверь | `toggle` | `il-18/doors/rear_door` | 2 |
| Багажный люк | `toggle` | `il-18/doors/cargo_hatch` | 1 |
| Триммер руля высоты | `command_knob` | `sim/flight_controls/pitch_trim_up, sim/flight_controls/pitch_trim_down` | 2 |
| двигателя 3 | `drag_axis` | `sim/cockpit2/engine/actuators/throttle_ratio[2]` | 1 |
| двигателя 4 | `drag_axis` | `sim/cockpit2/engine/actuators/throttle_ratio[3]` | 1 |
| двигателя 2 | `drag_axis` | `sim/cockpit2/engine/actuators/throttle_ratio[1]` | 1 |
| двигателя 1 | `drag_axis` | `sim/cockpit2/engine/actuators/throttle_ratio[0]` | 1 |
| Кран закрылков | `command_switch_up_down` | `sim/flight_controls/flaps_up, sim/flight_controls/flaps_down` | 1 |
| Шторка правая | `toggle` | `il-18/cockpit/curtain_right` | 1 |

Датарефы `il-18/...` создаются в `core/glbl_drfs.lua` (`drf_click`). Это сырые входы 0/1: анимации и логика систем будут читать их, имена заморожены (Hard Rule 1).

Стандартные `sim/...` (РУДы, закрылки, шасси, триммеры, свет, насосы, стоп-краны) пока управляют X-Plane напрямую. При переносе систем часть из них перейдёт на свои датарефы `il-18/...` с логикой SASL, как у Ан-24.
