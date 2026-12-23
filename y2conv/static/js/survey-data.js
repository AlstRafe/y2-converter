// Y2 Converter の設問診断（/survey）。形は survey.js の先頭。文は [日本語, 한국어, English, 繁體中文]。
window.SURVEY = {
  key: "/y2",
  title: ["変換のしかた診断", "변환 방식 진단", "Which format for me?", "轉檔方式診斷"],
  groups: [
    { id: "use", name: ["使いみち", "용도", "What you use it for", "用途"] },
    { id: "care", name: ["大事にしていること", "중요하게 여기는 것", "What matters to you", "重視的事"] },
  ],
  axes: [
    { id: "music", group: "use", name: ["音楽を聴く", "음악 듣기", "Listening to music", "聽音樂"] },
    { id: "talk", group: "use", name: ["話や講義を聴く", "이야기나 강의 듣기", "Talks and lectures", "聽談話與課程"] },
    { id: "watch", group: "use", name: ["動画を見る", "동영상 보기", "Watching video", "看影片"] },
    { id: "work", group: "use", name: ["編集や記録に使う", "편집이나 기록에 쓰기", "Editing and keeping records", "剪輯與留存"] },
    { id: "quality", group: "care", name: ["音質・画質", "음질·화질", "Quality", "音質與畫質"] },
    { id: "size", group: "care", name: ["容量の小ささ", "작은 용량", "Small files", "檔案小"] },
    { id: "compat", group: "care", name: ["どの機器でも開ける", "어떤 기기에서도 열림", "Plays anywhere", "任何裝置都能播"] },
    { id: "tidy", group: "care", name: ["曲名や並びの整理", "곡명과 정리", "Tidy names and tags", "曲名與整理"] },
  ],
  questions: [
    {
      id: "what",
      pick: 2,
      text: ["変換したいのは、どんな動画ですか", "변환하고 싶은 것은 어떤 동영상입니까?", "What kind of video do you want to convert?", "你想轉換哪一種影片？"],
      options: [
        { id: "song", text: ["自分の演奏や、使ってよい曲", "내 연주나 써도 되는 곡", "My own playing, or music I may use", "自己的演奏或可以使用的歌曲"], add: { music: 3, tidy: 1 } },
        { id: "lecture", text: ["講義、講演、ラジオのような話", "강의, 강연, 라디오 같은 이야기", "Lectures, talks and radio-style shows", "課程、演講、廣播類談話"], add: { talk: 3, size: 1 } },
        { id: "own", text: ["自分のチャンネルの動画", "내 채널의 동영상", "Videos from my own channel", "自己頻道的影片"], add: { work: 3, quality: 1 }, lean: { plan: 1 } },
        { id: "view", text: ["移動中に見たい動画", "이동 중에 보고 싶은 동영상", "Videos to watch on the move", "想在移動時看的影片"], add: { watch: 3, compat: 1 } },
      ],
    },
    {
      id: "where",
      text: ["できたファイルは、おもにどこで開きますか", "완성된 파일은 주로 어디에서 엽니까?", "Where will you mostly open the file?", "轉好的檔案主要在哪裡開啟？"],
      options: [
        { id: "phone", text: ["スマホ", "스마트폰", "A phone", "手機"], add: { size: 1, compat: 1 } },
        { id: "car", text: ["車や古い音楽プレーヤー", "자동차나 오래된 음악 플레이어", "The car or an older music player", "車上或舊款音樂播放器"], add: { compat: 3 } },
        { id: "pc", text: ["PC", "PC", "A PC", "電腦"], add: { quality: 1, work: 1 } },
        { id: "tv", text: ["テレビや大きな画面", "TV나 큰 화면", "A TV or big screen", "電視或大螢幕"], add: { watch: 1, quality: 2 } },
        { id: "edit", text: ["動画や音声の編集ソフト", "동영상이나 음성 편집 소프트웨어", "Video or audio editing software", "影音剪輯軟體"], add: { work: 2, quality: 2 } },
      ],
    },
    {
      id: "trade",
      text: ["どちらかを選ぶなら", "둘 중 하나를 고른다면?", "If you had to choose", "如果只能選一個"],
      options: [
        { id: "best", text: ["容量が大きくても、いちばんよい音と画質", "용량이 커도 가장 좋은 음질과 화질", "The best sound and picture, however big", "檔案大也沒關係，要最好的音質畫質"], add: { quality: 3 }, lean: { depth: 1 } },
        { id: "small", text: ["違いがわかりにくい程度なら、小さいほう", "차이를 알기 어렵다면 작은 쪽", "Smaller, if I can hardly tell the difference", "聽看不太出差別的話，選小的"], add: { size: 3 } },
        { id: "safe", text: ["どの機器でも確実に開けるほう", "어떤 기기에서도 확실히 열리는 쪽", "Whatever is sure to open anywhere", "任何裝置都一定打得開的"], add: { compat: 3 } },
      ],
    },
    {
      id: "many",
      text: ["1 回に変換する本数は", "한 번에 변환하는 개수는?", "How many do you convert at a time?", "一次會轉幾部？"],
      options: [
        { id: "one", text: ["必要なときに 1 本", "필요할 때 하나", "One, when I need it", "需要時轉一部"], add: {}, lean: { steady: -1, plan: -1 } },
        { id: "some", text: ["まとめて数本から数十本", "한꺼번에 몇 개에서 수십 개", "A few to a few dozen together", "一次數部到數十部"], add: { tidy: 1 }, lean: { plan: 1 } },
        { id: "list", text: ["再生リストを丸ごと", "재생목록 전체", "Whole playlists", "整個播放清單"], add: { tidy: 2 }, lean: { plan: 1 } },
        { id: "feed", text: ["増えた分を、そのつど", "늘어난 만큼 그때마다", "New ones as they are added", "有新增的就轉"], add: { tidy: 1 }, lean: { steady: 2 } },
      ],
    },
    {
      id: "part",
      text: ["動画のうち、使うのは", "동영상에서 쓰는 부분은?", "How much of the video do you use?", "影片中你會用到的部分是？"],
      options: [
        { id: "all", text: ["全部", "전부", "All of it", "全部"], add: {} },
        { id: "cut", text: ["一部だけ切り出したい", "일부만 잘라내고 싶다", "I only want a section", "只想擷取一段"], add: { work: 1 }, lean: { depth: 1 } },
        { id: "sound", text: ["音だけあればいい", "소리만 있으면 된다", "Just the sound", "只要聲音就好"], add: { music: 1, talk: 1, size: 1 } },
      ],
    },
    {
      id: "order",
      text: ["ファイルの整理は、どうしていますか", "파일 정리는 어떻게 하고 있습니까?", "How do you keep files in order?", "你怎麼整理檔案？"],
      options: [
        { id: "tag", text: ["曲名・アーティスト・ジャケットまでそろえる", "곡명, 아티스트, 재킷까지 맞춘다", "Titles, artists and covers all in place", "曲名、演出者、封面都整理好"], add: { tidy: 3 }, lean: { check: 1, plan: 1 } },
        { id: "folder", text: ["フォルダーを分けるだけ", "폴더만 나눈다", "Just separate folders", "只分資料夾"], add: { tidy: 1 }, lean: { plan: 1 } },
        { id: "search", text: ["必要なときに検索する", "필요할 때 검색한다", "I search when I need something", "需要時再搜尋"], add: {}, lean: { plan: -1 } },
        { id: "no", text: ["ダウンロードのフォルダーに入れたまま", "다운로드 폴더에 넣은 채로 둔다", "They stay in Downloads", "一直放在下載資料夾"], add: {}, lean: { plan: -2 } },
      ],
    },
    {
      id: "pain",
      pick: 2,
      text: ["これまでに困ったことは", "지금까지 곤란했던 점은?", "What has gone wrong before?", "之前遇過什麼困擾？"],
      options: [
        { id: "open", text: ["スマホやテレビで再生できなかった", "스마트폰이나 TV에서 재생되지 않았다", "It wouldn't play on my phone or TV", "手機或電視無法播放"], add: {} },
        { id: "full", text: ["容量がいっぱいになった", "용량이 가득 찼다", "I ran out of space", "容量滿了"], add: {} },
        { id: "bad", text: ["音や画質が思ったより悪かった", "음질이나 화질이 생각보다 나빴다", "It looked or sounded worse than expected", "音質或畫質比想像中差"], add: {} },
        { id: "slow", text: ["本数が多くて手間がかかった", "개수가 많아 번거로웠다", "Too many to do one by one", "數量太多很麻煩"], add: {} },
        { id: "none", text: ["とくにない", "딱히 없다", "Nothing in particular", "沒有特別的困擾"], add: {} },
      ],
    },
  ],
  types: [
    { when: { pick: ["where.car"] }, choice: { format: "mp3", bitrate: 320, height: "", compat: false }, name: ["MP3 が合う人", "MP3가 맞는 사람", "MP3 is for you", "適合 MP3 的人"], body: ["車や古いプレーヤーは MP3 しか読めないことがあります。320 kbps にしておけば、音の差はほとんど気になりません。", "자동차나 오래된 플레이어는 MP3만 읽을 때가 있습니다. 320 kbps로 해 두면 음질 차이는 거의 신경 쓰이지 않습니다.", "Cars and older players sometimes read only MP3. At 320 kbps you will hardly notice a difference.", "車用音響與舊播放器有時只能讀 MP3。選 320 kbps，幾乎聽不出差別。"] },
    { axis: "music", choice: { format: "m4a", bitrate: 320, height: "", compat: false }, name: ["M4A が合う人", "M4A가 맞는 사람", "M4A is for you", "適合 M4A 的人"], body: ["元の音声を作り直さずに取り出すので、音が変わらず、変換も速く終わります。最近のスマホ・PC ならそのまま再生できます。", "원래 음성을 다시 만들지 않고 꺼내므로 소리가 달라지지 않고 변환도 빨리 끝납니다. 요즘 스마트폰과 PC라면 그대로 재생됩니다.", "It takes out the original sound without re-encoding, so nothing changes and it is quick. Recent phones and PCs play it as it is.", "直接取出原始聲音，不重新編碼，所以音質不變、轉檔也快。近年的手機與電腦都能直接播放。"] },
    { axis: "talk", choice: { format: "mp3", bitrate: 128, height: "", compat: false }, name: ["小さな MP3 が合う人", "작은 MP3가 맞는 사람", "A small MP3 is for you", "適合小容量 MP3 的人"], body: ["人の声なら 128 kbps で十分に聞き取れます。320 kbps の半分以下の容量なので、長い講義を何本も持ち歩けます。", "사람 목소리는 128 kbps로도 충분히 알아들을 수 있습니다. 320 kbps의 절반 이하 용량이라 긴 강의를 여러 개 갖고 다닐 수 있습니다.", "Speech is clear at 128 kbps, and at less than half the size of 320 kbps you can carry many long lectures.", "人聲用 128 kbps 就聽得很清楚，容量不到 320 kbps 的一半，可以帶著好幾堂長課程。"] },
    { axis: "watch", choice: { format: "mp4", bitrate: 320, height: "", compat: true }, name: ["互換性重視の MP4 が合う人", "호환성 우선 MP4가 맞는 사람", "A compatible MP4 is for you", "適合高相容 MP4 的人"], body: ["H.264 + AAC の 1080p なら、iPhone の写真アプリや古いテレビでも開けます。4K の大きな画面で見るときだけ、互換性の指定を外してください。", "H.264 + AAC의 1080p라면 iPhone 사진 앱이나 오래된 TV에서도 열립니다. 4K 큰 화면으로 볼 때만 호환성 지정을 해제하세요.", "1080p in H.264 and AAC opens in the iPhone's Photos app and on older TVs. Turn compatibility off only for a big 4K screen.", "H.264 + AAC 的 1080p，在 iPhone 照片 App 與舊電視都能開。只有要用 4K 大螢幕看時，再取消相容性選項。"] },
    { axis: "work", choice: { format: "mp4", bitrate: 320, height: "", compat: false }, name: ["元の画質の MP4 が合う人", "원본 화질 MP4가 맞는 사람", "A full-quality MP4 is for you", "適合原始畫質 MP4 的人"], body: ["編集で書き出すたびに画質は落ちるので、もとは最高画質で残しておくほうが安全です。必要な場面だけなら、切り出しで時間も容量も減らせます。", "편집해서 내보낼 때마다 화질은 떨어지므로 원본은 최고 화질로 남겨 두는 편이 안전합니다. 필요한 장면만이라면 잘라내기로 시간과 용량을 줄일 수 있습니다.", "Every export loses some quality, so keep the source at its best. If you need only one scene, cutting it out saves time and space.", "每次剪輯輸出都會損失畫質，所以原始檔最好保留最高畫質。只需要某個片段的話，擷取可以省下時間和容量。"] },
  ],
  gaps: [
    { when: { pick: "pain.open" }, name: ["再生できないとき", "재생되지 않을 때", "When it won't play", "無法播放時"], text: ["MP4 は「互換性を優先」、音声は MP3 にすると、ほとんどの機器で開けます。", "MP4는 ‘호환성 우선’, 음성은 MP3로 하면 대부분의 기기에서 열립니다.", "Choose the compatible MP4 for video and MP3 for sound; nearly everything opens those.", "影片選「相容性優先」的 MP4，聲音選 MP3，幾乎所有裝置都能開。"] },
    { when: { pick: "pain.full" }, name: ["容量が足りないとき", "용량이 부족할 때", "When space runs out", "容量不足時"], text: ["話は 128 kbps、動画は 720p に下げると、見た目や聞こえ方をあまり変えずに小さくできます。", "이야기는 128 kbps, 동영상은 720p로 낮추면 보고 듣는 느낌을 크게 바꾸지 않고 줄일 수 있습니다.", "Dropping speech to 128 kbps and video to 720p makes files much smaller without changing much.", "談話用 128 kbps、影片降到 720p，就能在差異不大的情況下縮小檔案。"] },
    { when: { pick: "pain.bad" }, name: ["音や画質が悪いとき", "음질이나 화질이 나쁠 때", "When the quality is poor", "音質畫質不佳時"], text: ["元の動画より良くはなりません。変換する前に、元の画質がどこまであるかを見てください。", "원본 동영상보다 좋아지지는 않습니다. 변환하기 전에 원본 화질이 어디까지 있는지 확인하세요.", "A file can't be better than its source. Check the highest quality on offer before converting.", "不可能比原始影片更好。轉檔前先確認原始畫質最高到多少。"] },
    { when: { pick: ["pain.slow", "many.list", "many.feed"] }, name: ["本数が多いとき", "개수가 많을 때", "When there are many", "數量很多時"], text: ["PC アプリの「まとめて変換」と「再生リストを見回る」で、1 本ずつ貼る手間がなくなります。", "PC 앱의 ‘한꺼번에 변환’과 ‘재생목록 지켜보기’로 하나씩 붙여 넣는 수고가 없어집니다.", "Batch conversion and playlist watching in the PC app save you pasting links one by one.", "用 PC 應用程式的「批次轉換」與「追蹤播放清單」，就不用一個一個貼連結。"] },
  ],
  advice: [
    { text: ["形式ごとの音質・画質・容量の違いは、最初のページの表で見られます。", "형식별 음질, 화질, 용량의 차이는 첫 페이지의 표에서 볼 수 있습니다.", "The first page has a table comparing the formats' quality and size.", "首頁的表格可以比較各格式的音質、畫質與容量。"], label: ["形式の違いを見る", "형식 차이 보기", "Compare the formats", "查看格式差異"], href: "/#quality" },
    { text: ["リンクを貼って変換を始めます。", "링크를 붙여 넣고 변환을 시작합니다.", "Paste a link and start converting.", "貼上連結開始轉檔。"], label: ["変換のページへ", "변환 페이지로", "Go to the converter", "前往轉檔頁面"], href: "/" },
  ],
};
