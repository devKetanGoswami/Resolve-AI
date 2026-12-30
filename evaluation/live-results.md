# Live integration evaluation

[Render deployment](https://resolveai-atlas.onrender.com) · 2026-12-30 08:39 UTC · 5/5 checks passed

| Path | Synthetic question | Expected evidence | Route | Seconds | Result |
|---|---|---|---|---:|---|
| Groq | How do I connect to the VPN? | Remote access.txt | internal | 0.88 | Pass |
| Groq | PTO? | Time off.txt | internal | 0.70 | Pass |
| Tavily | How do I clear the Chrome cache? | support.google.com | web | 1.76 | Pass |
| Tavily | How do I set up Outlook automatic replies? | support.microsoft.com | web | 1.81 | Pass |
| Control | What is our VPN contract price? | Abstain | abstain | 0.13 | Pass |

Groq must select text from the expected sample, preserve the target phrase and emit the selection trace. A local quote alone fails. Tavily must return the expected HTTPS vendor domain after a rewrite, with the target phrase and a matching excerpt. Microsoft Learn cannot satisfy this check. The control must abstain with no approved search topic.

Times include the public HTTP round trip after readiness. Each question runs once in a fresh thread. The temporary workspace is deleted. These checks measure integration behavior on a small sample. They do not measure general answer accuracy or provider availability over time.

## Deployment comparison

The first run at 08:37 UTC on [360f777](https://github.com/devKetanGoswami/Resolve-AI/commit/360f777) passed 2/5. Both Groq requests fell back to local quotes, Chrome returned a valid source and Outlook abstained. The unsupported pricing question also abstained as intended.

The table above records the repeat run on [f9e2683](https://github.com/devKetanGoswami/Resolve-AI/commit/f9e2683). The update replaced the [retired Llama default](https://console.groq.com/docs/deprecations) with openai/gpt-oss-20b, clarified the fixed Outlook phrase and ranked eligible vendor passages by local similarity. Both runs used identical questions, checks and evidence cutoffs. The original fallback did not expose the precise provider error. These are regression cases used during tuning.

For the successful run both internal traces included **Groq selected evidence**. The Chrome and Outlook web results scored 0.693 and 0.800 cosine similarity respectively. These scores indicate relevance, not factual accuracy.
