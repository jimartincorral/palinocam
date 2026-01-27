# Changelog

All notable changes to this project will be documented in this file.

The format is based on [Keep a Changelog](https://keepachangelog.com/en/1.1.0/),
and this project adheres to [Semantic Versioning](https://semver.org/spec/v2.0.0.html).

## [1.2.1] - 2026-01-27

### Fixed
- **Update Button**: Now refreshes both measurement data AND prediction data when pressed. Previously only measurement data was being refreshed.

## [1.2.0] - 2026-01-26

### Added
- **Daily Prediction Sensors**: New sensors showing today's and tomorrow's pollen predictions based on daily prediction images from the Madrid Health Department. Predictions are updated every 4 hours and show levels (Low/Medium/High/Very High) for available pollen types.
- **Prediction attributes**: Tomorrow's prediction, prediction date, and fetch timestamps available as sensor attributes.
- **Improved logging**: Better debug logging for API responses and date parsing issues.
- **Data freshness tracking**: New `last_api_contact` attribute to track when the API was last successfully reached.

### Changed
- Manifest version bumped to 1.2.0
- Added Pillow as a dependency for image parsing

### Fixed
- **Options Flow Error**: Fixed 500 Internal Server Error when clicking the configure/cog icon. The options flow now works correctly with newer Home Assistant versions.
- **Prediction parsing**: Fixed async function declaration that prevented image parsing from working.

### Notes
- Prediction images are only available for 9 of the 11 stations (AYTM and LEGA excluded)
- Prediction pollen types vary by season (e.g., cypress in winter, grasses in spring)
- Sensors for unavailable prediction types will show "Unknown" until their season begins

## [1.1.0] - 2026-01-23

### Added
- **Update Button**: Added a new button entity to manually trigger a data update from the API.

### Fixed
- **Unavailable Sensors**: Fixed a crash caused by comparing timezone-aware timestamps (from the API) with timezone-naive timestamps (system time). Sensors now correctly handle timezone-aware dates.

## [1.0.1] - 2026-01-23

### Fixed
- Fixed `ValueError: Invalid datetime` by adding timezone information to API timestamps
- Added local icon support for Home Assistant UI

## [1.0.0] - 2026-01-23

### Added
- Initial release of the Palinocam integration
- Support for 11 monitoring stations across the Madrid region
- 27 pollen types tracked with type-specific thresholds
- Pollen level sensors (None, Low, Moderate, High, Very High)
- Combined Allergy Risk sensor with weighted calculation
- Last Update sensor for automation triggers
- Station selection via dropdown list or coordinates (auto-detect nearest)
- User-selectable pollen types to monitor
- Options flow to modify tracked pollen types after setup
- Stale data handling for weekends and off-season periods
- Data freshness attributes (fresh/recent/stale/very_stale)
- Spanish and English translations
- Integration logo/icon
- HACS compatibility with one-click install badges
- 8-hour update interval
