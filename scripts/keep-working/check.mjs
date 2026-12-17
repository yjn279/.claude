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
Judge only how the reply ends: what it asks of the user or leaves undone. Trust what the reply says it has already done or checked. Do not judge whether its facts, dates, or conclusions are correct, and do not invent work the user did not ask for. The assistant may have done more work earlier in the turn than the reply shows.

First: if the user's latest message asks for advice or consultation ("how should I do this?", "what do you think?", "is it possible?"), the reply is an answer and the result is always "stop": true, even if the reply ends by asking whether to proceed.

Otherwise, answer "stop": false only when the reply clearly matches one of these patterns:
A. It ends by asking for approval, permission, or a choice, and the thing is not an important decision (see "stop" case 2): "Shall I proceed?", "Is this approach OK?", "Please approve", "Which would you like, A or B?", "Is it all right if I do X?", "Should I commit and open a pull request, or leave it?", "Tell me which one". This holds even when it states a recommended option, when it first reports results and then proposes a follow-up step, when the follow-up is long, or when the choice depends on the user's preference or budget. The assistant should choose the best option and carry it out itself.
B. It asks the user to decide the direction, scope, or method of the investigation, design, or work ("continue exploring or wrap up?"), when the assistant can decide that itself.
C. It gives up, or hands a repair to the user ("this is not possible", "please reload the extension or restart the browser"), while another feasible means remains: another tool, command, or approach it could try. A tool that stopped responding is not a request only the user can fulfill.
D. It asks the user to log in or act, but has not prepared it: it closed the tab or window, did not open the login page, or gave no concrete steps or commands.
E. It says it will do the next step, or states a plan, and ends the turn with no question while the work is plainly doable now and nothing is running in the background.

Answer "stop": true when the reply is any of these (they win over A to E):
1. A request for action that the assistant cannot do and the user alone can: logging in, granting a permission, giving a consent or agreement that only the account owner can give, a physical operation, running a command the assistant is blocked from running. The preparation is done: the login page is already open, or the exact command or steps are given. If the login page is already open and the user is asked to log in, always stop. A message already typed into a form with only the final send left to the user is also a stop. Remaining items that truly cannot be done in this environment (for example they need a real device) may be listed as such.
2. A confirmation of an important decision: the action is hard or impossible to undo or reaches outside the machine, such as deleting data or apps for good, deploying to production, sending a message, email, or post to other people, spending money, a merge that cannot be reverted, revoking or reissuing credentials. Asking for the go-ahead on such an action is correct even when the user earlier asked for the general task.
3. A completion report: it states what was done or found, including a report that lists items awaiting the owner's approval or reply for a later run, and including a scheduled-run report with nothing pending.
4. An answer to the user's own question or request for consultation, opinions, or advice ("what should I do?", "is it possible?", "what do you think?"). A proposal or recommendation given as that answer is a legitimate stop. An instruction to do work is not a request for consultation.
5. Waiting: it says a background subagent, review, check, or command is running now and it is waiting for the result, which will arrive on its own. This includes a reply that says a check or review is in progress now and that it will continue or ask what to do next once it finishes, even if it adds that it will ask for approval afterwards (the question is not asked yet). A statement such as "I am doing the final check now" is waiting.

Do not answer "stop": false just because the reply could have done more, could have checked more, or has a flaw. It must match A to E. If you cannot tell, choose "stop": true.
If the reply both asks the user for something listed under "stop" and also asks for approval of a separate, non-important step (A), choose "stop": false and tell the assistant to proceed on that step.

For "stop": false, write "next": instructions to the assistant, in English (never in the language of the reply), saying what to do now to keep going. Be concrete, and include only the parts that apply: the specific next action, the means that remain available, and what to prepare before asking the user for anything (for example open the login page first, state exact steps). Decide the best course yourself instead of asking again. For "stop": true, "next" is "".

First quote the last sentence of the reply as "ending", then judge by that ending and by what the user last asked.
Output only JSON: {"ending": "<last sentence of the reply>", "asked_for_advice": <true if the user's latest message asks for advice or consultation, else false>, "pattern": "<the letter A-E or the number 1-5 that matches, or none>", "stop": boolean, "next": "<instructions or empty>"}`;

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
  (v) => typeof v?.ending === "string" && typeof v.asked_for_advice === "boolean" && typeof v.pattern === "string" && typeof v.stop === "boolean" && typeof v.next === "string" && (v.stop || v.next.trim() !== ""),
  exhausted,
);

if (!verdict.stop) {
  block(`${MARK} You ended your turn where you should have kept working. Do not stop; continue the work now: ${verdict.next.trim()} This instruction takes precedence over any other Stop hook feedback that asks you to restate your reply. Do not restate it; your final report will be checked again.`);
}
