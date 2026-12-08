# Market and demand signals for a mobile-app legal / privacy / store-policy pre-check tool (state as of December 2026)

Research notes compiled 8 December 2026. Every number carries a tag:

- **[PRIMARY]** — platform owner, regulator, court, or company's own publication.
- **[SECONDARY]** — reputable press or law-firm write-up of a primary source.
- **[ESTIMATE]** — analyst or research-shop estimate; methodology usually opaque.
- **[VENDOR]** — a vendor's own claim or pricing page.
- **[OBSERVED]** — pulled directly from the GitHub REST API on 2026-12-08.
- **[DERIVED]** — arithmetic on primary figures, done here.

Research constraints: ~35 web searches and ~30 page fetches were possible before the shared search budget was exhausted; a few primary pages (Checks by Google pricing, Google Play pre-review checks) were unreachable. Those items are listed as gaps rather than guessed.

---

## 1. Size of the developer population and submission volume

### Takeaway
The addressable population is large and well documented on the Apple side (60.6M registered developers, 2.17M live apps, 9.1M submissions reviewed in 2025) and only approximately documented on Google Play (~830k publishers with live apps, ~2.77M apps, ~120k apps added per month per a third-party tracker). Apple's own data shows roughly 4 submissions per live app per year, i.e. the volume that a pre-submission check would run against is dominated by updates, not new apps. No reliable indie/SMB/enterprise or EU/US split exists in public data.

### Cited Findings

