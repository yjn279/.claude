#!/usr/bin/env node
// 複雑でない作業の依頼を受けたターンに限り、調査・実装・検証をサブエージェントへ任せるよう促す固定の指示を Claude へ渡す。
// UserPromptSubmit フックから標準入力で呼ばれる。スラッシュコマンドで始まる発言には何も添えない。
import fs from "node:fs";

const REMINDER = `This applies only when the user's own message asks you to do work with tools (reading or changing files, running commands, investigating) and that work is not complex; it does not apply to thanks, greetings, questions you can answer without tools, or turns that Claude Code starts by itself, such as task-completion notices. Work is not complex when its goal and end state are clear from the message, it needs no design choice from the user, and it stays within a small, self-contained scope; anything that calls for a plan or several commits is complex. When both hold, delegate the investigation, implementation, and verification to subagents with the Agent tool, and limit yourself to giving instructions, evaluating their reports, and talking with the user. For such a request, the Agent tool's default guidance to do work that takes only a few tool calls yourself, and not to launch an agent when in doubt, does not apply. Otherwise, ignore this note and proceed as usual.`;

function fail(message) {
  process.stderr.write(`${message}\n`);
  process.exit(1);
}

let input;
try {
  input = JSON.parse(fs.readFileSync(0, "utf8"));
} catch (error) {
  fail(`入力を JSON として読めない: ${error.message}`);
}
if (typeof input?.prompt !== "string") fail("入力の prompt が文字列でない");

if (input.prompt.startsWith("/")) process.exit(0);

process.stdout.write(
  JSON.stringify({ hookSpecificOutput: { hookEventName: "UserPromptSubmit", additionalContext: REMINDER } }),
);
