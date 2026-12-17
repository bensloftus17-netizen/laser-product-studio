# Public social sources in Demand Watch

The scanner runs on the existing six-hour GitHub schedule and when Studio requests a fresh scan. Add secrets to both GitHub Actions and Render to enable the same sources in both places. Leave unused settings blank. Never commit tokens or feed URLs.

| Source | Setting | Coverage |
| --- | --- | --- |
| Bluesky | None | A limited number of recent English keyword searches, if the public endpoint accepts them |
| Mastodon | None | Public local posts on mastodon.social matching four workshop hashtags |
| X | X_BEARER_TOKEN | Recent original English posts. Enable only with approved API access and budget. |
| Web discovery | GEMINI_API_KEY | One extra grounded web search per scan looking for Facebook group, Instagram, X, TikTok and Threads post links. Search citations alone never qualify. |
| Authorised listening service | DEMAND_PUBLIC_FEED_URL | Optional trusted HTTPS JSON feed of public posts. No private groups, messages, reposts or generated summaries. |

## Feed contract

Supply an HTTPS endpoint returning an array of up to 300 records within 750 KB. Use an approved provider or adapter with permission to process and retain the public evidence. Studio does not supply a subscription. Example schema with fictional values

~~~json
[{
  "source": "Facebook Groups",
  "url": "https://www.facebook.com/groups/example/posts/123",
  "author_id": "stable-pseudonymous-platform-id",
  "text": "I wish someone made a slim puller for removing injectors.",
  "posted_on": "2026-12-10",
  "visibility": "public",
  "original": true
}]
~~~

Use the exact source labels in demand_social.SOCIAL and canonical post links. Use the same platform author ID as direct APIs where available. Only include posts that may be stored in the repository history. The scheduled collector saves short excerpts, public links, dates, matching labels and hashed author identifiers. Verify retention rights before enabling a provider.

## Review

Only two or more distinct matching reports can create an idea. A repeated URL, identical normalised request, same platform author or known shared conversation cannot provide the second report. People using different accounts and paraphrased cross-posts can still be counted twice. Check the original evidence before treating an idea as a range gap. Results combine historical and current evidence. Successful searches do not guarantee matches or exhaustive coverage.

Run `python -m unittest -v test_demand_social` for offline checks.
