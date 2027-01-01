"""Two to four isolated local Greatbow clients with optional loopback relays."""
import hashlib, os, re, struct, subprocess
from pathlib import Path
root = Path(os.environ["GREATBOW_LAB_ROOT"]).resolve()
candidate = os.environ.get("GREATBOW_RC_PROFILE")
game = Path(candidate).resolve() if candidate else root / "Greatbow"
work = root / "work/greatbow-hunt-01"
trial = os.environ.get("GREATBOW_PAIR_TRIAL", "network-review")
if not re.fullmatch(r"network-review(?:-[a-zA-Z0-9]+)*", trial):
    raise ValueError("Use network-review or network-review-<run> for the trial name")
study = work / trial
party_size = int(os.environ.get("GREATBOW_PARTY_SIZE", "2"))
guest_greatbow = os.environ.get('GREATBOW_GUEST_TRIAL') == '1'
hp_recovery = os.environ.get('GREATBOW_HP_RECOVERY') == '1'
trial_fps = os.environ.get('GREATBOW_PAIR_FPS', '30' if hp_recovery else '60')
if trial_fps not in ('30', '60'):
    raise ValueError("Use 30 or 60 FPS for the isolated pair")
if party_size not in (2, 3, 4):
    raise ValueError("Expected two to four hunters")
def sha(file):
    return hashlib.file_digest(file.open('rb'),'sha256').hexdigest()

def equip_clear_trial(v, b):
    """Fit the registered test hunter before the game validates gunner gear."""
    worn = struct.unpack_from('<7H', v, b+0x23b39)
    box = b+0x62ee
    if worn[1:] != (40, 41, 42, 43, 44, 48):
        raise ValueError('Expected registered test armor and talisman')
    weapon = v[box+36*worn[0]] & 31
    if weapon not in (7, 11, 17, 26):
        raise ValueError('Expected a mixed-party trial weapon')
    for part, index in enumerate(worn[1:6], 1):
        off = box+36*index
        if struct.unpack_from('<HH', v, off) != (160+part, 1066):
            raise ValueError('Expected the level 6 Neset trial set')
        # The wrong class silently loses all four body pieces on load.
        if weapon != 7:
            struct.pack_into('<H', v, off+2, 1067)
        struct.pack_into('<3H', v, off+6, 2672, 2672, 0)
    # Ten Mega Potions, Armorcharm and Armortalon. Preserve the ammo page.
    supplies = [(10, 10), (42, 1), (43, 1)]
    packed = sum((item+(qty<<12)) << (19*k) for k, (item, qty) in enumerate(supplies))
    v[b+0x27bf:b+0x27bf+57] = packed.to_bytes(57, 'little')

