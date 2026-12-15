"""Radimal pages: opening from PARTY and BINDER, gallery pictures, rename, share card, all 152 pages render,
and the catch flow (nickname prompt, NEW page). Usage: python tools/pages.py [shots_dir] [width]   (exit 1 on any failure)"""
from playwright.sync_api import sync_playwright
import os, sys, time
ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__))); OUT = sys.argv[1] if len(sys.argv) > 1 and sys.argv[1] != '-' else None; W = int(sys.argv[2]) if len(sys.argv) > 2 else 393
URL = 'file://' + os.path.join(ROOT, 'www', 'index.html')
bad = []
def ok(name, cond, extra=''):
    print(('ok   ' if cond else 'FAIL ') + name, extra if not cond else '')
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
    b = p.chromium.launch(args=['--disable-accelerated-2d-canvas', '--disable-gpu'])
    pg = b.new_page(viewport={'width': W, 'height': 852 if W > 330 else 693}, device_scale_factor=2); errs = []; pg.on('pageerror', lambda e: errs.append(str(e)))
    boot(pg)
    pg.evaluate("""()=>{SET.text='instant';G.flags.starter='Trollsprout';const a=makeMon('Trollsprout',12),b2=makeMon('Floppuss',11),c=makeMon('Snapviper',13);c.holo=true;G.holo={Snapviper:1};
      G.party=[a,b2,c];for(const n of ['Trollsprout','Floppuss','Snapviper','Dialupine','Milkwog'])G.seen[n]=1;for(const n of ['Trollsprout','Floppuss','Snapviper'])G.caught[n]=1;G.seen.Trolltree=1;openMenu();}""")
    def shot(name, full=False):
        OUT and pg.screenshot(path=os.path.join(OUT, f'{name}-{W}.png'), full_page=False)
    # party -> page
    pg.click('#plist .row canvas'); time.sleep(0.2)
    ok('party tap opens the page', pg.evaluate("()=>!!PAGE&&PAGE.n==='Trollsprout'&&!!PAGE.mon&&document.querySelector('#menu').classList.contains('page')"))
    ok('hero is an integer scale', pg.evaluate("()=>{const c=document.querySelector('.prof .hero canvas');return c.offsetWidth%c.width===0&&c.offsetWidth>=c.width*2;}"), pg.evaluate("()=>document.querySelector('.prof .hero canvas').offsetWidth"))
    ok('three gallery pictures', pg.evaluate("()=>[...document.querySelectorAll('.prof .shots button')].map(b=>b.dataset.shot).join()") == 'photo,family,holo')
    ok('nothing wider than the card', pg.evaluate("()=>{const d=document.querySelector('#plist');return d.scrollWidth<=d.clientWidth+1;}"))
    shot('page-1-photo')
    pg.click(".prof .shots [data-shot=family]"); time.sleep(0.1); shot('page-2-family')
    pg.click(".prof .shots [data-shot=holo]"); time.sleep(0.1); ok('holo locked note', pg.evaluate("()=>!!document.querySelector('.prof .cap')")); shot('page-3-holo-locked')
    pg.evaluate("()=>{document.querySelector('#plist').scrollTop=99999}"); time.sleep(0.1); shot('page-4-bottom')
    # rename
    pg.evaluate("()=>{document.querySelector('#plist').scrollTop=0}"); pg.click(".prof [data-act=rename]"); time.sleep(0.2); shot('name-entry')
    pg.keyboard.type('sir twig!!x#y'); 
    ok('typing a name does not drive the game', pg.evaluate("()=>mode==='menu'&&!!PAGE"))
    pg.click('#nameask [data-act=ok]'); time.sleep(0.2)
    ok('nickname cleaned and saved', pg.evaluate("()=>G.party[0].nick") == 'SIR TWIG!!', pg.evaluate("()=>G.party[0].nick"))
    ok('nickname survives a save round trip', pg.evaluate("()=>JSON.parse(JSON.stringify(G)).party[0].nick==='SIR TWIG!!'"))
    shot('page-5-renamed')
    pg.click(".prof [data-act=rename]"); time.sleep(0.1); pg.fill('#nameask input', ''); pg.keyboard.press('Enter'); time.sleep(0.1)
    ok('empty name clears the nickname', pg.evaluate("()=>G.party[0].nick===undefined&&!document.querySelector('#nameask')"))
    pg.click(".prof [data-act=rename]"); time.sleep(0.1); pg.fill('#nameask input', 'TWIGGY'); pg.click('#nameask [data-act=cancel]'); ok('cancel keeps things as they were', pg.evaluate("()=>G.party[0].nick===undefined"))
    pg.evaluate("()=>{G.party[0].nick='TWIGGY';renderMenu();}")
    # share
    pg.click(".prof [data-act=share]"); time.sleep(0.6)
    ok('share card shown', pg.evaluate("()=>{const i=document.querySelector('#sharebox img');return !!i&&i.naturalWidth===1080&&i.naturalHeight===1350;}"))
    shot('share-overlay')
    data = pg.evaluate("()=>document.querySelector('#sharebox img').src.split(',')[1]")
    import base64; OUT and open(os.path.join(OUT, f'share-card-{W}.png'), 'wb').write(base64.b64decode(data))
    pg.click('#sharebox [data-act=close]'); ok('share card closes', pg.evaluate("()=>!document.querySelector('#sharebox')"))
    # holo one
    pg.click(".prof .nav button:has-text('NEXT')"); pg.click(".prof .nav button:has-text('NEXT')"); time.sleep(0.1)
    ok('next walks the party', pg.evaluate("()=>PAGE.n==='Snapviper'&&PAGE.mon===G.party[2]"))
    pg.click(".prof .shots [data-shot=holo]"); time.sleep(0.1); ok('holo unlocked for a holo catch', pg.evaluate("()=>!document.querySelector('.prof .cap')")); shot('page-6-holo')
    pg.evaluate("()=>shareCard('Snapviper',G.party[2])"); time.sleep(0.5)
    OUT and open(os.path.join(OUT, f'share-card-holo-{W}.png'), 'wb').write(base64.b64decode(pg.evaluate("()=>document.querySelector('#sharebox img').src.split(',')[1]"))); pg.click('#sharebox [data-act=close]')
    # back to the list, then binder
    pg.keyboard.press('x'); time.sleep(0.1); ok('B goes back to the party list', pg.evaluate("()=>mode==='menu'&&!PAGE&&tab==='P'"))
    ok('party row shows the nickname', 'TWIGGY' in pg.evaluate("()=>document.querySelector('#plist .row .info').textContent"))
    pg.click('#tabD'); pg.click("#plist [data-mon=Dialupine]"); time.sleep(0.1)
    st=pg.evaluate("()=>({n:PAGE&&PAGE.n,mon:!!(PAGE&&PAGE.mon),lock:!!document.querySelector('.prof .lock'),share:!!document.querySelector('.prof [data-act=share]'),caught:!!G.caught.Dialupine})"); ok('binder tap opens a seen-only page', st['n']=='Dialupine' and not st['mon'] and st['lock'] and not st['share'], st)
    shot('page-7-seen-only')
    ok('unseen family member is not tappable', pg.evaluate("()=>document.querySelectorAll('#plist .evo .tap').length")==0)
    pg.keyboard.press('x'); pg.click("#plist [data-mon=Trollsprout]"); pg.click("#plist .evo .tap"); time.sleep(0.1); ok('family tap opens the seen relative', pg.evaluate("()=>PAGE.n")=='Trolltree')
    pg.keyboard.press('x'); pg.evaluate("()=>document.querySelector('#plist [data-mon=Bufferfly]').click()"); ok('unseen Radimal stays closed', pg.evaluate("()=>!PAGE"))
    pg.keyboard.press('x'); ok('B closes the menu', pg.evaluate("()=>mode==='map'"))
    # every species renders, bios complete
    r = pg.evaluate("""()=>{const out=[];for(const n of DEX.concat(['Glitchy'])){G.seen[n]=1;G.caught[n]=1;try{openProfile(n);for(const k of ['photo','family','holo']){PAGE.shot=k;renderMenu();}
      const d=document.querySelector('#plist');if(d.scrollWidth>d.clientWidth+1)out.push(n+' wide');if(!BIO[n])out.push(n+' no bio');drawShareCard(n,null);}catch(e){out.push(n+' '+e.message);}}closeMenu();return out;}""")
    ok('all 152 pages and cards render', not r, r[:6])
    # catch flow: nickname prompt and NEW page
    pg.evaluate("""()=>{delete G.caught.Milkwog;G.party=[makeMon('Trollsprout',30)];G.bag.gold=1;G.bag.slammer=20;window.__r=null;(async()=>{const w=makeMon('Milkwog',3);w.hp=1;const r=await battle([w]);window.__r=r;if(r!=='lose')newCatchCard();})();}""")
    seen_prompt = False; named = False
    for i in range(400):
        s = pg.evaluate("()=>({m:!!menuState,t:tbText.textContent,r:!!textResolve,ask:!!document.querySelector('#nameask'),done:window.__r,opts:[...document.querySelectorAll('#tbopts button')].map(b=>b.textContent)})")
        if s['done']: break
        if s['ask']:
            pg.fill('#nameask input', 'capn flat'); pg.click('#nameask [data-act=ok]'); named = True
        elif s['m'] and 'nickname' in s['t']:
            seen_prompt = s['opts'][:2] == ['NO', 'YES']; pg.evaluate("()=>{menuState.move('down');menuState.a()}")
        elif s['m'] and s['t'].startswith('What will'): pg.evaluate("()=>{menuState.go(1);menuState.a()}")
        elif s['m']:
            i2 = next((k for k, o in enumerate(s['opts']) if 'GOLD' in o.upper()), 0); pg.evaluate("(i)=>{menuState.go(i);menuState.a()}", i2)
        elif s['r']: pg.evaluate("()=>advance()")
        time.sleep(0.05)
    time.sleep(0.3)
    ok('catch asks for a nickname, NO first', seen_prompt and named, pg.evaluate("()=>window.__r"))
    ok('caught one carries the nickname', pg.evaluate("()=>G.party.concat(G.box).some(m=>m.name==='Milkwog'&&m.nick==='CAPN FLAT')"))
    ok('first catch opens its NEW page', pg.evaluate("()=>mode==='menu'&&!!PAGE&&PAGE.isNew&&PAGE.n==='Milkwog'&&!!document.querySelector('.prof .new')"))
    shot('page-8-new-catch')
    pg.keyboard.press('z'); ok('A returns to the game', pg.evaluate("()=>mode==='map'&&!PAGE"))
    ok('no page errors', not errs, errs)
    b.close()
print('\nPAGES', 'PASS' if not bad else 'FAIL ' + str(bad)); sys.exit(1 if bad else 0)
