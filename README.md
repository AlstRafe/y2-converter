# y2-converter

YouTube のリンクから **高品質な MP3 / MP4** を出力するツールです。
y2mate などのコンバーターサイトと同じ「URL を貼る → 画質を選ぶ → ダウンロード」の流れの Web UI と、コマンドライン版があります。

エンジンは [yt-dlp](https://github.com/yt-dlp/yt-dlp)、変換・結合は [ffmpeg](https://ffmpeg.org/) です。

## 品質

| 形式 | 中身 |
| --- | --- |
| **MP3** | YouTube の最高音質の音声ストリームを取得し、ffmpeg (LAME) で **320kbps** (256 / 192 / 128 も選択可) にエンコード。タイトル・投稿者・チャプターなどのメタデータと、サムネイルをカバー画像として埋め込みます。 |
| **MP4** | 最高解像度の映像 (4K / 8K / 60fps / HDR も対象) と最高音質の音声を別々に取得し、ffmpeg で **再エンコードせずに** 1 つの .mp4 に結合。画質の劣化はありません。解像度の上限 (1080p など) も選べます。 |
| **MP4 互換性優先** | H.264 + AAC を優先。iPhone / QuickTime / 古いテレビでもそのまま再生できます。YouTube では H.264 が最大 1080p のため、それ以上が必要なら通常モードを使ってください (VP9 / AV1 になります)。 |

> メモ: YouTube 側の音声は元々 AAC 約128kbps / Opus 約160kbps です。320kbps の MP3 は元音源の情報を最大限に残すための設定で、元より音質が上がるわけではありません。

## 必要なもの

- Python 3.10 以上
- ffmpeg と ffprobe (`brew install ffmpeg` / `sudo apt install ffmpeg` / `winget install ffmpeg`)
- [deno](https://deno.com/) (yt-dlp が YouTube を扱うときに使う JavaScript ランタイム。`brew install deno` など)

## インストール

```bash
git clone https://github.com/AlstRafe/y2-converter
cd y2-converter
python -m venv .venv && source .venv/bin/activate   # Windows: .venv\Scripts\activate
pip install -e .
```

## Web UI

```bash
y2conv serve            # http://127.0.0.1:8000 を開く
```

1. YouTube の URL を貼り付ける (貼った瞬間に読み込みが始まります)
2. 「MP3」か「MP4」タブで画質を選んで「変換」
3. 完了したら「ダウンロード」

Docker でも動きます:

```bash
docker build -t y2-converter .
docker run -p 8000:8000 y2-converter
```

設定 (環境変数):

| 変数 | 既定値 | 内容 |
| --- | --- | --- |
| `Y2CONV_WORK_DIR` | `<tmp>/y2conv` | 変換ファイルの一時保存先 |
| `Y2CONV_FILE_TTL` | `3600` | 変換済みファイルを残す秒数 |
| `Y2CONV_WORKERS` | `2` | 同時に変換するジョブ数 |
| `Y2CONV_ANY_SITE` | (なし) | `1` にすると YouTube 以外の URL も受け付ける |

## コマンドライン

```bash
y2conv "https://www.youtube.com/watch?v=..."                 # MP3 320kbps
y2conv "https://youtu.be/..." -b 256                         # MP3 256kbps
y2conv "https://youtu.be/..." -f mp4                         # MP4 最高画質
y2conv "https://youtu.be/..." -f mp4 -r 1080 --compat        # MP4 1080p, H.264+AAC
y2conv "https://youtu.be/..." -f mp4 -o ~/Downloads
```

## API

| メソッド | パス | 内容 |
| --- | --- | --- |
| POST | `/api/info` | `{url}` → タイトル、サムネイル、長さ、選べる解像度 |
| POST | `/api/convert` | `{url, format: "mp3"\|"mp4", bitrate, max_height, compat}` → `{job_id}` |
| GET | `/api/jobs/{job_id}` | 進捗 (`downloading` / `converting` / `done` / `error`、% / 速度 / 残り時間) |
| GET | `/api/jobs/{job_id}/file` | 完成ファイル |

## テスト

```bash
pip install -e ".[dev]"
pytest
```

テストは ffmpeg で生成したサンプル動画をローカル HTTP で配信し、ダウンロード → MP3 320kbps 変換 / MP4 結合までを実際に通します (YouTube には接続しません)。

## 注意

YouTube の利用規約と著作権法を守って使ってください。自分の動画、許可を得た動画、私的利用の範囲での利用を想定しています。YouTube の仕様変更で動かなくなったときは `pip install -U "yt-dlp[default]"` で yt-dlp を更新してください。
