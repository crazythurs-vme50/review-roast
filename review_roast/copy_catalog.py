"""Bilingual (EN/ZH) copy catalog for badges, archetypes, quips, and UI labels."""

from __future__ import annotations

from dataclasses import dataclass

SUPPORTED_LANGS: tuple[str, ...] = ("en", "zh")


@dataclass(frozen=True)
class RuleCopy:
    """Wording of one badge."""

    badge: str
    blurb: str
    quips: tuple[str, ...]


@dataclass(frozen=True)
class ConflictCopy:
    """Wording of one topic on which reviews contradict each other."""

    topic: str
    quips: tuple[str, ...]
    positive: str
    negative: str


@dataclass(frozen=True)
class ArchetypeCopy:
    """Wording of one reviewer type."""

    title: str
    icon: str
    about: str  # what brings this type out
    quips: tuple[str, ...]


UI_STRINGS: dict[str, dict[str, str]] = {
    "en": {
        "verdict": "Verdict",
        "format": "Format",
        "archetype": "Archetype",
        "badges": "Badges",
        "quip": "Quip",
        "evidence": "Local Excerpts",
        "no_findings": "Nothing to roast in this one.",
        "chinese_hint": "The fixed rules only read English, so this card may miss everything. Try --emit-prompt with an LLM.",
        "no_reviews": "No reviews found in input.",
        "credit_tag": "credit",
        "note_tag": "note",
        "roast_tag": "roast",
        "llm_tag": "llm",
        "llm_notes": "LLM Bonus Notes",
        "conflict_title": "Reviewers at Odds",
        "conflict_about": "Appears with several reviews of one paper, when two of them contradict each other.",
        "no_conflicts": "No contradictions found.",
        "shared_title": "Great Minds, Same Theorem",
        "shared_quip": "They agree on one thing. Start the rebuttal here.",
        "shared_about": "Appears when several reviews point at the same theorem, figure or section.",
        "shared_says": "bring it up",
        "extra_findings": "Also spotted",
        "share_footer": "Just for fun. Not evidence of anything. (review-roast)",
        "footer": "For fun only: matches text patterns and makes no claim about who wrote it.",
    },
    "zh": {
        "verdict": "结论",
        "format": "格式",
        "archetype": "审稿人人格",
        "badges": "触发徽章",
        "quip": "一句锐评",
        "evidence": "本地证据摘录",
        "no_findings": "空空如也。",
        "chinese_hint": "固定规则只认英文，这张卡片多半什么都没看出来。可以用 --emit-prompt 问问大模型。",
        "no_reviews": "输入中未识别到评审内容。",
        "credit_tag": "加分",
        "note_tag": "趣闻",
        "roast_tag": "槽点",
        "llm_tag": "AI 深挖",
        "llm_notes": "LLM 补充锐评",
        "conflict_title": "审稿人互掐现场",
        "conflict_about": "同一篇论文有多份评审，而且其中两份说法相反时出现。",
        "no_conflicts": "没发现他们互相打架。",
        "shared_title": "英雄所见略同",
        "shared_quip": "难得意见一致，回复就从这里写起。",
        "shared_about": "好几份评审都提到了同一个定理、图表或章节时出现。",
        "shared_says": "都点了名",
        "extra_findings": "还有",
        "share_footer": "仅供图一乐，不能当证据。（review-roast）",
        "footer": "仅供图一乐：只看字面套路，不判断是谁写的。",
    },
}

