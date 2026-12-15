# Y2 Converter

YouTube のリンクから **高品質な MP3 / M4A / MP4** を作るツール。Web のページ（サイト一覧の `/y2`、または自分の PC で `y2conv serve`）とコマンドラインがある。エンジンは [yt-dlp](https://github.com/yt-dlp/yt-dlp)、変換・結合は [ffmpeg](https://ffmpeg.org/)。

自分の動画か、権利者が許可した動画だけに使うこと。YouTube の利用規約は許可のないダウンロードを認めていない（ページにも常に出している）。

## 品質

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

Web のページでは、どの形式でも「一部だけ切り出す」・大きさの目安・貼り付けボタンが使える。YouTube のアドレスの `www.youtube.com` を
`<このサイト>/y2` に書き換えると読み込んだ状態で開く（`/watch?v=`・`/shorts/`・`/live/`・`/embed/`・`/<動画 ID>`）。
ホーム画面に追加すると、Android の YouTube アプリの「共有」から開ける（`manifest.webmanifest` の `share_target`）。

YouTube の仕様が変わって動かなくなったら `pip install -U "yt-dlp[default,deno]"`。

## サイトとして（Home Page の VM）

[Home Page](https://github.com/AlstRafe/home-page) の `sites.toml` に `/y2` として載り、VM では別のプロセス（`deploy/systemd/homepage-y2.service`）で動く。VM の CPU は 1/8 なので、ほかのサイトを止めないように:

- 変換は 1 度に 1 件、プロセスごと優先度を下げる（Nice=19、CPUWeight。ffmpeg も同じ）
- 訪問者: 動画 20 分まで、MP4 は 1080p まで、1 ファイル 1 GB まで、1 人 1 件、情報の読み込みは 1 分に 6 回まで。持ち主（Home Page にサインインした端末）は無制限
- できたファイルは 30 分で消す（`instance/work`）。動画の情報は 10 分覚える

| 環境変数                 | 既定値            | 内容                                                          |
| ------------------------ | ----------------- | ------------------------------------------------------------- |
| `Y2CONV_VISITORS`        | `limited`         | `off` にすると変換は持ち主だけ（訪問者はページだけ見られる）  |
| `Y2CONV_WORK_DIR`        | `<tmp>/y2conv`    | 変換したファイルの置き場所（サイトとしては `instance/work`）  |
| `Y2CONV_FFMPEG`          | （PATH から探す） | ffmpeg と ffprobe のあるフォルダー                            |
| `Y2CONV_MODE`            | `guide`           | サイトとして（hosting.py）: `server` でこのサーバーが変換する |
| `Y2CONV_TOOLS`           | （なし）          | PC アプリ（Hangar）: ffmpeg と deno を初回に取ってくる場所    |
| `Y2CONV_WORKERS`         | `1`               | 同時に変換する数                                              |
| `Y2CONV_QUEUE`           | `4`               | 訪問者が待てる数                                              |
| `Y2CONV_FILE_TTL`        | `1800`            | ファイルを残す秒数                                            |
| `Y2CONV_VISITOR_SECONDS` | `1200`            | 訪問者が変換できる動画の長さ（秒）                            |
| `Y2CONV_VISITOR_HEIGHT`  | `1080`            | 訪問者の MP4 の高さの上限                                     |

画面は 4 言語（日本語・韓国語・英語（英国）・繁体字中国語、`lang` クッキーはほかのサイトと共通）、ダーク / ライトもほかのサイトと共通。訳は `y2conv/texts.py`。変更は `changes.json`（リリースノート、`/y2/changes`）に 1 行足す。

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
