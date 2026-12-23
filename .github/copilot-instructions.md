# PlatserExport2HTML

## Development environment

- Operating system: Windows
- QGIS version: 3.44.15
- QGIS installation: OSGeo4W
- Python version: 3.12
- Editor: Visual Studio Code

## Project

This project contains PyQGIS scripts that export
geographical place information to HTML.

The scripts work with QGIS projects, vector layers,
attributes, map layouts and geographical coordinates.

## Coding guidelines

- Use APIs compatible with QGIS 3.44.
- Prefer standard PyQGIS functionality.
- Preserve existing functionality when making changes.
- Do not rename existing QGIS layers or attribute fields.
- Explain proposed changes before implementing them.
- Prefer complete, working Python examples.
- Include appropriate error handling.
- Do not modify files unless explicitly requested.

## Debugging

Scripts are executed inside QGIS.

VS Code connects to QGIS using debugpy
on localhost port 5678.

Do not assume scripts run in a standalone
Python environment.
