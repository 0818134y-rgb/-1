"""わちゃパ（ウェブ版）のセキュリティ対策の確認。ローカルの PeerJS サーバー(:9000)と http.server(:8091) を使う"""
import re, sys, time
from playwright.sync_api import sync_playwright

URL = 'http://127.0.0.1:8091/'
SERVER = "PgNet.server={host:'127.0.0.1',port:9000,path:'/',secure:false};"
ok = True
def check(cond, label):
    global ok
    print(('OK  ' if cond else 'NG  ') + label); ok = ok and cond

with sync_playwright() as p:
    b = p.chromium.launch(executable_path='/usr/bin/google-chrome', args=['--no-sandbox'])
    def page():
        pg = b.new_context().new_page()
        pg.add_init_script("window.__xss=0;addEventListener('DOMContentLoaded',function(){" + SERVER + "});")
        pg.goto(URL); pg.wait_for_function("window.PgNet && PgNet.server")
        return pg
    def name(pg, n):
        pg.evaluate("n => { const i = document.getElementById('nameIn'); i.value = n; i.dispatchEvent(new Event('input', {bubbles:true})); }", n)

    # --- 1. ふつうに遊べる（ホスト＋2人）。見えない文字は名前から消える ---
    host = page(); name(host, 'ホスト'); host.click('[data-act=host]')
    host.wait_for_selector('.code'); code = host.inner_text('.code').strip()
    check(re.fullmatch(r'\d{6}', code) is not None, f'部屋ができる（{code}）')
    guests = []
    for n in ['‮スパイ', 'ホスト​']:
        g = page(); name(g, n); g.click('[data-act=toJoin]'); g.fill('#codeIn', code); g.click('[data-act=join]')
        g.wait_for_selector('#roomLabel', timeout=15000); guests.append(g)
    host.wait_for_timeout(1500)
    txt = host.inner_text('main')
    check('スパイ' in txt and '‮' not in txt, '向きを変える文字は名前から消える')
    check('ホスト2' in txt and '​' not in txt, '見えない文字で同じ名前のふりはできない（ホスト2になる）')

    # --- 2. 送りすぎ・大きすぎる送信（細工した参加者） ---
    bad = page()
    res = bad.evaluate("""code => new Promise(res => {
      const peer = new Peer(undefined, PgNet.server);
      peer.on('open', () => {
        const c = peer.connect('zpg9-' + code, { reliable: true, metadata: { name: 'あらし\\u200B', proto: 9, did: 'x' } });
        let closed = false; c.on('close', () => { closed = true; });
        c.on('open', () => {
          setTimeout(() => {
            c.send('x'.repeat(200000));                                        // 大きすぎる
            for (let i = 0; i < 3000; i++) c.send('{"t":"kick","target":"host"}'); // 送りすぎ
            setTimeout(() => res({ closed: closed || !c.open }), 6000);
          }, 1500);
        });
      });
    })""", code)
    check(res['closed'], '送りすぎた接続はホストに切られる')
    host.wait_for_timeout(800)
    check('あらし' not in host.inner_text('main'), '切られた人は部屋から消える')
    check(len(guests[0].query_selector_all('#roomLabel')) == 1, 'ほかの参加者はそのまま遊べる')
    t0 = time.time(); host.evaluate('1+1'); check(time.time() - t0 < 1, 'ホストの画面は固まっていない')

    # --- 3. 細工したホスト：数のはずの所に HTML を入れた画面を送っても、参加者の画面には出ない ---
    fake = page()
    fake.evaluate("""() => new Promise(res => {
      const peer = new Peer('zpg9-999999', PgNet.server);
      peer.on('open', res);
      peer.on('connection', c => c.on('open', () => {
        const v = JSON.parse(window.__view);
        v.screen.players = undefined;
        const evil = JSON.stringify(v).replace(/"version":\\d+/, '"arenaTurnSec":"<img src=x onerror=window.__xss=1>"');
        c.send(JSON.stringify({ t: 'view', view: JSON.parse(evil) }));
      }));
    })""" if False else "() => 0")
    # ホストが送ったふつうの画面を土台に、数の所を HTML に書きかえて送る
    view = host.evaluate("""() => new Promise(res => {
      const peer = new Peer(undefined, PgNet.server);
      peer.on('open', () => { const c = peer.connect('zpg9-' + document.querySelector('.code').innerText.trim(), { reliable: true, metadata: { name: 'みる', proto: 9, did: 'y' } });
        c.on('data', d => { if (String(d).indexOf('"t":"view"') >= 0) { res(String(d)); c.close(); } }); });
    })""")
    evil = re.sub(r'"arenaTurnSec":\d+', '"arenaTurnSec":"<img src=x onerror=window.__xss=1>"', view)
    check(evil != view, '細工した画面を用意できた')
    fake.evaluate("""evil => new Promise(res => {
      const peer = new Peer('zpg9-999999', PgNet.server);
      peer.on('open', () => res());
      peer.on('connection', c => c.on('open', () => setTimeout(() => c.send(evil), 300)));
    })""", evil)
    victim = page(); name(victim, 'ひがい'); victim.click('[data-act=toJoin]'); victim.fill('#codeIn', '999999'); victim.click('[data-act=join]')
    victim.wait_for_timeout(4000)
    check(victim.evaluate('window.__xss') == 0, '細工したホストの HTML は動かない')
    check('<img' not in victim.inner_html('main') or 'onerror' not in victim.inner_html('main'), '細工した HTML は画面に入らない')

    nv = victim.evaluate('''v => { const G = (window['PartyGame:shared'] || window.partygame).com.zen.partygame.game;
        const ok = JSON.parse(v).view, bad = JSON.parse(%s).view;
        return [G.normalizeView(JSON.stringify(ok)) !== '', G.normalizeView(JSON.stringify(bad))]; }''' % repr(evil), view)
    check(nv[0] and nv[1] == '', 'ふつうの画面は通し、形の違う画面（数の所に文字）は捨てる')

    # --- 4. 他のサイトに埋め込まれたときは広告を出さない ---
    emb = b.new_context().new_page()
    emb.set_content('<iframe id=f src="http://localhost:8091/howto.html" width=800 height=600></iframe>')
    emb.wait_for_timeout(2500)
    fr = emb.frame_locator('#f')
    inner = emb.frames[1].content()
    check('admax-ads' not in inner.split('<div id="pgad">')[1][:200] if '<div id="pgad">' in inner else False, '埋め込まれた読みもののページに広告を出さない')
    direct = b.new_context().new_page(); direct.goto(URL + 'howto.html'); direct.wait_for_timeout(1000)
    check(direct.evaluate("!!document.querySelector('#pgad .admax-ads')"), 'ふつうに開けば広告枠は出る')
    emb2 = b.new_context().new_page()
    emb2.set_content('<iframe id=f src="http://localhost:8091/" width=800 height=600></iframe>'); emb2.wait_for_timeout(2500)
    check(emb2.frames[1].evaluate("!document.querySelector('#banner .admax-ads')"), '埋め込まれたゲーム画面にも広告を出さない')
    csp = direct.evaluate("document.querySelector('meta[http-equiv=Content-Security-Policy]').content")
    check("object-src 'none'" in csp, 'CSP が入っている')
    b.close()
print('ALL OK' if ok else 'FAILED'); sys.exit(0 if ok else 1)