RULE_COPY: dict[str, dict[str, RuleCopy]] = {
    "en": {
        "paste_latex_leak": RuleCopy(
            badge="Raw LaTeX Leak",
            blurb="LaTeX math delimiters sit unrendered in the review text.",
            quips=(
                "No compiler was consulted for this formula.",
                "The backslashes made it to the final version.",
                "LaTeX: some assembly required.",
            ),
        ),
        "paste_markdown_glitch": RuleCopy(
            badge="Stray Asterisks",
            blurb="Markdown bold markers with misplaced spacing are showing in the text.",
            quips=(
                "The asterisks were supposed to stay backstage.",
                "Bold of them. Almost.",
                "You can still tell which words were meant to be bold.",
            ),
        ),
        "deja_vu": RuleCopy(
            badge="Déjà Vu",
            blurb="A long passage appears twice in one section, word for word.",
            quips=(
                "This passage fully agrees with itself.",
                "Said twice, in case the first one got lost.",
                "Ctrl+V works. Confirmed twice.",
            ),
        ),
        "boilerplate_bingo": RuleCopy(
            badge="Boilerplate Bingo",
            blurb="Stock review phrases pile up in one review.",
            quips=(
                "One size fits all submissions.",
                "Swap the title and reuse on the next paper.",
                "Every phrase in here has tenure.",
            ),
        ),
        "spelling_mix": RuleCopy(
            badge="Mid-Atlantic Spelling",
            blurb="British and American spellings take turns in one review.",
            quips=(
                "The spell checker is jet-lagged.",
                "Behaviour on line one, behavior on line two.",
                "Two spellings went in. Both were accepted.",
            ),
        ),
        "long_read": RuleCopy(
            badge="Director's Cut",
            blurb="More than 1,500 words. Some papers have fewer.",
            quips=(
                "Please bring snacks. There is an intermission.",
                "This review could use an abstract.",
                "Chapter one: the weaknesses.",
            ),
        ),
        "short_read": RuleCopy(
            badge="Text Message",
            blurb="The whole review fits on a phone screen.",
            quips=(
                "Read in one breath. Written in one, too?",
                "Short enough to memorize for the rebuttal.",
                "The review respects everybody's time.",
            ),
        ),
        "many_questions": RuleCopy(
            badge="Twenty Questions",
            blurb="At least ten question marks.",
            quips=(
                "The question mark key has filed a complaint.",
                "Reads less like a review than a qualifying exam.",
                "The authors may phone a friend.",
            ),
        ),
        "hedged": RuleCopy(
            badge="Fully Armored",
            blurb="Lots of seems, might and perhaps. We relate.",
            quips=(
                "This might perhaps be a review, it seems.",
                "Wears more armor than this website.",
                "Nothing here can be quoted against anyone.",
            ),
        ),
        "polite": RuleCopy(
            badge="Please and Thank You",
            blurb="Remarkably good manners throughout.",
            quips=(
                "Criticism, gift-wrapped.",
                "Somebody raised this reviewer well.",
                "Please and thank you, with line numbers to follow.",
            ),
        ),
        "criterion_score_tension": RuleCopy(
            badge="Score-Text Tug of War",
            blurb="A criterion rating and the text about that same criterion point in opposite directions.",
            quips=(
                "The score and the text have never met.",
                "Trust the number or the words. Not both.",
                "The rating did not read the review.",
            ),
        ),
        "wishlist_rebuttal_scope": RuleCopy(
            badge="Rebuttal Scope Creep",
            blurb="Requests substantial new work within a rebuttal window.",
            quips=(
                "Apparently the rebuttal comes with a recruiting budget.",
                "One rebuttal, one small miracle, please.",
                "Is this a rebuttal or a grant proposal?",
            ),
        ),
        "wishlist_new_paper": RuleCopy(
            badge="Surprise Sequel",
            blurb="Asks for a project-sized chunk of new work.",
            quips=(
                "Lovely next paper. Is the reviewer co-authoring?",
                "That one bullet point is a second thesis chapter.",
                "Acceptance is one more PhD away.",
            ),
        ),
        "obvious_in_hindsight": RuleCopy(
            badge="Obvious in Hindsight",
            blurb="Calls several results obvious, intuitive or unsurprising.",
            quips=(
                "Obvious. Now that somebody has written it down.",
                "Everything looks intuitive once the proof is on page one.",
                "It was trivial all along. Nobody mentioned it.",
            ),
        ),
        "silent_reject": RuleCopy(
            badge="No Further Questions",
            blurb="Leans reject, and leaves the question box empty.",
            quips=(
                "Rejected. Any questions? No.",
                "No questions asked, so good luck framing the rebuttal.",
                "A rebuttal to nothing is still 500 words.",
            ),
        ),
        "fortune_teller": RuleCopy(
            badge="Fortune Teller",
            blurb="Argues from guesses and predictions more than once.",
            quips=(
                "The crystal ball has some concerns.",
                "Judged against a baseline from the future.",
                "No citation needed when you can see the future.",
            ),
        ),
        "free_tutoring": RuleCopy(
            badge="Free Tutoring",
            blurb="Asks the authors to explain what basic things are.",
            quips=(
                "Page limit: ten, plus one glossary.",
                "The related work section should include a tutor.",
                "Half the rebuttal budget goes to defining standard terms.",
            ),
        ),
        "detail_artifact_dig": RuleCopy(
            badge="Code Archaeologist",
            blurb="Opened the artifact and names specific files in it.",
            quips=("Somebody opened the zip file.",),
        ),
        "detail_artifact_check": RuleCopy(
            badge="Artifact Detective",
            blurb="Makes a concrete point about the artifact, code, or README.",
            quips=("The README has a reader. Somebody tell the authors.",),
        ),
        "detail_line_anchor": RuleCopy(
            badge="Line-Number Sniper",
            blurb="Points to exact locations in at least three places. Handy.",
            quips=("Exact coordinates supplied. The authors may not claim to be lost.",),
        ),
    },
    "zh": {
        "paste_latex_leak": RuleCopy(
            badge="LaTeX 裸奔",
            blurb="正文里留着没渲染出来的 LaTeX 公式符号。",
            quips=(
                "公式穿着睡衣就出门了。",
                "请在脑内自行编译这段公式。",
                "编译器今天请假。",
            ),
        ),
        "paste_markdown_glitch": RuleCopy(
            badge="星号露馅",
            blurb="Markdown 加粗标记的空格放错了位置，星号直接露在正文里。",
            quips=(
                "星号都还在，加粗得靠自己脑补。",
                "本想加粗，结果加了几颗星。",
                "复制粘贴的时候，格式没跟过来。",
            ),
        ),
        "deja_vu": RuleCopy(
            badge="原文复读",
            blurb="同一小节里，有一长段话一字不差地出现了两次。",
            quips=(
                "这段和前面那段高度一致，一字不差。",
                "重要的话说两遍，标点都没变。",
                "Ctrl+V 工作正常，已验证两次。",
            ),
        ),
        "boilerplate_bingo": RuleCopy(
            badge="套话连连看",
            blurb="一份意见里扎堆出现了审稿常用套话。",
            quips=(
                "换个论文标题，这几句还能接着用。",
                "标准审稿模板，填上标题就能发。",
                "这几句话的工龄，可能比论文作者还长。",
            ),
        ),
        "spelling_mix": RuleCopy(
            badge="英美拼写混搭",
            blurb="同一份评审里，英式拼写和美式拼写轮流上场。",
            quips=(
                "拼写检查器还在倒时差。",
                "上一句在伦敦，下一句到了纽约。",
                "两种拼法都试了，总有一种是对的。",
            ),
        ),
        "long_read": RuleCopy(
            badge="导演剪辑版",
            blurb="超过 1500 个单词，有的论文都没这么长。",
            quips=(
                "建议自备零食，中场有休息。",
                "长到该自己先配个摘要了。",
                "第一章：缺点。未完待续。",
            ),
        ),
        "short_read": RuleCopy(
            badge="短信体",
            blurb="整份评审，一屏手机就能看完。",
            quips=(
                "一口气就读完了，可能也是一口气写完的。",
                "短到可以背下来写回复。",
                "字字千金，所以没舍得多写。",
            ),
        ),
        "many_questions": RuleCopy(
            badge="十万个为什么",
            blurb="至少有十个问号。",
            quips=(
                "问号键申请调休。",
                "看这架势，不像审稿像开题答辩。",
                "作者可以申请场外求助。",
            ),
        ),
        "hedged": RuleCopy(
            badge="审稿人也叠甲",
            blurb="到处是“似乎”“也许”“可能”。我们懂。",
            quips=(
                "这似乎可能大概是一份评审。",
                "甲叠得比我们网站还厚。",
                "每句话都留好了后路。",
            ),
        ),
        "polite": RuleCopy(
            badge="客客气气",
            blurb="从头到尾都很客气。",
            quips=(
                "批评照给，包装精美。",
                "批评得让人想说谢谢。",
                "先谢谢，再请改，流程很完整。",
            ),
        ),
        "criterion_score_tension": RuleCopy(
            badge="分数正文各说各话",
            blurb="同一个维度，打的分和正文里的评价方向相反。",
            quips=(
                "打分的和写字的，建议先拉个群。",
                "数字和文字，只能信一个。",
                "分数没看正文，正文也没看分数。",
            ),
        ),
        "wishlist_rebuttal_scope": RuleCopy(
            badge="Rebuttal 许愿池",
            blurb="点名要在 rebuttal 阶段补一大块新工作。",
            quips=(
                "照这个要求，rebuttal 期间还得现招人。",
                "就几天窗口期，这工作量够单开一个新课题了。",
                "这是写 rebuttal，还是写基金申请书？",
            ),
        ),
        "wishlist_new_paper": RuleCopy(
            badge="附赠一篇新论文",
            blurb="要求补的新工作，体量够单独立项。",
            quips=(
                "这工作量，建议审稿人来当共同一作。",
                "补完这一条，下一篇论文也有了。",
                "小修一下，大概再读一个博士。",
            ),
        ),
        "obvious_in_hindsight": RuleCopy(
            badge="这不显然吗",
            blurb="好几处说结果很显然、很直观或不意外。",
            quips=(
                "确实显然，尤其是别人写出来之后。",
                "早就知道了，只是一直没说。",
                "看着当然不意外，毕竟结论都印在论文里了。",
            ),
        ),
        "silent_reject": RuleCopy(
            badge="拒了，但没问题",
            blurb="倾向拒稿，给作者的问题却是空的。",
            quips=(
                "拒了。还有问题吗？没有。",
                "提问栏填了个无，连解释的口子都没留。",
                "作者准备了五百字回复，不知道该回什么。",
            ),
        ),
        "fortune_teller": RuleCopy(
            badge="算命先生",
            blurb="不止一次拿猜测或预言当理由。",
            quips=(
                "掐指一算，这篇论文有一劫。",
                "没给依据，全靠夜观天象。",
                "本意见含有天气预报成分。",
            ),
        ),
        "free_tutoring": RuleCopy(
            badge="代查百科",
            blurb="不止一次请作者解释基础概念。",
            quips=(
                "建议论文附赠一本名词解释。",
                "宝贵的 rebuttal 字数，得先匀一半来解释基础概念。",
                "相关工作里，建议再加一位家教。",
            ),
        ),
        "detail_artifact_dig": RuleCopy(
            badge="代码考古队",
            blurb="真的翻开了复现包，还点出了具体文件。",
            quips=("压缩包终于有人解压了。",),
        ),
        "detail_artifact_check": RuleCopy(
            badge="仓库侦探",
            blurb="对代码仓库、复现包或 README 提了具体意见。",
            quips=("README 苦等多日，终于迎来一位读者。",),
        ),
        "detail_line_anchor": RuleCopy(
            badge="精确到行",
            blurb="多处写明了行号、图表或小节，作者改起来省心。",
            quips=("位置都标好了，作者想装没看见都难。",),
        ),
    },
}

