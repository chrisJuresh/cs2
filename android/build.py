"""Builds the Android app, with a JDK and Google's own tools and nothing else. See `android/README.md`.

    python android/build.py                                        the app, signed with the owner's key
    python android/build.py --send                                 and puts it where the site offers it from
    python android/build.py --try http://127.0.0.1:4390            one to try, against a site on this PC

Devices take it as an update of the one they have, as long as the key is the same. That is made the first time,
in KEY below, and is never in here. After a change raise `version` in made.json: a version that was sent stays as it is.
"""
import argparse, json, re, secrets, shutil, subprocess, sys, tempfile, urllib.error, urllib.request, zipfile
from pathlib import Path

HERE = Path(__file__).resolve().parent
ROOT = HERE.parent
TOOLS = Path.home() / 'Android'  # the JDK as `jdk` and Google's SDK as `sdk`
KEY = Path.home() / 'Documents/CS2 Guide signing key'
OUT = ROOT / 'android/out'
ORIGIN, MEDIA = 'https://cs2.chrisj.uk', 'https://cs2-media.chrisj.uk/'
MIN_SDK, SDK, BUILD_TOOLS = 33, 36, '36.0.0'
ALIAS = 'cs2guide'


def run(*command):
    done = subprocess.run([str(part) for part in command], capture_output=True, text=True, errors='replace')
    if done.returncode: sys.exit(f'{Path(str(command[0])).name} failed\n{done.stdout}{done.stderr}')
    return done.stdout


def signing_key(folder):
    """The key and the file with its password, made if there is neither."""
    key, password = folder / 'key.p12', folder / 'password'
    if key.exists() and password.exists(): return key, password
    if key.exists() or password.exists(): sys.exit(f'{folder} has only one of {key.name} and {password.name}, and both are needed')
    folder.mkdir(parents=True, exist_ok=True)
    password.write_text(secrets.token_urlsafe(32), 'ascii')
    run(TOOLS / 'jdk/bin/keytool', '-genkeypair', '-keystore', key, '-storetype', 'PKCS12', '-storepass:file', password,
        '-alias', ALIAS, '-dname', 'CN=CS2 Guide', '-keyalg', 'RSA', '-keysize', 4096, '-validity', 36500)
    print(f'Made the signing key in {folder}. Keep a copy of both files: without them no later version\n'
          'installs over this one, and the app has to be removed first.')
    return key, password


def build(out, key, password, origin, media, version, debug, work):
    tools, platform = TOOLS / 'sdk/build-tools' / BUILD_TOOLS, TOOLS / f'sdk/platforms/android-{SDK}/android.jar'
    manifest = (HERE / 'AndroidManifest.xml').read_text('utf8')
    shutil.copytree(HERE / 'res', work / 'res')
    # A plain picture, and not an adaptive icon: a launcher fills what one of those leaves empty, and this one is see-through.
    (work / 'res/mipmap-xxxhdpi').mkdir()
    shutil.copy(ROOT / 'icons/512.png', work / 'res/mipmap-xxxhdpi/icon.png')
    if debug: manifest = manifest.replace(
        '<application', '<application android:debuggable="true" android:usesCleartextTraffic="true"')
    (work / 'AndroidManifest.xml').write_text(manifest, 'utf8')
    run(tools / 'aapt2', 'compile', '--dir', work / 'res', '-o', work / 'res.zip')
    run(tools / 'aapt2', 'link', '-I', platform, '--manifest', work / 'AndroidManifest.xml', '--java', work / 'java',
        '--min-sdk-version', MIN_SDK, '--target-sdk-version', SDK, '--version-code', version, '--version-name', version,
        '-o', work / 'bare.apk', work / 'res.zip')
    (work / 'java/uk/chrisj/cs2guide/Built.java').write_text(
        'package uk.chrisj.cs2guide;\n\nfinal class Built {\n'
        f'    static final String ORIGIN = "{origin}";\n    static final String MEDIA = "{media}";\n'
        f'    static final boolean DEBUG = {str(debug).lower()};\n    static final int VERSION = {version};\n}}\n', 'utf8')
    sources = [*(HERE / 'src').rglob('*.java'), *(work / 'java').rglob('*.java')]
    run(TOOLS / 'jdk/bin/javac', '-encoding', 'utf8', '-Xlint:all,-serial', '-Werror', '--release', 17,
        '-classpath', platform, '-d', work / 'classes', *sources)
    run(TOOLS / 'jdk/bin/java', '-cp', tools / 'lib/d8.jar', 'com.android.tools.r8.D8', '--release',
        '--min-api', MIN_SDK, '--lib', platform, '--output', work, *(work / 'classes').rglob('*.class'))
    with zipfile.ZipFile(work / 'bare.apk', 'a', zipfile.ZIP_DEFLATED) as apk: apk.write(work / 'classes.dex', 'classes.dex')
    run(tools / 'zipalign', '-f', 4, work / 'bare.apk', work / 'aligned.apk')
    run(TOOLS / 'jdk/bin/java', '-jar', tools / 'lib/apksigner.jar', 'sign', '--ks', key, '--ks-key-alias', ALIAS,
        '--ks-pass', f'file:{password}', '--v4-signing-enabled', 'false', '--out', work / 'signed.apk', work / 'aligned.apk')
    shutil.copyfile(work / 'signed.apk', out)


def send(apk, version, wrangler):
    """A version that devices may have already stays as it is."""
    name = f'app/cs2-guide-{version}.apk'
    try:
        urllib.request.urlopen(urllib.request.Request(MEDIA + name, method='HEAD', headers={'User-Agent': 'Mozilla/5.0'}), timeout=30)
        sys.exit(f'{name} is there already: raise `version` in made.json')
    except urllib.error.HTTPError as no:
        if no.code != 404: raise
    print(run('node', wrangler, 'r2', 'object', 'put', f'cs2-media/{name}', '--remote', '--file', apk,
              '--content-type', 'application/vnd.android.package-archive', '--content-disposition', 'attachment; filename="CS2 Guide.apk"',
              '--cache-control', 'public, max-age=31536000, immutable')[-200:])


def main():
    parser = argparse.ArgumentParser(description='Builds the Android app; see android/README.md.')
    parser.add_argument('--try', dest='origin', help='http://127.0.0.1:port of a site to try it on')
    parser.add_argument('--media', default=MEDIA, help='with --try, where the pictures are')
    parser.add_argument('--version', type=int, help='with --try, to have one that is later than another')
    parser.add_argument('--send', metavar='WRANGLER', help="put it on the picture host, with the path of Cloudflare's wrangler.js")
    args = parser.parse_args()
    if args.origin and (args.send or not re.fullmatch(r'https?://[a-z0-9.-]+(:\d+)?', args.origin)): parser.error('--try is http:// and a name, and is never sent')
    version = args.origin and args.version or json.loads((HERE / 'made.json').read_text('utf8'))['version']
    OUT.mkdir(exist_ok=True)
    out = OUT / ('cs2-guide-try.apk' if args.origin else f'cs2-guide-{version}.apk')
    key, password = signing_key(OUT / 'try-key' if args.origin else KEY)  # nobody's device gets one of those to try
    with tempfile.TemporaryDirectory() as work: build(out, key, password, args.origin or ORIGIN, args.media if args.origin else MEDIA, version, bool(args.origin), Path(work))
    print(out)
    if args.send: send(out, version, args.send)


if __name__ == '__main__': main()
