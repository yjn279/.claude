// 使い方: node aac-login.mjs <プロファイル名> <ログイン画面の URL>
import { spawnSync } from "node:child_process";

function fail(message) {
  console.error(`エラー: ${message}`);
  process.exit(1);
}

const [profile, url, ...extra] = process.argv.slice(2);
if (!url || extra.length) fail("引数はプロファイル名とログイン画面の URL の 2 つです");
const target = URL.parse(url);
if (target?.protocol !== "https:" && !["127.0.0.1", "localhost"].includes(target?.hostname))
  fail("https の URL を指定してください");

// aac の出力は認証情報を含み得る。読めないときは中身を表示しない。承認は 60 秒まで待つ。
const query = `${profile} ${target.hostname}`;
const aac = spawnSync("aac", ["connect", "--domain", query, "--output", "json", "--timeout", "60"], {
  encoding: "utf8",
  stdio: ["ignore", "pipe", "inherit"],
});
let reply;
try {
  reply = JSON.parse(aac.stdout);
} catch {}
if (!reply?.success)
  fail(
    `「${query}」の認証情報を取得できません。Bitwarden に合う登録が 1 件だけあるか、aac listen の画面で承認されたかを確かめてください` +
      `（${reply?.error?.message ?? aac.error?.message ?? "aac の出力なし"}）`,
  );
const { username, password, uri } = reply.credential;
if (!username || !password || URL.parse(uri)?.origin !== target.origin)
  fail(`Bitwarden の登録にユーザー名とパスワードを入れ、URI を ${target.origin} にしてください`);

// ego-browser の中で動く。例外は値を含み得るので表示せず、どの段階で失敗したかだけを返す。
async function login({ profile, url, username, password }) {
  const { origin, hostname } = new URL(url);
  let task, result;
  let stage = "指定した名前のプロファイルがありません";
  try {
    const { id } = (await profiles()).find((p) => p.name === profile);
    stage = "ページを開けません";
    task = await createTaskSpace(`login ${hostname} ${Date.now()}`, { profileId: id });
    const page = task.page("p1");
    await page.goto(url);

    // 見えている入力欄に data-aac の目印を付ける。目当ての欄がまだなければ false、候補が複数なら失敗する。
    const find = (needsPassword) => {
      const shown = [...document.querySelectorAll("input:not(:disabled, [readonly])")].filter((el) =>
        el.checkVisibility({ visibilityProperty: true, opacityProperty: true }),
      );
      const only = (list) => {
        if (list.length > 1) throw new Error();
        return list[0];
      };
      const password = only(shown.filter((el) => el.type === "password"));
      const texts = shown.filter(
        (el) => ["text", "email", "tel"].includes(el.type) && (!password?.form || el.form === password.form),
      );
      // パスワード欄がない画面では、検索欄などを避けるため、ユーザー名の欄と分かるものだけを選ぶ。
      const user = only(
        [
          texts.filter((el) => el.autocomplete.includes("username")),
          texts.filter((el) => el.type === "email" || el.autocomplete.includes("email")),
          password ? texts : [],
        ].find((list) => list.length) ?? [],
      );
      if (!password && (needsPassword || !user)) return false;
      user?.setAttribute("data-aac", "username");
      password?.setAttribute("data-aac", "password");
      return { username: !!user, password: !!password };
    };
    const mark = async (needsPassword) => {
      await page.waitForFunction(find, needsPassword, { timeout: 15000 });
      return page.evaluate(find, needsPassword);
    };

    // 入力と送信の欄は、開いているページのオリジンを確かめてから指す。
    const field = async (kind) => {
      if (new URL(await page.url()).origin !== origin) {
        stage = "引数の URL と違うオリジンのページです";
        throw new Error();
      }
      return `css:[data-aac="${kind}"]`;
    };
    // ブラウザの拡張機能が Enter を打ち消すことがあるため、欄のフォームに送信ボタンがあれば押す。
    const submit = async (kind) => {
      const hasButton = await page.evaluate((kind) => {
        const { form } = document.querySelector(`[data-aac="${kind}"]`);
        const button = [...(form?.elements ?? [])].find((el) => el.type === "submit" && el.checkVisibility());
        button?.setAttribute("data-aac", `${kind}-submit`);
        return !!button;
      }, kind);
      if (hasButton) await page.click(await field(`${kind}-submit`));
      else await page.press(await field(kind), "Enter");
    };

    stage = "入力欄が見つからないか、1 つに絞れません";
    const shown = await mark(false);
    if (shown.username) await page.fill(await field("username"), username);
    if (!shown.password) {
      await submit("username");
      await mark(true);
    }
    await page.fill(await field("password"), password);
    const before = await page.url();
    await submit("password");

    stage = "送信しましたが、10 秒たっても画面が変わりません";
    await page.waitForFunction(
      (before) => location.href !== before || !document.querySelector('[data-aac="password"]')?.checkVisibility(),
      before,
      { timeout: 10000 },
    );
    stage = "送信して画面は変わりましたが、読み込みが終わりません";
    await page.waitForLoadState();
    const after = new URL(await page.url());
    result = `OK ${after.host}${after.pathname}`;
  } catch {
    result = `NG ${stage}`;
  }
  await task?.finish({ keep: [] });
  console.log(`AAC:${result}`);
}

const run = spawnSync("ego-browser", ["nodejs"], {
  input: `${login}\nawait login(${JSON.stringify({ profile, url: target.href, username, password })});`,
  encoding: "utf8",
  timeout: 90000,
});
const [, status, detail] = run.stdout?.match(/^AAC:(OK|NG) (.*)$/m) ?? [];
if (status !== "OK") fail(detail ?? `ego-browser の実行に失敗しました（終了コード ${run.status}）`);
console.log(`送信して画面が変わりました。サインインできたかは未確認です。送信後の URL: ${detail}`);
