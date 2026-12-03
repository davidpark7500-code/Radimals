"""Rebuild promo/radimals-data.js from the game itself. Usage: python promo/build.py

Loads www/index.html in headless Chromium and pulls everything the promo shows:
  - all 151 Radimals (name, number, type, description, evolution, 48px sprite + holo sprite)
  - the soundtrack (SONGS) so the promo plays the game's own music
  - trainer portraits (Chad and the four Cap leaders)
  - real gameplay footage: Chad's ambush in Dial-Up Downs and the first rival battle,
    plus a holo encounter, recorded as de-duplicated frames of the handheld screen
Catchphrases come from promo/quotes.json (keyed by current names; the build fails on a name
the game no longer has). Fonts: art/radimals-pixel-font.ttf and promo/fonts/VT323-Regular.ttf.

Set PW_CHROME to a Chromium binary if Playwright's own browser is not installed.
"""
from playwright.sync_api import sync_playwright
import base64, hashlib, json, os, time

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
GAME = 'file://' + os.path.join(ROOT, 'www', 'index.html')
OUT = os.path.join(ROOT, 'promo', 'radimals-data.js')
QUOTES = os.path.join(ROOT, 'promo', 'quotes.json')


def b64(path):
    return base64.b64encode(open(os.path.join(ROOT, path), 'rb').read()).decode()


def state(pg):
    return pg.evaluate("()=>({mode:mode,m:!!menuState,t:textOpen,ty:typing,r:!!textResolve,busy:busy,"
                       "txt:document.querySelector('#tbtext').textContent})")


def drive(pg, limit=300):
    """Click through dialogue and menus until the player is free on the map."""
    for _ in range(limit):
        s = state(pg)
        if s['mode'] == 'map' and not s['t'] and not s['busy']:
            return
        if s['m']:
            pg.evaluate("()=>menuState.a()")
        elif s['ty'] or s['r']:
            pg.keyboard.press('z')
        time.sleep(0.08)
    raise RuntimeError('game did not reach the map: %r' % state(pg))


def new_game(browser):
    pg = browser.new_page(viewport={'width': 390, 'height': 844}, device_scale_factor=1)
    errors = []
    pg.on('pageerror', lambda e: errors.append(str(e)))
    pg.goto(GAME)
    time.sleep(1.5)
    pg._errors = errors
    return pg


def record(pg, seconds, act=None, hold=1.3, until=None):
    """Screenshot the handheld screen as fast as possible for `seconds`, pressing A once each
    message has been on screen for `hold` seconds. `act(pg, t)` can add input. Returns
    [(t, png_bytes, text)]."""
    t0 = time.time()
    frames = []
    ready = None
    while time.time() - t0 < seconds:
        t = time.time() - t0
        png = pg.locator('#bezel').screenshot()
        s = state(pg)
        frames.append((round(t, 3), png, s['txt']))
        if until and until(s):
            break
        if act:
            act(pg, t, s)
        waiting = s['m'] or (s['r'] and not s['ty'])
        if waiting:
            if ready is None:
                ready = t
            elif t - ready > (0.9 if s['m'] else hold):
                pg.evaluate("()=>menuState.a()") if s['m'] else pg.keyboard.press('z')
                ready = None
        else:
            ready = None
    return frames


