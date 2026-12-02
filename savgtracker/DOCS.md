# SAVG Tracker

SAVG Tracker is a Home Assistant app for cataloguing physical video games, consoles, arcade boards, peripherals and accessories.

## Installation

1. In Home Assistant, open **Settings → Apps** (or **Add-ons**, depending on your Home Assistant version).
2. Open the app-store menu and choose **Repositories**.
3. Add this repository:
   `https://github.com/cdmn1/savgtracker-ha`
4. Find **SAVG Tracker** in the repository and install it.
5. Start the app and choose **Open Web UI**.

The app is designed for AMD64 Home Assistant installations.

## Data storage

The PostgreSQL database and all collection records are stored in the app's persistent `/data` directory. Restarting or updating the app does not intentionally reset the database.

Do not uninstall the app with the option to remove its data unless you have a separate backup.

## Settings

- **Timezone:** used for purchase/audit dates and timestamps. Defaults to `Europe/Lisbon`.

## Access and security

The web interface is provided through Home Assistant Ingress. Home Assistant handles user authentication, so SAVG Tracker does not ask you to create a second login or expose a separate web port. The app only accepts web requests from the Home Assistant Supervisor ingress proxy (plus its local health check).

## Backups

A configurable Home Assistant backup destination and in-app backup/restore workflow are planned. Until that is available, use Home Assistant's own app backup facility and retain copies outside the HA host.
