# Privacy

[中文版在下面](#隐私说明)

review-roast runs on your computer or, in the online version, inside your browser. The project has no server of its own, so your review never reaches us.

**What leaves your computer**

| Action | Sent | To |
|---|---|---|
| Paste text, open a file, make a picture | Nothing | – |
| Open the online version | Your IP address and the usual browser details, like on any website. Never the review | [GitHub](https://docs.github.com/en/pages/getting-started-with-github-pages/what-is-github-pages#data-collection), which hosts the page |
| Use `--llm` or **Analyze with the API** | The review text, up to 24,000 characters, and your API key | The provider you configured |
| Copy the prompt from **Ask an LLM** | Nothing until you paste it somewhere. It contains the review text | – |

**Your review**

- It is kept in memory while the program runs. It is not written to disk or logged.
- The page uses no cookies, browser storage, analytics or outside files.
- The local page only answers requests from your own computer and refuses other websites.
- The online page may only load its own files. Your browser enforces this, and the page keeps working if you go offline after it has started.

**Your API key** (local version only)

- It is read from an environment variable and sent only to the provider you configured.
- It is never sent to the page, and it is removed from error messages.
- Unencrypted connections are refused, except to your own computer.

**What we cannot control**

- Browser extensions, such as grammar checkers and translators, can read any page. The page asks them to stay away, but they may ignore it. Use a private window if in doubt.
- Clipboard managers keep what you copy, and shells keep commands you type, including a key typed into a command.
- LLM providers have their own rules for storing your text.

---

# 隐私说明

review-roast 在你自己的电脑上运行；在线版在你的浏览器里运行。项目没有自己的服务器，你的评审到不了我们手里。

**什么会离开你的电脑**

| 操作 | 发出的内容 | 发给谁 |
|---|---|---|
| 粘贴文字、打开文件、做成图片 | 没有 | – |
| 打开在线版 | 和访问任何网站一样，会有 IP 地址和浏览器信息，但没有评审 | [GitHub](https://docs.github.com/en/pages/getting-started-with-github-pages/what-is-github-pages#data-collection)，网页托管在上面 |
| 使用 `--llm` 或**用 API 分析** | 评审原文（最多 24,000 字符）和你的 API key | 你配置的服务商 |
| 复制**问大模型**里的 prompt | 你不贴去别处就不会外发；注意里面有评审原文 | – |

**你的评审**

- 只在程序运行时留在内存里，不写入硬盘，也不记日志。
- 网页不使用 cookie、浏览器存储、统计工具或外部文件。
- 本地版网页只回应你自己电脑的请求，拒绝其他网站。
- 在线版受浏览器限制，只能加载自身文件；页面启动后断网也能用。

**你的 API key**（只有本地版会用到）

- 从环境变量读取，只发给你配置的服务商。
- 不会传给网页，也会从错误信息里去掉。
- 除了连接你自己的电脑，不加密的连接一律拒绝。

**我们管不了的**

- 语法检查、翻译之类的浏览器扩展能读取任何网页。页面请它们别插手，但它们可能不听。不放心就用无痕窗口。
- 剪贴板工具会保存你复制的内容；终端会保存你输入的命令，包括直接写在命令里的 key。
- LLM 服务商怎么保存你的文字，由它们自己的规定决定。
