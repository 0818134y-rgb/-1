# ブラウザ版のテスト
1. `npm i peer express` して `node peerserver.js`（127.0.0.1:9000）
2. `python3 pc/build.py` の出力 `pc/out/PartyGameWeb` を `python3 -m http.server 8091` で出す
3. `python3 sec_e2e.py`（セキュリティ）、`python3 regress.py`（全ゲームが進むか）
