// ブラウザーの中で変換する部品（y2conv/static/vendor/）を作り直す: npm run vendor
//   media.js        Mediabunny（MPL-2.0）のうち使うものと、MP3 エンコーダーの登録
//   lame.worker.js  LAME（LGPL-2.0）の WebAssembly。Web Worker で動く（@mediabunny/mp3-encoder のまま）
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
  "Input",
  "Mp3OutputFormat",
  "Mp4OutputFormat",
  "Output",
  "WavOutputFormat",
  "canEncodeAudio",
  "canEncodeVideo",
];
const entry = `export { ${wanted.join(", ")} } from "mediabunny";
export { registerMp3Encoder } from "@mediabunny/mp3-encoder";`;

/** パッケージの中では Worker の中身が文字列で入っている。CSP で blob: を許さずに済むよう、置いたファイルから動かす。 */
const worker = {
  name: "worker from a file",
  setup(b) {
    b.onResolve({ filter: /^@mediabunny\/mp3-encoder$/ }, () => ({
      path: `${modules}/@mediabunny/mp3-encoder/src/index.ts`,
    }));
    b.onResolve({ filter: /shared\/mp3-misc$/ }, () => ({
      path: `${modules}/mediabunny/dist/modules/shared/mp3-misc.js`,
    }));
    b.onResolve({ filter: /encode\.worker$/ }, () => ({ path: "worker", namespace: "own" }));
    b.onLoad({ filter: /^worker$/, namespace: "own" }, () => ({
      contents: 'export default async () => new Worker(globalThis[Symbol.for("@mediabunny/mp3-encoder:workerUrl")]);',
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
    js: `/*! mediabunny@${version} + @mediabunny/mp3-encoder@${version} | MPL-2.0 | https://github.com/Vanilagy/mediabunny | tools/media.mjs */`,
  },
  outfile: `${out}/media.js`,
  plugins: [worker],
});
copyFileSync(
  `${modules}/@mediabunny/mp3-encoder/dist/bundles/mediabunny-mp3-encoder.worker.js`,
  `${out}/lame.worker.js`,
);
writeFileSync(
  `${out}/LICENSES.md`,
  `# y2conv/static/vendor

\`npm run vendor\`（tools/media.mjs）が作るファイル。手で直さない。

| ファイル         | もと                                                                              | 版     | ライセンス             |
| ---------------- | --------------------------------------------------------------------------------- | ------ | ---------------------- |
| \`media.js\`       | [Mediabunny](https://github.com/Vanilagy/mediabunny)                              | ${version} | MPL-2.0                |
| \`lame.worker.js\` | [@mediabunny/mp3-encoder](https://github.com/Vanilagy/mediabunny)、[LAME](https://lame.sourceforge.io/) 3.100 | ${version} | MPL-2.0、LGPL-2.0（LAME） |
`,
);
