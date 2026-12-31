# Close CS2 between maps and give the player's settings back, for another chat that needs the game. PAUSE and HOLD must exist.
cd /f/cs2-data; export PYTHONIOENCODING=utf8 PYTHONPATH=code
until [ -f data/capture/ground_ancient.out ]; do sleep 2; done
echo "last map: $(tail -1 data/capture/ground_inferno.out)"; ls data/capture/PAUSE data/capture/HOLD > /dev/null || exit 1
python -c "import cs2; cs2.attach()('quit')"
for i in $(seq 1 60); do tasklist | grep -qi "cs2.exe" || break; sleep 1; done
tasklist | grep -qi "cs2.exe" && { echo "CS2 STILL OPEN"; exit 1; }
sleep 3; python - <<'P'
import cs2,os,glob,filecmp
cs2.restore(); D=os.path.dirname(cs2.VIDEO[0]); K=max(glob.glob(cs2.HOME+'player_cfg_restored_*'),key=lambda p:int(p.rsplit('_',1)[1]))
F=os.listdir(K); bad=[f for f in F if not filecmp.cmp(K+'/'+f,D+'/'+f,False)]; print(len(F),'settings files checked, different:',bad)
P
rm -f data/capture/session.json; echo "CS2 closed $(date +%X)"
