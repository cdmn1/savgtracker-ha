# SAVG Tracker

SAVG Tracker is a Home Assistant app for cataloguing physical video games, consoles, arcade boards, peripherals and accessories.

## Installation

1. [Add the SAVG Tracker repository to Home Assistant](https://my.home-assistant.io/redirect/supervisor_add_addon_repository/?repository_url=https%3A%2F%2Fgithub.com%2Fcdmn1%2Fsavgtracker-ha), or open **Settings → Apps → Install app**.
2. If you used the link, confirm adding the repository. Otherwise, open the app-store menu, choose **Repositories**, and add `https://github.com/cdmn1/savgtracker-ha`.
3. Find **SAVG Tracker** in the repository and install it.
4. Start the app and choose **Open Web UI**.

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
