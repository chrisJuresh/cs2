"""Turn check_spots.py results into spots.js: a teleport spot per lineup that the game accepts."""
import json, glob, sys
D = sys.argv[1] + '/data/'; o = {}
for f in sorted(glob.glob(D + 'live_de_*.json')):
    for i, r in json.load(open(f)).items():
        if r['use']: o[i] = r['use']
open(sys.argv[2], 'w', encoding='utf8', newline='\n').write('// Teleport spots checked in the game: x, y, z of the feet. Made by pipeline/make_spots.py.\nwindow.SPOTS = ' + json.dumps(o, separators=(',', ':')) + ';\n')
print(len(o), 'spots')
