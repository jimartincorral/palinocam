# Palinocam - Madrid Pollen Network for Home Assistant

<p align="center">
  <img src="icon.png" alt="Palinocam Logo" width="200" height="200">
</p>

[![hacs_badge](https://img.shields.io/badge/HACS-Custom-orange.svg)](https://github.com/hacs/integration)
[![License: MIT](https://img.shields.io/badge/License-MIT-yellow.svg)](https://opensource.org/licenses/MIT)


A Home Assistant integration for monitoring pollen levels from the **Red Palinocam** (Palynological Network of the Community of Madrid, Spain).

## Features

- **11 Monitoring Stations** across the Madrid region
- **27 Pollen Types** tracked, including grasses, olive, cypress, and more
- **User-Selectable Allergens** - choose which pollen types to monitor
- **Allergy Risk Sensor** - combined risk score based on weighted allergen levels
- **Multiple Configuration Methods**:
  - Select station from a dropdown list
  - Auto-detect nearest station using coordinates
- **Spanish and English** translations
- **8-hour update interval** (data is updated daily)

## Monitoring Stations

| Code | Station Name | Location |
|------|-------------|----------|
| ALCA | Alcalá de Henares | Alcalá de Henares |
| ALCO | Alcobendas | Alcobendas |
| ALER | Madrid-Barrio Salamanca | Madrid (Clínica Subiza) |
| ARAN | Aranjuez | Aranjuez |
| AYTM | Madrid-Arganzuela | Madrid (Arganzuela) |
| COSL | Coslada | Coslada |
| FACF | Madrid-Ciudad Universitaria | Madrid (UCM) |
| GETA | Getafe | Getafe |
| LEGA | Leganés | Leganés |
| ROZA | Las Rozas | Las Rozas de Madrid |
| VILL | Collado Villalba | Moralzarzal |

## Installation

### HACS (Recommended)

[![Open your Home Assistant instance and open a repository inside the Home Assistant Community Store.](https://my.home-assistant.io/badges/hacs_repository.svg)](https://my.home-assistant.io/redirect/hacs_repository/?owner=jimartincorral&category=Integrations&repository=https%3A%2F%2Fgithub.com%2Fjimartincorral%2Fpalinocam)

1. Click the badge above to open the repository in HACS.
2. Click "Download".
3. Restart Home Assistant.

<details>
<summary>Manual HACS Installation</summary>

1. Open HACS in Home Assistant
2. Click the three dots in the top right corner
3. Select "Custom repositories"
4. Add this repository URL with category "Integration"
5. Click "Install"
6. Restart Home Assistant
</details>

### Manual Installation

1. Copy the `custom_components/palinocam` folder to your Home Assistant `custom_components` directory
2. Restart Home Assistant

## Configuration

[![Open your Home Assistant instance and show an integration.](https://my.home-assistant.io/badges/integration.svg)](https://my.home-assistant.io/redirect/integration/?domain=palinocam)

1. Click the badge above to add the Palinocam integration.
2. Alternatively, go to **Settings** → **Devices & Services** and click **+ Add Integration**.
3. Search for "Palinocam".
4. Choose your configuration method:
   - **Select from list**: Pick a station from the dropdown
   - **Use coordinates**: Click on the map to auto-select the nearest station
5. Select which pollen types you want to track
6. Done!

## Sensors

### Pollen Sensors

Each selected pollen type creates a sensor with:

- **State**: Level name (None, Low, Moderate, High, Very High)
- **Attributes**:
  - `grains_per_m3`: Raw pollen count
  - `numeric_state`: Level as number (0-4)
  - `level_name_es`: Spanish level name
  - `level_name_en`: English level name
  - `pollen_type_es`: Spanish pollen name
  - `pollen_type_en`: English pollen name
  - `allergy_weight`: Allergenicity weight
  - `thresholds`: Level thresholds for this pollen type

### Allergy Risk Sensor

Combined risk score based on all tracked pollens:

- **State**: Overall risk level (None to Very High)
- **Attributes**:
  - `numeric_state`: Risk level (0-4)
  - `top_contributors`: List of highest-level pollens
  - `breakdown`: Full list of all tracked pollens with levels

## Pollen Level Thresholds

Thresholds are based on Spanish aerobiology standards and vary by pollen type:

| Pollen Type | Low | Moderate | High | Very High |
|-------------|-----|----------|------|-----------|
| Gramíneas (Grasses) | 1-25 | 26-50 | 51-100 | >100 |
| Cupresáceas (Cypress) | 1-50 | 51-200 | 201-500 | >500 |
| Olivo (Olive) | 1-25 | 26-50 | 51-200 | >200 |
| Plátano (Plane Tree) | 1-50 | 51-100 | 101-300 | >300 |

## Data Source

All pollen data is provided by the **Red Palinocam** through the Madrid Open Data Portal:
- [datos.comunidad.madrid](https://datos.comunidad.madrid)
- License: Creative Commons Attribution (CC-BY)

## Troubleshooting

### No data for my station

The Palinocam network typically updates data **Monday through Friday**.

- **Weekends**: Data is usually not updated. The integration will show the last available data (from Friday) and mark it as "Stale" or "Recent".
- **Off-season**: In winter/summer months, updates may be less frequent.
- **Data Freshness**: Sensors include attributes like `data_freshness` (fresh/recent/stale) and `data_age_days` to help you understand how old the reading is.

### API Connection Issues

The integration fetches data from the Madrid Open Data Portal. If you experience connection issues, check:
1. Your internet connection
2. Whether the portal is accessible: https://datos.comunidad.madrid

## Contributing

Contributions are welcome! Please feel free to submit a Pull Request.

## License

This project is licensed under the MIT License - see the LICENSE file for details.

## Acknowledgments

- [Red Palinocam](https://www.comunidad.madrid/servicios/salud/polen) - Data provider
- [polleninformation](https://github.com/krissen/polleninformation) - Inspiration for this integration
