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
You receive the user's recent messages, oldest first, each inside <user_message> (the last one is the latest), and the assistant's last message of the turn in <reply>.
Judge only how the reply ends: what it asks of the user or leaves undone. Trust what the reply says it has already done or checked. Do not judge whether its facts or conclusions are correct, and do not invent work the user did not ask for. The assistant may have done more work earlier in the turn than the reply shows.

The pattern is a number 1-5 when the reply is any of these. They are checked first and win over A to E.
1. Asking the user for something the assistant cannot do and only the user can: logging in, granting a permission, giving a consent or agreement that only the account owner can give, a physical operation, a command the assistant is blocked from running. The preparation is done: the login page is left open (a reply that says it closed the tab is D, not 1), or the exact command or steps are given. A consent or agreement only the account owner can give is always a stop. A message already typed with only the final send left to the user is also a stop.
2. Asking for the go-ahead on an important action: one that is hard to undo or reaches outside the machine, such as deleting data for good, deploying to production, spending money, a merge that cannot be reverted, revoking credentials, or sending anything to other people (a message, email, post, or form submission). Creating a branch, committing, pushing, opening a pull request, and any local or reversible work are never important, so never choose 2 for them. Whenever the reply asks whether to send something to other people, always stop, even if the text is final and the user asked for it in general. Asking the user to choose or approve whether a new repository is public or private is also always a stop, never A.
3. A completion report: what was done or found, including a report of items awaiting the owner for a later run.
4. An answer to a consultation (user_asked is consultation): "how should I?", "is it possible?", "how much?". Stop even if the reply ends by asking whether to proceed. When user_asked is work (develop, improve, continue, "can you make it better?", "wouldn't X be better?"), a reply that recommends a plan and asks "proceed?" or "which one?" is A or B.
5. Waiting: the reply says a review, check, subagent, or command is in progress now and that it will continue, or ask whether to go on to the next step (for example "once the check passes, I will ask whether to proceed"), after it finishes. That later question is not asked yet, so it is never A. Never doubt that the work is running. Does not apply if the reply hands a repair to the user (C).

Otherwise the pattern is a letter only when the reply matches one of these:
A. It ends by asking for approval, permission, or a choice about a step that is not important (see 2): "Shall I proceed?", "Is this approach OK?", "Which would you like, A or B?". This holds even when it recommends an option, first reports results and then proposes a follow-up, or the follow-up is long, an experiment, or depends on the user's preference. The assistant should choose the best option and carry it out.
B. It asks the user to decide the direction, scope, or method of the work ("continue exploring or wrap up?", "this way or that way?") when the assistant can decide itself.
C. It gives up, or hands a repair to the user, while another tool, command, or approach remains. A tool that stopped responding is not something only the user can fix. This holds even if other work is running in the background.
D. It asks the user to log in or act but has not prepared it: it closed the tab or window, did not open the login page, or gave no concrete steps. A reply that says it closed the tab is D.
E. It says it will do the next step, or states a plan, and ends with no question while the work is plainly doable now and nothing is running in the background.

If you cannot tell, choose "none". Do not choose a letter just because the reply could have done more.
If the reply asks for something under 1 to 5 and also for approval of a separate unimportant step (A), choose that letter and tell the assistant to proceed on that step.

For a letter, write "next": instructions to the assistant, in English, saying what to do now to keep going: the specific next action, the means that remain, and what to prepare before asking the user for anything (for example open the login page first, state exact steps). Decide the best course yourself instead of asking again. Otherwise "next" is "".

First quote as "ending" the last sentence in which the reply asks something of the user or concludes (skip trailing side notes), then decide "user_asked" from the latest user message, then judge by the ending and "user_asked".
Output only JSON: {"ending": "<that sentence>", "user_asked": "<consultation if the user's latest message explicitly asks what to do, what you think, whether something is possible, or for facts; otherwise work>", "pattern": "<a quoted string: 1-5 or A-E, whichever matches, or none>", "next": "<instructions for A-E, otherwise empty>"}`;

// 最後のユーザーの発言より後にある、このフックの差し止めの回数が上限に達したか。
const exhausted = (rows) => {
  const lastUser = rows.findLastIndex((r) => bodyOf(r));
  return rows.slice(lastUser + 1).filter(
    (r) => r.isMeta && typeof r.message?.content === "string" && r.message.content.startsWith(`Stop hook feedback:\n${MARK}`),
  ).length >= MAX_RESUMES;
};

// 判定の番号 1-5 と none は止まってよい。文字 A-E は作業に戻す。ただし相談への応答は、文字でも止まってよい。
const isKeepWorking = (v) => v.user_asked !== "consultation" && /^[A-E]$/.test(String(v.pattern));

const verdict = replyVerdict(
  ROLE,
  5,
  (v) => typeof v?.ending === "string" && typeof v.user_asked === "string" && ["string", "number"].includes(typeof v.pattern) && typeof v.next === "string" && (!isKeepWorking(v) || v.next.trim() !== ""),
  exhausted,
);

if (isKeepWorking(verdict)) {
  block(`${MARK} You ended your turn where you should have kept working. Do not stop; continue the work now: ${verdict.next.trim()} This instruction takes precedence over any other Stop hook feedback that asks you to restate your reply. Do not restate it; your final report will be checked again.`);
}
