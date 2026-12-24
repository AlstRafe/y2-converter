// ブラウザーの中で変換する部品（y2conv/static/vendor/）を作り直す: npm run vendor
//   media.js        Mediabunny（MPL-2.0）のうち使うものと、MP3 エンコーダーの登録
//   media.worker.js Mediabunny が裏で動かすもの（透ける部分のある WebM を解くとき）。パッケージのまま
//   lame.worker.js  LAME（LGPL-2.0）の WebAssembly。Web Worker で動く（@mediabunny/mp3-encoder のまま）
//   aac.worker.js   FFmpeg（LGPL-2.1）の AAC エンコーダー。AAC を作れないブラウザー（Firefox と Linux）だけが読み込む
// 版は package.json。できたファイルはコミットする（サイトを動かす側に Node は要らない）。
import { copyFileSync, readFileSync, writeFileSync } from "node:fs";
import { resolve } from "node:path";
import { build } from "esbuild";

const modules = resolve("node_modules");
const out = resolve("y2conv/static/vendor");
const version = JSON.parse(readFileSync(`${modules}/mediabunny/package.json`, "utf8")).version;

const wanted = [
  "ALL_FORMATS",
  "AudioBufferSink",
  "AudioBufferSource",
  "AudioSample",
  "BlobSource",
  "BufferTarget",
  "Conversion",
  "EncodedAudioPacketSource",
  "EncodedPacketSink",
  "Input",
  "Mp3OutputFormat",
  "Mp4OutputFormat",
  "Output",
  "WavOutputFormat",
  "canEncodeAudio",
  "canEncodeVideo",
];
const entry = `export { ${wanted.join(", ")} } from "mediabunny";
export { registerMp3Encoder } from "@mediabunny/mp3-encoder";
export { registerAacEncoder } from "@mediabunny/aac-encoder";`;

/** パッケージの中では Worker の中身が文字列で入っている。CSP で blob: を許さずに済むよう、置いたファイルから動かす。 */
const worker = {
  name: "worker from a file",
  setup(b) {
    b.onResolve({ filter: /^@mediabunny\/(mp3|aac)-encoder$/ }, ({ path }) => ({
      path: `${modules}/${path}/src/index.ts`,
    }));
    b.onResolve({ filter: /shared\/(mp3|aac)-misc$/ }, ({ path }) => ({
      path: `${modules}/mediabunny/dist/modules/shared/${path.split("/").at(-1)}.js`,
    }));
    b.onResolve({ filter: /encode\.worker$/ }, ({ resolveDir }) => ({
      path: resolveDir.match(/@mediabunny\/[a-z0-9]+-encoder/)[0],
      namespace: "own",
    }));
    b.onLoad({ filter: /./, namespace: "own" }, ({ path }) => ({
      contents: `export default async () => new Worker(globalThis[Symbol.for("${path}:workerUrl")]);`,
    }));
  },
};

await build({
  stdin: { contents: entry, resolveDir: resolve(".") },
  bundle: true,
  format: "esm",
  minify: true,
  target: "es2022",
  legalComments: "none",
  banner: {
    js: `/*! mediabunny, @mediabunny/mp3-encoder and @mediabunny/aac-encoder@${version} | MPL-2.0 | https://github.com/Vanilagy/mediabunny | tools/media.mjs */`,
  },
  outfile: `${out}/media.js`,
  plugins: [worker],
});
for (const [name, file] of [
  ["mp3", "lame.worker.js"],
  ["aac", "aac.worker.js"],
])
  copyFileSync(
    `${modules}/@mediabunny/${name}-encoder/dist/bundles/mediabunny-${name}-encoder.worker.js`,
    `${out}/${file}`,
  );
copyFileSync(`${modules}/mediabunny/dist/bundles/mediabunny.worker.js`, `${out}/media.worker.js`);
writeFileSync(
  `${out}/LICENSES.md`,
  `# y2conv/static/vendor

\`npm run vendor\`（tools/media.mjs）が作るファイル。手で直さない。

| ファイル         | もと                                                                              | 版     | ライセンス             |
| ---------------- | --------------------------------------------------------------------------------- | ------ | ---------------------- |
| \`media.js\`       | [Mediabunny](https://github.com/Vanilagy/mediabunny)                              | ${version} | MPL-2.0                |
| \`media.worker.js\` | [Mediabunny](https://github.com/Vanilagy/mediabunny)                              | ${version} | MPL-2.0                |
| \`lame.worker.js\` | [@mediabunny/mp3-encoder](https://github.com/Vanilagy/mediabunny)、[LAME](https://lame.sourceforge.io/) 3.100 | ${version} | MPL-2.0、LGPL-2.0（LAME） |
| \`aac.worker.js\` | [@mediabunny/aac-encoder](https://github.com/Vanilagy/mediabunny)、[FFmpeg](https://ffmpeg.org/) の libavcodec | ${version} | MPL-2.0、LGPL-2.1（FFmpeg） |
`,
);
