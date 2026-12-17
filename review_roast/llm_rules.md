# Rules for the LLM pass

The regex rules catch fixed wording. These rules need judgment, so a language model applies them.
To add one, copy a block and edit it. No code changes are needed.

- `kind`: `roast` or `credit`.
- `badge`: English | Chinese. The model cannot change it.
- `persona`: who the card becomes if nothing else was roasted. One of `wishlist_wizard`,
  `split_verdict`, `seen_it_all`, `clipboard_alchemist`. Leave it out for credits.
- `flag`: what must be true of the review text.
- `skip`: the innocent case that looks similar.

## verdict_from_nowhere
- kind: roast
- badge: Verdict from Nowhere | 结论空降
- persona: split_verdict
- flag: The final recommendation does not follow from the review's own points. For example, the text is mostly praise with small fixes, yet it recommends rejection, or it lists fatal flaws yet recommends acceptance.
- skip: The review names one serious problem and explains why it decides the outcome.

## arguing_with_itself
- kind: roast
- badge: Arguing with Itself | 自己跟自己吵
- persona: split_verdict
- flag: Two statements in the review cannot both be true of the same aspect of the paper.
- skip: The statements are about different parts, or one explicitly qualifies the other.

## wrong_exam
- kind: roast
- badge: Wrong Exam | 考的不是这张卷子
- persona: seen_it_all
- flag: A main criticism is that the paper does not solve a problem which, by the review's own account, is outside the paper's stated scope or goal.
- skip: The review argues that the excluded problem undermines what the paper does claim.

## trust_me
- kind: roast
- badge: Trust Me, It's Bad | 懂的都懂
- persona: seen_it_all
- flag: A main reason for a low opinion is asserted with no example, location, citation or argument anywhere in the review. "Limited novelty" without naming any prior work is typical.
- skip: A short bullet that the review explains later.

## asked_and_answered
- kind: roast
- badge: Asked and Answered | 自问自答
- persona: seen_it_all
- flag: The review asks the authors something that the review itself already answers.
- skip: The review repeats an open weakness as a question, or asks for more detail than it already has.

## mission_impossible
- kind: roast
- badge: Mission Impossible | 神仙任务
- persona: wishlist_wizard
- flag: Two requests cannot both be met, or one request cannot be met by any paper of this kind.
- skip: The request is large but doable.

## matter_of_taste
- kind: roast
- badge: Matter of Taste | 个人口味
- persona: seen_it_all
- flag: A personal preference, such as a favourite tool, notation or title style, is listed as a weakness with no harm to the paper explained.
- skip: The preference is offered as an optional or minor suggestion.

## brought_a_fix
- kind: credit
- badge: Brought the Remedy | 带着药方来的
- flag: The review names a specific problem and gives a concrete fix that the authors could carry out.
- skip: General advice such as "clarify" or "add experiments".

## caught_a_real_one
- kind: credit
- badge: Caught a Real One | 抓到真虫
- flag: The review points at a specific claim, proof step, number or file and shows why it is wrong.
- skip: The review only says that it looks wrong or is unclear.