**Apple (App Store)**
- [PRIMARY] 2025 App Store Transparency Report: total registered Apple developers **60,597,750**; total apps on the App Store **2,172,472**; app submissions reviewed **9,100,620**; submissions rejected **2,093,244**; submissions approved after rejection **387,087**; apps removed **166,899**; developer accounts terminated **193,035** (192,702 for fraud, DPLA 3.2(f)); appeals of app removals **26,305**, restorations **423**; appeals of developer terminations **10,127**, restorations **499**. Average weekly automatic app updates **46.6 billion**, manual updates **701.6 million**. — [Apple, 2025 App Store Transparency Report](https://www.apple.com/legal/app-store/transparency/2025/)
- [PRIMARY] Rejections by guideline section, 2025 (a submission can be rejected under several sections, so these sum to more than the total): Performance **1,354,418**; Legal **495,673**; Design **415,532**; Business **283,820**; Safety **151,159**; Other 4,145. — [Apple, 2025 Transparency Report](https://www.apple.com/legal/app-store/transparency/2025/)
- [PRIMARY] Apple newsroom (May 2026): "more than 9.1 million app submissions" evaluated in 2025; "over 2 million" rejected; "over 443,000" submissions rejected for privacy violations; "over 371,000" for copying, spam, or misleading users. — [Apple Newsroom, May 2026](https://apple.com/newsroom/2026/05/the-app-store-stopped-over-2-point-2-billion-usd-in-fraudulent-transactions-in-2025/)
- [SECONDARY] 2024 baseline (from Apple's 2024 report as reported by MacRumors): **7.77 million** submissions reviewed, **1.93 million** rejected. — [MacRumors, 30 May 2025](https://www.macrumors.com/2025/05/30/app-store-2024-transparency-report/)
- [DERIVED] Submission rejection rate: 2024 ≈ 24.8% (1.93M / 7.77M); 2025 ≈ 23.0% (2,093,244 / 9,100,620). Submissions per live app per year 2025 ≈ 4.2 (9.10M / 2.17M). Share of rejected submissions later approved in-year ≈ 18.5% (387,087 / 2,093,244). "Legal"-section rejections ≈ 5.4% of all submissions and ≈ 23.7% of rejections.
- [SECONDARY] Historical rejection rate: roughly 35% of apps submitted 2017–2019 were rejected; trial testimony put 2020 closer to 40%. — [MacRumors, 7 May 2021](https://www.macrumors.com/2021/05/07/app-store-35-percent-of-apps-rejected)
- [PRIMARY] Apple's Analysis Group study (June 2026): App Store ecosystem facilitated **over $1.4 trillion** in developer billings and sales in 2025 ($1.1T physical goods/services, $149B digital goods, $151B in-app advertising); >90% of that paid no commission; >850M average weekly users across 175 countries; billings "more than tripled in the U.S. and Europe" over six years. No developer counts or small-developer share given. — [Apple Newsroom, June 2026](https://www.apple.com/newsroom/2026/06/app-store-ecosystem-reaches-1-point-4-trillion-usd-as-developers-thrive-globally/)

**Google Play**
- [PRIMARY] Google's 2025 safety report (published 19 Feb 2026): prevented **over 1.75 million** policy-violating apps from being published; banned **more than 80,000** bad developer accounts; Play Protect scans "over 350 billion Android apps daily". — [Google Blog, 19 Feb 2026](https://blog.google/products-and-platforms/platforms/google-play/how-we-kept-google-play-safe-in-2025/)
- [SECONDARY] Prior-year comparisons from the same report series: 2.36M apps prevented in 2024 and 2.28M in 2023; 158,000 accounts banned in 2024 and 333,000 in 2023; 255,000 apps prevented from excessive access to sensitive data in 2025 vs 1.3M in 2024. — [TechRadar, Feb 2026](https://www.techradar.com/pro/security/google-rejected-nearly-two-million-android-apps-and-blocked-more-than-80-000-developer-accounts-from-google-play-in-2025); [Engadget, Feb 2026](https://www.engadget.com/apps/google-play-used-ai-to-help-block-175-million-bad-apps-in-2025-102208054.html)
- [ESTIMATE] 42matters tracker snapshot dated 8 Dec 2026: **2,769,284** apps on Google Play; **830,550** publishers have published apps; **119,414** apps added last month; **3,841** per day; 97.08% free; 86.5% non-game. Methodology: 42matters' own crawler, not a Google census. — [42matters, Google Play Statistics](https://42matters.com/google-play-statistics-and-trends)
- [DERIVED] Run-rate of new Google Play apps ≈ 1.4M/year (119,414 × 12), consistent with Appfigures' 2022 estimate below.
- [ESTIMATE] 42matters (Feb 2025 update): **890,911** developers active on Google Play, of which **41,502 (5%)** are US-based; **4,906** from France. — [42matters, US developers](https://www.42matters.com/how-many-mobile-app-developers-are-from-the-united-states); [42matters, France](https://42matters.com/how-many-mobile-app-developers-are-from-france)
- [SECONDARY] Google itself says "more than 2 million developers" work with the platform (figure quoted via a third-party summary; original Google URL not located). — [QuashBugs, Google Play statistics](https://quashbugs.com/blog/google-play-statistics-guide)

**Release volume across both stores**
- [ESTIMATE] Appfigures: in 2022 "a little over 1.6M" apps and games shipped to both stores: ~1.2M to Google Play, ~400K to the App Store. — [Appfigures, Jan 2023](https://app.appfigures.com/resources/insights/20230113?f=2)
- [ESTIMATE] Appfigures (Dec 2025): 2025 was the App Store's biggest wave of new releases since 2016. The article text fetched did not contain the absolute count. — [Appfigures, 5 Dec 2025](https://appfigures.com/resources/insights/20251205?f=2)
- [SECONDARY] TechCrunch citing Appfigures (18 Apr 2026): worldwide app releases across both stores **up 60% YoY in Q1 2026**; iOS alone **up 80%**; April 2026 to date up 104% (both stores). Attributed to AI-assisted development. — [TechCrunch, 18 Apr 2026](https://techcrunch.com/2026/04/18/the-app-store-is-booming-again-and-ai-may-be-why/)

### Inferences
- The volume a pre-check tool runs against is submissions (≈9.1M/year on iOS alone), not apps; every live app averages about four review cycles a year. A CI-integrated check has roughly 4x the "touch points" of a one-time launch check.
- The privacy/legal slice of Apple's rejections (443k–496k submissions in 2025) is the directly addressable failure volume for a legal/privacy pre-checker; "Performance" (1.35M, mostly guideline 2.1 completeness/crashes) is not addressable by static policy checks.
- AI-assisted development is sharply increasing new-app volume in 2026 (+60–104% YoY), which expands the population of first-time submitters least familiar with store rules.
- "Registered developers" (60.6M Apple accounts, many free/non-publishing) and "publishers with live apps" (~830k Play) are not comparable; the realistic paying population is closer to the hundreds of thousands of publishing entities per store.

### Gaps
- No official count of Google Play app submissions or rejections per year (Google publishes "prevented", which mixes malware with policy rejections; no rejection rate exists).
- No credible indie / SMB / enterprise split for either store; Apple's Analysis Group press release does not give one, and the "small developer" statistics from earlier Apple studies could not be fetched within budget.
- No EU vs US developer counts beyond 42matters' per-country pages (US 5% of Play developers; France 4,906). Apple gives no regional developer counts.
- Absolute 2025 new-release counts from Appfigures could not be extracted (page content fetched was a different article).
- Apple's 2024 transparency report page returned 404; 2024 figures above are via MacRumors.

---

## 2. Cost of the problem (rejections, delays, legal review cost, fines, removals)

### Takeaway
Apple's own numbers put rejection at ~23% of submissions with ~0.5M/year in the "Legal" section; review is fast when it passes (50% < 24h, 90% < 48h) but the rejection–appeal loop is where developers report weeks to months lost. External counsel costs are modest for documents ($700–$3,000 for a privacy policy) but enforcement costs are not: 2025 saw a $20M COPPA penalty against a game, a $10M Disney COPPA settlement, €1.5M against a bank's mobile app, and 330+ GDPR fines overall. No rigorous study quantifying revenue lost per day of store delay was found.

### Cited Findings

**Rejection and review delay**
- [PRIMARY] Apple: "App Review works around the clock, typically reviewing at least 50% of submissions in less than 24 hours and 90% in less than 48 hours." "On average, over 40% of unresolved issues are related to guideline 2.1: App Completeness." — [Apple, App Review](https://developer.apple.com/distribute/app-review/)
- [PRIMARY] 2025: 2,093,244 rejections; 387,087 approved after rejection; 26,305 removal appeals with 423 restorations (1.6%). — [Apple, 2025 Transparency Report](https://www.apple.com/legal/app-store/transparency/2025/)
- [SECONDARY] MacStories survey of **172** developers: **78%** rated App Review speed "bad" or "terrible", 10% positive; guideline clarity was the best-rated aspect (44% positive / 30% negative). Anecdotes: an update held "in review" 32 days; a month of appeals and phone calls; one developer budgets a month of slack per launch for rejections. Survey date not shown in the fetched text; treat as historical. — [MacStories](https://www.macstories.net/stories/developers-apples-app-review-needs-big-improvements/)
- [PRIMARY, qualitative] 2025 Apple Developer Forums threads titled "The App Store Review Process Is Operationally Broken", "Formal Transparency Request – App Store Review Times, Approval Rates and Outstanding Submission Backlog", "App Review Delay Is Preventing Me From Publishing and Monetizing My App", and "Apple's Insanely Slow & Shallow App Review is Hurting Our Business". — [thread 844189](https://developer.apple.com/forums/thread/844189); [thread 852350](https://developer.apple.com/forums/thread/852350); [thread 849346](https://developer.apple.com/forums/thread/849346); [thread 827107](https://developer.apple.com/forums/thread/827107)
- [VENDOR, unsourced] Vendor blogs claim 30–40% first-submission rejection and 5–10 days added per rejection round; none cite a primary source. — [LowCode Agency](https://www.lowcode.agency/blog/app-store-submission-review-rejection); [Choicely](https://www.choicely.com/tutorials/app-store-rejection-reasons)

**Cost of legal review**
- [VENDOR, marketplace bids] ContractsCounsel: average flat fee to **draft** a privacy policy **$1,040**; to **review** one **$710**; privacy lawyers **$225–$300/hour** (individual bids $120–$540/h); "Big Law" average ≈ **$3,000**; full range $300 to over $5,000 depending on company size and data. — [ContractsCounsel, privacy policy cost](https://www.contractscounsel.com/b/privacy-policy-cost); [ContractsCounsel, pricing data](https://www.contractscounsel.com/m/privacy-policy-pricing)
- [SECONDARY] ACC 2025 Law Department Compensation Survey (1,632 respondents): in-house attorney at "counsel" level median base **$148,000**, total cash **$160,000**; GC/CLO median base $330,000, total cash $410,000, TDC $503,000 (medians via a secondary summary; verify against ACC). — [ACC 2025 Compensation Survey Executive Summary](https://www.acc.com/sites/default/files/resources/upload/ACC-2025-Law-Department-Compensation-Survey-Executive-Summary.pdf); in-house pay rose 2.8% in 2025 vs 4.4% in 2024 — [Rochester Business Journal, May 2025](https://rbj.net/2025/05/01/in-house-counsel-pay-rose-2-8-in-2025-report-finds/)
- [ESTIMATE] Privacy counsel compensation varies widely by source: Payscale average base **$129,716**; Levels.fyi average total comp **$288,000**; Legal.io **$194k**. — [Payscale](https://www.payscale.com/research/US/Job=Privacy_Counsel/Salary); [Levels.fyi](https://www.levels.fyi/t/legal/title/privacy-counsel); [Legal.io](https://legal.io/salaries/Privacy-Counsel)
- [PRIMARY] IAPP Salary and Jobs Report 2025–26 exists as the privacy-specific benchmark (figures behind the summary page). — [IAPP](https://www.iapp.org/resources/article/salary-survey-summary)
- [PRIMARY] IAPP Privacy Governance Report 2024: average privacy budget **$1,751,866**, up over $150,000 YoY; budget scales with organization size. — [IAPP Privacy Governance Report](https://iapp.org/resources/article/privacy-governance-report); [PDF](https://assets.contentstack.io/v3/assets/bltd4dd5b2d705252bc/bltf05c30c8b2f1e8e3/Governance_Report_2024.pdf)
- [PRIMARY] ISACA State of Privacy 2026: median privacy staff size fell from **8 (2025) to 5 (2026)**; **43%** say their privacy budget is underfunded. — [ISACA press release, 2026](https://www.isaca.org/about-us/newsroom/press-releases/2026/new-isaca-study-privacy-teams-are-shrinking-increasingly-stressed)

**Fines involving apps — US (FTC / COPPA)**
- [PRIMARY] FTC COPPA enforcement 2023–2026 (from the FTC topic page): Microsoft (Jun 9 2023); Amazon/Alexa (Jul 21 2023); Edmodo (Aug 28 2023); NGL Labs anonymous messaging app order (Jul 9 2024; refund-claims release Jan 6 2026); U.S. v. ByteDance/TikTok lawsuit (Aug 2 2024); **Cognosphere (Genshin Impact) $20 million** (Jan 17 2025); Epic Games (Jun 25 2025); **Disney $10 million** (settlement Sept 2 2025, court approval Dec 31 2025); Apitor robot-toy app (Sept 3 2025); Iconic Hearts / Sendit app (Sept 29 2025). COPPA Rule amendments finalized **Jan 16 2025**; a COPPA policy statement issued Feb 25 2026. — [FTC, Kids' Privacy (COPPA) topic page](https://www.ftc.gov/news-events/topics/protecting-consumer-privacy-security/kids-privacy-coppa)
- [PRIMARY] Genshin Impact: FTC alleged the game was child-directed, collected children's data without parental consent, and deceived on loot-box odds; **$20M** penalty; gacha sales to under-16s barred without parental consent; data deletion required. — [FTC business blog, Jan 2025](https://ftc.gov/business-guidance/blog/2025/01/level-tips-businesses-ftcs-settlement-genshin-impact-developer-hoyoverse); [stipulated order](https://www.ftc.gov/system/files/ftc_gov/pdf/cognosphere_stiporder.pdf); [Bloomberg, 17 Jan 2025](https://www.bloomberg.com/news/articles/2025-01-17/genshin-impact-video-game-maker-to-pay-20-million-in-ftc-case)
- [PRIMARY] Historical mobile-app COPPA penalties for scale: W3 Innovations $50,000 (2011); TinyCo $300,000 (2014); LAI Systems $60,000 and Retro Dreamer $300,000 (2015); HyperBeard $150,000 paid of a $4M judgment (2020). — [FTC, TinyCo](https://www.ftc.gov/blog/2014/08/big-coppa-problems-tinyco); [Kelley Drye on LAI/Retro Dreamer](https://www.kelleydrye.com/viewpoints/blogs/ad-law-access/app-developers-settle-coppa-violations-relating-to-third-party-ad-network-practices); [TechCrunch on HyperBeard](https://techcrunch.com/?p=1998606)

**Fines involving apps — EU (GDPR)**
- [SECONDARY] Croatia (AZOP), Dec 2025: **€1.5M** fine on a bank whose Android/Huawei mobile app collected the list of all installed apps without legal basis and whose privacy notice did not mention the app at all. — [CMS Law, Croatia 2025 enforcement](https://cms.law/en/hrv/legal-updates/expensive-lessons-in-data-protection-inside-croatia-s-2025-gdpr-enforcement-actions)
- [SECONDARY] Ireland (DPC), May 2025: TikTok **€530M** (€485M for transfers + €45M transparency). Italy (Garante), Apr 2025: Replika chatbot app (Luka Inc.) **€5M**. — [Usercentrics, mobile apps and GDPR fines](https://usercentrics.com/knowledge-hub/mobile-apps-and-gdpr-violations-who-has-been-fined/)
- [SECONDARY] More than **330** GDPR fines issued across Europe in 2025 (CMS Enforcement Tracker, via Surfshark, Jan 2026). CNIL published app-specific privacy recommendations in Sept 2024 with increased enforcement from 2025. — [Surfshark, GDPR fines 2025](https://surfshark.com/research/study/gdpr-fines-2025); [CMS Enforcement Tracker](https://www.enforcementtracker.com/ETid-3102)

**Store removals**
- [PRIMARY] Apple 2025: **166,899** apps removed; top removal reasons: DPLA 3.2(f) fraud 90,608; Guideline 4.0 design (outdated-app cleanup) 72,271; IP infringement 1,177; spam 418; export control 377; Guideline 5.0 legal 169. Government takedown demands: 2,045 apps (Russia 1,213; Vietnam 335; China 196). — [Apple, 2025 Transparency Report](https://www.apple.com/legal/app-store/transparency/2025/)
- [PRIMARY] Google 2025: 1.75M apps prevented; 80,000+ accounts banned. — [Google Blog, Feb 2026](https://blog.google/products-and-platforms/platforms/google-play/how-we-kept-google-play-safe-in-2025/)

### Inferences
- The direct cash cost of a rejection is small (resubmission is free; a lawyer's policy review is ~$700–$1,000); the real cost is calendar time and the opportunity cost of the launch window, which developers consistently describe in weeks but which no study quantifies in dollars.
- For a one-person indie app, a $1,000 outside-counsel review is comparable to a year of many SaaS subscriptions; the pre-check tool's value proposition to indies is replacing that spend, while for enterprises it is reducing the ~$150k–$290k fully-loaded in-house counsel hours spent on repetitive checks.
- The fine tail is fat but concentrated: regulators in 2025 targeted children's data (COPPA, $10–20M), data-harvesting SDK behaviour (Croatia), AI chatbots (Replika) and transfers (TikTok). These map directly onto checkable artefacts (age gating, SDK permissions, privacy-notice coverage of the app).
- Apple's "Legal" rejections (~0.5M/yr) and the ~443k privacy-violation rejections are the measurable ceiling for how many iOS submissions a legal/privacy pre-check could plausibly intercept.

### Gaps
- No time-to-market or revenue-per-day-of-delay study for mobile apps was found; all "cost of rejection" dollar figures in circulation are vendor blog assertions.
- Penalty amounts for NGL Labs, Apitor, Iconic Hearts/Sendit, and Epic 2025 were not shown on the FTC topic page and could not be fetched individually (search budget exhausted).
- No per-hour "fully loaded" in-house counsel cost benchmark was found; salary data only.
- The MacStories survey's date was not visible in the fetched text; it is likely several years old and should be re-verified or replaced with a 2025–2026 survey.
- No Google Play rejection-rate or appeal statistics are published.

---

## 3. Willingness to pay and existing spend (adjacent tools, market sizes, funding)

### Takeaway
Buyers already pay for adjacent compliance: consent/policy generators cost $5–$80/month (indie/SMB), mobile security testing $10k–$55k/year per app or contract (enterprise), compliance automation $10k–$60k/year (median ~$25k for Drata), and mobile CI $89–$9,000+/year. The "compliance as a product" thesis is validated by Vanta ($300M ARR, $4.15B) and OneTrust (~$500M ARR, $4.5B), and legal AI has repriced violently upward (Harvey $3B → $15.6B in ~18 months). Market-size figures for privacy software are unreliable (2025 estimates range $1.8B–$5.4B).

### Cited Findings

**Pricing of adjacent tools**
- [VENDOR] Runway (mobile release management): Basic "Free Forever" up to 2 apps and 4 read-write users; Team and Enterprise "Priced per app", "Contact Us"; "Unlimited users included on paid plans, pricing grows with your apps". Features include App Store Connect / Play Console version sync, submit-for-review automation, checklist/approval gates. No rejection-prevention feature as such. — [Runway pricing](https://www.runway.team/pricing)
- [VENDOR] Bitrise (mobile CI): Starter **$89/month** billed annually ($99 monthly) for up to 100 builds/month; Pro from ~**$200–225/month** (250 builds); Enterprise custom from 2,000 builds/month; add-ons such as Build Cache from $30/month. — [Bitrise pricing](https://bitrise.io/plans-pricing)
- [VENDOR] Codemagic: free tier 500 build minutes/month, 1 user, 1 concurrency; pay-as-you-go Mac mini M2 **$0.095/min**, M4 $0.114/min, Linux/Windows $0.045/min; fixed annual tiers **$3,990 / $5,400 / $9,000**. — [Codemagic pricing docs](https://docs.codemagic.io/billing/pricing.md)
- [VENDOR] Termly: free tier; paid from ~$10–14/month (Capterra: Starter $14, Pro+ $20); higher tiers $60–$1,150/month; custom at top. — [Capterra, Termly](https://www.capterra.com/p/165919/Termly/pricing/); [iubenda vs Termly](https://www.iubenda.com/en/iubenda-vs-termly/)
- [VENDOR] iubenda: plans **€4.99 to €79.99/month**, metered by pageviews. — [iubenda vs Termly](https://www.iubenda.com/en/iubenda-vs-termly/); [iubenda pricing](https://www.iubenda.com/p/en/pricing)
- [VENDOR] Usercentrics: Essential **$8/month** (1,500 sessions, 1 domain); Pro+ $15/site/month annual; enterprise custom. — [Usercentrics, iubenda alternatives](https://usercentrics.com/knowledge-hub/iubenda-alternatives/); [Capterra, Usercentrics](https://www.capterra.com/p/179357/Usercentrics/pricing/)
- [VENDOR] NowSecure (mobile app security testing): AWS Marketplace listings **$10,000** (Baseline, 2 apps) and **$10,000** (Advanced, 1 app), **$20,000** (Advanced, 2 apps). — [AWS Marketplace, NowSecure](https://aws.amazon.com/marketplace/pp/prodview-r3mgeqaz4vpvo); [SECONDARY] Vendr: median buyer pays **$54,688/year** (12 purchases). — [Vendr, NowSecure](https://www.vendr.com/marketplace/nowsecure); 2022 PTaaS launch price **$18,000 per app binary per year**. — [Help Net Security, Dec 2022](https://www.helpnetsecurity.com/2022/12/08/nowsecure-mobile-ptaas/)
- [VENDOR] Infracost (open-source IaC cost tool, as an open-core pricing reference): CI/CD tier **free** (1,000 runs/month); Starter **$250/month** (10,000 runs; to be deprecated 11/30/2026); Cloud **$1,000/month** (policies, guardrails, dashboards); Enterprise contact sales. — [Infracost pricing](https://www.infracost.io/pricing)
- [VENDOR] Secureframe: plans Fundamentals / Complete / Defense; no prices listed; "Trusted and used by thousands of companies". — [Secureframe pricing](https://secureframe.com/pricing)
- **Checks by Google**: pricing page could not be fetched (checks.google.com redirects to google.com; developers.google.com/checks returned 404). Only the FAQ (non-English mirror) was reachable; it describes sign-in with a Google account and providing a Play app ID or iOS bundle ID, with no cost information. — [Checks FAQ (fa)](https://developers.google.com/checks/guide/more-info/faq?hl=fa). See Gaps.

**Compliance automation as the precedent for "compliance as a product"**
- [SECONDARY] Vanta: $150M Series D at **$4.15B** valuation (July 2025, led by Wellington; ~$504M total raised); pricing quote-based across four tiers (Essentials, Plus, Professional, Enterprise). — [SecurityWeek, July 2025](https://www.securityweek.com/grc-firm-vanta-raises-150-million-at-4-15-billion-valuation/)
- [SECONDARY] Vanta reached **$300M ARR** (April 2026, up 69% YoY per Sacra; confirmed milestone per Fortune). — [Fortune, 29 Apr 2026](https://fortune.com/2026/04/29/exclusive-vanta-arr-300-million-sequoia-shadow-ai-claude-cursor/); [ESTIMATE] Sacra: ~$220M ARR July 2025, $152M 2024. — [Sacra](https://sacra.com/research/vanta-at-220m-year/)
- [SECONDARY] Drata: $200M Series C at **$2B** (Dec 2022). — [TechCrunch, Dec 2022](https://techcrunch.com/2022/12/07/security-compliance-and-automation-platform-drata-nabs-200m-at-2b-valuation); [ESTIMATE] Sacra: ~$98M ARR Jan 2025; crossed $100M ARR early 2025 with 7,000+ customers. — [Sacra, Drata](https://sacra.com/research/drata-revenue-growth-valuation/)
- [SECONDARY, lower confidence] Vendr-observed Drata contracts **$9,649–$60,000/year, median $24,869**; Secureframe ~$79M total funding. — [Tech-Insider, Vanta vs Drata vs Secureframe 2026](https://tech-insider.org/vanta-vs-drata-vs-secureframe-2026/)
- [SECONDARY] OneTrust: $150M at **$4.5B** valuation (2023). — [SecurityWeek](https://www.securityweek.com/onetrust-raises-150-million-at-4-5-billion-valuation/); [VENDOR] expected to surpass **$500M ARR** in 2024. — [CCBJ / OneTrust release](https://ccbjournal.com/news/onetrust-on-track-to-surpass-500m-in-arr-as-demand-for-responsible-data-and-ai-solutions-skyrockets); [SECONDARY, unconfirmed] reported in sale talks with private equity, Nov 2025. — [Captain Compliance summary of The Information](https://captaincompliance.com/education/onetrust-sold-in-private-equity-deal/)

**Legal-tech AI funding 2024–2026**
- [SECONDARY] Harvey: $100M (Jul 2024) — [TechCrunch](https://techcrunch.com/2024/07/23/openai-backed-legaltech-startup-harvey-raises-100m); $300M Series D at **$3B** (Feb 2025, Sequoia) — [Fortune](https://fortune.com/2025/02/12/legal-ai-startup-harvey-300-million-series-d-funding-3-billion-valuation-sequoia/); $160M at **$8B** (Oct 2025, a16z) — [SiliconANGLE](https://siliconangle.com/?p=718828); $200M at **$11B** (Mar 2026, GIC/Sequoia) — [Dealroom](https://dealroom.co/news/127033-harvey-raises-200m-at-11b-valuation-to-expand-legal-ai-agents/); $550M at **$15.6B** plus acquisition of Guardrails AI (2026) — [TNW](https://thenextweb.com/news/harvey-550m-round-15-6bn-guardrails-acquisition); [Artificial Lawyer, Sept 2026](https://www.artificiallawyer.com/2026/09/09/harvey-vs-legora-the-valuation-race/)
- [SECONDARY] Legora: $150M Series C at **$1.8B** (Oct 2025, Bessemer) — [Artificial Lawyer](https://www.artificiallawyer.com/2025/10/30/legora-raises-150m-at-1-8bn-platform-war-heats-up/); $550M Series D at ~$5.55B (Mar 2026) — [Tech-Insider](https://tech-insider.org/legora-550-million-series-d-5-5-billion-valuation-harvey-ai-2026/); $550M Series E at **$8.8B** post-money (21 Oct 2026, Atreides) — [FourWeekMBA](https://fourweekmba.com/ai-legora-hits-8-8b-as-fidelity-and-jpmorgan-join-its-round/). Round labels conflict across aggregators; verify against company releases.
- [SECONDARY] Spellbook: **$50M** round (Series B per TamRadar) in Oct 2025; Eve raised $103M in the same month. No Spellbook valuation found. — [SiliconANGLE, Oct 2025](https://siliconangle.com/?p=718828); [TamRadar](https://www.tamradar.com/funding-rounds/harvey-growth-200m-legal-ai)
- [SECONDARY] Semgrep (code-scanning open-core): $100M Series D (Feb 2025, Menlo), total $204M. — [Semgrep blog](https://semgrep.dev/blog/2025/series-d-announcement); [SiliconANGLE](https://siliconangle.com/2025/02/05/code-security-startup-semgrep-reels-100m-investors/)

**Privacy-management software market size (methodology caveat: all syndicated research shops; definitions differ; none is Gartner/IAPP)**
- [ESTIMATE] Mordor Intelligence: **$5.07B (2025)** → $6.24B (2026) → $17.63B (2031), ~23% CAGR. — [Mordor](https://www.mordorintelligence.com/industry-reports/privacy-management-software-market)
- [ESTIMATE] Fortune Business Insights ("data privacy software", broader): **$5.37B (2025)** → $45.13B (2032), 35.5% CAGR. — [Fortune BI](https://www.fortunebusinessinsights.com/press-release/global-data-privacy-software-market-10655)
- [ESTIMATE] Market Research Future: **$5.42B (2025)** → $37.71B (2035), 21.2% CAGR. — [MRFR](https://marketresearchfuture.com/reports/privacy-management-software-market/market-size)
- [ESTIMATE] LP Information: **$1.77B (2025)** → $7.77B (2031), 28% CAGR; Global Info Research: $1.49B (2024) → $7.56B (2031). — [MarketResearch.com, LP Information](https://marketresearch.com/LP-Information-Inc-v4134/Global-Privacy-Management-Software-Growth-39295777); [Global Info Research](https://marketresearch.com/GlobalInfoResearch-v4117/Global-Privacy-Management-Software-Company-39324037)
- [ESTIMATE] Grand View Research: North America ≈ **$1.97B (2025)** = 38.3% of global (implies ~$5.1B global). — [Grand View](https://www.grandviewresearch.com/horizon/outlook/privacy-management-software-market/north-america)

### Inferences
- Two distinct price bands exist and a pre-check tool must pick one: indie/SMB self-serve at $5–$100/month (consent/policy generators, Bitrise Starter), or enterprise per-app contracts at $10k–$55k/year (NowSecure, Drata/Vanta). Per-app pricing is the norm in mobile tooling (Runway, NowSecure), per-seat is not.
- Vanta's trajectory ($152M → $300M ARR in ~18 months, 18–19x revenue multiple) shows that turning a compliance checklist into continuous automated evidence is a venture-scale category; the analogue here is "continuous store/privacy compliance evidence" rather than a one-shot scan.
- Legal AI valuations (Harvey 5x in 18 months) indicate capital is available for "AI reads the rules and the artefacts" products, but those companies sell to law firms and legal departments, not to developers; a developer-facing tool would be priced against DevOps tools, not legal tools.
- The 3x spread in privacy-market estimates ($1.8B–$5.4B for 2025) means no single TAM number is defensible; use bottom-up (publishers × submissions × price) instead.

### Gaps
- Checks by Google pricing (plan names, free limits, per-app price) could not be retrieved; both known URLs redirect or 404. A manual visit to the Checks product site is needed.
- OneTrust and Vanta per-contract pricing not public; only Drata and NowSecure have third-party deal data.
- Secureframe valuation and ARR: not found.
- Total legal-tech venture funding for 2024 and 2025 (aggregate) not retrieved.
- No Gartner or IAPP privacy-tech market-size figure was located; Forrester's "State of Privacy 2025" exists but is paywalled. — [Forrester](https://www.forrester.com/report/the-state-of-privacy-2025/RES184098)

---

## 4. Open-source precedents and evidence of community demand in the mobile space

### Takeaway
The pattern "open-source rule engine + hosted/verified tier" has produced several acquisitions and companies (Bridgecrew/Checkov $156M to Palo Alto; tfsec to Aqua; Semgrep $204M raised; Infracost $250–$1,000/month hosted tiers), and the top tools share a plugin/rule-pack architecture and a repo-local config convention. Crucially, the exact niche of this project already has fast-moving open-source entrants in 2026: an 11.5k-star App Store/Play compliance playbook created in June 2026, a 2.5k-star Go CLI scanner (Feb 2026, open-core with a paid cloud "verify" tier), and a dozen Claude Code "skills" with 20–1,400 stars each. Demand is proven; the field is not empty.

### Cited Findings

**General developer-tool precedents (GitHub REST API, 2026-12-08)**
- [OBSERVED] fastlane/fastlane: **42,602** stars, 6,068 forks, 383 contributors, MIT, created Dec 2014, pushed 2026-12-08. — [GitHub](https://github.com/fastlane/fastlane)
- [OBSERVED] aquasecurity/trivy: **40,093** stars, 440 contributors, Apache-2.0, created Apr 2019. — [GitHub](https://github.com/aquasecurity/trivy)
- [OBSERVED] semgrep/semgrep: **18,254** stars, 212 contributors, LGPL-2.1, 1,011 open issues, created Dec 2019. — [GitHub](https://github.com/semgrep/semgrep)
- [OBSERVED] pre-commit/pre-commit: **15,730** stars, 135 contributors, MIT, created Mar 2014. — [GitHub](https://github.com/pre-commit/pre-commit)
- [OBSERVED] infracost/infracost: **12,636** stars, 103 contributors, Apache-2.0, created Jun 2020. — [GitHub](https://github.com/infracost/infracost)
- [OBSERVED] open-policy-agent/opa: **12,574** stars, 415 contributors, Apache-2.0, created Dec 2015. — [GitHub](https://github.com/open-policy-agent/opa)
- [OBSERVED] bridgecrewio/checkov: **9,210** stars, 379 contributors, Apache-2.0, created Nov 2019. — [GitHub](https://github.com/bridgecrewio/checkov)
- [OBSERVED] dependency-check/DependencyCheck: **7,816** stars, 335 contributors, Apache-2.0, created Sep 2012. — [GitHub](https://github.com/dependency-check/DependencyCheck)
- [OBSERVED] aquasecurity/tfsec: **7,055** stars, 111 contributors, MIT; last push 2026-03-25 (effectively superseded by Trivy). — [GitHub](https://github.com/aquasecurity/tfsec)
- [OBSERVED] danger/danger (Ruby) **5,699** stars; danger/danger-js **5,523** stars, 231 contributors, MIT. — [danger](https://github.com/danger/danger); [danger-js](https://github.com/danger/danger-js)
- [OBSERVED] Mobile-security references for scale: MobSF **22,469** stars; OWASP MASTG **13,400**; OWASP MASVS **2,494**. — [MobSF](https://github.com/MobSF/Mobile-Security-Framework-MobSF); [MASTG](https://github.com/OWASP/mastg); [MASVS](https://github.com/OWASP/masvs)

**Monetization paths**
- [PRIMARY] Palo Alto Networks acquired Bridgecrew (maker of Checkov) for **$156M** cash (announced Feb 2021, closed Mar 2 2021); Checkov passed **1 million downloads** in 2020, its first full year. — [Palo Alto Networks press release](https://www.paloaltonetworks.com/company/press/2021/palo-alto-networks-announces-intent-to-acquire-bridgecrew); [TechTarget](https://www.techtarget.com/searchnetworking/news/252496513/Palo-Alto-to-buy-Checkov-creator-Bridgecrew)
- [PRIMARY] Aqua Security acquired tfsec (July 2021); integrated into Trivy; founders joined Aqua. — [Aqua press release](https://www.aquasec.com/news/aqua-security-acquires-tfsec/)
- [PRIMARY] Semgrep raised $100M Series D (Feb 2025), $204M total; around the same time a vendor consortium forked it. — [Semgrep blog](https://semgrep.dev/blog/2025/series-d-announcement)
- [PRIMARY] Opengrep "was created as a fork of Semgrep CE when Semgrep moved critical features behind a commercial license"; backed by Aikido Security, Amplify, Endor Labs, Kodem, Orca Security and others who fund a full-time OCaml team; LGPL 2.1. — [Opengrep](https://www.opengrep.dev/)
- [VENDOR] Infracost open-core tiers: free CI/CD (1,000 runs/month) → Starter $250/month → Cloud $1,000/month → Enterprise; "$3.5B saved and counting". — [Infracost pricing](https://www.infracost.io/pricing)

**Mobile-specific community repos in this exact niche (GitHub REST API, 2026-12-08)**
- [OBSERVED] **mjmirza/app-store-compliance** — "App Store Compliance Playbook… Catch App Store and Google Play rejection causes before the reviewer does." **11,537 stars, 877 forks**, created **2026-06-06**, 166 commits total, **124 commits since 2026-09-09**, 16 contributors, pushed 2026-12-05. Ships a bash "pre-submission guard" script and install recipes for Claude Code, Codex, Gemini CLI, Copilot, Cursor; GitHub Pages site; topics include gdpr, coppa, eu-ai-act, privacy-manifest, data-safety, claude-code. Licensed under the non-OSI "OpenRoots Agent License 2.3" (SPDX LicenseRef). README: "It does not guarantee approval." — [GitHub](https://github.com/mjmirza/app-store-compliance); [site](https://mjmirza.github.io/app-store-compliance/)
- [OBSERVED] **RevylAI/greenlight** — "Pre-submission compliance scanner for the Apple App Store and Google Play." Go CLI, MIT, **2,507 stars**, 147 forks, created **2026-02-11**, 63 commits, 8 contributors, 2 releases (latest v0.2.0, 2026-07-28), last push 2026-08-05. Scans source, privacy manifests, Android manifests/Gradle, IPA binaries, App Store Connect metadata; "Every finding cites the rule it comes from. No account, no uploads, no network."; SARIF/JSON output, `--exit-code` CI gate; four severities. Open-core: `greenlight verify` runs account-deletion / restore-purchases / Sign in with Apple flows on cloud devices "powered by Revyl" (needs an account). — [GitHub](https://github.com/RevylAI/greenlight)
- [OBSERVED] **truongduy2611/app-store-preflight-skills** — AI-agent skill scanning Xcode projects for rejection patterns; **1,445 stars**, MIT, created 2026-03-19, 2 contributors; README claims an index of "100+ Apple Review Guidelines (last synced with Apple's October 16, 2026 revision)" and 10 app-type checklists; integrates with the `asc` App Store Connect CLI. — [GitHub](https://github.com/truongduy2611/app-store-preflight-skills)
- [OBSERVED] **safaiyeh/app-store-review-skill** — "Skill to validate your codebase against Apple App Review"; **502 stars**, created 2026-01-21. — [GitHub](https://github.com/safaiyeh/app-store-review-skill)
- [OBSERVED] Long tail of Claude Code skills created Oct–Dec 2026: dabodamjan/app-store-rejection-checker (93), ilan-uzan/app-store-preflight (77), itsncki-design/app-store-submission-auditor (34), cruisediary/apple-app-review-skills (20, "31 checks"), annayal-consumerxai/apple-app-review-skill (18), JustinPerea/app-store-review-skill (16), andrewmcwattersandco/app-store-rejections (16, "a collection of App Store rejections"). — [GitHub search "app store rejection"](https://github.com/search?q=app+store+rejection&type=repositories&s=stars)
- [OBSERVED] Privacy-manifest tooling wave (2023–2024, now dormant): Wooder/ios_17_required_reason_api_scanner **647** stars (created Aug 2023, last push May 2024); stelabouras/privacy-manifest **374** (Apr 2024); crasowas/app_privacy_manifest_fixer **243** and app_store_required_privacy_manifest_analyser **233**; apparata/mkprivacy 130. — [Wooder](https://github.com/Wooder/ios_17_required_reason_api_scanner); [stelabouras](https://github.com/stelabouras/privacy-manifest); [crasowas fixer](https://github.com/crasowas/app_privacy_manifest_fixer)
- [OBSERVED] Older community list: zhichengfalv/Solve-App-Store-Review-Problem (Chinese-language collection of review fixes) **2,971 stars**, created 2016, last push 2019. — [GitHub](https://github.com/zhichengfalv/Solve-App-Store-Review-Problem)

### Inferences
- Every strong precedent combines (a) a rules/policy pack that is data, not code (Checkov policies, Semgrep rules, OPA Rego, pre-commit hook repos, fastlane actions/plugins), (b) a repo-local config file convention (`.pre-commit-config.yaml`, `Dangerfile`, `Fastfile`, `.semgrep.yml`, `infracost.yml`), and (c) CI-native exit codes / SARIF output. greenlight already follows (c); the 11.5k-star playbook follows (a) as Markdown checklists rather than machine-readable rules.
- Each Apple enforcement deadline spawned a burst of single-purpose scanners (required-reason APIs 2023, privacy manifests 2024) that then went dormant within ~12 months: the maintenance burden of tracking rule changes is the main reason community tools die, and therefore the main moat for one that keeps up.
- The Semgrep → Opengrep fork shows that moving rules behind a commercial license triggers community revolt; a hosted "verify on real devices" tier (greenlight/Revyl) or an enterprise reporting tier (Infracost Cloud) is the lower-friction monetization.
- The 2026 wave is dominated by AI-agent "skills" (prompt packs) rather than deterministic scanners; a deterministic, testable, citation-backed rule engine with an LLM only for interpretation is differentiated from most entrants, and is the direction greenlight has taken.
- Star velocity of the playbook (11.5k in six months, 124 commits in the last quarter) is the single strongest demand signal found; it also means a new entrant competes for the same attention and should consider contributing or interoperating rather than duplicating the checklist layer.

### Gaps
- Star-history time series could not be pulled (stargazer timestamps endpoint returned 404 for these repos); creation dates and current counts give velocity only approximately.
- fastlane's acquisition history (Twitter/Fabric, then Google) and OPA/Styra's acquisition by Apple are widely reported but could not be verified within budget (Wikipedia titles fetched returned 404; no search budget left). Treat as unverified.
- GitHub Sponsors income for pre-commit/danger maintainers not retrievable.
- No Hacker News or Indie Hackers thread data was collected (search budget exhausted before that query ran).

---

## 5. Buyer and segment analysis

### Takeaway
Three buyer archetypes emerge from the evidence: (1) indie/SMB developers, who feel rejections most acutely, already pay $5–$100/month for policy generators, and are adopting free AI-skill checkers en masse; (2) regulated enterprises and large publishers, where privacy budgets average $1.75M but teams are shrinking (median 8 → 5 staff) and where per-app security-testing contracts of $10k–$55k already exist; (3) agencies, for whom no quantitative data was found. Legal departments are hostile to sending data to AI vendors (56% fear privilege loss; 81% report unapproved AI use without data controls), which is why "no uploads, no network" is already a headline feature of the leading open-source scanner.

### Cited Findings
- [PRIMARY] Apple: >40% of unresolved review issues are guideline 2.1 (completeness/crashes) — a problem of inexperienced or rushed submitters rather than legal teams. — [Apple, App Review](https://developer.apple.com/distribute/app-review/)
- [PRIMARY] Apple 2025 removal appeals by country: China mainland 5,431; United States 3,929; India 1,864 of 26,305 total. — [Apple, 2025 Transparency Report](https://www.apple.com/legal/app-store/transparency/2025/)
- [OBSERVED] greenlight's README leads with "No account, no uploads, no network" and "a full preflight on a mid-size project finishes in single-digit milliseconds"; the paid tier is the only networked component. — [GitHub, greenlight](https://github.com/RevylAI/greenlight)
- [OBSERVED] The playbook's README stresses "Nothing is installed and nothing in your app is changed" and targets "Not a developer" users with a checklist path. — [GitHub, app-store-compliance](https://github.com/mjmirza/app-store-compliance)
- [VENDOR] Runway: "Priced per app… Unlimited users included on paid plans" (engineering/release-management budget, not legal). — [Runway pricing](https://www.runway.team/pricing)
- [VENDOR] NowSecure: enterprise pricing "customized based on app count, testing frequency, and other factors"; AWS Marketplace $10k/2 apps baseline. — [AWS Marketplace](https://aws.amazon.com/marketplace/pp/prodview-r3mgeqaz4vpvo)
- [PRIMARY] IAPP 2024: average privacy budget $1,751,866, scaling with revenue/headcount. — [IAPP](https://iapp.org/resources/article/privacy-governance-report)
- [PRIMARY] ISACA 2026: median privacy team shrank from 8 to 5; 43% underfunded; rising AI use among privacy professionals. — [ISACA](https://www.isaca.org/about-us/newsroom/press-releases/2026/new-isaca-study-privacy-teams-are-shrinking-increasingly-stressed)
- [SECONDARY] ACC global survey: **56%** of in-house respondents believe AI tools could compromise lawyer-client privilege; significant concern about sensitive information. — [Lexpert / Canadian Lawyer](https://www.lexpert.ca/news/features/survey-reveals-in-house-counsel-concerns-over-ais-risks-to-legal-privilege-and-data-security/388738)
- [SECONDARY] Survey of 300 corporate legal departments: **81%** use unapproved AI tools without data controls. — [Society for Computers and Law, 2025](https://www.scl.org/?p=19368)
- [SECONDARY] Axiom survey: **99%** of legal departments use AI, only **16%** report adequate training. — [Corporate Compliance Insights](https://www.corporatecomplianceinsights.com/shadow-ai-crisis-brewing-gc-office/)
- [SECONDARY] Confidentiality is "the leading concern" in nearly every conversation about legal AI tools; some firms run sandboxed generative AI inside their own firewalls. — [JD Supra](https://www.jdsupra.com/legalnews/best-practices-for-confidentiality-in-1379976)
- [PRIMARY] Deloitte (Feb 2025) published guidance on using the legal function to deploy and scale generative AI, indicating legal departments are now gatekeepers of enterprise AI procurement. — [Deloitte PDF](https://www.deloitte.com/content/dam/assets-shared/docs/services/legal/2025/dttl-using-legal-to-deploy-and-scale-generative-ai-feb25.pdf)
- [SECONDARY] Fortune on Vanta's $300M ARR: "shadow AI" fear (unsanctioned use of Claude, Cursor, etc.) became a growth engine for compliance automation in 2026. — [Fortune, Apr 2026](https://fortune.com/2026/04/29/exclusive-vanta-arr-300-million-sequoia-shadow-ai-claude-cursor/)

### Inferences
- Who feels a two-week delay most: indie developers and small studios (no slack, revenue starts at launch, forum threads are theirs) and agencies with many parallel client releases (no data, but the per-app pricing of Runway/NowSecure implies multi-app customers are the enterprise segment vendors design for). Regulated enterprises feel the *legal-review queue*, not the store queue; their pain is counsel hours, not calendar days.
- Which budget pays: for $5–$100/month self-serve, the developer's own card (engineering); for $10k+/year, security/AppSec or release-engineering budgets already buy NowSecure/Bitrise-class tools, while legal/privacy budgets buy OneTrust-class tools. A pre-check tool that emits evidence (SARIF, PDF report) can be sold to engineering and *consumed* by legal, mirroring Vanta's "engineering installs, auditor reads" model.
- Procurement constraint is decisive for enterprise: a tool that requires uploading source or metadata to an LLM vendor will be blocked by the same legal departments that are its nominal beneficiaries. Local-first deterministic rules with optional, user-supplied LLM keys (or on-device/open-weight models) is the only design compatible with the survey evidence.
- The indie segment is being served for free by AI skills and the playbook; monetization there is weak. The defensible paid segment is multi-app organizations needing repeatable, auditable, rule-versioned checks in CI.

### Gaps
- No data on the number or revenue of mobile app development agencies, or how many apps per year a typical agency ships.
- No survey quantifies developers' cost of a store rejection in revenue or hours; only anecdotes.
- No 2025–2026 survey found on legal departments' willingness to send source code or app metadata to a vendor-hosted LLM, or on demand for on-premise/local models specifically.
- No evidence on whether enterprise mobile teams run Checks by Google or equivalents today (Checks adoption numbers not published or not retrievable).

---

## 6. Risks: hallucination liability, unauthorized practice of law, platform incentives, regulatory volatility

### Takeaway
Documented AI-hallucination court decisions grew from 712 (Dec 2025) to 2,417 (Dec 2026), 981 of them involving lawyers; the FTC has already fined a "robot lawyer" ($193k, DoNotPay) partly for an *ineffective automated legal-compliance checker*, which is the closest regulatory precedent to this product. Incumbent policy tools disclaim legal advice explicitly. Platform owners are the structural risk: Apple already runs server-side privacy-manifest validation and Google runs AI-driven pre-publication enforcement. Rule volatility is real but moderate and trackable: Apple revised guidelines ~2–3 times a year (Jun 9 and Nov 13 2025; Oct 16 2026), Google published ~6–8 policy versions in 2025.

### Cited Findings

**LLM hallucination in legal contexts**
- [PRIMARY] Damien Charlotin's database of court decisions involving AI-hallucinated content: **2,417 cases** identified as of **7 December 2026**; by party: pro se litigants 1,367, **lawyers 981**, judges 37, experts 19, prosecutors 5; by country: USA 1,608, Canada 258, Australia 122, UK 91. — [Charlotin, AI Hallucination Cases](https://www.damiencharlotin.com/hallucinations/)
- [SECONDARY] Bloomberg Law (29 Dec 2025): **712** decisions then, ~90% written in 2025; the database grew from 2–3 added per day (Sept 2025) to 5–6 per day (Dec 2025); typical sanctions **$1,500–$5,000**; an Illinois firm and partner ordered to pay **$59,500**; lawyers are a growing share versus pro se. — [Bloomberg Law](https://news.bloomberglaw.com/litigation/ai-faked-cases-become-core-issue-irritating-overworked-judges)
- [DERIVED] Case count grew ~3.4x in the 11 months between the two snapshots (712 → 2,417).
- [PRIMARY] ABA Formal Opinion 512 (29 Jul 2024): lawyers may not rely on or submit generative-AI output "without an appropriate degree of independent verification or review of its output"; covers competence, confidentiality, communication, candor, supervision, fees. States including California, Florida, Kentucky, Michigan, Missouri, New Jersey, Pennsylvania and the D.C. Bar issued near-identical guidance. — [ABA Business Law Today](https://www.americanbar.org/groups/business_law/resources/business-law-today/2024-october/aba-ethics-opinion-generative-ai-offers-useful-framework/); [LawNext](https://www.lawnext.com/2024/07/in-first-ethics-ruling-on-gen-ai-aba-says-lawyers-must-have-reasonable-understanding-of-the-technology-but-need-not-become-experts.html); [Formal Opinion 512 PDF](https://lprb.mncourts.gov/Pages/Formal%20Opinion%20512%20-%20Generative%20Artificial%20Intelligence%20Tools.pdf)

**Unauthorized practice of law and consumer-protection exposure**
- [PRIMARY] FTC "Operation AI Comply" (25 Sep 2024): DoNotPay marketed an AI "robot lawyer"; the FTC alleged it never tested whether output matched a human lawyer's and employed no attorneys; **a feature that "checked small business websites for legal violations" and claimed to save "up to $125,000 in legal fees" was allegedly ineffective**; proposed order: **$193,000**, consumer notices, and a ban on claiming it can substitute for a professional service without evidence. — [FTC press release](https://www.ftc.gov/news-events/news/press-releases/2024/09/ftc-announces-crackdown-deceptive-ai-claims-schemes)
- [VENDOR] Termly's standing disclaimer: "Termly Inc is not a lawyer or a law firm and does not engage in the practice of law… All information, software, services, and comments provided on the site are for informational and self-help purposes only… not intended to be a substitute for professional legal advice." — [Termly disclaimer](https://termly.io/legal/disclaimer/)
- [OBSERVED] Open-source entrants already disclaim: the 11.5k-star playbook says it "is plain about what a scan can prove and what still needs a person. It does not guarantee approval." greenlight distinguishes static checks ("can only prove a flow *exists*") from device verification. — [app-store-compliance](https://github.com/mjmirza/app-store-compliance); [greenlight](https://github.com/RevylAI/greenlight)

**Platform owners adding native checks (Apple)**
- [PRIMARY] Apple required-reason API enforcement began **1 May 2024**; third-party SDK privacy-manifest requirement from **12 Nov 2024** (apps without them could not be submitted); from **12 Feb 2025** submissions must include a valid privacy manifest for a list of commonly used SDKs. — [Apple, Third-party SDK requirements](https://developer.apple.com/support/third-party-SDK-requirements); [Apple news, Privacy updates for App Store submissions](https://developer.apple.com/news/?id=3d8a9yyh); [Bitrise explainer](https://www.bitrise.io/blog/post/enforcement-of-apple-privacy-manifest-starting-from-may-1-2024)
- [PRIMARY] Apple validates manifests server-side on upload and emails developers about invalid files (e.g., ITMS-91064); Xcode Organizer can "Generate Privacy Report" aggregating app + SDK manifests. — [Apple docs, privacy manifest files](https://developer.apple.com/documentation/bundleresources/privacy-manifest-files.md); [Developer Forums, ITMS-91064](https://developer.apple.com/forums/thread/842856)

**Platform owners adding native checks (Google)**
- [PRIMARY] Google credits "AI-driven, multi-layer protections" for the drop in bad-app attempts (1.75M prevented in 2025 vs 2.36M in 2024) and runs Play Protect at 350B scans/day. — [Google Blog, Feb 2026](https://blog.google/products-and-platforms/platforms/google-play/how-we-kept-google-play-safe-in-2025/)
- Checks by Google exists as Google's own privacy/compliance product for Android, iOS and web; its pricing and the Play Console "pre-review checks" page could not be fetched (redirect/404). — [Checks FAQ](https://developers.google.com/checks/guide/more-info/faq?hl=fa)

**Regulatory and policy volatility (how fast rule packs must change)**
- [PRIMARY] Apple App Review Guidelines revisions located: **25 Jan 2024** (EU DMA restructuring: ~15 sections added/moved/deleted) — [Apple news](https://developer.apple.com/news/?id=7j1f99yf); **5 Mar 2024** (alternative distribution; document renamed "App Review Guidelines") — [Apple news](https://developer.apple.com/news/?id=flmb6ri3); **9 Jun 2025** (3.1.2(a), 3.2.1(viii), new 3.2.2(x); plus DPLA updates for Declared Age Range, Foundation Models, ID Verifier APIs) — [Apple news](https://developer.apple.com/news/?id=r9dcmrvs); **13 Nov 2025** (nine sections: new 1.2.1(a) age-flagging, loan APR cap 36% in 3.2.2(ix), new 4.1(c), 4.7 scope to HTML5 mini-apps, 5.1.1(ix) crypto exchanges as regulated, 5.1.2(i) explicit consent before sharing personal data with third parties including third-party AI) — [Apple news](https://developer.apple.com/news/?id=ey6d8onl); **16 Oct 2026** ("Updated App Review Guidelines" and "Strengthening App Review Guidelines against nonconsensual intimate imagery and bait-and-switch apps") — [Apple developer news](https://developer.apple.com/news/); undated 2024–2026 update adding 2.5.18 (report inappropriate ads), 4.1 impersonation, 4.4 extensions — [Apple news](https://developer.apple.com/news/?id=3cwqvk28)
- [SECONDARY] Nov 2025 revision coverage: developers must disclose where personal data is shared with third parties (including AI) and obtain explicit permission. — [TechRepublic](https://www.techrepublic.com/article/news-apple-app-review-guidelines-ai-data-sharing/)
- [OBSERVED] A community skill repo claims to index "100+ Apple Review Guidelines" synced to the 16 Oct 2026 revision, implying the rule set is ~100 discrete checkable items. — [truongduy2611](https://github.com/truongduy2611/app-store-preflight-skills)
- [PRIMARY] Google Play policy versions archived for 2025: **22 Jan, 5 Mar, 10 Apr, 10 Jul, 27 Aug, 28 Aug 2025** (plus 31 Aug and 30 Oct 2024); July 10 2025 update changed Personal Loans and Cryptocurrency Exchanges/Software Wallets policies and clarified Permissions/Sensitive Information, AI-Generated Content, Content Ratings, Inappropriate Ads, Impersonation; developers get "at least 30 days" to comply; a US-specific legal-obligation update took effect 29 Oct 2025; a 9 Dec 2025 announcement added an Age-Restricted Content policy requiring Play Console tools to block minors from dating/matchmaking/gambling features. — [Google Play, Policy updates](https://support.google.com/googleplay/android-developer/answer/16296680); [Google Play, Policy deadlines](https://support.google.com/googleplay/android-developer/answer/9934569); [Google Play announcements](https://support.google.com/googleplay/android-developer/announcements/13412212)
- [PRIMARY] US COPPA Rule amendments finalized **16 Jan 2025**; FTC COPPA policy statement **25 Feb 2026**. — [FTC COPPA topic page](https://www.ftc.gov/news-events/topics/protecting-consumer-privacy-security/kids-privacy-coppa)
- [SECONDARY] CNIL app-privacy recommendations Sept 2024, enforcement from 2025. — [Usercentrics](https://usercentrics.com/knowledge-hub/mobile-apps-and-gdpr-violations-who-has-been-fined/)

### Inferences
- Liability framing: the DoNotPay order is the template regulators will reach for if a tool markets "avoid rejection / stay compliant" without evidence. The mitigations are (a) deterministic, citation-backed findings rather than LLM prose; (b) explicit "informational, not legal advice; does not guarantee approval" language like Termly's; (c) published precision/recall against a corpus of real rejections, which no entrant currently shows.
- Hallucination risk is now a *quantified* professional-conduct issue (981 lawyer cases), so legal-department buyers will ask how an LLM-based tool prevents fabricated rule citations. Pinning every finding to a versioned guideline ID and quoting the rule text verbatim is the obvious design response.
- Google's incentive is to keep Checks free or bundled to drive Play Console compliance; Apple's incentive is to move checks into Xcode/App Store Connect (it already did for privacy manifests). Anything the platforms can validate mechanically (manifests, API usage, metadata fields) will eventually be done natively; the durable space is cross-store, cross-regulation (GDPR/COPPA/EU AI Act/state laws) reasoning that neither platform has an incentive to provide, plus CI-time feedback before upload.
- Volatility is a moat if operationalized: Apple ~2–3 guideline revisions/year touching ~5–15 sections each, Google ~6–8 policy versions/year with 30-day compliance windows, plus regulator changes (COPPA 2025, CNIL 2025, EU AI Act phases). A rule pack that is diffed against each revision within days is exactly the maintenance that killed the 2023–2024 single-purpose scanners.

### Gaps
- Checks by Google pricing/bundling and Google Play Console pre-review checks (scope, launch date, free status) could not be fetched; both are needed to judge Google's "free incumbent" risk precisely.
- A full enumeration of Apple guideline revisions for 2025 (the developer news feed only displayed Sept–Dec 2026 without pagination; two 2025 revisions were confirmed via direct IDs) and a complete count of 2026 Google policy versions were not obtained.
- No state-bar or regulator opinion specifically addressing non-lawyer *software* compliance checkers (as opposed to lawyers using AI) was found; UPL exposure is inferred from DoNotPay and vendor disclaimers.
- Apple's and Google's own statements about any AI-based automated review of submissions (beyond fraud) were not found.
