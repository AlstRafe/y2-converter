"""全サイトの検索（Home Page の Ctrl+K と /search）への答え: 使いみち、ファイルにできること、困ったとき。

このサイトの検索の欄は YouTube のリンクしか受け取らない（sites.toml の ``takes_only``）ので、「着信音」「音量」「カット」の
ような言葉には、ここがページを答える。どの言語の言葉でも当たり、出すのは訪問者の言語。

形は VAL Tracker の valtracker/find.py と同じ: ``find(words, lang)`` -> ``[(題名, サイト内のアドレス, ひとこと), …]``。"""

from __future__ import annotations

import re
import unicodedata
from functools import cache

from y2conv import i18n

#: 手元のファイルの面を、使いみち（とその下の印）を選んだ状態で開くアドレス（deck.js の remember と marked）。
FILE = "/?side=file&use="

#: 題名、アドレス、ひとこと（前に付ける形式と、文）、ほかの言い方（画面には出ない。4 言語の、打ちそうな言葉）。
ROWS = (
    (
        "スマホや車で聴く",
        FILE + "mp3",
        ("MP3", "曲名とジャケット付き"),
        "音楽 曲 320kbps 変換 動画から音声 music song audio convert 음악 노래 변환 音樂 歌曲 轉檔",
    ),
    (
        "音を変えずに残す",
        FILE + "m4a",
        ("M4A", "元の AAC のまま取り出す"),
        "抽出 音だけ 無劣化 extract lossless 추출 무손실 擷取 無損",
    ),
    (
        "講義や会話を小さく",
        FILE + "voice",
        ("", "64 kbps モノラル、1 時間で約 27 MB"),
        "録音 ボイスメモ 会議 授業 ポッドキャスト 軽く 圧縮 recording meeting lecture podcast voice compress "
        "녹음 회의 수업 팟캐스트 압축 錄音 會議 上課 壓縮",
    ),
    (
        "着信音や合図に",
        FILE + "ring",
        ("", "29 秒まで、音量をそろえてフェード"),
        "アラーム 通知音 目覚まし ringtone alarm notification 벨소리 알람 알림음 鈴聲 鬧鐘 提示音",
    ),
    (
        "編集ソフトに渡す",
        FILE + "wav",
        ("WAV", "圧縮なし、16 bit"),
        "非圧縮 premiere davinci audacity 무압축 無壓縮",
    ),
    (
        "きれいなまま見る",
        FILE + "mp4",
        ("MP4", "映像も音声も作り直さない"),
        "動画 変換 mkv mov webm video convert 동영상 변환 影片 轉檔",
    ),
    (
        "Discord やメールで送る",
        FILE + "send",
        ("", "選んだ MB に収まる MP4"),
        "圧縮 動画圧縮 容量 サイズ 小さく 軽く 添付 ディスコード gmail 10MB 20MB 25MB 50MB compress shrink smaller size "
        "attachment 압축 용량 디스코드 첨부 壓縮 檔案大小 附件",
    ),
    (
        "古いテレビや iPhone で見る",
        FILE + "tv",
        ("", "H.264 と AAC、1080p まで"),
        "h264 avc 互換 古い機器 compatible old 호환 相容",
    ),
    (
        "好きなところだけカットする",
        FILE + "mp3",
        ("", "始めと終わりを選ぶ。前後の無音も切れる"),
        "カット トリミング 切り取り 切る 無音 trim cut crop silence 자르기 편집 무음 剪輯 剪切 裁剪 靜音",
    ),
    (
        "つなげて 1 本にする",
        FILE + "mp3&join=1",
        ("", "一覧の上から順に。曲名とジャケットは 1 つ目のもの"),
        "結合 連結 合体 マージ くっつける merge join combine 합치기 병합 合併 串接",
    ),
    (
        "音量をそろえる（-14 LUFS）",
        FILE + "mp3&level=1",
        ("", "音楽配信と同じくらいの大きさに"),
        "音を大きく ノーマライズ ラウドネス volume louder normalize loudness 볼륨 소리 크게 노멀라이즈 音量 調大 標準化",
    ),
    (
        "始めと終わりをフェード",
        FILE + "mp3&fade=1",
        ("", "0.5 秒で入り、2 秒で消える"),
        "フェードイン フェードアウト fade 페이드 淡入 淡出",
    ),
    (
        "曲名・アーティスト・ジャケットを付ける",
        FILE + "mp3",
        ("", "MP3 と M4A"),
        "タグ id3 アルバムアート 画像 サムネイル tag metadata artwork album thumbnail 태그 앨범 썸네일 標籤 專輯 縮圖",
    ),
    (
        "変換のしかた診断",
        "/survey",
        ("", "使いみちから形式を選ぶ"),
        "おすすめ どの形式 which format 추천 어떤 형식 推薦 哪種格式",
    ),
    (
        "形式のちがい",
        "/#quality",
        ("", "大きさ、もとからの変化、開けるところ"),
        "違い 比較 拡張子 mp3 m4a aac wav mp4 difference compare format 차이 비교 格式 差別",
    ),
    (
        "できたファイルが再生できない",
        "/#help-play",
        ("", "困ったとき"),
        "開けない 見られない 音が出ない cannot play open 재생 안 됨 無法播放",
    ),
    ("音が小さい", "/#help-quiet", ("", "困ったとき"), "聞こえない quiet too low 안 들림 聽不到"),
    (
        "ファイルを読めないと言われる",
        "/#help-read",
        ("", "困ったとき"),
        "対応形式 エラー unsupported error flac ogg 지원 형식 오류 支援格式 錯誤",
    ),
    ("MP4 の始まりが数秒ずれる", "/#help-start", ("", "困ったとき"), "ずれ 同期 sync offset 싱크 不同步"),
    ("リリースノート", "/changes", ("", ""), "更新 アップデート 新機能 update changelog 업데이트 更新"),
)
#: YouTube のリンク: 公開のサイトは案内だけ（変換は PC アプリで）、アプリの中ではここで変換する。
YOUTUBE = "ダウンロード 保存 再生リスト youtube download save playlist 유튜브 다운로드 저장 재생목록 下載 播放清單"
GUIDE = ("YouTube の変換は PC アプリ「Hangar」で", "/?side=link", ("", "Windows、無料"), YOUTUBE)
HERE = ("YouTube のリンクを貼る", "/?side=link", ("", ""), YOUTUBE)
#: 答える数（全サイトの検索が使うのは 5 つまで）。
FOUND = 5