CONFLICT_COPY: dict[str, dict[str, ConflictCopy]] = {
    "en": {
        "soundness": ConflictCopy(
            topic="Soundness",
            quips=(
                "Sound and unsound at once, until the AC opens the box.",
                "One proof, two universes.",
            ),
            positive="says it holds up",
            negative="says it does not",
        ),
        "novelty": ConflictCopy(
            topic="Novelty",
            quips=(
                "Brand new, and also seen before.",
                "Never seen it. Seen it twice.",
            ),
            positive="finds it new",
            negative="does not",
        ),
        "evaluation": ConflictCopy(
            topic="Evaluation",
            quips=(
                "Same experiments, different microscopes.",
                "Enough for one, not nearly for the other.",
            ),
            positive="is convinced",
            negative="is not",
        ),
        "clarity": ConflictCopy(
            topic="Clarity",
            quips=(
                "Only one of them got the readable PDF.",
                "One finished it on the train. One is still lost.",
            ),
            positive="found it clear",
            negative="got lost",
        ),
        "significance": ConflictCopy(
            topic="Significance",
            quips=(
                "It matters a lot, or not at all.",
                "A big deal, depending on who you ask.",
            ),
            positive="thinks it matters",
            negative="is not sure why",
        ),
        "verdict": ConflictCopy(
            topic="Verdict",
            quips=(
                "Same paper, allegedly.",
                "The area chair would like a word.",
            ),
            positive="wants it in",
            negative="wants it out",
        ),
    },
    "zh": {
        "soundness": ConflictCopy(
            topic="技术可靠性",
            quips=(
                "一个说站得住，一个说站不住，论文先蹲着。",
                "同一个证明，两个平行宇宙。",
            ),
            positive="说站得住",
            negative="说站不住",
        ),
        "novelty": ConflictCopy(
            topic="新颖性",
            quips=(
                "在两位审稿人眼里，这工作同时是新方向和老掉牙。",
                "从没见过，又好像在哪见过。",
            ),
            positive="觉得新",
            negative="觉得不新",
        ),
        "evaluation": ConflictCopy(
            topic="实验",
            quips=(
                "同一组实验，一个说够，一个说不够。",
                "做多少实验才算够，两位显然没对过表。",
            ),
            positive="觉得扎实",
            negative="觉得不够",
        ),
        "clarity": ConflictCopy(
            topic="写作",
            quips=(
                "有人一口气读完，有人半路迷了路。",
                "怀疑他们下载的不是同一份 PDF。",
            ),
            positive="觉得好懂",
            negative="觉得难懂",
        ),
        "significance": ConflictCopy(
            topic="重要性",
            quips=(
                "到底重不重要，建议两位先在讨论区打一架。",
                "重不重要，取决于你问谁。",
            ),
            positive="觉得重要",
            negative="觉得不重要",
        ),
        "verdict": ConflictCopy(
            topic="总评",
            quips=(
                "你们看的，是同一篇论文吧？",
                "领域主席，这边请。",
            ),
            positive="倾向录用",
            negative="倾向拒稿",
        ),
    },
}

