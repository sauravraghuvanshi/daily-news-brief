# News sources, tested

Tested on 24 December 2026, and the four newest on 30 December. **138 of 138 sources opened from the running App
Service** and gave articles the app could read.

- **Newest** is the newest item the app saw.
- **A week** is how many items carried a date in the last seven days. A feed that shows only its latest items can count
  low.
- A page that opens but holds no articles counts as failed. **About this brief** lists every failure, and after three days
  names another source that covers the same topic.

To test them all from your computer, run `python scripts/test_sources.py`. To change the list, edit
[config/sources.yaml](../config/sources.yaml). Why these, and the rules the app follows: [news sources](decisions/news-sources.md).

## AI labs outside China

| Source | Read as | From App Service | Newest | A week |
|---|---|---|---|---|
| [OpenAI](https://openai.com/news/rss.xml) | Feed | Opened | 23 Dec | 18 |
| [OpenAI API changelog](https://developers.openai.com/api/docs/changelog) | Page | Opened | 21 Dec | 5 |
| [Anthropic](https://www.anthropic.com/news) | Page | Opened | 21 Dec | 5 |
| [Claude changelog](https://claude.com/changelog) | Page | Opened | 22 Dec | 20 |
| [Claude API release notes](https://platform.claude.com/docs/en/release-notes/overview) | Page | Opened | 22 Dec | 3 |
| [Google DeepMind](https://deepmind.google/blog/rss.xml) | Feed | Opened | 22 Dec | 1 |
| [Google AI blog](https://blog.google/innovation-and-ai/rss/) | Feed | Opened | 18 Dec | 3 |
| [Google Research](https://research.google/blog/rss/) | Feed | Opened | 23 Dec | 5 |
| [Gemini API changelog](https://ai.google.dev/gemini-api/docs/changelog) | Page | Opened | 18 Dec | 1 |
| [Meta AI research](https://research.meta.ai/blog/) | Page | Opened | 18 Dec | 1 |
| [Meta newsroom](https://about.fb.com/news/feed/) | Feed | Opened | 21 Dec | 2 |
| [Mistral](https://mistral.ai/news) | Page | Opened | 22 Dec | 1 |
| [SpaceX Super Intelligence](https://spacexsi.com/news) | Page | Opened | 22 Oct | 0 |
| [Official Microsoft Blog](https://blogs.microsoft.com/feed/) | Feed | Opened | 8 Dec | 0 |
| [NVIDIA blog](https://blogs.nvidia.com/feed/) | Feed | Opened | 17 Dec | 1 |
| [NVIDIA press releases](https://nvidianews.nvidia.com/releases.xml) | Feed | Opened | 14 Dec | 0 |
| [Cohere](https://cohere.com/blog) | Page | Opened | 23 Dec | 2 |
| [Thinking Machines](https://thinkingmachines.ai/blog/) | Page | Opened | 23 Dec | 1 |
| [Hugging Face blog](https://huggingface.co/blog/feed.xml) | Feed | Opened | 21 Dec | 5 |

## China's AI labs

| Source | Read as | From App Service | Newest | A week |
|---|---|---|---|---|
| [DeepSeek](https://api-docs.deepseek.com/updates/) | Page | Opened | 14 Dec | 0 |
| [Alibaba Cloud Model Studio](https://www.alibabacloud.com/help/en/model-studio/newly-released-models) | Page | Opened | 22 Dec | 3 |
| [Moonshot AI](https://www.kimi.com/en/blog/) | Page | Opened | 22 Dec | 1 |
| [Z.ai](https://docs.z.ai/release-notes/new-released) | Page | Opened | 26 Aug | 0 |
| [MiniMax](https://platform.minimax.io/docs/release-notes/models) | Page | Opened | 3 Dec | 0 |
| [Tencent Hunyuan](https://hy.tencent.com/research) | API | Opened | 3 Dec | 0 |
| [ByteDance Seed](https://seed.bytedance.com/en/research) | Page | Opened | 14 Dec | 0 |
| [Baidu ERNIE](https://ernie.baidu.com/blog/) | Page | Opened | 11 Nov | 0 |
| [DeepSeek on Hugging Face](https://huggingface.co/deepseek-ai) | API | Opened | 12 Dec | 0 |
| [Qwen on Hugging Face](https://huggingface.co/Qwen) | API | Opened | 3 Dec | 0 |
| [Moonshot AI on Hugging Face](https://huggingface.co/moonshotai) | API | Opened | 2 Nov | 0 |
| [Z.ai on Hugging Face](https://huggingface.co/zai-org) | API | Opened | 1 Dec | 0 |
| [MiniMax on Hugging Face](https://huggingface.co/MiniMaxAI) | API | Opened | 8 Nov | 0 |
| [Tencent on Hugging Face](https://huggingface.co/tencent) | API | Opened | 22 Dec | 3 |
| [ByteDance Seed on Hugging Face](https://huggingface.co/ByteDance-Seed) | API | Opened | 6 Nov | 0 |
| [Baidu on Hugging Face](https://huggingface.co/baidu) | API | Opened | 25 Nov | 0 |
| [StepFun on Hugging Face](https://huggingface.co/stepfun-ai) | API | Opened | 14 Oct | 0 |
| [Xiaomi MiMo on Hugging Face](https://huggingface.co/XiaomiMiMo) | API | Opened | 27 Sep | 0 |

## English coverage of China's AI

| Source | Read as | From App Service | Newest | A week |
|---|---|---|---|---|
| [South China Morning Post](https://www.scmp.com/rss/36/feed) | Feed | Opened | 24 Dec | 44 |
| [Pandaily](https://pandaily.com/feed/) | Feed | Opened | 24 Dec | 20 |
| [TechNode](https://technode.com/feed/) | Feed | Opened | 24 Dec | 30 |
| [Hello China Tech](https://hellochinatech.com/feed) | Feed | Opened | 24 Dec | 4 |
| [ChinaTalk](https://www.chinatalk.media/feed) | Feed | Opened | 17 Dec | 1 |
| [Interconnects](https://www.interconnects.ai/feed) | Feed | Opened | 19 Dec | 1 |

## Cloud and developer tools

| Source | Read as | From App Service | Newest | A week |
|---|---|---|---|---|
| [Azure updates](https://www.microsoft.com/releasecommunications/api/v2/azure/rss) | Feed | Opened | 21 Dec | 6 |
| [Microsoft Foundry blog](https://devblogs.microsoft.com/foundry/feed/) | Feed | Opened | 18 Dec | 1 |
| [AWS what's new](https://aws.amazon.com/about-aws/whats-new/recent/feed/) | Feed | Opened | 23 Dec | 79 |
| [AWS News Blog](https://aws.amazon.com/blogs/aws/feed/) | Feed | Opened | 14 Dec | 0 |
| [Google Cloud release notes](https://docs.cloud.google.com/feeds/gcp-release-notes.xml) | Feed | Opened | 23 Dec | 6 |
| [Google Cloud blog](https://cloudblog.withgoogle.com/rss/) | Feed | Opened | 21 Dec | 17 |
| [Cloudflare changelog](https://developers.cloudflare.com/changelog/rss/index.xml) | Feed | Opened | 24 Dec | 43 |
| [GitHub changelog](https://github.blog/changelog/feed/) | Feed | Opened | 23 Dec | 10 |
| [Vercel changelog](https://vercel.com/atom) | Feed | Opened | 23 Dec | 33 |
| [Oracle Cloud release notes](https://docs.oracle.com/en-us/iaas/releasenotes/) | Page | Opened | 22 Dec | 9 |
| [Alibaba Cloud blog](https://www.alibabacloud.com/blog) | Page | Opened | 24 Dec | 20 |

## News and analysis

| Source | Read as | From App Service | Newest | A week |
|---|---|---|---|---|
| [The Decoder](https://the-decoder.com/) | Page | Opened | 24 Dec | 6 |
| [TechCrunch](https://techcrunch.com/category/artificial-intelligence/feed/) | Feed | Opened | 23 Dec | 20 |
| [The Verge](https://www.theverge.com/rss/ai-artificial-intelligence/index.xml) | Feed | Opened | 23 Dec | 10 |
| [InfoQ](https://feed.infoq.com/ai-ml-data-eng/) | Feed | Opened | 23 Dec | 9 |
| [Simon Willison](https://simonwillison.net/atom/everything/) | Feed | Opened | 23 Dec | 23 |
| [Epoch AI](https://epoch.ai/atom.xml) | Feed | Opened | 23 Dec | 5 |
| [The New Stack](https://thenewstack.io/feed/) | Feed | Opened | 23 Dec | 26 |
| [SiliconANGLE](https://siliconangle.com/feed/) | Feed | Opened | 24 Dec | 30 |
| [Data Center Dynamics](https://www.datacenterdynamics.com/en/rss/) | Feed | Opened | 24 Dec | 20 |
| [Ars Technica](https://feeds.arstechnica.com/arstechnica/index) | Feed | Opened | 23 Dec | 20 |
| [The Guardian](https://www.theguardian.com/technology/artificialintelligenceai/rss) | Feed | Opened | 24 Dec | 20 |
| [The Information](https://www.theinformation.com/feed), its public feed only | Feed | Opened | 30 Dec | 20 |
| [BBC News](https://feeds.bbci.co.uk/news/technology/rss.xml) | Feed | Opened | 23 Dec | 15 |
| [CNBC](https://www.cnbc.com/id/19854910/device/rss/rss.html) | Feed | Opened | 24 Dec | 30 |
| [BleepingComputer](https://www.bleepingcomputer.com/feed/) | Feed | Opened | 24 Dec | 15 |
| [The Hacker News](https://feeds.feedburner.com/TheHackersNews) | Feed | Opened | 24 Dec | 50 |
| [ET CISO](https://ciso.economictimes.indiatimes.com/rss/recentstories) | Feed | Opened | 30 Dec | 20 |

## Discussion

| Source | Read as | From App Service | Newest | A week |
|---|---|---|---|---|
| [AINews](https://latent.space/feeds/news.xml) | Feed | Opened | 24 Dec | 5 |
| [Techmeme](https://www.techmeme.com/feed.xml) | Feed | Opened | 24 Dec | 15 |
| [Hacker News](https://hn.algolia.com/api/v1/search_by_date) | API | Opened | 24 Dec | 29 |
| [TLDR AI](https://tldr.tech/api/rss/ai) | Feed | Opened | 23 Dec | 4 |
| [Generative AI](https://newsletter.genai.works/), split into its stories | Feed | Opened | 29 Dec | 6 |
| [Hugging Face papers](https://huggingface.co/api/daily_papers) | API | Opened | 22 Dec | 9 |

## India

| Source | Read as | From App Service | Newest | A week |
|---|---|---|---|---|
| [Entrackr](https://entrackr.com/rss) | Feed | Opened | 24 Dec | 50 |
| [Inc42](https://inc42.com/feed/) | Feed | Opened | 24 Dec | 24 |
| [YourStory](https://yourstory.com/feed) | Feed | Opened | 24 Dec | 20 |
| [Economic Times](https://economictimes.indiatimes.com/tech/artificial-intelligence) | Page | Opened | 24 Dec | 10 |
| [Economic Times](https://economictimes.indiatimes.com/tech/rssfeeds/13357270.cms) | Feed | Opened | 24 Dec | 50 |
| [Economic Times](https://economictimes.indiatimes.com/tech/startups/rssfeeds/78570540.cms) | Feed | Opened | 24 Dec | 31 |
| [Economic Times](https://economictimes.indiatimes.com/tech/information-tech/rssfeeds/78570530.cms) | Feed | Opened | 24 Dec | 9 |
| [Economic Times](https://gcc.economictimes.indiatimes.com/rss/recentstories) | Feed | Opened | 24 Dec | 15 |
| [Economic Times](https://economictimes.indiatimes.com/markets/ipos/fpos/rssfeeds/14655708.cms) | Feed | Opened | 24 Dec | 49 |
| [Economic Times](https://economictimes.indiatimes.com/markets/rssfeeds/1977021501.cms) | Feed | Opened | 24 Dec | 50 |
| [Moneycontrol](https://www.moneycontrol.com/news/technology/) | Page | Opened | 24 Dec | not counted |
| [Moneycontrol](https://www.moneycontrol.com/news/business/markets/) | Page | Opened | 4 Jan | 6 |
| [The Hindu](https://www.thehindu.com/business/feeder/default.rss) | Feed | Opened | 24 Dec | 60 |
| [The Hindu](https://www.thehindu.com/news/national/feeder/default.rss) | Feed | Opened | 24 Dec | 60 |
| [The Hindu](https://www.thehindu.com/elections/feeder/default.rss) | Feed | Opened | 23 Dec | 10 |
| [Economic Times](https://economictimes.indiatimes.com/news/politics-and-nation/rssfeeds/1052732854.cms) | Feed | Opened | 24 Dec | 50 |
| [Business Standard](https://www.business-standard.com/rss/politics-155.rss) | Feed | Opened | 23 Dec | 12 |
| [NDTV](https://feeds.feedburner.com/ndtvnews-india-news) | Feed | Opened | 24 Dec | 20 |
| [Hindustan Times](https://www.hindustantimes.com/feeds/rss/india-news/rssfeed.xml) | Feed | Opened | 24 Dec | 100 |
| [Mint](https://www.livemint.com/rss/AI) | Feed | Opened | 24 Dec | 30 |
| [Business Standard](https://www.business-standard.com/rss/technology-108.rss) | Feed | Opened | 24 Dec | 35 |
| [Business Standard](https://www.business-standard.com/rss/companies-101.rss) | Feed | Opened | 24 Dec | 35 |
| [Mint](https://www.livemint.com/rss/companies) | Feed | Opened | 24 Dec | 35 |
| [The Hindu](https://www.thehindu.com/sci-tech/technology/feeder/default.rss) | Feed | Opened | 24 Dec | 59 |
| [Business Standard](https://www.business-standard.com/rss/markets-106.rss) | Feed | Opened | 24 Dec | 35 |
| [IndianStartupNews](https://indianstartupnews.com/rss) | Feed | Opened | 24 Dec | 36 |
| [Reserve Bank of India](https://www.rbi.org.in/pressreleases_rss.xml) | Feed | Opened | 24 Dec | 10 |
| [SEBI](https://www.sebi.gov.in/sebirss.xml) | Feed | Opened | 23 Dec | 30 |
| [PRS Legislative Research](https://prsindia.org/billtrack) | Page | Opened | 24 Dec | not counted |

## Markets

Added when the brief learned to report how the markets closed and [what analysts say about shares](decisions/markets.md).
Some are read only for that part and never become stories.

| Source | Read as | Used for | From App Service | Newest | A week |
|---|---|---|---|---|---|
| [CNBC](https://www.cnbc.com/id/20910258/device/rss/rss.html) | Feed | Stories too | Opened | 24 Dec | 5 |
| [CNBC](https://www.cnbc.com/id/15839069/device/rss/rss.html) | Feed | Stories too | Opened | 23 Dec | 7 |
| [CNBC](https://www.cnbc.com/id/15839135/device/rss/rss.html) | Feed | Stories too | Opened | 19 Dec | 5 |
| [MarketWatch](https://feeds.content.dowjones.io/public/rss/mw_topstories) | Feed | Stories too | Opened | 24 Dec | 10 |
| [The Wall Street Journal](https://feeds.content.dowjones.io/public/rss/RSSMarketsMain) | Feed | Stories too | Opened | 24 Dec | 55 |
| [TradingView](https://www.tradingview.com/news/top-providers/tradingview/) | Page | Markets part only | Opened | 24 Dec | 30 |
| [Yahoo Finance](https://finance.yahoo.com/topic/stock-market-news/) | Page | Markets part only | Opened | 24 Dec | 57 |
| [Yahoo Finance](https://finance.yahoo.com/topic/tech/) | Page | Markets part only | Opened | 24 Dec | 37 |
| [Yahoo Finance](https://finance.yahoo.com/topic/earnings/) | Page | Markets part only | Opened | 24 Dec | 25 |
| [TheStreet](https://www.thestreet.com/.rss/full/) | Feed | Markets part only | Opened | 24 Dec | 50 |
| [Kiplinger](https://www.kiplinger.com/feed/all) | Feed | Markets part only | Opened | 24 Dec | 50 |
| [DIGITIMES](https://www.digitimes.com/rss/daily.xml) | Feed | Stories too | Opened | 24 Dec | 67 |
| [TrendForce](https://www.trendforce.com/news/) | Page | Stories too | Opened | 24 Dec | 5 |
| [TrendForce](https://www.trendforce.com/presscenter/news) | Page | Stories too | Opened | 24 Dec | 5 |
| [StorageNewsletter](https://www.storagenewsletter.com/feed/) | Feed | Stories too | Opened | 24 Dec | 20 |
| [Crunchbase News](https://news.crunchbase.com/feed/) | Feed | Stories too | Opened | 23 Dec | 5 |
| [TechCrunch](https://techcrunch.com/category/venture/feed/) | Feed | Stories too | Opened | 21 Dec | 4 |
| [Economic Times](https://economictimes.indiatimes.com/markets/stocks/news/rssfeeds/2146843.cms) | Feed | Stories too | Opened | 24 Dec | 50 |
| [Economic Times](https://economictimes.indiatimes.com/markets/us-stocks/news) | Page | Stories too | Opened | 24 Dec | 16 |
| [Economic Times](https://economictimes.indiatimes.com/markets/expert-view/rssfeeds/50649960.cms) | Feed | Markets part only | Opened | 24 Dec | 16 |
| [Mint](https://www.livemint.com/rss/markets) | Feed | Stories too | Opened | 24 Dec | 35 |
| [Moneycontrol](https://www.moneycontrol.com/news/business/stocks/) | Page | Markets part only | Opened | 24 Dec | 7 |
| [Business Standard](https://www.business-standard.com/markets/news) | Page | Stories too | Opened | 24 Dec | 18 |
| [BusinessLine](https://www.thehindubusinessline.com/markets/stock-markets/feeder/default.rss) | Feed | Stories too | Opened | 24 Dec | 60 |
| [BusinessLine](https://www.thehindubusinessline.com/portfolio/feeder/default.rss) | Feed | Markets part only | Opened | 24 Dec | 45 |
| [NDTV Profit](https://feeds.feedburner.com/ndtvprofit-latest) | Feed | Stories too | Opened | 24 Dec | 20 |
| [Vested](https://vestedfinance.com/blog/) | Page | Stories too | Opened | 24 Dec | 1 |

## Something different

| Source | Read as | From App Service | Newest | A week |
|---|---|---|---|---|
| [BBC News](https://feeds.bbci.co.uk/news/science_and_environment/rss.xml) | Feed | Opened | 24 Dec | 28 |
| [Quanta Magazine](https://www.quantamagazine.org/feed/) | Feed | Opened | 23 Dec | 3 |
| [Nature](https://www.nature.com/nature.rss) | Feed | Opened | 23 Dec | 59 |
| [The Guardian](https://www.theguardian.com/science/rss) | Feed | Opened | 24 Dec | 19 |
| [The Conversation](https://theconversation.com/global/articles.atom) | Feed | Opened | 23 Dec | 10 |

## Used only to check for misses

The app never builds an edition from these. Sunday's check compares the week with them.

| Source | Read as | Newest | A week |
|---|---|---|---|
| [LLM Releases](https://www.llm-releases.com/latest) | Page | 22 Dec | 4 |
| [Zvi Mowshowitz](https://thezvi.wordpress.com/feed/) | Feed | 23 Dec | 7 |
| [Last Week in AI](https://lastweekin.ai/feed) | Feed | 1 Dec | 0 |
| [Import AI](https://jack-clark.net/feed/) | Feed | 7 Dec | 0 |
| [Recode China AI](https://www.recodechinaai.com/feed) | Feed | 20 Dec | 1 |
| [CTC Decoded](https://ctcdecoded.com/) | Page | 24 Dec | 21 |

## Weekly reads

[Weekly reads](decisions/reads.md) have a list of their own in [config/reads.yaml](../config/reads.yaml): 144 blogs and
pages by the people who run tech companies, AI labs and banks, by engineering teams, and by the analysts and investors who
study them. On 30 December the live app could read all of them. A few keep programs out of their pages, and are read from
their own feeds instead. To test them, run `python scripts/test_sources.py --reads`.

## Tried and left out

| Source | Why |
|---|---|
| The Indian Express, ChinAI, VentureBeat, Scroll | They open from a home connection but refuse cloud addresses. The Hindu, Economic Times, Business Standard and NDTV cover Indian politics instead. ChinaTalk covers ChinAI's topic |
| The Register, Lobsters, MediaNama | Their rules don't allow this use |
| Tencent Hunyuan's research page | It's empty until JavaScript fills it in, so the app reads the list behind it |
| Investing.com, Benzinga, MarketScreener | They refuse cloud addresses. TradingView and Yahoo Finance carry the same ratings |
| CNBC Pro | It's for subscribers only |
| Gartner, Counterpoint, McKinsey, LPL Research and DoorDash, for Weekly reads | They refuse cloud addresses. TrendForce, Deloitte, Epoch AI, SemiAnalysis and IEEE Spectrum cover chips, memory and AI |
| Andrew Ng's letters in The Batch, and ARK Invest, for Weekly reads | They refuse cloud addresses |
| Blogs at substack.com itself, such as Clouded Judgement | It refuses cloud addresses. Substack blogs with an address of their own open |
| YourStory's newsletter pages | They give the live app a bot check. The brief reads YourStory's own feed, which has its stories |
| Microsoft AI's news page, DBS | They give the live app a bot check. For Weekly reads, Mustafa Suleyman's own site and a web search stand in |
| INDmoney | It gives cloud addresses a bot check. Economic Times, Mint, Moneycontrol and Vested carry the same news |
| LinkedIn and X | They don't allow apps, and the app never reads social networks. Weekly reads follows their authors [on their own sites](decisions/reads.md) |
| Blocks and Files, CNBC-TV18 | Their rules don't allow this use |
| Old feeds from Economic Times, Moneycontrol, MarketWatch and TrendForce | They stopped months ago, so the app reads those sites' pages instead |
| The Batch | It refuses cloud addresses. Zvi Mowshowitz's round-ups do the same job for Sunday's check |

## Status pages

These answer "Is anything down?", every three minutes.

| Service | Its status page | Worth knowing |
|---|---|---|
| Azure | [Open](https://azure.status.microsoft/en-us/status) | Azure's public page covers widespread incidents only. |
| Microsoft 365 | [Open](https://status.cloud.microsoft/m365/) | Microsoft's public page covers the largest incidents only. |
| AWS | [Open](https://health.aws.amazon.com/health/status) |  |
| Google Cloud | [Open](https://status.cloud.google.com/) |  |
| OpenAI | [Open](https://status.openai.com/) |  |
| Claude | [Open](https://status.claude.com/) |  |
| GitHub | [Open](https://www.githubstatus.com/) |  |
| Gemini API | [Open](https://aistudio.google.com/status) | Checked through Google Cloud's status page. AI Studio's own page can't be read by an app. |
| Cloudflare | [Open](https://www.cloudflarestatus.com/) |  |
| Hugging Face | [Open](https://status.huggingface.co/) |  |
| DeepSeek | [Open](https://status.deepseek.com/) |  |