_KANA = {code: code + 0x60 for code in range(0x3041, 0x3097)}


def folded(text: str) -> str:
    """見比べるときの形: 全角・半角、大文字・小文字、ひらがな・カタカナの違いを無くす。"""
    return " ".join(unicodedata.normalize("NFKC", text).casefold().split()).translate(_KANA)


def _within(part: str, text: str) -> bool:
    """``part`` が ``text`` にあるか。英数字は語の頭だけ（"ring" は "ringtone" に当たり、"recording" には当たらない）。"""
    if part not in text:
        return False
    return not part[0].isascii() or re.search(rf"(?<![a-z0-9]){re.escape(part)}", text) is not None


@cache
def _rows(mode: str) -> list[tuple[tuple, list[str], list[str], str]]:
    """(もとの行, どの言語の題名も, ほかの言い方, 探す相手の全部)。"""
    made = []
    for row in (*ROWS, GUIDE if mode == "guide" else HERE):
        title, _, (code, note), more = row
        titles = [folded(i18n.text(lang, title)) for lang in i18n.LANGS]
        notes = [folded(i18n.text(lang, note)) for lang in i18n.LANGS]
        others = folded(more)
        made.append((row, titles, others.split(), " ".join([*titles, folded(code), *notes, others])))
    return made


def find(asked: str, lang: str, mode: str = "guide") -> list[tuple[str, str, str]]:
    """``asked`` のどの言葉も含むもの。題名か形式と同じ、題名の始まり、題名の中かほかの言い方、ひとことだけ、の順。"""
    whole = folded(asked)
    parts = whole.split()
    if not parts:
        return []
    found = []
    for row, titles, others, text in _rows(mode):
        if not all(_within(part, text) for part in parts):
            continue
        title, path, (code, note), _ = row
        if whole in titles or whole == folded(code):
            fit = 0
        elif any(name.startswith(whole) for name in titles):
            fit = 1
        else:
            near = any(_within(whole, name) for name in titles) or any(word.startswith(whole) for word in others)
            fit = 2 if near else 3
        said = i18n.text(lang, note)
        found.append((fit, (i18n.text(lang, title), path, f"{code} · {said}" if code else said)))
    found.sort(key=lambda one: one[0])
    return [one[1] for one in found[:FOUND]]
