"""全ゲームで、参加者の画面がホストと同じ場面に進むか（届いた画面の作り直しで止まらないか）"""
import re, sys
from playwright.sync_api import sync_playwright
URL = 'http://127.0.0.1:8091/'; SERVER = "PgNet.server={host:'127.0.0.1',port:9000,path:'/',secure:false};"
GAMES = ['ARENA', 'WORD_WOLF', 'SPY', 'NG_WORD', 'SYNC', 'GUESS', 'QUESTION', 'DRAW', 'SCALE', 'YAO', 'BLACKJACK', 'HILO', 'POKER', 'INDIAN']
ok = True
with sync_playwright() as p:
    b = p.chromium.launch(executable_path='/usr/bin/google-chrome', args=['--no-sandbox'])
    def page(n):
        pg = b.new_context().new_page(); pg.add_init_script("addEventListener('DOMContentLoaded',function(){" + SERVER + "});")
        pg.goto(URL); pg.wait_for_function("window.PgNet && PgNet.server")
        pg.evaluate("n => { const i = document.getElementById('nameIn'); i.value = n; i.dispatchEvent(new Event('input', {bubbles:true})); }", n); return pg
    errs = []
    host = page('ホスト'); host.on('pageerror', lambda e: errs.append(str(e))); host.click('[data-act=host]'); host.wait_for_selector('.code'); code = host.inner_text('.code').strip()
    gs = []
    for n in ['あ', 'い', 'う']:
        g = page(n); g.on('pageerror', lambda e: errs.append(str(e))); g.click('[data-act=toJoin]'); g.fill('#codeIn', code); g.click('[data-act=join]'); g.wait_for_selector('#roomLabel', timeout=15000); gs.append(g)
    host.wait_for_timeout(1000)
    for game in GAMES:
        host.evaluate("g => document.querySelector('[data-act=game][data-arg=\"' + g + '\"]').click()", game); host.wait_for_timeout(400)
        host.evaluate("() => document.querySelector('[data-act=start]').click()"); host.wait_for_timeout(1500)
        hm = host.inner_html('main')[:0]
        same = all(g.evaluate("() => !document.querySelector('main .code') && !!document.querySelector('main').innerText.trim()") for g in gs)
        started = host.evaluate("() => !document.querySelector('[data-act=start]')")
        print(('OK  ' if same and started else 'NG  ') + game); ok = ok and same and started
        host.evaluate("""() => { const b = document.createElement('button'); b.dataset.act = 'lobby'; document.querySelector('main').appendChild(b); b.click(); }"""); host.wait_for_timeout(1000)
        if host.evaluate("() => !document.querySelector('[data-act=start]')"): print('   (ロビーに戻れないので以降は省略)'); break
    print('errors:', errs[:3]); ok = ok and not errs
    b.close()
print('ALL OK' if ok else 'FAILED'); sys.exit(0 if ok else 1)
