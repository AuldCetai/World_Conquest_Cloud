# Project Sengoku

The Japan-focused development project for World Conquest, including the Korea and Ryukyu regional extensions.

**Git branch:** `Not-main` (the Japan branch). Use **Project Sengoku** as the local checkout directory name.

- Start the application with [Play_Project_Sengoku.cmd](Play_Project_Sengoku.cmd).
- Open [Project Sengoku.code-workspace](Project%20Sengoku.code-workspace) in VS Code. It selects the maintained Godot application and labels editor tabs with their full paths.
- The application source and assets are in [World_Conquest_Godot](World_Conquest_Godot/).
- Read the [application README](World_Conquest_Godot/README.txt) for setup and the current implementation, and [REGIONS.md](World_Conquest_Godot/REGIONS.md) for the regional extensions.

The separate **Office Universalis** multi-map baseline is on [`v251-regional-baseline`](https://github.com/AuldCetai/World_Conquest_Cloud/tree/v251-regional-baseline). Keep the projects in separate checkout directories.

These names identify the development projects. Existing campaign IDs, Godot resource paths, save formats and saved-game locations are retained. Historical `PreJapan` copies are archives, not this working project.

Git LFS assets are required. The Windows launcher prepares new or changed assets before starting. Exclude `Legacy/`, old release ZIPs and generated caches from uploads.
