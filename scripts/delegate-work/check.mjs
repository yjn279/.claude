#!/usr/bin/env node
// 作業が要る依頼かを Haiku で判断し、要るときは実行を Sonnet のサブエージェントへ任せるよう促す。
// UserPromptSubmit フックから呼ばれ、Haiku にはいまの発言と直前の返答（あれば）を渡す。
import { spawnSync } from "node:child_process";
import fs from "node:fs";

const NOTE = "ユーザーの依頼は複雑なので、実行は Sonnet のサブエージェントに任せ、あなたは実行管理に専念してください。";
const KEEP = 2000;
const CHUNK = 1 << 20;

const ROLE = `You receive the latest message that an AI coding assistant got, in <message>, and the assistant's previous reply, in <previous_reply>, when there is one.
Answer one question: does what the assistant should do next require investigating, changing, verifying, or operating something, such as reading code or files, editing files, running commands, or merging a pull request?
Answer "no" when conversation alone is enough, such as for thanks, a greeting, or a question answerable from general knowledge.
Output only one word: yes or no.`;

const fail = (message) => {
  process.stderr.write(`${message}\n`);
  process.exit(1);
};
const tail = (text) => (text.length > KEEP ? `…${text.slice(-KEEP)}` : text);

// 会話記録を末尾からさかのぼり、メインエージェントの最後の返答の文を返す。無ければ空文字を返す。
const lastReply = (path) => {
  let fd;
  try {
    fd = fs.openSync(path, "r");
  } catch (e) {
    if (e.code === "ENOENT") return "";
    fail(`会話記録を開けない: ${e.message}`);
  }
  try {
    let pos = fs.fstatSync(fd).size;
    let rest = Buffer.alloc(0);
    while (pos > 0) {
      const size = Math.min(CHUNK, pos);
      pos -= size;
      const chunk = Buffer.alloc(size);
      fs.readSync(fd, chunk, 0, size, pos);
      const buf = Buffer.concat([chunk, rest]);
      let end = buf.length;
      for (let i = buf.length - 1; i >= 0; i--) {
        if (buf[i] !== 0x0a) continue;
        const text = replyText(buf.subarray(i + 1, end).toString("utf8"));
        if (text) return text;
        end = i;
      }
      rest = buf.subarray(0, end);
    }
    return replyText(rest.toString("utf8"));
  } catch (e) {
    fail(`会話記録を読めない: ${e.message}`);
  } finally {
    fs.closeSync(fd);
  }
};

// 会話記録の 1 行から、メインエージェントの返答の文を取り出す。返答でなければ空文字を返す。
const replyText = (line) => {
  if (!line.includes('"type":"assistant"')) return "";
  let row;
  try {
    row = JSON.parse(line);
  } catch (e) {
    fail(`会話記録の行を JSON として読めない: ${e.message}`);
  }
  if (row.type !== "assistant" || row.isSidechain || !Array.isArray(row.message?.content)) return "";
  return row.message.content.filter((part) => part.type === "text").map((part) => part.text).join("\n").trim();
};

let input;
try {
  input = JSON.parse(fs.readFileSync(0, "utf8"));
} catch (e) {
  fail(`入力を JSON として読めない: ${e.message}`);
}
if (typeof input?.prompt !== "string") fail("入力の prompt が文字列でない");

const reply = lastReply(input.transcript_path);
const material = `${reply ? `<previous_reply>\n${tail(reply)}\n</previous_reply>\n` : ""}<message>\n${tail(input.prompt)}\n</message>`;

const asked = spawnSync(
  "claude",
  ["--print", "--safe-mode", "--no-session-persistence", "--model", "haiku", "--system-prompt", ROLE],
  { input: material, encoding: "utf8", timeout: 20_000 },
);
if (asked.status !== 0) {
  fail(`Haiku の呼び出しに失敗した（${asked.error?.message ?? `終了 ${asked.status}: ${asked.stderr}${asked.stdout}`}）`);
}

const answer = asked.stdout.trim();
if (answer === "no") process.exit(0);
if (answer !== "yes") fail(`Haiku の答えが yes でも no でもない: ${asked.stdout}`);
process.stdout.write(JSON.stringify({ hookSpecificOutput: { hookEventName: "UserPromptSubmit", additionalContext: NOTE } }));