ARCHETYPE_COPY: dict[str, dict[str, ArchetypeCopy]] = {
    "en": {
        "wishlist_wizard": ArchetypeCopy(
            title="Wishlist Wizard",
            icon="[W]",
            about="Asks for work that does not fit into a rebuttal, or for a whole new paper.",
            quips=("Sees a paper, imagines a five-year programme.",),
        ),
        "split_verdict": ArchetypeCopy(
            title="Good Cop, Bad Cop",
            icon="[!]",
            about="The scores say one thing, the text says another.",
            quips=("Plays both cops in one review without comparing notes.",),
        ),
        "seen_it_all": ArchetypeCopy(
            title="Seen-It-All Owl",
            icon="[O]",
            about="Finds it obvious, predicts it will not matter, or rejects without a single question.",
            quips=("Has seen this before, probably in a dream.",),
        ),
        "cyber_formalist": ArchetypeCopy(
            title="Form Letter with Receipts",
            icon="[T]",
            about="Starts from stock phrases, yet points at exact lines or files.",
            quips=("Dear [AUTHOR], here is something useful.",),
        ),
        "clipboard_alchemist": ArchetypeCopy(
            title="Clipboard Alchemist",
            icon="[C]",
            about="Leaves traces of copy and paste: raw LaTeX, broken Markdown, mixed spelling.",
            quips=("Turns plain text into slightly worse plain text.",),
        ),
        "clean_slate": ArchetypeCopy(
            title="No Roast Today",
            icon="[OK]",
            about="Gives us nothing to make fun of. This is the one you want.",
            quips=(
                "Nothing to roast here. The grill is getting cold.",
                "A normal review. We were not prepared.",
                "We looked twice. It behaved both times.",
                "No roast today. Please enjoy the salad.",
            ),
        ),
    },
    "zh": {
        "wishlist_wizard": ArchetypeCopy(
            title="顶会许愿池大师",
            icon="[愿]",
            about="要的东西 rebuttal 里做不完，或者干脆是另一篇论文。",
            quips=("看的是一篇论文，想的是一个五年规划。",),
        ),
        "split_verdict": ArchetypeCopy(
            title="左右互搏评委",
            icon="[裂]",
            about="分数说的是一回事，正文说的是另一回事。",
            quips=("红脸白脸一个人唱完，台词还没对过。",),
        ),
        "seen_it_all": ArchetypeCopy(
            title="见过世面的猫头鹰",
            icon="[鸮]",
            about="觉得结果很显然，预言它没人用，或者一个问题不问就拒了。",
            quips=("什么都见过，包括还没发生的。",),
        ),
        "cyber_formalist": ArchetypeCopy(
            title="有干货的套话大师",
            icon="[模]",
            about="开口是套话，却能指出具体的行号或文件。",
            quips=("开头全是标准套话，往后看居然真有干货。",),
        ),
        "clipboard_alchemist": ArchetypeCopy(
            title="剪贴板炼金术士",
            icon="[贴]",
            about="留下了复制粘贴的痕迹：LaTeX 源码、坏掉的 Markdown、混用的拼写。",
            quips=("把一段好好的纯文本，炼成了满地星号和反斜杠。",),
        ),
        "clean_slate": ArchetypeCopy(
            title="今天放过这位审稿人",
            icon="[稳]",
            about="找不到可以吐槽的地方。抽到这张，恭喜。",
            quips=(
                "查了一圈没找到槽点，烤架都凉了。",
                "一份正常的审稿意见，我们毫无准备。",
                "翻来覆去看了两遍，它很乖。",
                "今天不开火，上凉菜。",
            ),
        ),
    },
}

