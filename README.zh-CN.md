# review-roast

[English](README.md) | **简体中文**

**也许不是你的问题，是这份评审的问题。**

辛苦打磨一年的工作，只换来三行意见，很沮丧？审稿人追着要的东西第 1 页就写了，很生气？又被拒了，开始怀疑自己？

先来这里发泄一下。把审稿意见贴进来，看看这次抽到了哪种审稿人，领一张不正经的卡片，发给同门乐一乐。今晚先把电脑合上。

![四张示例卡片：互掐的审稿人、许愿池大师、见过世面的猫头鹰、左右互搏的评委](docs/cards-zh.png)

*四张都来自虚构的评审，主角是烤面包机、饼干和发条公鸡。*

> 抱歉，如果这个玩笑冒犯了你。如果没有，那抱歉，是笑话不行。

**[在浏览器里直接玩](https://crazythurs-vme50.github.io/review-roast/)**，不用安装，评审也不会上传。

## 说点正经的

有时候碰上敷衍的审稿人确实憋屈；有时候对方真戳中了硬伤，那更扎心。但不管哪种，说的都只是手上这一版稿子。

录用与否，运气的成分不小。NeurIPS 2021 把同一批论文交给两组人审，一组录用的论文，另一组拒了[大约一半](https://blog.neurips.cc/2021/12/08/the-neurips-2021-consistency-experiment)。再伟大的工作，当年也有人不看好：1964 年，Peter Higgs 关于希格斯模型的那篇短文，第一次投稿就[被拒了](https://nucleares.unam.mx/~bijker/subnuclear/HiggsBoson.pdf)。

就算碰上 AI 写的审稿意见，模型的判断也代替不了真正读过论文的同行。去做你觉得有意义的研究，用不着所有人都认可。先好好吃顿饭，睡一觉，出门走走，见见那些不关心你 h-index 的人。rebuttal 明早再写也来得及。

如果一直缓不过来，请和信得过的人聊聊，或者找专业人士帮忙。

## 怎么用

[在线版](https://crazythurs-vme50.github.io/review-roast/)会在你的浏览器里运行 Python。第一次打开要下载约 6 MB；页面启动之后，中途断网也能接着用。

想在自己电脑上运行，需要 Python 3.10 或更新版本，不用另装任何库。

```bash
git clone https://github.com/crazythurs-vme50/review-roast
cd review-roast
python3 -m review_roast --web
```

装了 [uv](https://docs.astral.sh/uv/) 的话，一行就够：

```bash
uvx --from git+https://github.com/crazythurs-vme50/review-roast review-roast --web
```

浏览器会打开一个在本地运行的网页，粘贴审稿意见或选文件都行；OpenReview 上的直接复制网页文字即可。手头没有现成的也没关系，页面里备了七份编好的样例。

## 能看出什么

- **审稿人人格**：顶会许愿池大师、左右互搏评委、见过世面的猫头鹰、有干货的套话大师、剪贴板炼金术士，还有"今天放过这位审稿人"。网页上的**人格图鉴**会逐个介绍。
- **徽章**：比如"附赠一篇新论文"（要补的实验够再发一篇）、"拒了，但没问题"（拒稿，提问栏是空的）、"算命先生"。
- **该夸就夸**：写清楚行号、真的打开了复现包，都有加分徽章。
- **不好不坏，图个乐**："短信体"、"导演剪辑版"、"十万个为什么"、"客客气气"，以及处处留后路的"审稿人也叠甲"。
- **互掐现场**：同一篇论文有多份评审时，会列出他们在哪里说法相反。

目前只能识别英文评审，卡片有中英文两版。

## 发出去之前

请用**做成图片**按钮，可以直接保存或复制。图里只有人格、锐评和徽章，没有结论、分数、行号、评审原文，也没有 LLM 写的关于论文的话。

整页截图的内容要多得多。审稿人可能认出自己写的评审，也就知道论文是谁的了。论文还在匿名评审的话，请等结果出来再发。

## 隐私简述

| 你做了什么 | 什么会离开你的电脑 |
|---|---|
| 粘贴文字或打开文件 | 没有 |
| 使用可选的 LLM 按钮 | 评审原文，发给你自己配置的服务商 |

在线版的评审同样只留在你的浏览器里。不过网页放在 GitHub 上，和访问任何网站一样，GitHub 能看到你的 IP 地址。

没有账号、cookie、统计和日志。细节见 [PRIVACY.md](PRIVACY.md#隐私说明)。

## 叠甲

- 我们只吐槽文字，不吐槽人。人我们惹不起，人手里有分。
- 审稿是无偿劳动，吐槽审稿也是。大家都不容易。
- 有徽章不代表对方用了 AI，也不代表没用。我们什么都没说。
- 请不要把卡片附在 rebuttal 里。真的，不要。
- 如果你就是那位审稿人：辛苦了，意见很有道理，下一版就改。
- 如果你是程序主席：这是一个关于烤面包机的项目。

网页里还能继续叠。不开玩笑的部分在 [DISCLAIMER.md](DISCLAIMER.md#免责条款)：**只使用你有权使用的评审，不要用它去找审稿人或打扰审稿人。**

<details>
<summary>命令行用法</summary>

如果是克隆下来用的，把下面的 `review-roast` 换成 `python3 -m review_roast`。

```bash
review-roast review.txt --lang zh        # 在终端里看卡片
review-roast review.txt --lang zh --format share   # 不含评审细节的短文字
review-roast --paste --lang zh           # 粘贴后按 Ctrl-D
```

`--format md` 和 `--format json` 不含评审原文，但会显示结论、分数和行号。

</details>

<details>
<summary>可选：让 LLM 补充</summary>

固定规则只能抓固定说法。有些槽点需要判断力，比如论文做的是猫的雨衣，审稿人因为没拿狗做实验而拒稿。这类可以交给模型：

```bash
export GEMINI_API_KEY=...
review-roast --web --llm --provider gemini
```

| `--provider` | 读取的 key | 默认模型 |
|---|---|---|
| `openai`（默认） | `OPENAI_API_KEY` | `gpt-6-luna` |
| `anthropic` | `ANTHROPIC_API_KEY` | `claude-haiku-5-5` |
| `gemini` | `GEMINI_API_KEY` | `gemini-3.5-flash-lite` |
| `deepseek` | `DEEPSEEK_API_KEY` | `deepseek-flash` |
| `openrouter` | `OPENROUTER_API_KEY` | `openai/gpt-6-luna` |
| `ollama` | 不需要，在你自己的电脑上运行 | 用 `--model` 指定 |

`--model NAME` 可以换模型。其他兼容 OpenAI 的接口，用 `--api-base URL --model NAME`，key 放在 `REVIEW_ROAST_API_KEY` 里。每个 key 只会发给它所属的服务商。

免费额度可能会拿你发的内容去改进产品，Google 对 Gemini 免费层就是这样说明的。保密的评审请用 Ollama，或者只用离线规则。

调用失败时卡片保持原样，页面会说明原因，比如 key 不对、被限流或超时。短暂的故障会自动重试两次。

之后每张卡片会多一个按钮，你确认后会把**评审原文**发给这家服务商。保密的评审请不要发给第三方。

没有 key 也行：点**问大模型**，自己把 prompt 贴给模型，再把回答贴回来。

规则是纯文本，写在 [`llm_rules.md`](review_roast/llm_rules.md)。复制一段就能加新规则，用 `--llm-rules FILE` 换成自己的文件。模型必须引用所依据的那一行，引文对不上就丢弃，但它仍可能判断错。

</details>

<details>
<summary>部署一份自己的在线版</summary>

免费，也不需要服务器，因为计算都在访客自己的浏览器里完成。

1. Fork 这个仓库。
2. 在你的 fork 里打开 **Settings > Pages**，把 **Source** 选成 **GitHub Actions**。
3. 打开 **Actions** 页，启用 workflow，选 **Website**，点 **Run workflow**。

几分钟后就能在 `https://你的用户名.github.io/review-roast/` 打开。以后每次推送到 `main` 都会自动更新。想先在自己电脑上看看：

```bash
python3 website/build.py --repository 你的用户名/review-roast
python3 -m http.server 8000 --bind 127.0.0.1 --directory _site
```

构建时会下载 [Pyodide](https://pyodide.org)（能在浏览器里运行的 Python），并核对固定的校验值。

</details>

<details>
<summary>参与贡献</summary>

```bash
python3 -m unittest discover -s tests
uvx ruff check && uvx ruff format --check
```

样例和测试必须全部现编。**不要在 issue 或 pull request 里贴真实评审。** 写烤面包机、点心和小动物都行。

</details>

[MIT License](LICENSE)
