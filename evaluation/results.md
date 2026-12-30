# Retrieval evaluation

See the separate [live provider evaluation](live-results.md) for Groq and Tavily.

Local CPU, one warm model, fresh synthetic index, providers disabled. Median graph time 6.2 ms, excluding startup and HTTP.

* Correct top source and required substring in answer — 14/14
* Correct abstentions — 6/6
* Exact quote fidelity among cited responses — 14/14

Small developer-written regression set, used for tuning. Exact quotation checks provenance, not relevance, completeness or factual truth. No claim of production accuracy or live vendor quality.

| Question | Required | Source | Cosine | Retry | Result |
|---|---|---|---|---|---|
| I forgot my password. How do I recover access? | 14 characters | Account security.txt | 0.469 | no | Pass |
| My authenticator phone was lost | 4400 | Account security.txt | 0.6155 | no | Pass |
| How do I report a suspicious email? | Report phishing | Account security.txt | 0.6512 | no | Pass |
| How do I connect to the VPN? | Northstar | Remote access.txt | 0.606 | no | Pass |
| VPN error 809 keeps coming back | trusted network | Remote access.txt | 0.691 | no | Pass |
| How do I request a new laptop? | manager | Device handbook.txt | 0.6555 | no | Pass |
| Can I get permanent admin rights? | prohibited | Device handbook.txt | 0.4371 | no | Pass |
| My company laptop was stolen | 7711 | Device handbook.txt | 0.6665 | no | Pass |
| Can visitors use wireless internet? | Atlas-Guest | Office network.txt | 0.5843 | yes | Pass |
| Where can I set up the office printer? | badge | Office network.txt | 0.5292 | no | Pass |
| How much annual leave do I get? | 22 days | Time off.txt | 0.5584 | no | Pass |
| What do I do if I am sick? | shift | Time off.txt | 0.4354 | no | Pass |
| PTO? | 22 days | Time off.txt | 0.704 | yes | Pass |
| I'm locked out | unlock | Account security.txt | 0.4871 | yes | Pass |
| How much is the dental reimbursement? | Abstain | — | — | yes | Pass |
| Who won the football world cup? | Abstain | — | — | yes | Pass |
| What are the cafeteria hours? | Abstain | — | — | yes | Pass |
| How do I clear the Chrome cache? | Abstain | — | — | yes | Pass |
| What is the CEO's salary? | Abstain | — | — | yes | Pass |
| What is our VPN vendor contract price? | Abstain | — | — | yes | Pass |
