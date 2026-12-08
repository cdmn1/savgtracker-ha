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

The app also maps its dedicated Home Assistant app configuration folder to `/config` inside the container. On the Home Assistant host this is normally `/addon_configs/3c89692b_savgtracker/` for this repository installation. SAVG Tracker creates these folders there:

- `artwork/` — locally cached cover images
- `backups/` — compressed database backups
- `exports/` — reserved for future collection exports

The folder is app-specific; SAVG Tracker does not need access to your full Home Assistant configuration or other apps' folders.

Do not uninstall the app with the option to remove its data unless you have a separate backup.

## Settings

- **Timezone:** used for purchase/audit dates and timestamps. Defaults to `Europe/Lisbon`.
- **Automatic backup interval:** hours between scheduled backups; defaults to 24 (allowed 1–168).
- **Backup retention:** number of newest backups to keep; defaults to 10 (allowed 1–100).

## Access and security

The web interface is provided through Home Assistant Ingress. Home Assistant handles user authentication, so SAVG Tracker does not ask you to create a second login or expose a separate web port. The app only accepts web requests from the Home Assistant Supervisor ingress proxy (plus its local health check).

## Backups

Open **Backups** in the SAVG Tracker navigation to create a backup immediately, review backup history, download an archive or restore one. Backups are compressed PostgreSQL custom-format dumps inside `.tar.gz` archives. You can optionally include the artwork folder. Automatic backups use the configured interval and retention count. Before restoring, SAVG Tracker validates the archive and creates a separate safety backup of the current database. Backup downloads are provided through the app UI; the folders are not exposed as a public directory listing. Keep an additional copy outside the Home Assistant host for disaster recovery.