def launch(i, *, pivot_trial=False):
    assert 1 <= i <= party_size
    lane = work / f'field-finals/lane{i-1}'
    home = study / f'p{i}'
    home.mkdir(parents=True, exist_ok=True)
    assert home.resolve() == home and not (home/'test-pid.txt').exists()
    exe = lane/'mhgurecomp.exe'
    assert sha(exe)=='4870d49c44e13779618207fd67993d04ce104b30b813cea3758a57a1f6e00941'
    assert sha(lane/'mhgugame.dll')=='44ccf0dfea931f9e24eb76b77e6c44a88593ea157b84e2202488812c70b9bfef'
    assert sha(lane/'data/exefs/main')=='b3935415499549adaf4c0e89822831daa175cfd456a7990791c79be3997645ef'
    native = game/'mods/MHGU Definitive Edition/exefs/subsdk3'
    if candidate:
        assert sha(native)=='08740a8fc803454c0e41d748f5e4bc13dd5656bcdd36461c6189e01856f1a04d'
        assert sha(game/'engine_modules/GreatbowFeedback/GreatbowFeedback.dll')=='9807f226f438903165d7aafa92b5235166afa5a067271efb17a26ee593e51c2f'
        assert 'GREATBOW_TEST_MODULES' not in os.environ
    else:
        assert sha(native)=='f94bca3825a3678eb6a9c2af5b79212f1e474cc7f1fed2d6dbff9deab0fd03d2'
    save = home/'save/save_0'
    save.mkdir(parents=True)
    for name in ['system','system_backup']:
        # A repeatable combat start without the new guest's Guild registration.
        template = 1 if hp_recovery or os.environ.get('GREATBOW_REGISTERED_PARTY') == '1' else min(i,2)
        src = root/f'work/circular-party-0222/p{template}/save/save_0'/name
        v = bytearray(src.read_bytes())
        b = 36+struct.unpack_from('<I',v,52+4*v[43])[0]
        # Guests use independent copies of the test hunter. Identify them
        # by network slot, since their displayed hunter names can be identical.
        worn = b+0x23b39
        row = b+0x62ee+36*struct.unpack_from('<H',v,worn)[0]
        assert 0 < row < len(v)-36
        v[row:row+36]=bytes(36)
        mixed = os.environ.get('GREATBOW_MIXED_PARTY') == '1'
        # Nightwatch, Petrified Bow, Petrified Cannon and Petrified Blade.
        equipment = [(26,3),(17,1),(11,1),(7,1)] if mixed else [(26,3)]+[(26,5)]*3
        if hp_recovery:
            assert party_size == 2 and not mixed and not guest_greatbow
            equipment = [(26,37)] * 2  # Last Cataclysm on the two disposable hunters
        if guest_greatbow:
            assert mixed and party_size == 4
            equipment[0],equipment[1] = equipment[1],equipment[0]
        if pivot_trial:
            equipment[i-1] = (26,3)  # Nightwatch in both solo quests
        struct.pack_into('<HH',v,row,*equipment[i-1])
        v[b+0x23b4c]=0
        struct.pack_into('<4H',v,b+0x23a59,0,0,0,0)
        struct.pack_into('<I',v,b+0x27bf+57,208+(50<<12))
        if os.environ.get('GREATBOW_CLEAR_TRIAL') == '1':
            if not mixed or os.environ.get('GREATBOW_REGISTERED_PARTY') != '1':
                raise ValueError('Use the registered mixed party for a clear trial')
            equip_clear_trial(v, b)
        (save/name).write_bytes(v)
    ini = (lane/'test.ini').read_text(encoding='utf-8-sig')
    join_port = 39830+i if i>1 and os.environ.get('GREATBOW_LOCAL_RELAY')=='1' else 39731
    overrides = dict(Resolution='640x360',Server='Off',Join=f'127.0.0.1:{join_port}',Port=str(39730+i),
                     BonusContent='Off',SaveLocation=str(home/'save'),RichPresence='Off',
                     ShaderPrewarm='Off',FriendRequests='Off',RyuServe='Off',RoomServe='Off')
    if hp_recovery or 'GREATBOW_PAIR_FPS' in os.environ:
        overrides['FPS']=trial_fps
    for key,value in overrides.items():
        ini,n = re.subn('(?m)^'+key+r' =.*$',lambda _:key+' = '+value,ini)
        assert n==1,key
    (home/'pair.ini').write_text(ini)
    (home/'input.txt').write_text(f'fps {trial_fps}\n',encoding='ascii')
    env={k:v for k,v in os.environ.items() if not k.startswith('MHGU_')}
    options=dict(HOME=home,CONFIG=home/'pair.ini',CONTROL=home/'input.txt',SAVE_DIR=home/'save',
                 MODS_DIR=game/'mods',ENGINE_MODULES_DIR=Path(os.environ.get('GREATBOW_TEST_MODULES',game/'engine_modules')).resolve(),DATA_DIR=lane/'data',
                 LDN_SERVER='Off',LDN_JOIN=overrides['Join'],LDN_PORT=overrides['Port'],
                 QUICKHUNT='town',AUDIO_GAIN='0',PAD_PATH='__pairtest__',LOG_MOVES=1,
                 LOG_HITSYNC=1,LOG_SHOTPOS=1,LOG_PLHITS=1,LOG_HPSCALE=1,GREATBOW_TRACE=1)
    if pivot_trial:
        options.update(QUICKHUNT={1:'206', 2:'409'}[i], START_AREA='5', SUMMON_NOPIN='1', EMTRACE='1')
    env.update({'MHGU_'+k:str(v) for k,v in options.items()})
    info=subprocess.STARTUPINFO()
    info.dwFlags|=subprocess.STARTF_USESHOWWINDOW
    info.wShowWindow=0
    proc=subprocess.Popen([str(exe)],cwd=home,env=env,startupinfo=info,creationflags=subprocess.CREATE_NO_WINDOW)
    (home/'test-pid.txt').write_text(str(proc.pid))
    print(i,proc.pid,flush=True)
    return proc
if __name__=='__main__':
    from concurrent.futures import ThreadPoolExecutor
    with ThreadPoolExecutor(party_size) as pool:
        list(pool.map(launch,range(1,party_size+1)))
