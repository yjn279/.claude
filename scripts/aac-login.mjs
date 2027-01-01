#!/usr/bin/env node
// 使い方: aac run --domain <ホスト> --env-all -- node aac-login.mjs <ログイン画面の URL>
import { spawnSync } from "node:child_process";

const PROFILE = "Profile 5"; // ego lite の「ありす」

function fail(message) {
  console.error(`エラー: ${message}`);
  process.exit(1);
}

const [url, ...extra] = process.argv.slice(2);
if (!url || extra.length) fail("引数はログイン画面の URL 1 つです");
const { AAC_USERNAME: username, AAC_PASSWORD: password, AAC_URI: uri } = process.env;
if (!username || !password || !uri) fail("AAC_USERNAME、AAC_PASSWORD、AAC_URI が必要です");

let target, saved;
try {
  target = new URL(url);
  saved = new URL(uri.includes("://") ? uri : `https://${uri}`);
} catch {
  fail("引数または AAC_URI が URL として読めません");
}
if (target.protocol !== "https:" && !["127.0.0.1", "localhost"].includes(target.hostname))
  fail("https ではない URL には入力しません");
if (target.hostname !== saved.hostname) fail("引数の URL と AAC_URI のホストが違います");

// ego-browser の中で動く。値を含み得る例外は出力せず、どの段階で失敗したかだけを出す。
async function login({ url, origin, username, password, space }) {
  const say = (line) => console.log(`AAC:${line}`);
  let page;
  let stage = "タブの作成";
  try {
    const task = await createTaskSpace(space.name, { profileId: space.profileId });
    page = task.page("p1");
    const checkHost = async () => {
      stage = "ホストの確認（引数の URL と違うページです）";
      if (new URL(await page.url()).origin !== origin) throw new Error();
    };

    // 見えている入力欄に data-aac の目印を付け、付けた種類を返す。候補が複数なら失敗。
    const findFields = () =>
      page.evaluate(() => {
        const visible = (el) =>
          el.checkVisibility({ visibilityProperty: true, opacityProperty: true }) && !el.disabled && !el.readOnly;
        document.querySelectorAll("[data-aac]").forEach((el) => el.removeAttribute("data-aac"));
        const inputs = [...document.querySelectorAll("input")].filter(visible);
        const passwords = inputs.filter((el) => el.type === "password");
        if (passwords.length > 1) throw new Error();
        const scope = passwords[0]?.form;
        const texts = inputs.filter((el) => ["text", "email", "tel"].includes(el.type) && (!scope || el.form === scope));
        const users =
          [
            texts.filter((el) => el.autocomplete.includes("username")),
            texts.filter((el) => el.type === "email" || el.autocomplete.includes("email")),
            texts,
          ].find((list) => list.length) ?? [];
        if (users.length > 1) throw new Error();
        users[0]?.setAttribute("data-aac", "username");
        passwords[0]?.setAttribute("data-aac", "password");
        return { username: users.length === 1, password: passwords.length === 1 };
      });

    const fill = async (kind, value) => {
      await checkHost();
      stage = "入力";
      await page.fill(`css:[data-aac="${kind}"]`, value);
    };

    stage = "ページを開く";
    await page.goto(url);
    await checkHost();
    stage = "入力欄を探す";
    await page.waitForSelector('css:input:not([type="hidden"])', { state: "visible", timeout: 15000 });
    let fields = await findFields();
    if (!fields.username && !fields.password) throw new Error();
    if (fields.username) await fill("username", username);

    if (!fields.password) {
      stage = "パスワード欄を待つ";
      await page.press('css:[data-aac="username"]', "Enter");
      await page.waitForSelector('css:input[type="password"]', { state: "visible", timeout: 15000 });
      await checkHost();
      stage = "入力欄を探す";
      fields = await findFields();
      if (!fields.password) throw new Error();
    }
    await fill("password", password);
    say("入力した");

    await checkHost();
    stage = "送信";
    const before = await page.url();
    await page.press('css:[data-aac="password"]', "Enter");
    say("送信した");

    stage = "送信後の確認";
    const changed = await page
      .waitForFunction(
        (before) => location.href !== before || !document.querySelector('[data-aac="password"]')?.checkVisibility(),
        before,
        { timeout: 10000 },
      )
      .catch((error) => {
        if (!/timeout|timed out/i.test(`${error.name} ${error.message}`)) throw error;
        return false;
      });
    if (changed) await page.waitForLoadState();
    else say("送信後 10 秒たっても画面が変わらない");
    const after = new URL(await page.url());
    say(`送信後の URL: ${after.host}${after.pathname}`);
  } catch {
    say(`失敗: ${stage}`);
  } finally {
    // 画面に残った値を、後からの読み取りに備えて消す。
    await page
      ?.evaluate(
        (values) => document.querySelectorAll("input").forEach((el) => values.includes(el.value) && (el.value = "")),
        [username, password],
      )
      .catch(() => say("失敗: 入力欄の値を消せませんでした"));
  }
}

const input = {
  url: target.href,
  origin: target.origin,
  username,
  password,
  space: { name: `login ${target.hostname} ${Date.now()}`, profileId: PROFILE },
};
console.log(`タスクスペース: ${input.space.name}`);
const result = spawnSync("ego-browser", ["nodejs"], {
  input: `${login}\nawait login(${JSON.stringify(input)});`,
  env: Object.fromEntries(Object.entries(process.env).filter(([key]) => !key.startsWith("AAC_"))),
  encoding: "utf8",
  timeout: 90000,
});

const lines = (result.stdout ?? "").split("\n").filter((line) => line.startsWith("AAC:")).map((line) => line.slice(4));
lines.forEach((line) => console.log(line));
if (result.status !== 0 || !lines.length) fail(`ego-browser の実行に失敗しました（終了コード ${result.status}）`);
if (lines.some((line) => line.startsWith("失敗"))) process.exit(1);