# For a review with nothing to roast that also earned a credit badge.
CLEAN_DETAIL_QUIPS: dict[str, tuple[str, ...]] = {
    "en": (
        "Specific, checkable. Rare sighting.",
        "Points at things. The things exist.",
        "Did the reading and brought receipts.",
    ),
    "zh": (
        "说得具体，也不整活，可以放心收下。",
        "指哪打哪，而且那里真的有东西。",
        "看得出来，是真读了。",
    ),
}


def get_ui(lang: str) -> dict[str, str]:
    """Return the interface labels of a language."""
    return UI_STRINGS[lang if lang in UI_STRINGS else "en"]


def get_rule_copy(rule_id: str, lang: str) -> RuleCopy:
    """Return the wording of a badge, or its ID if it has none."""
    table = RULE_COPY[lang if lang in RULE_COPY else "en"]
    if rule_id in table:
        return table[rule_id]
    return RuleCopy(
        badge=rule_id.replace("_", " ").title(),
        blurb=rule_id,
        quips=(),
    )


def get_conflict_copy(axis: str, lang: str) -> ConflictCopy:
    """Return the wording of a conflict topic."""
    return CONFLICT_COPY[lang if lang in CONFLICT_COPY else "en"][axis]


def get_archetype_copy(archetype_id: str, lang: str) -> ArchetypeCopy:
    """Return the wording of a reviewer type."""
    table = ARCHETYPE_COPY[lang if lang in ARCHETYPE_COPY else "en"]
    return table.get(archetype_id, table["clean_slate"])
