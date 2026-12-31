# Y2 Converter

手元の動画・音声と YouTube のリンクから **MP3 / M4A / WAV / MP4** を作るツール。Web のページ（サイト一覧の `/y2`、または自分の PC で `y2conv serve`）とコマンドラインがある。

- **手元のファイル**（A 面）: ブラウザの中だけで変換する。ファイルはどこへも送らない。[Mediabunny](https://mediabunny.dev/) と WebCodecs、MP3 は LAME（WASM）。AAC を作れないブラウザ（Firefox と Linux）では FFmpeg の AAC（WASM）
- **YouTube のリンク**（B 面）: エンジンは [yt-dlp](https://github.com/yt-dlp/yt-dlp)、変換・結合は [ffmpeg](https://ffmpeg.org/)。公開のサイトではできず、PC アプリか自分の PC で行う

自分の動画か、権利者が許可した動画だけに使うこと。YouTube の利用規約は許可のないダウンロードを認めていない（ページにも常に出している）。

## 使いみち

ページでは形式の名前ではなく、何に使うかで選ぶ（`?use=` の値）。

| `use`   | 何のため                   | 中身                                                                            |
| ------- | -------------------------- | ------------------------------------------------------------------------------- |
| `mp3`   | スマホや車で聴く           | MP3 320〜128 kbps、曲名・アーティスト・ジャケット                               |
| `m4a`   | 音を変えずに残す           | 元の AAC をそのまま取り出す                                                     |
| `voice` | 講義や会話を小さく         | MP3 64 kbps モノラル                                                            |
| `ring`  | 着信音や合図に             | MP3 192 kbps、29 秒、音量をそろえてフェード                                     |
| `wav`   | 編集ソフトに渡す           | 16 bit（手元のファイルだけ）                                                    |
| `mp4`   | きれいなまま見る           | 映像も音声も作り直さない                                                        |
| `send`  | Discord やメールで送る     | 選んだ MB（10 / 20 / 25 / 50）に収まる H.264 + AAC の MP4（手元のファイルだけ） |
| `tv`    | 古いテレビや iPhone で見る | H.264 + AAC、1080p まで                                                         |

着信音が 29 秒なのは、iPhone（iOS 26 以降）が着信音にできるのが 30 秒未満の音だけだから。`send` は、もう収まっている H.264 なら作り直さず、そうでなければ長さから 1 秒に使えるビットを出して、まだきれいに見えるいちばん大きな映像を選ぶ（`local.js` の `fit`）。

手元のファイルは、`mp3`・`voice`・`wav` なら何本かをつなげて 1 本にできる（`local.js` の `join`）。

どれも波形を見ながら範囲を決められ、前後の無音切り、音量そろえ（-14 LUFS、頭打ちは -1 dB）、フェードを付けられる。A 面と B 面で同じ結果になるよう、B 面は `core.py` の `mono` / `level` / `fade` / `title` / `artist` で同じ指定を ffmpeg に渡す。

## YouTube からの品質

| 形式             | 中身                                                                                                                                                |
| ---------------- | --------------------------------------------------------------------------------------------------------------------------------------------------- |
| MP3              | YouTube の最高音質の音声を取り、ffmpeg（LAME）で 320 kbps（256 / 192 / 128 も可）に。題名・投稿者・チャプターとサムネイル（カバー画像）を埋め込む。 |
| M4A              | YouTube の音声（AAC）を再エンコードせずに取り出す。音質は元のまま、CPU もほとんど使わない。                                                         |
| MP4              | 最高解像度の映像（4K / 8K / 60 fps / HDR も）と最高音質の音声を、再エンコードせずに 1 つの .mp4 に。画質は落ちない。高さの上限も選べる。            |
| MP4 互換性を優先 | H.264 + AAC を選ぶ。iPhone / QuickTime / 古いテレビでもそのまま再生できる。YouTube の H.264 は 1080p まで。                                         |

YouTube の音声は元々 AAC 約 128 kbps / Opus 約 160 kbps。320 kbps は変換で失うものを最小にする設定で、元より良くなるわけではない。

## 自分の PC で動かす

必要なもの: Python 3.14 以上、ffmpeg と ffprobe（`winget install ffmpeg` / `brew install ffmpeg` / `sudo apt install ffmpeg`）。YouTube のスクリプトを解く deno は `requirements.txt` から入る。

```bash
git clone https://github.com/AlstRafe/y2-converter
cd y2-converter
python -m venv .venv && .venv\Scripts\activate   # macOS / Linux: source .venv/bin/activate
pip install -e .
y2conv serve                                      # http://127.0.0.1:8000 （開いた人が持ち主: 上限なし）
```

コマンドライン:

```bash
y2conv "https://www.youtube.com/watch?v=..."            # MP3 320 kbps
y2conv "https://youtu.be/..." -b 256                    # MP3 256 kbps
y2conv "https://youtu.be/..." -f mp4                    # MP4 最高画質
y2conv "https://youtu.be/..." -f mp4 -r 1080 --compat   # MP4 1080p、H.264 + AAC
y2conv "https://youtu.be/..." -f mp4 -o ~/Downloads
y2conv "https://youtu.be/..." -f m4a                    # 元の音声のまま
y2conv "https://youtu.be/..." --from 1:30 --to 2:45     # 一部だけ（どの形式でも）
```

`/y2/?side=file&use=voice` のように、面（`side` = `file` / `link`）と使いみちを選んだ状態で開ける。YouTube のアドレスの `www.youtube.com` を
`<このサイト>/y2` に書き換えると読み込んだ状態で開く（`/watch?v=`・`/shorts/`・`/live/`・`/embed/`・`/<動画 ID>`）。
ホーム画面に追加すると、Android の YouTube アプリの「共有」から開ける（`manifest.webmanifest` の `share_target`）。

YouTube の仕様が変わって動かなくなったら `pip install -U "yt-dlp[default,deno]"`。

## サイトとして（Home Page の VM）と PC アプリ

[Home Page](https://github.com/AlstRafe/home-page) の `sites.toml` に `/y2` として載る。YouTube は VM（データセンター）からの取得を bot として断るので、公開のサイトは YouTube を変換せず（手元のファイルはブラウザの中で変換する）、PC アプリ「Hangar」（Home Page の `homepage/desktop.py`）へ案内する（`hosting.py`、mode `guide`）。変換は Hangar の中（mode `pc`）か、自分で動かす `python -m y2conv web`（mode `server`）で、どちらも使うのは持ち主だけなので上限は無い。

- 変換は 1 度に 1 件、残りは順番待ち。できたファイルは 30 分で消す。動画の情報は 10 分覚える
- 変換はページを離れても続き、戻ると続きから出る（`GET /api/jobs/` が動いているものを答える）。「やめる」は `POST /api/jobs/<id>/stop`（取得も ffmpeg もすぐ終わる）
- Hangar は初めての変換で ffmpeg と deno を取ってくる（`y2conv/tools.py`、リリースの SHA-256 と照らす）

| 環境変数          | 既定値            | 内容                                                          |
| ----------------- | ----------------- | ------------------------------------------------------------- |
| `Y2CONV_MODE`     | `guide`           | サイトとして（hosting.py）: `server` でこのサーバーが変換する |
| `Y2CONV_WORK_DIR` | `<tmp>/y2conv`    | 変換したファイルの置き場所（サイトとしては `instance/work`）  |
| `Y2CONV_FFMPEG`   | （PATH から探す） | ffmpeg と ffprobe のあるフォルダー                            |
| `Y2CONV_TOOLS`    | （なし）          | PC アプリ（Hangar）: ffmpeg と deno を初回に取ってくる場所    |
| `Y2CONV_WORKERS`  | `1`               | 同時に変換する数                                              |
| `Y2CONV_FILE_TTL` | `1800`            | ファイルを残す秒数                                            |

画面は 4 言語（日本語・韓国語・英語（英国）・繁体字中国語、`lang` クッキーはほかのサイトと共通）、ダーク / ライトもほかのサイトと共通。訳は `y2conv/texts.py`。変更は `changes.json`（リリースノート、`/y2/changes`）に 1 行足す。

## ページの部品（`y2conv/static/js`）

| ファイル                        | 役目                                                                                       |
| ------------------------------- | ------------------------------------------------------------------------------------------ |
| `deck.js`                       | 画面の操作: 2 つの面、使いみち、変換の開始と結果。`y2.choice` などの保存                   |
| `local.js`                      | 手元のファイルを開く・波形と音量を測る・変換する・つなぐ・ZIP にする（`window.Local`）     |
| `tape.js`                       | 波形と範囲のつまみ（`window.Tape`）                                                        |
| `pc.js`                         | PC アプリだけの、保存したファイル・まとめて変換・見回り・設定                              |
| `vendor/`                       | Mediabunny、LAME、FFmpeg の AAC。`package.json` の版を上げたら `npm run vendor` で作り直す |
| `survey*.js` / `css/survey.css` | 診断。`survey.js` と `survey.css` は全サイト共通（元は home-page）                         |

## 書式とチェック

[Home Page の共通ルール](https://github.com/AlstRafe/home-page/blob/master/docs/CONVENTIONS.md) と同じ設定ファイル・ツール。

```bash
npm install                                     # 初回だけ（Prettier・ESLint・Playwright）
npm run format && npm run lint                  # JS・CSS・JSON・Markdown
uvx ruff@0.17.7 format . && uvx ruff@0.17.7 check .
uvx taplo@0.9.3 fmt
python -m unittest discover -s tests            # ffmpeg があれば実際に変換する（見本の動画、YouTube にはつながない）
python tests/ui/serve.py 5077 & node tests/ui/check.js   # 4 言語 × 360〜1440px × ライト/ダーク
```
