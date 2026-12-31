@echo off
rem Opens the site and lets its "Open in CS2" button work. Close the small helper window to stop.
start "Opening Book helper" /min powershell -NoProfile -ExecutionPolicy Bypass -File "%~dp0helper\opening-book.ps1"
