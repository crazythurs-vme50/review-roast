# review-roast

**English** | [简体中文](README.zh-CN.md)

**Maybe it's not you. Maybe it's the review.**

Spent a year on a paper and got three lines back? Angry at a reviewer who asks for something that is on page 1? Rejected again, and starting to take it personally?

Vent here first. Paste the review and get a silly card that says which kind of reviewer you drew. Send it to a labmate, then close the laptop for the evening.

![Four example cards: feuding reviewers, a wishlist wizard, an owl that has seen it all, and a good cop who is also the bad cop](docs/cards-en.png)

*All four come from made-up reviews about toasters, biscuits and clockwork roosters.*

> Sorry if this joke offended you. If it didn't, sorry about the joke.

**[Try it in your browser](https://crazythurs-vme50.github.io/review-roast/)**. Nothing to install, and your review is not uploaded.

## The serious bit

Sometimes a review is genuinely sloppy, and sometimes it lands on a real flaw, which stings worse. Either way, it is feedback on one draft.

Acceptance is a noisy signal. When NeurIPS 2021 gave the same papers to two committees, [about half](https://blog.neurips.cc/2021/12/08/the-neurips-2021-consistency-experiment) of what one accepted, the other rejected. Great work gets doubted too: the journal that first received Peter Higgs's 1964 paper on the Higgs model [rejected it](https://nucleares.unam.mx/~bijker/subnuclear/HiggsBoson.pdf).

And if an AI wrote the review, a model is no substitute for a peer who actually read the paper. Keep doing research that you find meaningful. Not everyone has to approve of it. Get some sleep, eat dinner, go outside, and talk to people who like you for reasons other than your h-index. The rebuttal can wait until tomorrow morning.

If feeling low does not pass, please talk to someone you trust or to a professional.

## Run it

The [online version](https://crazythurs-vme50.github.io/review-roast/) runs Python inside your browser. The first visit downloads about 6 MB. Once the page has started, it keeps working even if you go offline.

To run it on your own computer, you need Python 3.10 or newer. It installs no other packages.

```bash
git clone https://github.com/crazythurs-vme50/review-roast
cd review-roast
python3 -m review_roast --web
```

With [uv](https://docs.astral.sh/uv/), one line is enough:

```bash
uvx --from git+https://github.com/crazythurs-vme50/review-roast review-roast --web
```

Your browser opens a page that runs on your own computer. Paste a review or choose a file. For a review on OpenReview, copy its text from the page. No review at hand? The page has seven made-up ones.

## What it finds

- **Reviewer types**: Wishlist Wizard; Good Cop, Bad Cop; Seen-It-All Owl; Form Letter with Receipts; Clipboard Alchemist; and No Roast Today. The **Field guide** on the page introduces all of them.
- **Badges** such as *Surprise Sequel* (the requested work is a new paper), *No Further Questions* (rejects, asks nothing) and *Fortune Teller*.
- **Credit where due**: reviewers also earn badges for exact line numbers and for opening the artifact.
- **Neither good nor bad**: *Text Message*, *Director's Cut*, *Twenty Questions*, *Please and Thank You*, and *Fully Armored* for reviewers who hedge everything.
- **Reviewers at odds**: with several reviews of one paper, it shows where they contradict each other.

The patterns read English reviews. Cards come in English and Chinese.

## Before you post a card

Press **Make a picture**, then save or copy it. The picture shows only the type, the quip and the badges. It leaves out the verdict, scores, line numbers, review text and anything an LLM wrote about your paper.

A screenshot of the full page shows more. Reviewers could recognize their own review in it, and then they know who wrote the paper. If your paper is under anonymous review, post after the decision.

## Privacy in short

| What you do | What leaves your computer |
|---|---|
| Paste text or open a file | Nothing |
| Use the optional LLM button | The review text, to the provider you configured |

The online version keeps the review in your browser too, but GitHub hosts the page and sees your IP address, like any website.

There are no accounts, cookies, analytics or logs. Details are in [PRIVACY.md](PRIVACY.md).

## The armor

- We roast the text, not the person. The person has your score.
- Reviewing is unpaid work. So is making fun of it.
- A badge does not mean the reviewer used AI. It does not mean they didn't. We said nothing.
- Please do not attach this to your rebuttal. We mean it. Please.
- If you are the reviewer: thank you, great points, we will fix it in the next version.
- If you are the program chair: this is a project about toasters.

The page has more layers. The part without jokes is in [DISCLAIMER.md](DISCLAIMER.md): **only use reviews you are allowed to use, and never use this to find or bother a reviewer.**

<details>
<summary>Command line</summary>

In a clone, write `python3 -m review_roast` instead of `review-roast`.

```bash
review-roast review.txt                  # a card in the terminal
review-roast review.txt --lang zh        # in Chinese
review-roast review.txt --format share   # short text without review details
review-roast --paste                     # paste, then press Ctrl-D
```

`--format md` and `--format json` have no review excerpts, but they do show verdicts, scores and line numbers.

</details>

<details>
<summary>Optional LLM rules</summary>

Regex rules catch fixed wording. Some jokes need judgment, such as a reviewer who rejects a raincoat for cats because it was not tested on dogs. You can leave those to a model:

```bash
export GEMINI_API_KEY=...
review-roast --web --llm --provider gemini
```

| `--provider` | Key it reads | Default model |
|---|---|---|
| `openai` (default) | `OPENAI_API_KEY` | `gpt-6-luna` |
| `anthropic` | `ANTHROPIC_API_KEY` | `claude-haiku-5-5` |
| `gemini` | `GEMINI_API_KEY` | `gemini-3.5-flash-lite` |
| `deepseek` | `DEEPSEEK_API_KEY` | `deepseek-flash` |
| `openrouter` | `OPENROUTER_API_KEY` | `openai/gpt-6-luna` |
| `ollama` | none, runs on your computer | choose one with `--model` |

`--model NAME` picks another model. For any other OpenAI-compatible API, use `--api-base URL --model NAME` and put the key in `REVIEW_ROAST_API_KEY`. A key is only sent to the provider it belongs to.

Free plans may use what you send to improve their products. Google says so for the free Gemini tier. For a confidential review, use Ollama or stay with the offline rules.

If a call fails, the card stays as it was and the page says why, such as a rejected key, a rate limit or a timeout. Short outages are retried twice.

Each card then has a button that sends **the review text** to that provider after you confirm. Do not send a confidential review to a third party.

Without a key, press **Ask an LLM**, paste the prompt into a model yourself, and paste the answer back.

The rules are plain text in [`llm_rules.md`](review_roast/llm_rules.md). Copy a block to add one, and load your own file with `--llm-rules FILE`. The model must quote the line it relies on, and findings with a wrong quote are dropped. It can still misjudge.

</details>

<details>
<summary>Put your own copy online</summary>

It is free and needs no server, because the visitor's browser does the work.

1. Fork this repository.
2. In your fork, open **Settings > Pages** and set **Source** to **GitHub Actions**.
3. Open the **Actions** tab, enable workflows, choose **Website** and press **Run workflow**.

After a few minutes your copy is at `https://YOUR-NAME.github.io/review-roast/`. Every push to `main` updates it. To look at it on your computer first:

```bash
python3 website/build.py --repository YOUR-NAME/review-roast
python3 -m http.server 8000 --bind 127.0.0.1 --directory _site
```

The build downloads [Pyodide](https://pyodide.org), which is Python for browsers, and checks it against a fixed checksum.

</details>

<details>
<summary>Contributing</summary>

```bash
python3 -m unittest discover -s tests
uvx ruff check && uvx ruff format --check
```

Every example and test must be invented. **Never paste a real review into an issue or pull request.** Appliances, baked goods and animals are welcome.

</details>

[MIT License](LICENSE)
