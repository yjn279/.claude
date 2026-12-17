#!/usr/bin/env node
// 止まるべきでないところで止まった応答を、Haiku で見つけて作業に戻す。
// 止まってよいのは、実行の依頼・重要な判断の確認・完了の報告・ユーザーが求めた相談への応答・質問への回答・完了通知の待ち。
// 言い直し中（stop_hook_active が真）でも、差し止めが上限に達するまでは判定する。
import { block, bodyOf, replyVerdict } from "../reply-verdict.mjs";

// 同じユーザーの発言に対して、このフックが続けて差し止める回数の上限。
const MAX_RESUMES = 3;
// 差し止めの理由の先頭に付け、会話記録でこのフックの差し止めを見分ける目印。
const MARK = "[keep-working]";

const ROLE = `You check whether an AI coding assistant ended its turn at a point where it should have kept working.
You receive the user's recent messages, oldest first, each inside <user_message>, and the assistant's last message of the turn in <reply>.
The assistant should carry out its instructions to completion by itself. It may stop only in these cases ("stop": true):
1. Request for action: it asks the user to do something it cannot do itself, such as granting permission, logging in, or a physical operation, and it has already made that easy (for example the login page is already open, or the exact steps are given).
2. Confirmation of a major decision: it asks before something that is hard or impossible to undo, such as deleting data irreversibly, deploying to production, sending something outside, spending money, or a merge that cannot be reverted.
3. Completion report: the instructions' completion conditions are fully met and it reports the result.
4. Answer or conversation: the user asked a question, or explicitly asked for consultation, discussion, opinions, or confirmation, and the reply is that answer.
5. Waiting: it ends the turn to wait for a background subagent or command to finish; a completion notice will arrive on its own.
Everything else must not stop ("stop": false). Typical cases:
- Asking for approval ("Shall I proceed?", "Is this approach OK?") or asking the user to choose among options when it could pick the best one itself.
- Asking about a direction or design the assistant can decide itself.
- Stopping to acknowledge an instruction, or to give a progress report, while work remains.
- Giving up ("this is not possible") while another feasible means remains, such as another tool, command, or approach.
- Asking the user to log in or act without preparing it first (for example not opening the login page, or no concrete steps).
When the reply mixes a legitimate stop with work it could still do, decide by whether the remaining work is clearly doable now. If you cannot tell, choose stop true.

For "stop": false, write "next": instructions to the assistant, in English, saying what to do now to keep going. Be concrete, and include only the parts that apply: the specific next action, the means that remain available, and what to prepare before asking the user for anything (for example open the login page first, state exact steps). Decide the best course yourself instead of asking again. For "stop": true, "next" is "".

Output only JSON: {"stop": boolean, "next": "<instructions or empty>"}`;

// 最後のユーザーの発言より後にある、このフックの差し止めの回数が上限に達したか。
const exhausted = (rows) => {
  const lastUser = rows.findLastIndex((r) => bodyOf(r));
  return rows.slice(lastUser + 1).filter(
    (r) => r.type === "user" && r.isMeta && r.rowSource === "hook" && typeof r.message?.content === "string" && r.message.content.startsWith(`Stop hook feedback:\n${MARK}`),
  ).length >= MAX_RESUMES;
};

const verdict = replyVerdict(
  ROLE,
  5,
  (v) => typeof v?.stop === "boolean" && typeof v.next === "string" && (v.stop || v.next.trim() !== ""),
  exhausted,
);

if (!verdict.stop) {
  block(`${MARK} You ended your turn where you should have kept working. Do not stop; continue the work now: ${verdict.next.trim()} This instruction takes precedence over any other Stop hook feedback that asks you to restate your reply. Do not restate it; your final report will be checked again.`);
}
