"""画面の文の訳（韓国語・英語（英国）・繁体字中国語）。日本語の文がキー（i18n.text）。

1 文ずつ ``"日本語": {"ko": …, "en-GB": …, "zh-TW": …}``。訳の抜けはテスト（tests/test_web.py）が見つける。
"""

from __future__ import annotations

TEXTS: dict[str, dict[str, str]] = {
    # --- ヘッダーと共通 ---
    "サイト一覧": {"ko": "사이트 목록", "en-GB": "All sites", "zh-TW": "網站列表"},
    "サイト一覧へ戻る": {"ko": "사이트 목록으로 돌아가기", "en-GB": "Back to all sites", "zh-TW": "回到網站列表"},
    "本文へスキップ": {"ko": "본문으로 건너뛰기", "en-GB": "Skip to content", "zh-TW": "跳到主要內容"},
    "言語": {"ko": "언어", "en-GB": "Language", "zh-TW": "語言"},
    "ダークモード {state}": {"ko": "다크 모드 {state}", "en-GB": "Dark mode {state}", "zh-TW": "深色模式 {state}"},
    "自動": {"ko": "자동", "en-GB": "auto", "zh-TW": "自動"},
    "オフ": {"ko": "끔", "en-GB": "off", "zh-TW": "關"},
    "オン": {"ko": "켬", "en-GB": "on", "zh-TW": "開"},
    "ダークモード: 自動 → オフ → オン": {
        "ko": "다크 모드: 자동 → 끔 → 켬",
        "en-GB": "Dark mode: auto → off → on",
        "zh-TW": "深色模式：自動 → 關 → 開",
    },
    "YouTube を MP3・MP4 に": {
        "ko": "YouTube를 MP3·MP4로",
        "en-GB": "YouTube to MP3 and MP4",
        "zh-TW": "YouTube 轉 MP3、MP4",
    },
    "YouTube の動画のリンクから、MP3（最大 320 kbps）か MP4（元の画質のまま、最大 8K）を作ります。": {
        "ko": "YouTube 동영상 링크로 MP3(최대 320 kbps)나 MP4(원본 화질 그대로, 최대 8K)를 만듭니다.",
        "en-GB": "Turns a YouTube link into an MP3 (up to 320 kbps) or an MP4 at the original quality (up to 8K).",
        "zh-TW": "用 YouTube 影片的連結製作 MP3（最高 320 kbps）或 MP4（保持原畫質，最高 8K）。",
    },
    # --- 最初の区画 ---
    "YouTube の動画のリンクを貼ると、MP3（最大 320 kbps）か MP4（元の画質のまま、最大 8K）を作ります。変換はこのサーバーで行い、できたファイルは 30 分後に消えます。": {
        "ko": "YouTube 동영상 링크를 붙여 넣으면 MP3(최대 320 kbps)나 MP4(원본 화질 그대로, 최대 8K)를 만듭니다. 변환은 이 서버에서 하며, 만든 파일은 30분 뒤에 지워집니다.",
        "en-GB": "Paste a YouTube link and get an MP3 (up to 320 kbps) or an MP4 at the original quality (up to 8K). The conversion runs on this server, and the file is deleted 30 minutes later.",
        "zh-TW": "貼上 YouTube 影片的連結，就能做出 MP3（最高 320 kbps）或 MP4（保持原畫質，最高 8K）。轉換在這台伺服器上進行，做好的檔案 30 分鐘後刪除。",
    },
    "YouTube のリンク": {"ko": "YouTube 링크", "en-GB": "YouTube link", "zh-TW": "YouTube 連結"},
    "読み込む": {"ko": "불러오기", "en-GB": "Load", "zh-TW": "讀取"},
    "自分の動画か、権利者が許可した動画だけに使ってください。YouTube の利用規約は、許可のないダウンロードを認めていません。": {
        "ko": "본인의 동영상이나 권리자가 허락한 동영상에만 사용해 주세요. YouTube 이용약관은 허락 없는 다운로드를 인정하지 않습니다.",
        "en-GB": "Use it only for your own videos or videos whose rights holder allows it. YouTube's Terms of Service do not permit downloading without permission.",
        "zh-TW": "請只用於自己的影片，或權利人允許的影片。YouTube 的服務條款不允許未經許可的下載。",
    },
    "動画の情報を読み込んでいます（数秒〜30 秒）": {
        "ko": "동영상 정보를 불러오는 중입니다 (몇 초~30초)",
        "en-GB": "Loading the video's details (a few seconds to 30 seconds)",
        "zh-TW": "正在讀取影片資訊（幾秒到 30 秒）",
    },
    "形式": {"ko": "형식", "en-GB": "Format", "zh-TW": "格式"},
    "MP3（音声）": {"ko": "MP3 (오디오)", "en-GB": "MP3 (audio)", "zh-TW": "MP3（音訊）"},
    "MP4（動画）": {"ko": "MP4 (동영상)", "en-GB": "MP4 (video)", "zh-TW": "MP4（影片）"},
    "音質": {"ko": "음질", "en-GB": "Audio quality", "zh-TW": "音質"},
    "画質": {"ko": "화질", "en-GB": "Video quality", "zh-TW": "畫質"},
    "最高": {"ko": "최고", "en-GB": "Best", "zh-TW": "最高"},
    "元の音声は約 {kbps} kbps です。320 kbps にしても元より良くはなりませんが、変換で失うものがいちばん少なくなります。": {
        "ko": "원본 오디오는 약 {kbps} kbps입니다. 320 kbps로 해도 원본보다 좋아지지는 않지만, 변환으로 잃는 것이 가장 적습니다.",
        "en-GB": "The original audio is about {kbps} kbps. 320 kbps will not make it better than the original, but it loses the least in conversion.",
        "zh-TW": "原始音訊約 {kbps} kbps。轉成 320 kbps 不會比原始更好，但轉換時損失最少。",
    },
    "互換性を優先（H.264 + AAC、1080p まで）": {
        "ko": "호환성 우선 (H.264 + AAC, 1080p까지)",
        "en-GB": "Most compatible (H.264 + AAC, up to 1080p)",
        "zh-TW": "相容性優先（H.264 + AAC，最高 1080p）",
    },
    "iPhone の写真アプリや古いテレビで再生できないときに。": {
        "ko": "iPhone 사진 앱이나 오래된 TV에서 재생되지 않을 때.",
        "en-GB": "For when the file will not play in the iPhone Photos app or on an older TV.",
        "zh-TW": "在 iPhone 照片 App 或舊電視上無法播放時使用。",
    },
    "変換する": {"ko": "변환하기", "en-GB": "Convert", "zh-TW": "開始轉換"},
    "別の動画": {"ko": "다른 동영상", "en-GB": "Another video", "zh-TW": "換一支影片"},
    "順番待ち（前に {n} 件）": {
        "ko": "대기 중 (앞에 {n}건)",
        "en-GB": "Waiting ({n} ahead)",
        "zh-TW": "排隊中（前面還有 {n} 件）",
    },
    "順番待ち": {"ko": "대기 중", "en-GB": "Waiting", "zh-TW": "排隊中"},
    "ダウンロード中": {"ko": "다운로드 중", "en-GB": "Downloading", "zh-TW": "下載中"},
    "変換中": {"ko": "변환 중", "en-GB": "Converting", "zh-TW": "轉換中"},
    "残り {time}": {"ko": "남은 시간 {time}", "en-GB": "{time} left", "zh-TW": "剩餘 {time}"},
    "完成しました": {"ko": "완성했습니다", "en-GB": "Ready", "zh-TW": "完成了"},
    "ダウンロード": {"ko": "다운로드", "en-GB": "Download", "zh-TW": "下載"},
    "{minutes} 分後にサーバーから消えます": {
        "ko": "{minutes}분 뒤에 서버에서 지워집니다",
        "en-GB": "Deleted from the server in {minutes} min",
        "zh-TW": "{minutes} 分鐘後從伺服器刪除",
    },
    "今 {n} 件が変換中か順番待ちです": {
        "ko": "지금 {n}건이 변환 중이거나 대기 중입니다",
        "en-GB": "{n} conversions are running or waiting now",
        "zh-TW": "目前有 {n} 件正在轉換或排隊",
    },
    # --- 失敗（ERRORS と同じ文） ---
    "YouTube の動画のリンクを入れてください。": {
        "ko": "YouTube 동영상 링크를 넣어 주세요.",
        "en-GB": "Enter a link to a YouTube video.",
        "zh-TW": "請輸入 YouTube 影片的連結。",
    },
    "動画が見つかりません。リンクを確かめてください。": {
        "ko": "동영상을 찾을 수 없습니다. 링크를 확인해 주세요.",
        "en-GB": "The video was not found. Please check the link.",
        "zh-TW": "找不到影片，請確認連結。",
    },
    "この動画は見られない状態です（削除・非公開・地域の制限など）。": {
        "ko": "이 동영상은 볼 수 없는 상태입니다 (삭제·비공개·지역 제한 등).",
        "en-GB": "This video cannot be watched (removed, private, blocked in this region or similar).",
        "zh-TW": "這支影片目前無法觀看（已刪除、不公開、地區限制等）。",
    },
    "非公開やメンバー限定の動画は変換できません。": {
        "ko": "비공개 또는 멤버십 전용 동영상은 변환할 수 없습니다.",
        "en-GB": "Private and members-only videos cannot be converted.",
        "zh-TW": "不公開或會員專屬的影片無法轉換。",
    },
    "年齢制限のある動画は変換できません。": {
        "ko": "연령 제한이 있는 동영상은 변환할 수 없습니다.",
        "en-GB": "Age-restricted videos cannot be converted.",
        "zh-TW": "有年齡限制的影片無法轉換。",
    },
    "生放送中の動画は変換できません。終わってからもう一度試してください。": {
        "ko": "생방송 중인 동영상은 변환할 수 없습니다. 끝난 뒤에 다시 시도해 주세요.",
        "en-GB": "Live streams cannot be converted. Please try again once it has ended.",
        "zh-TW": "直播中的影片無法轉換，請在結束後再試一次。",
    },
    "このサーバーで変換できるのは {minutes} 分までの動画です。": {
        "ko": "이 서버에서 변환할 수 있는 것은 {minutes}분 이하의 동영상입니다.",
        "en-GB": "This server converts videos of up to {minutes} minutes.",
        "zh-TW": "這台伺服器只能轉換 {minutes} 分鐘以內的影片。",
    },
    "YouTube がこのサーバーからの取得を一時的に止めています。しばらくしてからもう一度試すか、自分の PC で動かしてください。": {
        "ko": "YouTube가 이 서버에서의 가져오기를 일시적으로 막고 있습니다. 잠시 뒤에 다시 시도하거나, 자신의 PC에서 실행해 주세요.",
        "en-GB": "YouTube is temporarily refusing requests from this server. Try again later, or run it on your own computer.",
        "zh-TW": "YouTube 暫時拒絕來自這台伺服器的請求。請稍後再試，或在自己的電腦上執行。",
    },
    "YouTube につながりませんでした。少ししてからもう一度試してください。": {
        "ko": "YouTube에 연결하지 못했습니다. 잠시 뒤에 다시 시도해 주세요.",
        "en-GB": "Could not reach YouTube. Please try again in a moment.",
        "zh-TW": "無法連上 YouTube，請稍後再試。",
    },
    "サーバーに変換の道具（ffmpeg）がまだ入っていません。": {
        "ko": "서버에 변환 도구(ffmpeg)가 아직 설치되지 않았습니다.",
        "en-GB": "The conversion tool (ffmpeg) is not installed on the server yet.",
        "zh-TW": "伺服器上還沒有安裝轉換工具（ffmpeg）。",
    },
    "続けて調べすぎです。1 分ほど待ってください。": {
        "ko": "너무 연달아 조회했습니다. 1분 정도 기다려 주세요.",
        "en-GB": "Too many look-ups in a row. Please wait about a minute.",
        "zh-TW": "查詢太頻繁了，請等約 1 分鐘。",
    },
    "変換は 1 人 1 件ずつです。今の変換が終わってからどうぞ。": {
        "ko": "변환은 한 사람당 1건씩입니다. 지금 변환이 끝난 뒤에 해 주세요.",
        "en-GB": "One conversion at a time per person. Please wait for the current one to finish.",
        "zh-TW": "每人一次只能轉換 1 件，請等目前的轉換完成。",
    },
    "混み合っています。少ししてからもう一度試してください。": {
        "ko": "혼잡합니다. 잠시 뒤에 다시 시도해 주세요.",
        "en-GB": "It is busy right now. Please try again in a little while.",
        "zh-TW": "目前人多，請稍後再試。",
    },
    "このサーバーでの変換は、今は持ち主だけが使えます。自分の PC で動かす方法は下にあります。": {
        "ko": "이 서버에서의 변환은 지금은 운영자만 쓸 수 있습니다. 자신의 PC에서 실행하는 방법은 아래에 있습니다.",
        "en-GB": "Converting on this server is for the owner only at the moment. How to run it on your own computer is below.",
        "zh-TW": "目前只有站長能在這台伺服器上轉換。在自己電腦上執行的方法在下方。",
    },
    "ファイルは消えました。もう一度変換してください。": {
        "ko": "파일이 지워졌습니다. 다시 변환해 주세요.",
        "en-GB": "The file has been deleted. Please convert it again.",
        "zh-TW": "檔案已刪除，請重新轉換。",
    },
    "選んだ形式か画質が正しくありません。": {
        "ko": "선택한 형식이나 화질이 올바르지 않습니다.",
        "en-GB": "The chosen format or quality is not valid.",
        "zh-TW": "選擇的格式或畫質不正確。",
    },
    "変換できませんでした。別の画質を選ぶか、少ししてからもう一度試してください。": {
        "ko": "변환하지 못했습니다. 다른 화질을 고르거나 잠시 뒤에 다시 시도해 주세요.",
        "en-GB": "The conversion failed. Choose another quality, or try again in a little while.",
        "zh-TW": "轉換失敗。請選擇別的畫質，或稍後再試。",
    },
    "サーバーにつながりませんでした。": {
        "ko": "서버에 연결하지 못했습니다.",
        "en-GB": "Could not reach the server.",
        "zh-TW": "無法連上伺服器。",
    },
    # --- 品質 ---
    "品質": {"ko": "품질", "en-GB": "Quality", "zh-TW": "品質"},
    "MP4（互換性を優先）": {"ko": "MP4 (호환성 우선)", "en-GB": "MP4 (most compatible)", "zh-TW": "MP4（相容性優先）"},
    "YouTube にある最高音質の音声（AAC 約 128 kbps か Opus 約 160 kbps）を、LAME で 320・256・192・128 kbps の MP3 にします。題名・投稿者・チャプターとサムネイルも埋め込みます。": {
        "ko": "YouTube에 있는 최고 음질의 오디오(AAC 약 128 kbps 또는 Opus 약 160 kbps)를 LAME으로 320·256·192·128 kbps MP3로 만듭니다. 제목·업로더·챕터와 섬네일도 넣습니다.",
        "en-GB": "Takes YouTube's best audio (AAC at about 128 kbps or Opus at about 160 kbps) and encodes it with LAME as a 320, 256, 192 or 128 kbps MP3, with the title, uploader, chapters and thumbnail embedded.",
        "zh-TW": "取 YouTube 上音質最好的音訊（AAC 約 128 kbps 或 Opus 約 160 kbps），用 LAME 轉成 320、256、192、128 kbps 的 MP3，並嵌入標題、上傳者、章節與縮圖。",
    },
    "いちばん高い解像度の映像（4K・8K・60 fps・HDR も）と音声を、再エンコードせずに 1 つの MP4 にまとめます。画質は YouTube にあるもののままです。": {
        "ko": "가장 높은 해상도의 영상(4K·8K·60 fps·HDR 포함)과 오디오를 재인코딩 없이 하나의 MP4로 합칩니다. 화질은 YouTube에 있는 그대로입니다.",
        "en-GB": "Joins the highest-resolution video (4K, 8K, 60 fps and HDR included) and the audio into one MP4 without re-encoding, so the picture is exactly what YouTube has.",
        "zh-TW": "把最高解析度的影像（含 4K、8K、60 fps、HDR）與音訊不重新編碼地合併成一個 MP4，畫質與 YouTube 上的相同。",
    },
    "H.264 と AAC を選びます。iPhone・QuickTime・古いテレビでもそのまま再生できますが、YouTube の H.264 は 1080p までです。": {
        "ko": "H.264와 AAC를 고릅니다. iPhone·QuickTime·오래된 TV에서도 바로 재생되지만, YouTube의 H.264는 1080p까지입니다.",
        "en-GB": "Picks H.264 and AAC, which play as they are on an iPhone, in QuickTime and on older TVs. YouTube only offers H.264 up to 1080p.",
        "zh-TW": "選用 H.264 與 AAC，在 iPhone、QuickTime、舊電視上都能直接播放，但 YouTube 的 H.264 最高只有 1080p。",
    },
    # --- 使い方 ---
    "使い方": {"ko": "사용 방법", "en-GB": "How to use it", "zh-TW": "使用方法"},
    "YouTube のアドレス欄か「共有」からリンクをコピーする": {
        "ko": "YouTube 주소창이나 ‘공유’에서 링크를 복사합니다",
        "en-GB": "Copy the link from YouTube's address bar or its Share button",
        "zh-TW": "從 YouTube 的網址列或「分享」複製連結",
    },
    "上の欄に貼る（貼るとすぐ読み込みます）": {
        "ko": "위 칸에 붙여 넣습니다 (붙여 넣으면 바로 불러옵니다)",
        "en-GB": "Paste it into the box above (it loads straight away)",
        "zh-TW": "貼到上面的欄位（貼上後立刻讀取）",
    },
    "MP3 か MP4 と、音質か画質を選んで「変換する」を押す": {
        "ko": "MP3나 MP4와 음질 또는 화질을 고르고 ‘변환하기’를 누릅니다",
        "en-GB": "Choose MP3 or MP4 and the quality, then press Convert",
        "zh-TW": "選擇 MP3 或 MP4 以及音質或畫質，按「開始轉換」",
    },
    "「ダウンロード」を押す。ファイルは 30 分でサーバーから消えます": {
        "ko": "‘다운로드’를 누릅니다. 파일은 30분 뒤 서버에서 지워집니다",
        "en-GB": "Press Download. The file is deleted from the server after 30 minutes",
        "zh-TW": "按「下載」。檔案 30 分鐘後會從伺服器刪除",
    },
    # --- 上限 ---
    "このサーバーでの上限": {"ko": "이 서버의 제한", "en-GB": "Limits on this server", "zh-TW": "這台伺服器的限制"},
    "このサーバーはほかのサイトと同じ小さな VM で動いているので、変換は 1 度に 1 件ずつ、ほかのサイトより低い優先度で行います。": {
        "ko": "이 서버는 다른 사이트와 같은 작은 VM에서 돌아가므로, 변환은 한 번에 1건씩 다른 사이트보다 낮은 우선순위로 합니다.",
        "en-GB": "This server shares a small VM with the other sites, so it converts one video at a time, at a lower priority than the other sites.",
        "zh-TW": "這台伺服器和其他網站共用一台小型 VM，所以一次只轉換 1 件，優先順序也比其他網站低。",
    },
    "{minutes} 分": {"ko": "{minutes}분", "en-GB": "{minutes} min", "zh-TW": "{minutes} 分鐘"},
    "動画の長さ": {"ko": "동영상 길이", "en-GB": "Video length", "zh-TW": "影片長度"},
    "MP4 の画質": {"ko": "MP4 화질", "en-GB": "MP4 quality", "zh-TW": "MP4 畫質"},
    "1 件": {"ko": "1건", "en-GB": "1", "zh-TW": "1 件"},
    "1 人が同時に変換できる数": {
        "ko": "한 사람이 동시에 변환할 수 있는 수",
        "en-GB": "Conversions at once per person",
        "zh-TW": "每人同時可轉換的數量",
    },
    "30 分": {"ko": "30분", "en-GB": "30 min", "zh-TW": "30 分鐘"},
    "ファイルを残す時間": {"ko": "파일 보관 시간", "en-GB": "How long the file is kept", "zh-TW": "檔案保留時間"},
    "上限なしで使うには、自分の PC で動かせます（Python と ffmpeg）。": {
        "ko": "제한 없이 쓰려면 자신의 PC에서 실행할 수 있습니다 (Python과 ffmpeg).",
        "en-GB": "To use it without limits, run it on your own computer (Python and ffmpeg).",
        "zh-TW": "想不受限制地使用，可以在自己的電腦上執行（Python 與 ffmpeg）。",
    },
    "手順（GitHub）": {"ko": "설치 방법 (GitHub)", "en-GB": "Instructions (GitHub)", "zh-TW": "步驟（GitHub）"},
    "持ち主としてサインインしているので、この端末からの変換に上限はありません。": {
        "ko": "운영자로 로그인되어 있으므로 이 기기에서의 변환에는 제한이 없습니다.",
        "en-GB": "You are signed in as the owner, so conversions from this device have no limits.",
        "zh-TW": "你以站長身分登入，所以從這台裝置轉換沒有限制。",
    },
    # --- 最近の変更・足もと ---
    "最近の変更": {"ko": "최근 변경", "en-GB": "Recent changes", "zh-TW": "最近的變更"},
    "リリースノート": {"ko": "릴리스 노트", "en-GB": "Release notes", "zh-TW": "版本資訊"},
    "ソースコード": {"ko": "소스 코드", "en-GB": "Source code", "zh-TW": "原始碼"},
    "YouTube は Google LLC の商標です。Y2 Converter は YouTube・Google とは関係がありません。": {
        "ko": "YouTube는 Google LLC의 상표입니다. Y2 Converter는 YouTube·Google과 관계가 없습니다.",
        "en-GB": "YouTube is a trademark of Google LLC. Y2 Converter is not affiliated with YouTube or Google.",
        "zh-TW": "YouTube 是 Google LLC 的商標。Y2 Converter 與 YouTube、Google 無關。",
    },
    "ページが見つかりません": {"ko": "페이지를 찾을 수 없습니다", "en-GB": "Page not found", "zh-TW": "找不到頁面"},
    "このアドレスのページはありません。": {
        "ko": "이 주소의 페이지는 없습니다.",
        "en-GB": "There is no page at this address.",
        "zh-TW": "這個網址沒有頁面。",
    },
    "{name} のトップへ": {
        "ko": "{name} 첫 화면으로",
        "en-GB": "Go to the {name} home page",
        "zh-TW": "前往 {name} 首頁",
    },
    "まだありません。": {"ko": "아직 없습니다.", "en-GB": "Nothing yet.", "zh-TW": "目前還沒有。"},
}

