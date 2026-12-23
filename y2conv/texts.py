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
    # --- 最初の区画 ---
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
    "音声": {"ko": "오디오", "en-GB": "audio", "zh-TW": "音訊"},
    "元の音声のまま": {"ko": "원본 음성 그대로", "en-GB": "original audio", "zh-TW": "保持原始音訊"},
    "動画": {"ko": "동영상", "en-GB": "video", "zh-TW": "影片"},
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
    "{minutes} 分後に消えます。保存してください": {
        "ko": "{minutes}분 뒤에 지워집니다. 저장해 주세요",
        "en-GB": "Deleted in {minutes} min. Save it",
        "zh-TW": "{minutes} 分鐘後刪除，請儲存",
    },
    "今 {n} 件が変換中か順番待ちです": {
        "ko": "지금 {n}건이 변환 중이거나 대기 중입니다",
        "en-GB": "{n} conversions are running or waiting now",
        "zh-TW": "目前有 {n} 件正在轉換或排隊",
    },
    # --- 2026-12-15 他の変換サイトと比べて足したもの ---
    "YouTube の動画のリンクを貼ると、MP3（最大 320 kbps）、M4A（元の音声のまま）か MP4（元の画質のまま、最大 8K）を作ります。変換はこのサーバーで行い、できたファイルは 30 分後に消えます。": {
        "ko": "YouTube 동영상 링크를 붙여 넣으면 MP3(최대 320 kbps), M4A(원본 음성 그대로)나 MP4(원본 화질 그대로, 최대 8K)를 만듭니다. 변환은 이 서버에서 하며, 만든 파일은 30분 뒤에 지워집니다.",
        "en-GB": "Paste a YouTube link and get an MP3 (up to 320 kbps), an M4A with the original audio, or an MP4 at the original quality (up to 8K). The conversion runs on this server, and the file is deleted 30 minutes later.",
        "zh-TW": "貼上 YouTube 影片的連結，就能做出 MP3（最高 320 kbps）、M4A（保持原始音訊）或 MP4（保持原畫質，最高 8K）。轉換在這台伺服器上進行，做好的檔案 30 分鐘後刪除。",
    },
    "YouTube の動画のリンクから、MP3（最大 320 kbps）、M4A（元の音声のまま）か MP4（元の画質のまま、最大 8K）を作ります。": {
        "ko": "YouTube 동영상 링크로 MP3(최대 320 kbps), M4A(원본 음성 그대로)나 MP4(원본 화질 그대로, 최대 8K)를 만듭니다.",
        "en-GB": "Turns a YouTube link into an MP3 (up to 320 kbps), an M4A with the original audio, or an MP4 at the original quality (up to 8K).",
        "zh-TW": "用 YouTube 影片的連結製作 MP3（最高 320 kbps）、M4A（保持原始音訊）或 MP4（保持原畫質，最高 8K）。",
    },
    "貼り付け": {
        "ko": "붙여 넣기",
        "en-GB": "Paste",
        "zh-TW": "貼上",
    },
    "サムネイル画像（最大サイズ）": {
        "ko": "썸네일 이미지(최대 크기)",
        "en-GB": "Thumbnail image (largest size)",
        "zh-TW": "縮圖（最大尺寸）",
    },
    "YouTube の音声（AAC）を再エンコードせずに取り出すので、音質は元のままです。iPhone・Android・Windows・Mac でそのまま再生できます。": {
        "ko": "YouTube의 음성(AAC)을 다시 인코딩하지 않고 꺼내므로 음질은 원본 그대로입니다. iPhone·Android·Windows·Mac에서 바로 재생할 수 있습니다.",
        "en-GB": "YouTube's audio (AAC) is taken out without re-encoding, so the quality stays as it is. It plays as is on iPhone, Android, Windows and Mac.",
        "zh-TW": "直接取出 YouTube 的音訊（AAC），不重新編碼，所以音質與原本相同。iPhone、Android、Windows、Mac 都能直接播放。",
    },
    "一部だけ切り出す": {
        "ko": "일부만 잘라 내기",
        "en-GB": "Cut out a part",
        "zh-TW": "只擷取一部分",
    },
    "始め": {
        "ko": "시작",
        "en-GB": "Start",
        "zh-TW": "開始",
    },
    "終わり": {
        "ko": "끝",
        "en-GB": "End",
        "zh-TW": "結束",
    },
    "「分:秒」か「時:分:秒」で。MP4 はキーフレームで切るので、数秒ずれることがあります。": {
        "ko": "‘분:초’나 ‘시:분:초’로 입력합니다. MP4는 키프레임에서 자르므로 몇 초 어긋날 수 있습니다.",
        "en-GB": "Enter minutes:seconds or hours:minutes:seconds. MP4s are cut at keyframes, so they may be off by a few seconds.",
        "zh-TW": "請以「分:秒」或「時:分:秒」輸入。MP4 在關鍵影格處切割，可能會差幾秒。",
    },
    "YouTube の音声（AAC 約 128 kbps）を再エンコードせずに取り出します。MP3 より音質が落ちず、ファイルも小さくなります。": {
        "ko": "YouTube의 음성(AAC 약 128 kbps)을 다시 인코딩하지 않고 꺼냅니다. MP3보다 음질이 떨어지지 않고 파일도 작아집니다.",
        "en-GB": "Takes YouTube's audio (AAC, about 128 kbps) out without re-encoding. No quality is lost as with MP3, and the file is smaller.",
        "zh-TW": "直接取出 YouTube 的音訊（AAC 約 128 kbps），不重新編碼。音質不會像 MP3 那樣變差，檔案也更小。",
    },
    "形式と、音質か画質を選んで「変換する」を押す。一部だけ欲しいときは「一部だけ切り出す」で始めと終わりを入れる": {
        "ko": "형식과 음질 또는 화질을 고르고 ‘변환하기’를 누릅니다. 일부만 필요하면 ‘일부만 잘라 내기’에서 시작과 끝을 넣습니다",
        "en-GB": "Choose the format and the quality, then press Convert. For only part of it, enter a start and an end under Cut out a part",
        "zh-TW": "選擇格式以及音質或畫質，按「開始轉換」。只要一部分時，在「只擷取一部分」輸入開始與結束",
    },
    "もっと早く": {
        "ko": "더 빠르게",
        "en-GB": "Quicker ways",
        "zh-TW": "更快的方法",
    },
    "YouTube のアドレスの「www.youtube.com」を「{host}」に書き換えると、その動画を読み込んだ状態で開きます。": {
        "ko": "YouTube 주소의 ‘www.youtube.com’을 ‘{host}’로 바꾸면 그 동영상을 불러온 상태로 열립니다.",
        "en-GB": "Replace “www.youtube.com” in a YouTube address with “{host}” and the page opens with that video already loaded.",
        "zh-TW": "把 YouTube 網址中的「www.youtube.com」改成「{host}」，就會開啟並已讀取該影片。",
    },
    "スマホではこのページをホーム画面に追加すると、YouTube アプリの「共有」から Y2 Converter を選べます（Android）。": {
        "ko": "휴대폰에서 이 페이지를 홈 화면에 추가하면 YouTube 앱의 ‘공유’에서 Y2 Converter를 고를 수 있습니다(Android).",
        "en-GB": "On a phone, add this page to your home screen and Y2 Converter appears in the YouTube app's Share menu (Android).",
        "zh-TW": "在手機上把這個頁面加到主畫面後，就能從 YouTube App 的「分享」選擇 Y2 Converter（Android）。",
    },
    "約 {size}": {
        "ko": "약 {size}",
        "en-GB": "about {size}",
        "zh-TW": "約 {size}",
    },
    "終わりは始まりより後にしてください": {
        "ko": "끝은 시작보다 뒤로 해 주세요",
        "en-GB": "The end must come after the start",
        "zh-TW": "結束時間必須晚於開始時間",
    },
    "{length} を切り出します": {
        "ko": "{length}을 잘라 냅니다",
        "en-GB": "Cuts out {length}",
        "zh-TW": "將擷取 {length}",
    },
    "作ったものを探す": {"ko": "만든 파일 찾기", "en-GB": "Search what you made", "zh-TW": "搜尋已製作的檔案"},
    "作ったものを探す（題・ファイル名）": {
        "ko": "만든 파일 찾기(제목·파일 이름)",
        "en-GB": "Search what you made (title or file name)",
        "zh-TW": "搜尋已製作的檔案（標題、檔名）",
    },
    "見つかりませんでした": {"ko": "찾지 못했습니다", "en-GB": "Nothing found", "zh-TW": "找不到"},
    "再生リストを見回る（新しい動画だけ自動で変換）": {
        "ko": "재생목록 지켜보기(새 동영상만 자동 변환)",
        "en-GB": "Watch a playlist (convert new videos automatically)",
        "zh-TW": "追蹤播放清單（只自動轉換新影片）",
    },
    "再生リストのリンク": {"ko": "재생목록 링크", "en-GB": "Playlist link", "zh-TW": "播放清單連結"},
    "見る間隔": {"ko": "확인 간격", "en-GB": "Check every", "zh-TW": "檢查間隔"},
    "{n} 時間ごと": {"ko": "{n}시간마다", "en-GB": "{n} h", "zh-TW": "每 {n} 小時"},
    "今ある動画も変換する": {
        "ko": "지금 있는 동영상도 변환",
        "en-GB": "Also convert the videos already there",
        "zh-TW": "也轉換現有影片",
    },
    "見回りに加える": {"ko": "지켜보기에 추가", "en-GB": "Start watching", "zh-TW": "加入追蹤"},
    "アプリが動いている間だけ見ます。試合中とゲームが前面の間は見ません。": {
        "ko": "앱이 실행 중일 때만 확인합니다. 경기 중이나 게임이 앞에 있을 때는 확인하지 않습니다.",
        "en-GB": "Checked only while the app is running, never during a match or while the game is in front.",
        "zh-TW": "只在應用程式執行時檢查。比賽中或遊戲在前景時不檢查。",
    },
    "保存先と変換の設定": {
        "ko": "저장 위치와 변환 설정",
        "en-GB": "Folders and conversion settings",
        "zh-TW": "儲存位置與轉換設定",
    },
    "MP3・M4A の保存先": {"ko": "MP3·M4A 저장 위치", "en-GB": "Folder for MP3 and M4A", "zh-TW": "MP3、M4A 的儲存位置"},
    "MP4 の保存先": {"ko": "MP4 저장 위치", "en-GB": "Folder for MP4", "zh-TW": "MP4 的儲存位置"},
    "選ぶ": {"ko": "선택", "en-GB": "Choose", "zh-TW": "選擇"},
    "全部と同じにする": {"ko": "전체와 같게", "en-GB": "Use the main folder", "zh-TW": "與全部相同"},
    "変換が終わったらフォルダーで表示する（ゲームが前面のときは出しません）": {
        "ko": "변환이 끝나면 폴더에서 표시(게임이 앞에 있을 때는 표시하지 않음)",
        "en-GB": "Show the file in its folder when a conversion ends (not while the game is in front)",
        "zh-TW": "轉換完成後在資料夾中顯示（遊戲在前景時不顯示）",
    },
    "サムネイルをファイルに埋め込む": {
        "ko": "썸네일을 파일에 넣기",
        "en-GB": "Embed the thumbnail in the file",
        "zh-TW": "將縮圖嵌入檔案",
    },
    "音声のサムネイルは正方形（ジャケット）に切る": {
        "ko": "음성 파일의 썸네일은 정사각형(재킷)으로 자르기",
        "en-GB": "Crop audio thumbnails to a square (cover art)",
        "zh-TW": "音訊的縮圖裁成正方形（封面）",
    },
    "「アーティスト - 曲名」の題をタグのアーティストと曲名に分ける": {
        "ko": "'아티스트 - 곡명' 제목을 태그의 아티스트와 곡명으로 나누기",
        "en-GB": "Split “Artist - Title” titles into the artist and title tags",
        "zh-TW": "將「歌手 - 曲名」的標題分成標籤的歌手與曲名",
    },
    "試合中とゲームが前面の間は、次の変換を始めない": {
        "ko": "경기 중이나 게임이 앞에 있을 때는 다음 변환을 시작하지 않기",
        "en-GB": "Don't start the next conversion during a match or while the game is in front",
        "zh-TW": "比賽中或遊戲在前景時不開始下一個轉換",
    },
    "試合が終わったら始めます": {
        "ko": "경기가 끝나면 시작합니다",
        "en-GB": "Starts when the match ends",
        "zh-TW": "比賽結束後開始",
    },
    "全部と同じ": {"ko": "전체와 같음", "en-GB": "Same as the main folder", "zh-TW": "與全部相同"},
    "見回りに加えました": {"ko": "지켜보기에 추가했습니다", "en-GB": "Now watching", "zh-TW": "已加入追蹤"},
    "{n} 本を変換に回しました": {
        "ko": "{n}개를 변환 대기열에 넣었습니다",
        "en-GB": "{n} sent to conversion",
        "zh-TW": "已將 {n} 部送去轉換",
    },
    "次は {time}": {"ko": "다음 {time}", "en-GB": "Next: {time}", "zh-TW": "下次 {time}"},
    "{n} 本を確認済み": {"ko": "{n}개 확인함", "en-GB": "{n} seen", "zh-TW": "已確認 {n} 部"},
    "今すぐ見る": {"ko": "지금 확인", "en-GB": "Check now", "zh-TW": "立即檢查"},
    "外す": {"ko": "제거", "en-GB": "Remove", "zh-TW": "移除"},
    "保存先を変える": {"ko": "저장 위치 변경", "en-GB": "Change folder", "zh-TW": "變更儲存位置"},
    "保存先を変えました": {"ko": "저장 위치를 바꿨습니다", "en-GB": "Folder changed", "zh-TW": "已變更儲存位置"},
    "まとめて変換（複数のリンク・再生リスト）": {
        "ko": "한꺼번에 변환(여러 링크·재생목록)",
        "en-GB": "Convert several at once (links or a playlist)",
        "zh-TW": "批次轉換（多個連結或播放清單）",
    },
    "リンクを 1 行に 1 つ。再生リストのリンクは中の動画すべて（200 本まで）": {
        "ko": "한 줄에 링크 하나. 재생목록 링크는 안의 모든 동영상(200개까지)",
        "en-GB": "One link per line. A playlist link adds every video in it (up to 200)",
        "zh-TW": "每行一個連結。播放清單連結會加入其中所有影片（最多 200 部）",
    },
    "最高画質": {"ko": "최고 화질", "en-GB": "Best quality", "zh-TW": "最高畫質"},
    "まとめて変換": {"ko": "한꺼번에 변환", "en-GB": "Convert all", "zh-TW": "全部轉換"},
    "{n} 本を順に変換します": {
        "ko": "{n}개를 차례로 변환합니다",
        "en-GB": "Converting {n} in turn",
        "zh-TW": "將依序轉換 {n} 部",
    },
    "{done} / {n} 本が終わりました": {
        "ko": "{done} / {n}개 완료",
        "en-GB": "{done} of {n} done",
        "zh-TW": "已完成 {done} / {n} 部",
    },
    "変換が終わりました": {"ko": "변환이 끝났습니다", "en-GB": "Conversion finished", "zh-TW": "轉換完成"},
    "変換できませんでした": {"ko": "변환하지 못했습니다", "en-GB": "Conversion failed", "zh-TW": "無法轉換"},
    "開く": {"ko": "열기", "en-GB": "Open", "zh-TW": "開啟"},
    "フォルダーで表示": {"ko": "폴더에서 보기", "en-GB": "Show in folder", "zh-TW": "在資料夾中顯示"},
    "フォルダーを開く": {"ko": "폴더 열기", "en-GB": "Open folder", "zh-TW": "開啟資料夾"},
    "保存先": {"ko": "저장 위치", "en-GB": "Saved to", "zh-TW": "儲存位置"},
    "保存しました": {"ko": "저장했습니다", "en-GB": "Saved", "zh-TW": "已儲存"},
    "保存したファイル": {"ko": "저장한 파일", "en-GB": "Saved files", "zh-TW": "已儲存的檔案"},
    "移動か削除されています": {
        "ko": "이동되었거나 삭제되었습니다",
        "en-GB": "Moved or deleted",
        "zh-TW": "已移動或刪除",
    },
    "できたファイルは「ダウンロード」フォルダーに保存されます。「開く」ですぐ再生でき、下の一覧から前に作ったものも開けます": {
        "ko": "만든 파일은 ‘다운로드’ 폴더에 저장됩니다. ‘열기’로 바로 재생할 수 있고, 아래 목록에서 전에 만든 파일도 열 수 있습니다",
        "en-GB": "Finished files are saved in your Downloads folder. “Open” plays one straight away, and the list below opens the ones you made before",
        "zh-TW": "完成的檔案會儲存在「下載」資料夾。按「開啟」即可播放，也能從下方列表開啟之前製作的檔案",
    },
    "この端末で最近作ったもの": {
        "ko": "이 기기에서 최근에 만든 파일",
        "en-GB": "Made on this device recently",
        "zh-TW": "最近在這台裝置上製作的檔案",
    },
    "貼り付けを読めませんでした。欄に長押しで貼ってください。": {
        "ko": "붙여 넣을 내용을 읽지 못했습니다. 입력란을 길게 눌러 붙여 넣어 주세요.",
        "en-GB": "Could not read the clipboard. Press and hold the box to paste instead.",
        "zh-TW": "無法讀取剪貼簿。請長按欄位貼上。",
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
    "YouTube が取得を一時的に止めています。しばらくしてからもう一度試してください。": {
        "ko": "YouTube가 가져오기를 일시적으로 막고 있습니다. 잠시 뒤에 다시 시도해 주세요.",
        "en-GB": "YouTube is temporarily refusing requests. Try again later.",
        "zh-TW": "YouTube 暫時拒絕請求。請稍後再試。",
    },
    "YouTube につながりませんでした。少ししてからもう一度試してください。": {
        "ko": "YouTube에 연결하지 못했습니다. 잠시 뒤에 다시 시도해 주세요.",
        "en-GB": "Could not reach YouTube. Please try again in a moment.",
        "zh-TW": "無法連上 YouTube，請稍後再試。",
    },
    "YouTube の動画のリンクから、MP3（最大 320 kbps）、M4A（元の音声のまま）か MP4（元の画質のまま、最大 8K）を作ります。変換は Windows の PC アプリ「Hangar」で、あなたの PC と回線で行います。": {
        "ko": "YouTube 동영상 링크로 MP3(최대 320 kbps), M4A(원본 음성 그대로) 또는 MP4(원본 화질 그대로, 최대 8K)를 만듭니다. 변환은 Windows PC 앱 ‘Hangar’에서 여러분의 PC와 회선으로 합니다.",
        "en-GB": "Makes an MP3 (up to 320 kbps), an M4A (the original audio) or an MP4 (the original quality, up to 8K) from a YouTube link. Conversion happens in the Windows PC app “Hangar”, on your own PC and connection.",
        "zh-TW": "用 YouTube 影片連結製作 MP3（最高 320 kbps）、M4A（保持原始音訊）或 MP4（保持原畫質，最高 8K）。轉換在 Windows PC 應用程式「Hangar」中，以你的電腦與網路進行。",
    },
    "YouTube の動画のリンクを貼ると、MP3（最大 320 kbps）、M4A（元の音声のまま）か MP4（元の画質のまま、最大 8K）を作ります。変換はこの PC で行い、上限はありません。": {
        "ko": "YouTube 동영상 링크를 붙여 넣으면 MP3(최대 320 kbps), M4A(원본 음성 그대로) 또는 MP4(원본 화질 그대로, 최대 8K)를 만듭니다. 변환은 이 PC에서 하며 제한이 없습니다.",
        "en-GB": "Paste a YouTube link to make an MP3 (up to 320 kbps), an M4A (the original audio) or an MP4 (the original quality, up to 8K). Conversion happens on this PC, with no limits.",
        "zh-TW": "貼上 YouTube 影片連結，即可製作 MP3（最高 320 kbps）、M4A（保持原始音訊）或 MP4（保持原畫質，最高 8K）。轉換在這台電腦進行，沒有上限。",
    },
    "変換は PC アプリで": {
        "ko": "변환은 PC 앱에서",
        "en-GB": "Conversion is in the PC app",
        "zh-TW": "轉換請用 PC 應用程式",
    },
    "YouTube は、データセンターにあるサーバーからの取得を断ります。そのため変換は、Windows の PC アプリ「Hangar」の中で、あなたの PC と回線で行います。": {
        "ko": "YouTube는 데이터 센터에 있는 서버의 요청을 거부합니다. 그래서 변환은 Windows PC 앱 ‘Hangar’ 안에서 여러분의 PC와 회선으로 합니다.",
        "en-GB": "YouTube refuses requests from servers in data centres. So conversion happens inside the Windows PC app “Hangar”, on your own PC and connection.",
        "zh-TW": "YouTube 會拒絕來自資料中心伺服器的請求。因此轉換是在 Windows PC 應用程式「Hangar」中，以你的電腦與網路進行。",
    },
    "PC アプリをダウンロード": {
        "ko": "PC 앱 다운로드",
        "en-GB": "Download the PC app",
        "zh-TW": "下載 PC 應用程式",
    },
    "Windows 10 / 11、無料。VAL Tracker・CoreLab・NewsBridge も同じアプリに入っています。変換の道具（ffmpeg と deno）は、最初の変換のときに自動で取ってきます。": {
        "ko": "Windows 10 / 11, 무료. VAL Tracker, CoreLab, NewsBridge도 같은 앱에 들어 있습니다. 변환 도구(ffmpeg와 deno)는 처음 변환할 때 자동으로 받아 옵니다.",
        "en-GB": "Windows 10 / 11, free. VAL Tracker, CoreLab and NewsBridge are in the same app. The conversion tools (ffmpeg and deno) are fetched automatically at the first conversion.",
        "zh-TW": "Windows 10 / 11，免費。VAL Tracker、CoreLab、NewsBridge 也在同一個應用程式中。轉換工具（ffmpeg 和 deno）會在第一次轉換時自動取得。",
    },
    "PC アプリ「Hangar」をダウンロードして開き、Y2 Converter を選ぶ": {
        "ko": "PC 앱 ‘Hangar’를 다운로드해 열고 Y2 Converter를 고른다",
        "en-GB": "Download and open the PC app “Hangar”, then choose Y2 Converter",
        "zh-TW": "下載並開啟 PC 應用程式「Hangar」，選擇 Y2 Converter",
    },
    "「ダウンロード」を押して、保存する場所を選ぶ": {
        "ko": "‘다운로드’를 누르고 저장할 위치를 고른다",
        "en-GB": "Press Download and choose where to save it",
        "zh-TW": "按「下載」並選擇儲存位置",
    },
    "変換は PC アプリ「Hangar」でできます。このサイトのサーバーは YouTube に断られるため変換しません。": {
        "ko": "변환은 PC 앱 ‘Hangar’에서 할 수 있습니다. 이 사이트의 서버는 YouTube에 거부되므로 변환하지 않습니다.",
        "en-GB": "Conversion is available in the PC app “Hangar”. This site's server does not convert, because YouTube refuses it.",
        "zh-TW": "可以在 PC 應用程式「Hangar」中轉換。本網站的伺服器會被 YouTube 拒絕，因此不進行轉換。",
    },
    "変換の道具（ffmpeg と deno）を取ってこられませんでした。ネットにつながっているか確かめて、もう一度試してください。": {
        "ko": "변환 도구(ffmpeg와 deno)를 받아 오지 못했습니다. 인터넷 연결을 확인하고 다시 시도해 주세요.",
        "en-GB": "Could not fetch the conversion tools (ffmpeg and deno). Check that you are online and try again.",
        "zh-TW": "無法取得轉換工具（ffmpeg 和 deno）。請確認網路連線後再試一次。",
    },
    "初回の準備中（変換の道具を取ってきています）": {
        "ko": "처음 한 번만 준비 중(변환 도구를 받는 중)",
        "en-GB": "First-time setup (fetching the conversion tools)",
        "zh-TW": "首次準備中（正在取得轉換工具）",
    },
    "変換の道具（ffmpeg）が見つかりません。": {
        "ko": "변환 도구(ffmpeg)를 찾을 수 없습니다.",
        "en-GB": "The conversion tool (ffmpeg) was not found.",
        "zh-TW": "找不到轉換工具（ffmpeg）。",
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
    "「ダウンロード」を押す。ファイルは 30 分でサーバーから消えます": {
        "ko": "‘다운로드’를 누릅니다. 파일은 30분 뒤 서버에서 지워집니다",
        "en-GB": "Press Download. The file is deleted from the server after 30 minutes",
        "zh-TW": "按「下載」。檔案 30 分鐘後會從伺服器刪除",
    },
    # --- 上限 ---
    "{minutes} 分": {"ko": "{minutes}분", "en-GB": "{minutes} min", "zh-TW": "{minutes} 分鐘"},
    "30 分": {"ko": "30분", "en-GB": "30 min", "zh-TW": "30 分鐘"},
    # --- 変換のしかた診断（/survey。設問と結果の文は static/js/survey-data.js） ---
    "変換のしかた診断": {"ko": "변환 방식 진단", "en-GB": "Which format for me?", "zh-TW": "轉檔方式診斷"},
    "迷ったら、変換のしかた診断で選ぶ": {
        "ko": "고민된다면 변환 방식 진단으로 고르기",
        "en-GB": "Not sure? Find the format for you",
        "zh-TW": "拿不定主意？用轉檔方式診斷來選",
    },
    "使いみち、開く機器、これまでに困ったことの 7 問から、合う形式と設定がわかります。": {
        "ko": "용도, 여는 기기, 지금까지 곤란했던 점을 묻는 7문항으로 맞는 형식과 설정을 알 수 있습니다.",
        "en-GB": "Seven questions about what it is for, where you will play it and what has gone wrong before, and you get the format and settings that suit you.",
        "zh-TW": "回答用途、播放裝置與遇過的困擾共 7 題，就能知道適合的格式與設定。",
    },
    "この診断は JavaScript を使います。": {
        "ko": "이 진단은 JavaScript를 사용합니다.",
        "en-GB": "This quiz needs JavaScript.",
        "zh-TW": "這項診斷需要 JavaScript。",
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
    "bot": "YouTube が取得を一時的に止めています。しばらくしてからもう一度試してください。",
    "network": "YouTube につながりませんでした。少ししてからもう一度試してください。",
    "ffmpeg": "変換の道具（ffmpeg）が見つかりません。",
    "app_only": "変換は PC アプリ「Hangar」でできます。このサイトのサーバーは YouTube に断られるため変換しません。",
    "tools": "変換の道具（ffmpeg と deno）を取ってこられませんでした。ネットにつながっているか確かめて、もう一度試してください。",
    "gone": "ファイルは消えました。もう一度変換してください。",
    "bad_option": "選んだ形式か画質が正しくありません。",
    "other": "変換できませんでした。別の画質を選ぶか、少ししてからもう一度試してください。",
    "offline": "サーバーにつながりませんでした。",
}
