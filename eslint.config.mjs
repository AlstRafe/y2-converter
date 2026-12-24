// y2conv/static のスクリプト用の ESLint（npm run lint）。レイアウトは Prettier（npm run format）、
// ルールはミスを拾う。rules ブロックは News Site・Infra Game・VAL Tracker のものと同じ。
import js from "@eslint/js";
import globals from "globals";

export default [
  { ignores: ["instance/", ".venv/", "build/", "y2conv/static/vendor/"] },
  js.configs.recommended,
  {
    rules: {
      // An unused catch binding, or an argument kept for a shared signature such as (argv, ctx), is fine.
      "no-unused-vars": ["warn", { args: "none", caughtErrors: "none" }],
      "no-useless-assignment": "warn",
      "no-useless-escape": "warn",
      "preserve-caught-error": "warn",
      // Japanese text has full-width spaces.
      "no-irregular-whitespace": ["error", { skipStrings: true, skipTemplates: true, skipRegExps: true }],
      // el.textContent = el.textContent and the like go through a setter on purpose.
      "no-self-assign": ["error", { props: false }],
    },
  },
  {
    files: ["y2conv/static/**/*.js"],
    languageOptions: { sourceType: "script", globals: { ...globals.browser } },
  },
  {
    files: ["tools/**/*.mjs"],
    languageOptions: { globals: globals.node },
  },
  {
    // ブラウザーでの確認: Node と、ページの中で動く関数（evaluate）。
    files: ["tests/ui/**/*.js"],
    languageOptions: { sourceType: "commonjs", globals: { ...globals.node, ...globals.browser } },
  },
];
