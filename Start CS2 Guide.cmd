@echo off
rem Opens the site and lets its "Open in CS2" button work. Close the small helper window to stop.
start "CS2 Guide helper" /min powershell -NoProfile -ExecutionPolicy Bypass -File "%~dp0helper\cs2-guide.ps1"