#: 失敗の種類（core.ConvertError.code・jobs.Busy.code）-> 画面の文（日本語。訳は上）。
ERRORS = {
    "bad_url": "YouTube の動画のリンクを入れてください。",
    "not_found": "動画が見つかりません。リンクを確かめてください。",
    "unavailable": "この動画は見られない状態です（削除・非公開・地域の制限など）。",
    "private": "非公開やメンバー限定の動画は変換できません。",
    "age": "年齢制限のある動画は変換できません。",
    "live": "生放送中の動画は変換できません。終わってからもう一度試してください。",
    "too_long": "このサーバーで変換できるのは {minutes} 分までの動画です。",
    "bot": "YouTube がこのサーバーからの取得を一時的に止めています。しばらくしてからもう一度試すか、自分の PC で動かしてください。",
    "network": "YouTube につながりませんでした。少ししてからもう一度試してください。",
    "ffmpeg": "サーバーに変換の道具（ffmpeg）がまだ入っていません。",
    "slow_down": "続けて調べすぎです。1 分ほど待ってください。",
    "one_at_a_time": "変換は 1 人 1 件ずつです。今の変換が終わってからどうぞ。",
    "queue_full": "混み合っています。少ししてからもう一度試してください。",
    "owner_only": "このサーバーでの変換は、今は持ち主だけが使えます。自分の PC で動かす方法は下にあります。",
    "gone": "ファイルは消えました。もう一度変換してください。",
    "bad_option": "選んだ形式か画質が正しくありません。",
    "other": "変換できませんでした。別の画質を選ぶか、少ししてからもう一度試してください。",
    "offline": "サーバーにつながりませんでした。",
}