def main():
    quotes = json.load(open(QUOTES))
    with sync_playwright() as p:
        browser = p.chromium.launch(executable_path=os.environ.get('PW_CHROME') or None)

        # ---- roster, songs, portraits ----
        pg = new_game(browser)
        roster = pg.evaluate("""()=>DEX.map(n=>{const s=SPECIES[n];
          return {n:s.n,name:n,type:s.type,desc:s.desc,rate:s.rate,evo:s.evo||null,
                  spr:MONSPR[n].toDataURL(),holo:HOLOSPR[n].toDataURL(),px:MONSPR[n].width}})""")
        songs = pg.evaluate("()=>JSON.parse(JSON.stringify(SONGS))")
        people = pg.evaluate("""()=>{const out={chad:{name:'CHAD',img:portrait(CAST.chad).toDataURL()}};
          for(const k in LEADERS){const L=LEADERS[k];out[k]={name:L.name,cap:L.pog,img:portrait(L.look).toDataURL()};}
          return out}""")
        chad_lines = pg.evaluate("()=>MAPS.home.npcs.find(n=>n.id==='chad1').before")
        title_png = pg.locator('#bezel').screenshot()
        pg.close()

        names = {r['name'] for r in roster}
        missing = sorted(set(quotes) - names)
        if missing:
            raise SystemExit('quotes.json names the game no longer has: %s' % ', '.join(missing))
        for r in roster:
            r['quote'] = quotes.get(r['name'], '')

        # ---- footage 1: Chad ambush + first rival battle (Dialupine vs Chad's Trollsprout) ----
        pg = new_game(browser)
        pg.keyboard.press('z'); time.sleep(0.4)
        pg.evaluate("()=>{menuState&&menuState.a();}")
        drive(pg)
        pg.evaluate("""()=>{const m=makeMon('Dialupine',6);m.moves=['Lava Pocket','Noogie'];
          G.party=[m];G.flags.starter='Floppuss';G.map='home';G.x=4;G.y=8;G.dir='up';}""")
        time.sleep(0.5)
        holding = {'down': False}

        def walk(pg, t, s):
            if 0.6 < t < 2.4 and not holding['down']:
                pg.keyboard.down('ArrowUp'); holding['down'] = True
            if holding['down'] is True and (t >= 2.4 or s['t']):
                pg.keyboard.up('ArrowUp'); holding['down'] = None
        chad = record(pg, 32, walk, until=lambda s: 'Booyah' in s['txt'] and not s['ty'])
        end = chad[-1][0]
        chad += [(round(end + t + 0.08, 3), png, txt) for t, png, txt in record(pg, 1.6)]
        errors = pg._errors
        pg.close()

        # ---- footage 2: a holographic wild encounter ----
        pg = new_game(browser)
        pg.keyboard.press('z'); time.sleep(0.4)
        pg.evaluate("()=>{menuState&&menuState.a();}")
        drive(pg)
        pg.evaluate("""()=>{G.party=[makeMon('Floppuss',9)];G.flags.starter='Floppuss';
          const w=makeMon('Pagerpup',7);w.holo=true;battle([w]);}""")
        holo = record(pg, 8, hold=1.8, until=lambda s: s['txt'].startswith('Go,') and not s['ty'])
        errors += pg._errors
        pg.close()
        browser.close()
    if errors:
        raise SystemExit('page errors: %s' % errors)

    # de-duplicate frames across clips
    frames, index = [], {}

    def pack(clip):
        seq = []
        for t, png, txt in clip:
            h = hashlib.md5(png).hexdigest()
            if h not in index:
                index[h] = len(frames)
                frames.append('data:image/png;base64,' + base64.b64encode(png).decode())
            if not seq or seq[-1][1] != index[h]:
                seq.append([t, index[h]])
        return {'dur': clip[-1][0], 'seq': seq, 'text': [[t, txt] for t, _, txt in clip]}

    footage = {'title': len(frames), 'clips': {}}
    frames.append('data:image/png;base64,' + base64.b64encode(title_png).decode())
    footage['clips']['chad'] = pack(chad)
    footage['clips']['holo'] = pack(holo)
    footage['frames'] = frames

    js = ["// Generated by promo/build.py from www/index.html. Do not edit by hand.",
          "// VT323 by Peter Hull, SIL Open Font License 1.1 (promo/fonts/VT323-OFL.txt).",
          "window.VT323_FONT=" + json.dumps(b64('promo/fonts/VT323-Regular.ttf')) + ";",
          "window.RADPIX_FONT=" + json.dumps(b64('art/radimals-pixel-font.ttf')) + ";",
          "window.RADIMALS=" + json.dumps(roster, separators=(',', ':'), ensure_ascii=False) + ";",
          "window.SONGS=" + json.dumps(songs, separators=(',', ':')) + ";",
          "window.PEOPLE=" + json.dumps(people, separators=(',', ':')) + ";",
          "window.CHAD_LINES=" + json.dumps(chad_lines, ensure_ascii=False) + ";",
          "window.FOOTAGE=" + json.dumps(footage, separators=(',', ':'), ensure_ascii=False) + ";", ""]
    open(OUT, 'w').write('\n'.join(js))
    print('wrote %s: %d Radimals, %d songs, %d footage frames (chad %.1fs, holo %.1fs), %.1f MB' % (
        os.path.relpath(OUT, ROOT), len(roster), len(songs), len(frames),
        footage['clips']['chad']['dur'], footage['clips']['holo']['dur'], os.path.getsize(OUT) / 1e6))


if __name__ == '__main__':
    main()
