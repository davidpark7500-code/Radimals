"""UI checks: sound comes back after the app was in the background (simulated iOS \"interrupted\" context, frozen clock,
dead context), the move list opens on the last move and wraps, party order (MOVE / HERE), menu safe-area padding.
Usage: python tools/uicheck.py [shots_dir]   (exit 1 on any failure)"""
from playwright.sync_api import sync_playwright
import os, sys, time
ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__))); OUT = sys.argv[1] if len(sys.argv) > 1 else None
URL = 'file://' + os.path.join(ROOT, 'www', 'index.html')
bad = []
def ok(name, cond, extra=''):
    print(('ok   ' if cond else 'FAIL ') + name, extra)
    if not cond: bad.append(name)
def boot(pg):
    pg.goto(URL); time.sleep(1)
    pg.keyboard.press('z'); time.sleep(0.4)
    for _ in range(20):
        if pg.evaluate('()=>!!menuState'): break
        pg.keyboard.press('z'); time.sleep(0.15)
    pg.evaluate('()=>menuState.a()'); time.sleep(0.3)
    for _ in range(60):
        if pg.evaluate("()=>mode==='map'&&!textOpen"): break
        pg.keyboard.press('z'); time.sleep(0.08)
with sync_playwright() as p:
    b = p.chromium.launch(args=['--disable-accelerated-2d-canvas', '--disable-gpu', '--autoplay-policy=no-user-gesture-required'])
    pg = b.new_page(viewport={'width': 393, 'height': 852}, device_scale_factor=2); errs = []; pg.on('pageerror', lambda e: errs.append(str(e)))
    boot(pg)
    # ---------- audio
    r = pg.evaluate("()=>({state:AC&&AC.state,track:curName})"); ok('audio running after boot', r['state'] == 'running', r)
    # (a) iOS-style: context reports "interrupted" on return, resume() works
    r = pg.evaluate("""async()=>{const ac=AC;let st='interrupted',calls=0;const real=ac.resume.bind(ac);
      Object.defineProperty(document,'hidden',{configurable:true,get:()=>true});document.dispatchEvent(new Event('visibilitychange'));
      Object.defineProperty(ac,'state',{configurable:true,get:()=>st});ac.resume=()=>{calls++;st='running';ac.onstatechange&&ac.onstatechange();return real();};
      await new Promise(r=>setTimeout(r,300));const gHidden=MASTER.gain.value;
      Object.defineProperty(document,'hidden',{configurable:true,get:()=>false});document.dispatchEvent(new Event('visibilitychange'));
      await new Promise(r=>setTimeout(r,700));return {calls,gHidden,g:MASTER.gain.value,same:ac===AC,track:curName};}""")
    ok('interrupted context is resumed on return', r['calls'] >= 1 and r['same'], r)
    ok('muted while hidden, volume back after', r['gHidden'] < 0.01 and r['g'] > 0.95, r)
    # (b) resume() refused at first, then a touch brings it back
    pg.reload(); boot(pg)
    r = pg.evaluate("""async()=>{const ac=AC;let st='interrupted',calls=0,allow=false;
      Object.defineProperty(ac,'state',{configurable:true,get:()=>st});ac.resume=()=>{calls++;if(!allow)return Promise.reject(new Error('no'));st='running';ac.onstatechange&&ac.onstatechange();return Promise.resolve();};
      document.dispatchEvent(new Event('touchend'));const c1=calls;allow=true;document.dispatchEvent(new Event('touchend'));
      return {c1,calls,st};}""")
    ok('any touch resumes a parked context', r['c1'] == 1 and r['st'] == 'running', r)
    # (c) context that never comes back -> rebuilt, music carries on
    pg.reload(); boot(pg)
    r = pg.evaluate("""async()=>{const ac=AC,before=curName;Object.defineProperty(ac,'state',{configurable:true,get:()=>'interrupted'});ac.resume=()=>Promise.reject(new Error('no'));
      window.dispatchEvent(new Event('pageshow'));await new Promise(r=>setTimeout(r,2600));
      const t0=AC.currentTime;await new Promise(r=>setTimeout(r,300));
      return {rebuilt:ac!==AC,state:AC.state,before,after:curName,adv:AC.currentTime>t0,osc:TRACKBUS?TRACKBUS._osc.length:-1,g:MASTER.gain.value};}""")
    ok('dead context is rebuilt and the same track plays', r['rebuilt'] and r['state'] == 'running' and r['before'] == r['after'] and r['adv'] and r['osc'] > 0, r)
    # (d) "running" but clock frozen -> rebuilt
    pg.reload(); boot(pg)
    r = pg.evaluate("""async()=>{const ac=AC;Object.defineProperty(ac,'currentTime',{configurable:true,get:()=>5});
      document.dispatchEvent(new Event('resume'));await new Promise(r=>setTimeout(r,2600));return {rebuilt:ac!==AC,state:AC.state,track:curName};}""")
    ok('frozen clock is detected and rebuilt', r['rebuilt'] and r['state'] == 'running', r)
    # (e) healthy context is left alone
    pg.reload(); boot(pg)
    r = pg.evaluate("""async()=>{const ac=AC;window.dispatchEvent(new Event('focus'));await new Promise(r=>setTimeout(r,2600));return {same:ac===AC,state:AC.state};}""")
    ok('healthy context is not rebuilt', r['same'] and r['state'] == 'running', r)
    sfxok = pg.evaluate("()=>{try{sfx('select');sfx('thud');cry('Dialupine');return true;}catch(e){return String(e);}}"); ok('sfx after return', sfxok is True, sfxok)

    # ---------- move menu
    pg.reload(); boot(pg)
    pg.evaluate("""()=>{SET.text='instant';SET.anim=false;G.flags.starter='Dialupine';const m=makeMon('Dialupine',30);m.moves=m.moves.slice(0,4);m.hp=m.st.hp=9999;G.party=[m];window.__m=m;
      const f=makeMon('Floppuss',2);f.hp=f.st.hp=99999;battle([f],{});}""")
    def wait_menu(kind):
        for _ in range(200):
            s = pg.evaluate("()=>({m:!!menuState,id:document.querySelector('#tbopts').dataset.menu,r:!!textResolve})")
            if s['m'] and s['id'] == kind: return True
            if s['r']: pg.evaluate("()=>advance()")
            time.sleep(0.05)
        return False
    sel = "()=>[...document.querySelectorAll('#tbopts button')].findIndex(b=>b.classList.contains('sel'))"
    nm = pg.evaluate("()=>__m.moves.length"); ok('test mon has 3+ moves', nm >= 3, nm)
    ok('main menu', wait_menu('')); pg.evaluate("()=>menuState.a()"); ok('move menu', wait_menu('moves'))
    ok('first time opens on move 1', pg.evaluate(sel) == 0)
    pg.evaluate("()=>menuState.move('up')"); ok('up from the top goes to the last move', pg.evaluate(sel) == nm - 1, pg.evaluate(sel))
    OUT and pg.screenshot(path=os.path.join(OUT, 'moves-wrap.png'))
    pg.evaluate("()=>menuState.move('down')"); ok('down from the bottom goes to the first', pg.evaluate(sel) == 0)
    pg.evaluate("()=>{menuState.move('up');menuState.a()}")
    ok('main menu again', wait_menu('')); pg.evaluate("()=>menuState.a()"); ok('move menu again', wait_menu('moves'))
    ok('opens on the move used last', pg.evaluate(sel) == nm - 1, pg.evaluate(sel))
    OUT and pg.screenshot(path=os.path.join(OUT, 'moves-remembered.png'))
    pg.evaluate("()=>{menuState.go(1);menuState.a()}"); wait_menu(''); pg.evaluate("()=>menuState.a()"); wait_menu('moves')
    ok('remembers a different move next turn', pg.evaluate(sel) == 1)

    # ---------- evolution leaves the Radimal where the battle had it (it used to stay mid-screen, over the HUD)
    pg.reload(); boot(pg)
    pg.evaluate("""()=>{SET.text='instant';SET.anim=false;G.flags.starter='Dialupine';const m=makeMon('Dialupine',15);m.exp=16**3-1;G.party=[m];window.__m=m;
      const f=makeMon('Milkwog',2);f.hp=1;window.__res=null;const rc=rewardsCheck;window.rewardsCheck=async()=>{window.__pos=[B.meX,B.meY,!!B.evo];await say('AFTER EVOLUTION');return rc();};battle([f],{}).then(r=>window.__res=r);}""")
    seenEvo = False; after = None
    for i in range(600):
        s = pg.evaluate("()=>({m:!!menuState,r:!!textResolve,t:tbText.textContent,evo:!!B.evo,x:B.meX,y:B.meY,name:__m.name,done:window.__res,id:document.querySelector('#tbopts').dataset.menu})")
        if s['done']: break
        if s['evo']: seenEvo = True
        if s['t'].startswith('AFTER EVOLUTION') and after is None:
            after = (s['x'], s['y']); time.sleep(0.2); OUT and pg.screenshot(path=os.path.join(OUT, 'after-evolution.png'))
        if s['m'] and s['id'] == 'moves': pg.evaluate("()=>{const i=__m.moves.findIndex(x=>MOVES[x][1]>0);menuState.go(Math.max(0,i));menuState.a()}")
        elif s['m']: pg.evaluate("()=>menuState.a()")
        elif s['r']: pg.evaluate("()=>advance()")
        time.sleep(0.04)
    ok('test battle ends in an evolution', seenEvo and pg.evaluate("()=>__m.name") == 'Modemauler', pg.evaluate("()=>[__m.name,__m.lv,window.__res]"))
    ok('after evolving, the Radimal is back in its battle spot', after is not None and after[0] == 6 and after[1] == 50, after)

    # ---------- party order + menu safe area
    pg.reload(); boot(pg)
    pg.add_style_tag(content=":root{--sat:59px}")
    pg.evaluate("""()=>{G.flags.starter='Dialupine';G.party=['Dialupine','Floppuss','Trollsprout','Snapviper'].map((n,i)=>makeMon(n,10+i));G.money=15;openMenu();}""")
    names = "()=>G.party.map(m=>m.name)"
    lab = "()=>[...document.querySelectorAll('#plist [data-ord]')].map(b=>b.textContent)"
    ok('every row has MOVE', pg.evaluate(lab) == ['MOVE'] * 4, pg.evaluate(lab))
    OUT and pg.screenshot(path=os.path.join(OUT, 'party-1.png'))
    pg.click("#plist [data-ord='3']"); ok('picked row says CANCEL, others HERE', pg.evaluate(lab) == ['HERE', 'HERE', 'HERE', 'CANCEL'], pg.evaluate(lab))
    OUT and pg.screenshot(path=os.path.join(OUT, 'party-2-picked.png'))
    pg.click("#plist [data-ord='1']"); ok('4th and 2nd trade places', pg.evaluate(names) == ['Dialupine', 'Snapviper', 'Trollsprout', 'Floppuss'], pg.evaluate(names))
    pg.click("#plist [data-ord='2']"); pg.click("#plist [data-ord='0']"); ok('3rd becomes lead', pg.evaluate(names) == ['Trollsprout', 'Snapviper', 'Dialupine', 'Floppuss'], pg.evaluate(names))
    pg.click("#plist [data-ord='1']"); pg.click("#plist [data-ord='1']"); ok('CANCEL changes nothing', pg.evaluate(names) == ['Trollsprout', 'Snapviper', 'Dialupine', 'Floppuss'] and pg.evaluate(lab) == ['MOVE'] * 4)
    pg.click("#plist [data-ord='1']"); pg.click('#tabB'); pg.click('#tabP'); ok('leaving the tab drops the pick', pg.evaluate(lab) == ['MOVE'] * 4)
    OUT and pg.screenshot(path=os.path.join(OUT, 'party-3-after.png'))
    pad = pg.evaluate("()=>getComputedStyle(document.querySelector('#menu')).paddingTop"); ok('menu top padding (no notch in this browser)', pad == '10px', pad)
    css = pg.evaluate("()=>[...document.styleSheets].flatMap(s=>[...s.cssRules]).find(r=>r.selectorText==='#menu').style.padding"); print('     #menu padding rule:', css)
    ok('menu padding uses the safe area', 'safe-area-inset-top' in css and 'safe-area-inset-bottom' in css)
    ok('no page errors', not errs, errs)
    b.close()
print('\nUICHECK', 'PASS' if not bad else 'FAIL ' + str(bad)); sys.exit(1 if bad else 0)
