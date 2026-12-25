// 手元のファイルをブラウザーの中だけで変換する（サーバーへは送らない）。部品は vendor/media.js（Mediabunny と LAME、
// tools/media.mjs）で、ファイルが選ばれたときに初めて読み込む。画面のことは deck.js。
//   Local.open(file)            長さ・曲名・ジャケット・中の映像と音声
//   Local.scan(source, onMore)  音の形（1 秒に 20 本）と、音量をそろえるための大きさ（BS.1770）
//   Local.limits(source)        作れない形式とその理由
//   Local.size(source, how)     できるファイルの大きさの目安
//   Local.fit(source, how)      「送る」: 決めた MB に収まる映像の大きさと品質（収まらなければ null）
//   Local.make(source, how, onProgress) → { done, stop }
//   Local.join(parts, how, onProgress)  何本かをつないで 1 本に → { done, stop }
//   Local.sample(name)          見本の音（その場で作る）
//   Local.zip(files)            まとめて保存（ZIP、圧縮なし）
(() => {
  "use strict";
  /** 音の形: 1 秒に何本か。 */
  const RATE = 20;
  /** そろえる先の音量（LUFS）と、超えない山（-1 dB）。 */
  const TARGET = -14;
  const CEILING = 10 ** (-1 / 20);
  const FADE_IN = 0.5;
  const FADE_OUT = 2;
  /** 1 つのファイルとしてブラウザーに持たせる上限（ArrayBuffer は 2 GB まで）。 */
  const MOST = 1.8e9;
  /** AudioDecoder の無いブラウザー（iOS 18 まで）で、丸ごと読んで解く上限。 */
  const WHOLE = 300e6;

  let place = {};
  let loading = null;

  /** 部品を読み込む（1 度だけ）。 */
  function parts() {
    loading ??= import(place.media).then(async (m) => {
      // Worker は置いたファイルから（CSP で blob: を許さない）
      globalThis[Symbol.for("mediabunny:workerUrl")] = place.help;
      globalThis[Symbol.for("@mediabunny/mp3-encoder:workerUrl")] = place.mp3;
      globalThis[Symbol.for("@mediabunny/aac-encoder:workerUrl")] = place.aac;
      // MP3 はいつも LAME で。ブラウザーのもの（Linux の WebKit）は、選んだ kbps を守らない
      m.registerMp3Encoder();
      // Firefox と Linux のブラウザーには AAC のエンコーダーが無い（本体は使うときに初めて読み込む）
      if (!(await m.canEncodeAudio("aac"))) m.registerAacEncoder();
      return m;
    });
    loading.catch(() => (loading = null)); // 回線の失敗: 次に選んだときにもう一度
    return loading;
  }

  const fail = (code) => Object.assign(new Error(code), { code });

  // --- 開く -------------------------------------------------------------------

  async function open(file) {
    const m = await parts();
    const input = new m.Input({ source: new m.BlobSource(file), formats: m.ALL_FORMATS });
    if (!(await input.canRead())) throw fail("unreadable");
    const [audio, video, tags] = await Promise.all([
      input.getPrimaryAudioTrack(),
      input.getPrimaryVideoTrack(),
      input.getMetadataTags().catch(() => ({})),
    ]);
    if (!audio && !video) throw fail("unreadable");
    const duration = await input.computeDuration();
    if (!(duration > 0)) throw fail("unreadable");
    const source = { file, input, duration, tags, audio: null, video: null, peaks: null };
    if (audio) {
      const stats = await audio.computePacketStats(200);
      source.audio = {
        track: audio,
        codec: await audio.getCodec(),
        channels: await audio.getNumberOfChannels(),
        rate: await audio.getSampleRate(),
        bitrate: stats.averageBitrate,
        streams: "AudioDecoder" in window && (await audio.canDecode()),
      };
    }
    if (video) {
      source.video = {
        track: video,
        codec: await video.getCodec(),
        width: await video.getDisplayWidth(),
        height: await video.getDisplayHeight(),
        rate: (await video.computePacketStats(120)).averagePacketRate,
        decodes: await video.canDecode(),
      };
    }
    const front = (tags.images || []).find((image) => image.kind === "coverFront") || (tags.images || [])[0];
    source.image = front ? new Blob([front.data], { type: front.mimeType }) : null;
    return source;
  }

  // --- 音を読む ---------------------------------------------------------------

  /** ファイル全体を一度に解く（AudioDecoder が無いか、その音声を知らないブラウザー）。 */
  async function whole(source) {
    if (source.decoded) return source.decoded;
    if (source.file.size > WHOLE) throw fail("too_big");
    try {
      const context = new OfflineAudioContext(2, 1, 48000);
      source.decoded = await context.decodeAudioData(await source.file.arrayBuffer());
    } catch {
      throw fail("no_decoder");
    }
    return source.decoded;
  }

  /** 音声を先頭から順に { buffer, at } で。 */
  async function* sound(source) {
    if (source.audio.streams) {
      const m = await parts();
      for await (const piece of new m.AudioBufferSink(source.audio.track).buffers())
        yield { buffer: piece.buffer, at: piece.timestamp };
      return;
    }
    yield { buffer: await whole(source), at: 0 };
  }

  /** BS.1770 の K 特性（2 段のフィルター）の係数。サンプリング周波数ごとに計算する。 */
  function weighting(rate) {
    const shelf = Math.tan((Math.PI * 1681.974450955533) / rate);
    const vh = 10 ** (3.999843853973347 / 20);
    const vb = vh ** 0.4996667741545416;
    const q1 = 0.7071752369554196;
    const a = 1 + shelf / q1 + shelf * shelf;
    const pass = Math.tan((Math.PI * 38.13547087602444) / rate);
    const q2 = 0.5003270373238773;
    const b = 1 + pass / q2 + pass * pass;
    return [
      [
        (vh + (vb * shelf) / q1 + shelf * shelf) / a,
        (2 * (shelf * shelf - vh)) / a,
        (vh - (vb * shelf) / q1 + shelf * shelf) / a,
        (2 * (shelf * shelf - 1)) / a,
        (1 - shelf / q1 + shelf * shelf) / a,
      ],
      [1, -2, 1, (2 * (pass * pass - 1)) / b, (1 - pass / q2 + pass * pass) / b],
    ];
  }

  /** 音の形と、0.1 秒ごとの大きさを測る。``onMore(fraction)``: 途中経過（形は source.peaks に入っていく）。 */
  async function scan(source, onMore) {
    const count = Math.max(1, Math.ceil(source.duration * RATE));
    source.peaks = new Float32Array(count);
    const tenths = new Float64Array(Math.ceil(source.duration * 10) + 1);
    const memory = [];
    let filters = null;
    let last = performance.now();
    for await (const { buffer, at } of sound(source)) {
      if (source.closed) return;
      const rate = buffer.sampleRate;
      filters ??= weighting(rate);
      const [f, g] = filters;
      for (let c = 0; c < Math.min(2, buffer.numberOfChannels); c++) {
        const data = buffer.getChannelData(c);
        const s = (memory[c] ??= new Float64Array(8));
        for (let i = 0; i < data.length; i++) {
          const x = data[i];
          const y = f[0] * x + f[1] * s[0] + f[2] * s[1] - f[3] * s[2] - f[4] * s[3];
          s[1] = s[0];
          s[0] = x;
          s[3] = s[2];
          s[2] = y;
          const z = y - 2 * s[4] + s[5] - g[3] * s[6] - g[4] * s[7];
          s[5] = s[4];
          s[4] = y;
          s[7] = s[6];
          s[6] = z;
          const t = at + i / rate;
          const slot = (t * RATE) | 0;
          const size = x < 0 ? -x : x;
          if (size > source.peaks[slot]) source.peaks[slot] = size;
          const tenth = (t * 10) | 0;
          if (tenth < tenths.length) tenths[tenth] += (z * z) / (rate / 10);
        }
      }
      if (performance.now() - last > 60) {
        onMore?.(Math.min(1, (at + buffer.duration) / source.duration));
        await new Promise((resolve) => setTimeout(resolve)); // 画面を止めない
        last = performance.now();
      }
    }
    source.tenths = tenths;
    onMore?.(1);
  }

  /** ``start``〜``end`` の音量（LUFS）。0.4 秒ずつの平均から、静かなところを除いて。 */
  function loudness(source, start, end) {
    if (!source.tenths) return null;
    const part = source.tenths.subarray(Math.floor(start * 10), Math.max(1, Math.ceil(end * 10)));
    const blocks = [];
    for (let i = 0; i + 4 <= part.length; i++) blocks.push((part[i] + part[i + 1] + part[i + 2] + part[i + 3]) / 4);
    if (!blocks.length) blocks.push(part.reduce((sum, x) => sum + x, 0) / part.length);
    const level = (power) => -0.691 + 10 * Math.log10(power);
    const mean = (list) => list.reduce((sum, x) => sum + x, 0) / list.length;
    const heard = blocks.filter((power) => level(power) > -70);
    if (!heard.length) return null;
    const gate = level(mean(heard)) - 10;
    return level(mean(heard.filter((power) => level(power) > gate)));
  }

  function highest(source, start, end) {
    let top = 0;
    for (let i = Math.floor(start * RATE); i < Math.min(source.peaks.length, Math.ceil(end * RATE)); i++)
      top = Math.max(top, source.peaks[i]);
    return top;
  }

  /** 音量をそろえるための倍率。歪まない（山が -1 dB を超えない）ところまで。 */
  function gain(source, start, end) {
    const now = loudness(source, start, end);
    if (now === null) return 1;
    return Math.min(10 ** ((TARGET - now) / 20), CEILING / Math.max(highest(source, start, end), 1e-4));
  }

  /** 前後の無音を除いた範囲。いちばん大きい音の 1%（-40 dB）より小さいところを無音とする。 */
  function heard(source) {
    const { peaks } = source;
    const floor = Math.max(0.0015, highest(source, 0, source.duration) * 0.01);
    let first = 0;
    let last = peaks.length - 1;
    while (first < last && peaks[first] < floor) first++;
    while (last > first && peaks[last] < floor) last--;
    return [Math.max(0, first / RATE - 0.1), Math.min(source.duration, (last + 1) / RATE + 0.2)];
  }

  // --- 作る -------------------------------------------------------------------

  /** 使いみちごとの中身。reads: 音声を解いて作り直す（音量とフェードを付けられる）。 */
  const USES = {
    mp3: { ext: "mp3", reads: true },
    voice: { ext: "mp3", reads: true, bitrate: 64, channels: 1 },
    ring: { ext: "mp3", reads: true, bitrate: 192 },
    wav: { ext: "wav", reads: true },
    m4a: { ext: "m4a" },
    mp4: { ext: "mp4", video: true },
    tv: { ext: "mp4", video: true },
    send: { ext: "mp4", video: true },
  };
  /** そのまま MP4 に入れられる映像と音声。 */
  const FITS = { video: ["avc", "hevc", "vp9", "av1"], audio: ["aac", "opus", "mp3", "ac3", "eac3", "flac"] };

  /** 作れない形式 → 理由（文の種類）。 */
  async function limits(source) {
    const m = await parts();
    const no = {};
    const { audio, video } = source;
    const aac = audio && (audio.codec === "aac" || ((audio.streams || false) && (await m.canEncodeAudio("aac"))));
    if (!audio) for (const use of ["mp3", "voice", "ring", "wav", "m4a"]) no[use] = "no_sound";
    else if (!aac) no.m4a = "no_encoder";
    if (!video) no.mp4 = no.tv = no.send = "no_picture";
    else {
      if (!FITS.video.includes(video.codec) || (audio && !FITS.audio.includes(audio.codec))) no.mp4 = "no_fit";
      if (!video.decodes || (audio && !aac) || !(await m.canEncodeVideo("avc", { width: 1280, height: 720 })))
        no.tv = no.send = "no_encoder";
    }
    return no;
  }

  /** 短い辺を ``edge`` まで（長い辺はその 16/9 まで）に縮めた大きさ（偶数）。 */
  function shrunk(video, edge) {
    const [short, long] = [Math.min(video.width, video.height), Math.max(video.width, video.height)];
    const scale = Math.min(1, edge / short, (edge * 16) / 9 / long);
    const even = (n) => Math.max(2, Math.round((n * scale) / 2) * 2);
    return { width: even(video.width), height: even(video.height) };
  }

  /** 1080p までに縮めた大きさと、その映像のビットレート。 */
  function screen(video) {
    const box = shrunk(video, 1080);
    return { ...box, bitrate: Math.round(Math.max(1e6, box.width * box.height * 2.6)) };
  }

  /** 1 画素あたりのビット: これより少ないと、H.264 は四角い模様が目立つ。小さくしてでも、これを保つ。 */
  const CLEAR = 0.055;
  /** 入れ物の分と、エンコーダーが目標からずれる分を残す。 */
  const SPARE = 0.93;

  /** 「送る」（``how.limit`` MB に収める）: いちばん大きく、まだきれいに見える映像。どれも無理なら null。
   *  ゲームの録画のような 60 fps は、720p までは滑らかさを残す。もう収まっている H.264 は作り直さない（``anew`` でなければ）。 */
  function fit(source, how, anew) {
    const { video, audio, file, duration } = source;
    const span = how.end - how.start;
    const ready = video.codec === "avc" && (!audio || audio.codec === "aac") && how.start < 0.05;
    if (ready && !anew && (file.size * span) / duration < how.limit * 1e6 * 0.98)
      return { width: video.width, height: video.height, copy: true };
    const room = (how.limit * 8e6 * SPARE) / span; // 1 秒に使えるビット
    const sound = !audio ? 0 : room > 1.5e6 ? 128e3 : room > 6e5 ? 96e3 : 64e3;
    const fast = Math.min(60, video.rate || 30);
    const slow = Math.min(30, fast);
    const plans = [1080, 720, 540, 480, 360, 240].map((edge) => [edge, slow]);
    if (fast > 35) plans.unshift([1080, fast], [720, fast]);
    for (const [edge, rate] of plans) {
      const box = shrunk(video, edge);
      const pixels = box.width * box.height * (slow + (rate - slow) / 2); // 増えたコマは前と似ているので半分に数える
      if ((room - sound) / pixels < CLEAR * (edge === 240 ? 0.6 : 1)) continue;
      const most = Math.max(4e5, pixels * 0.16); // これより多くしても見分けがつかない
      return { ...box, rate, sound, bitrate: Math.round(Math.min(room - sound, most)) };
    }
    return null;
  }

  function size(source, how) {
    const span = how.end - how.start;
    const { audio, video, file, duration } = source;
    if (how.use === "send") {
      const plan = fit(source, how);
      return !plan ? 0 : plan.copy ? (file.size * span) / duration : (span * (plan.bitrate + plan.sound)) / 8;
    }
    const copied = audio && audio.codec === "aac" ? audio.bitrate : 160e3;
    if (how.use === "mp4") return (file.size * span) / duration;
    if (how.use === "tv") return (span * (screen(video).bitrate + (audio ? copied : 0))) / 8;
    if (how.use === "m4a") return (span * copied) / 8;
    if (how.use === "wav") return span * audio.rate * Math.min(2, audio.channels) * 2;
    return span * (USES[how.use].bitrate || how.bitrate) * 125;
  }

  /** 音に倍率とフェードをかける（``at``: できるファイルの中の秒。``fade`` が in か out なら、その片方だけ）。 */
  function shape(data, channels, rate, at, span, level, fade) {
    const frames = data.length / channels;
    for (let i = 0; i < frames; i++) {
      const t = at + i / rate;
      let by = level;
      if (fade)
        by *= Math.min(1, fade === "out" ? 1 : t / FADE_IN, fade === "in" ? 1 : Math.max(0, span - t) / FADE_OUT);
      for (let c = 0; c < channels; c++) {
        const k = i * channels + c;
        data[k] = Math.max(-1, Math.min(1, data[k] * by));
      }
    }
  }

  function tagsOf(source, how) {
    const said = { ...source.tags, title: how.title || undefined, artist: how.artist || undefined };
    delete said.raw; // もとの形式のもので、別の形式には書けない
    delete said.images;
    if (how.use === "wav") {
      // WAV の情報欄は西ヨーロッパの文字だけ
      for (const [key, value] of Object.entries(said))
        if (typeof value === "string" && /[^\0-\xff]/.test(value)) delete said[key];
      return said;
    }
    return how.cover ? { ...said, images: [how.cover] } : said;
  }

  /** ``how``: { use, bitrate, start, end, level, fade, title, artist, cover, limit }。つなぐときは音の形もそろえる
   *  （rate、channels）。答えの done はできたファイル（Blob）。 */
  function make(source, how, onProgress) {
    let running = null;
    let stopped = false;
    const work = async (plan) => {
      const m = await parts();
      const kind = USES[how.use];
      const about = size(source, how);
      if (about > MOST) throw fail("too_big");
      if (how.use === "send" && !plan) throw fail("too_long");
      const span = how.end - how.start;
      const target = new m.BufferTarget();
      const format =
        kind.ext === "mp3"
          ? new m.Mp3OutputFormat()
          : kind.ext === "wav"
            ? new m.WavOutputFormat()
            : new m.Mp4OutputFormat({ fastStart: about > 2e8 ? false : "in-memory" });
      const output = new m.Output({ format, target });
      const tags = tagsOf(source, how);
      const { audio, video } = source;
      const channels = kind.channels || how.channels || Math.min(2, audio ? audio.channels : 2);
      if (kind.reads && how.level && !source.tenths) await scan(source);
      const level = kind.reads && how.level ? gain(source, how.start, how.end) : 1;
      const rate =
        how.rate || (kind.ext === "mp3" && ![32000, 44100, 48000].includes(audio.rate) ? 44100 : audio?.rate);

      if (kind.reads && !audio.streams) {
        // 全部を一度に解いた音から（AudioDecoder の無いブラウザー）
        const all = await whole(source);
        const context = new OfflineAudioContext(channels, Math.ceil(span * rate), rate);
        const player = context.createBufferSource();
        player.buffer = all;
        player.connect(context.destination);
        player.start(0, how.start, span);
        const cut = await context.startRendering();
        const codec = kind.ext === "mp3" ? "mp3" : "pcm-s16";
        const track = new m.AudioBufferSource({ codec, bitrate: (kind.bitrate || how.bitrate) * 1000 });
        output.addAudioTrack(track);
        output.setMetadataTags(tags);
        await output.start();
        for (let from = 0; from < cut.length && !stopped; from += rate) {
          const length = Math.min(rate, cut.length - from);
          const piece = new AudioBuffer({ length, numberOfChannels: channels, sampleRate: rate });
          for (let c = 0; c < channels; c++) {
            const data = cut.getChannelData(c).slice(from, from + length);
            shape(data, 1, rate, from / rate, span, level, how.fade);
            piece.copyToChannel(data, c);
          }
          await track.add(piece);
          onProgress?.((from + length) / cut.length);
        }
        if (stopped) {
          await output.cancel();
          throw fail("stopped");
        }
        await output.finalize();
        return new Blob([target.buffer], { type: "audio/" + (kind.ext === "mp3" ? "mpeg" : "wav") });
      }

      const audioOptions = !kind.reads
        ? how.use === "mp4" || plan?.copy
          ? {}
          : plan
            ? { codec: "aac", bitrate: plan.sound, numberOfChannels: channels, forceTranscode: true }
            : { codec: "aac", bitrate: audio && audio.codec !== "aac" ? 192e3 : undefined }
        : {
            codec: kind.ext === "mp3" ? "mp3" : "pcm-s16",
            bitrate: kind.ext === "mp3" ? (kind.bitrate || how.bitrate) * 1000 : undefined,
            numberOfChannels: channels,
            sampleRate: rate,
            forceTranscode: true,
            process:
              level === 1 && !how.fade
                ? undefined
                : (sample) => {
                    const wide = { format: "f32", planeIndex: 0 };
                    const data = new Float32Array(sample.allocationSize(wide) / 4);
                    sample.copyTo(data, wide);
                    const { numberOfChannels, sampleRate, timestamp } = sample;
                    shape(data, numberOfChannels, sampleRate, timestamp, span, level, how.fade);
                    return new m.AudioSample({ data, format: "f32", numberOfChannels, sampleRate, timestamp });
                  },
          };
      const conversion = await m.Conversion.init({
        input: source.input,
        output,
        tracks: "primary",
        trim: { start: how.start, end: how.end },
        tags,
        showWarnings: false,
        audio: Object.fromEntries(Object.entries(audioOptions).filter(([, value]) => value !== undefined)),
        video: !kind.video
          ? { discard: true }
          : how.use === "tv"
            ? { codec: "avc", ...screen(video), fit: "contain", forceTranscode: true }
            : plan && !plan.copy
              ? {
                  codec: "avc",
                  width: plan.width,
                  height: plan.height,
                  bitrate: plan.bitrate,
                  fit: "contain",
                  forceTranscode: true,
                  ...(plan.rate < (video.rate || 30) - 1 && { frameRate: plan.rate }),
                }
              : {},
        // 途中から切っても作り直さない: 映像はいちばん近い切れ目（キーフレーム）から、AAC は 0.02 秒の単位で
        copy: how.use === "mp4" || how.use === "m4a" || plan?.copy ? { shiftTolerance: Infinity } : {},
      });
      if (!conversion.isValid) throw fail("no_encoder");
      running = conversion;
      conversion.onProgress = (done) => onProgress?.(done);
      if (stopped) throw fail("stopped");
      try {
        await conversion.execute();
      } catch (e) {
        throw stopped ? fail("stopped") : e;
      }
      const type = kind.video ? "video/mp4" : { mp3: "audio/mpeg", wav: "audio/wav", m4a: "audio/mp4" }[kind.ext];
      return new Blob([target.buffer], { type });
    };
    /** 「送る」: エンコーダーが目標を超えて、できたものが収まらなければ、その分だけ絞ってもう一度。 */
    const within = async () => {
      let plan = fit(source, how);
      for (let turn = 0; turn < 4; turn++) {
        const blob = await work(plan);
        const over = blob.size / (how.limit * 1e6);
        if (over <= 1) return blob;
        if (plan.copy) plan = fit(source, how, true);
        else plan = { ...plan, bitrate: Math.round((plan.bitrate / over) * 0.94) };
      }
      throw fail("too_long");
    };
    return {
      done: how.use === "send" ? within() : work(),
      stop() {
        stopped = true;
        running?.cancel();
      },
    };
  }

  /** つなげる使いみち。 */
  const JOINS = ["mp3", "voice", "wav"];

  /** ``jobs``: [{ source, start, end }] を、``how`` の形でひとつながりの 1 本に。それぞれを同じ形（音の数と細かさ）で
   *  作ってから、できた音の束をそのまま順に入れる（つなぐときには作り直さない）。 */
  function join(jobs, how, onProgress) {
    const total = jobs.reduce((sum, job) => sum + job.end - job.start, 0);
    const rates = new Set(jobs.map(({ source }) => source.audio.rate));
    const [rate] = rates;
    const same = {
      rate: rates.size === 1 && [32000, 44100, 48000].includes(rate) ? rate : 48000,
      channels: Math.min(2, Math.max(...jobs.map(({ source }) => source.audio.channels))),
    };
    let running = null;
    let stopped = false;
    const work = async () => {
      const m = await parts();
      const pieces = [];
      let past = 0;
      for (const [index, { source, start, end }] of jobs.entries()) {
        if (stopped) throw fail("stopped");
        // フェードは、できた 1 本の始めと終わりだけ（継ぎ目では音を落とさない）
        const fade = how.fade && (index === 0 ? "in" : index === jobs.length - 1 && "out");
        const part = { ...how, ...same, start, end, fade, title: "", artist: "", cover: null };
        running = make(source, part, (done) => onProgress?.((past + done * (end - start)) / total));
        pieces.push(await running.done);
        past += end - start;
      }
      const wav = USES[how.use].ext === "wav";
      const target = new m.BufferTarget();
      const output = new m.Output({ format: wav ? new m.WavOutputFormat() : new m.Mp3OutputFormat(), target });
      const track = new m.EncodedAudioPacketSource(wav ? "pcm-s16" : "mp3");
      output.addAudioTrack(track);
      output.setMetadataTags(tagsOf(jobs[0].source, how));
      await output.start();
      let at = 0;
      for (const piece of pieces) {
        const input = new m.Input({ source: new m.BlobSource(piece), formats: m.ALL_FORMATS });
        const sound = await input.getPrimaryAudioTrack();
        const decoderConfig = await sound.getDecoderConfig();
        let from = null;
        let to = 0;
        for await (const packet of new m.EncodedPacketSink(sound).packets()) {
          from ??= packet.timestamp;
          to = packet.timestamp + packet.duration - from;
          await track.add(packet.clone({ timestamp: at + packet.timestamp - from }), { decoderConfig });
        }
        at += to;
      }
      if (stopped) throw fail("stopped");
      await output.finalize();
      return new Blob([target.buffer], { type: wav ? "audio/wav" : "audio/mpeg" });
    };
    return {
      done: work(),
      stop() {
        stopped = true;
        running?.stop();
      },
    };
  }

  // --- 見本と ZIP -------------------------------------------------------------

  /** 見本の音: 前後に 1.5 秒の無音がある 24 秒の和音とメロディー（切り出しと無音の除き方を試せる）。 */
  async function sample(name) {
    const rate = 44100;
    const context = new OfflineAudioContext(2, 27 * rate, rate);
    const out = context.createGain();
    out.gain.value = 0.3;
    out.connect(context.destination);
    const note = (midi, at, length, type, loud, side) => {
      const tone = context.createOscillator();
      const volume = context.createGain();
      const pan = context.createStereoPanner();
      tone.type = type;
      tone.frequency.value = 440 * 2 ** ((midi - 69) / 12);
      pan.pan.value = side;
      volume.gain.setValueAtTime(0, at);
      volume.gain.linearRampToValueAtTime(loud, at + 0.015);
      volume.gain.exponentialRampToValueAtTime(0.001, at + length);
      tone.connect(volume).connect(pan).connect(out);
      tone.start(at);
      tone.stop(at + length);
    };
    const chords = [
      [57, 60, 64],
      [53, 57, 60],
      [48, 55, 64],
      [55, 59, 62],
    ];
    const tune = [76, 74, 72, 74, 76, 79, 76, 72, 69, 72, 74, 76, 74, 71, 67, 71];
    for (let bar = 0; bar < 12; bar++) {
      const at = 1.5 + bar * 2;
      const chord = chords[bar % 4];
      note(chord[0] - 12, at, 1.9, "triangle", 1, 0);
      chord.forEach((midi, i) => note(midi, at + i * 0.04, 1.8, "triangle", 0.45, i - 1));
      if (bar >= 2)
        for (let i = 0; i < 4; i++)
          note(tune[((bar % 4) * 4 + i) % 16], at + i * 0.5, 0.7, "sine", 0.7, i % 2 ? 0.3 : -0.3);
    }
    const made = await context.startRendering();
    const data = new Int16Array(made.length * 2);
    const [left, right] = [made.getChannelData(0), made.getChannelData(1)];
    for (let i = 0; i < made.length; i++) {
      data[i * 2] = left[i] * 32767;
      data[i * 2 + 1] = right[i] * 32767;
    }
    const head = new DataView(new ArrayBuffer(44));
    const text = (at, letters) => [...letters].forEach((c, i) => head.setUint8(at + i, c.charCodeAt(0)));
    text(0, "RIFF");
    head.setUint32(4, 36 + data.byteLength, true);
    text(8, "WAVEfmt ");
    head.setUint32(16, 16, true);
    head.setUint16(20, 1, true);
    head.setUint16(22, 2, true);
    head.setUint32(24, rate, true);
    head.setUint32(28, rate * 4, true);
    head.setUint16(32, 4, true);
    head.setUint16(34, 16, true);
    text(36, "data");
    head.setUint32(40, data.byteLength, true);
    return new File([head, data], `${name}.wav`, { type: "audio/wav" });
  }

  let table = null;
  function crc(bytes) {
    table ??= Uint32Array.from({ length: 256 }, (_, n) => {
      for (let k = 0; k < 8; k++) n = n & 1 ? 0xedb88320 ^ (n >>> 1) : n >>> 1;
      return n;
    });
    let c = ~0;
    for (let i = 0; i < bytes.length; i++) c = table[(c ^ bytes[i]) & 255] ^ (c >>> 8);
    return ~c >>> 0;
  }

  /** ``files``: [{ name, blob }]。音も映像ももう縮めてあるので、ZIP では並べるだけ。 */
  async function zip(files) {
    const body = [];
    const list = [];
    let at = 0;
    for (const { name, blob } of files) {
      const label = new TextEncoder().encode(name);
      const sum = crc(new Uint8Array(await blob.arrayBuffer()));
      const record = (central) => {
        const v = new DataView(new ArrayBuffer(central ? 46 : 30));
        let o = 0;
        const u16 = (n) => (v.setUint16(o, n, true), (o += 2));
        const u32 = (n) => (v.setUint32(o, n, true), (o += 4));
        u32(central ? 0x02014b50 : 0x04034b50);
        if (central) u16(20);
        u16(20);
        u16(0x0800); // 名前は UTF-8
        u16(0);
        u16(0);
        u16(0x21); // 1980-01-01
        u32(sum);
        u32(blob.size);
        u32(blob.size);
        u16(label.length);
        u16(0);
        if (central) {
          u16(0);
          u16(0);
          u16(0);
          u32(0);
          u32(at);
        }
        return v;
      };
      list.push(record(true), label);
      body.push(record(false), label, blob);
      at += 30 + label.length + blob.size;
    }
    const length = list.reduce((sum, part) => sum + part.byteLength, 0);
    const end = new DataView(new ArrayBuffer(22));
    end.setUint32(0, 0x06054b50, true);
    end.setUint16(8, files.length, true);
    end.setUint16(10, files.length, true);
    end.setUint32(12, length, true);
    end.setUint32(16, at, true);
    return new Blob([...body, ...list, end], { type: "application/zip" });
  }

  window.Local = {
    RATE,
    TARGET,
    USES,
    set: (urls) => (place = urls),
    open,
    scan,
    loudness,
    gain,
    heard,
    limits,
    fit,
    size,
    make,
    JOINS,
    join,
    sample,
    zip,
  };
})();
