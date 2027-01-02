# The Android app

The site in a window of its own, for Android 13 and later. It shows the live site, and answers what the page asks for from the device where that is saved. What a browser does with `sw.js` and `offline.js` it does itself, so it can go on saving while it is closed, and clearing the browser does not take its maps. On a Galaxy Tab S6 Lite the map also turns a little more smoothly in it than in Chrome: 60 frames a second against 54.

- `Shell` is the window, and what the page can ask for (`window.cs2App`, used by `offline.js`). Only the site's own page opens in it; everything else goes to the browser.
- `Kept` is the storage. Files are named by their digest, so a new release costs only what it changed. `now` is the last release whose own files are all here, `next` a later one that still misses some. `sw.js` works the same way.
- `Keeper` fetches what is missing, eight files at once, over Wi-Fi only. `Work` runs it when somebody asked, with a notification. `Rest` runs it from Android's job scheduler: when Wi-Fi comes back, and twice a day.
- `Update` installs a later version, and only when somebody presses "Update the app". Nothing looks for one by itself.

The site is newer than any app, so what the page can ask for stays and does what it did.

## Building
It needs a JDK in `%USERPROFILE%\Android\jdk` and Google's SDK in `%USERPROFILE%\Android\sdk` (platform 36, build tools 36.0.0), and nothing else: no Gradle.

1. After a change, raise `version` in `made.json`.
2. `python android/build.py --send <path of wrangler.js>` builds it, signs it with the owner's key and puts it at `https://cs2-media.chrisj.uk/app/cs2-guide-<version>.apk`. A version that is there stays as it is.
3. Merge. The release then names that version in `build.txt`, which is where "Save offline" finds it. Send it first, or the site offers a file that is not there.

The key is in `Documents\CS2 Guide signing key`, outside the repository, and is made the first time. Keep a copy: without it no later version installs over this one.

To try a change, run `node offline.mjs`, serve the folder, link the port to the device with `adb reverse`, and build with `--try http://127.0.0.1:<port>`. That one has a key of its own, so remove it before installing the real one. Run `offline.mjs` again after each change to the page, because a file that differs from the list is not taken.
