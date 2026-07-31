---
title: "Technical Debt vs. Architecture Debt: Don’t Confuse Them"
type: source
created: "2026-07-30T09:22:23.963717"
source: "https://thenewstack.io/technical-debt-vs-architecture-debt-dont-confuse-them/"
word_count: 9054
tags: [research-source, web]
anchor_id: "d2a2dc50d"
---
![Image 5: Revisit consent button](https://cdn-cookieyes.com/assets/images/revisit.svg)

We value your privacy

We use cookies to enhance your browsing experience, serve personalised ads or content, and analyse our traffic. By clicking "Accept All", you consent to our use of cookies.

Customise Reject All Accept All

Customise Consent Preferences![Image 6](https://cdn-cookieyes.com/assets/images/close.svg)

We use cookies to help you navigate efficiently and perform certain functions. You will find detailed information about all cookies under each consent category below.

The cookies that are categorised as "Necessary" are stored on your browser as they are essential for enabling the basic functionalities of the site. ...Show more

Necessary Always Active

Necessary cookies are required to enable the basic features of this site, such as providing secure log-in or adjusting your consent preferences. These cookies do not store any personally identifiable data.

*   Cookie BCTempID 
*   Duration 10 minutes 
*   Description No description available. 

*   Cookie __eoi 
*   Duration 6 months 
*   Description Description is currently not available. 

*   Cookie __cf_bm 
*   Duration 1 hour 
*   Description This cookie, set by Cloudflare, is used to support Cloudflare Bot Management.  

*   Cookie _cfuvid 
*   Duration session 
*   Description Cloudflare sets this cookie to track users across sessions to optimize user experience by maintaining session consistency and providing personalized services 

*   Cookie AWSALBCORS 
*   Duration 7 days 
*   Description Amazon Web Services set this cookie for load balancing. 

*   Cookie li_gc 
*   Duration 6 months 
*   Description Linkedin set this cookie for storing visitor's consent regarding using cookies for non-essential purposes. 

*   Cookie __hssrc 
*   Duration session 
*   Description This cookie is set by Hubspot whenever it changes the session cookie. The __hssrc cookie set to 1 indicates that the user has restarted the browser, and if the cookie does not exist, it is assumed to be a new session. 

*   Cookie __hssc 
*   Duration 1 hour 
*   Description HubSpot sets this cookie to keep track of sessions and to determine if HubSpot should increment the session number and timestamps in the __hstc cookie. 

*   Cookie BCSessionID 
*   Duration 1 year 1 month 4 days 
*   Description Blueconic sets this cookie as a unique identifier for the BlueConic profile. 

*   Cookie AWSALB 
*   Duration 7 days 
*   Description AWSALB is an application load balancer cookie set by Amazon Web Services to map the session to the target. 

*   Cookie __Secure-YNID 
*   Duration 6 months 
*   Description Google cookie used to protect user security and prevent fraud, especially during the login process. 

*   Cookie jwtOnAir 
*   Duration 1 month 1 day 
*   Description Description is currently not available. 

*   Cookie jwt 
*   Duration 1 month 1 day 
*   Description No description available. 

*   Cookie csrfToken 
*   Duration 1 month 1 day 
*   Description Description is currently not available. 

*   Cookie _octo 
*   Duration 1 year 
*   Description No description available. 

*   Cookie logged_in 
*   Duration 1 year 
*   Description No description available. 

*   Cookie csrf_token 
*   Duration session 
*   Description No description available. 

*   Cookie token_v2 
*   Duration 1 day 
*   Description Description is currently not available. 

*   Cookie VISITOR_PRIVACY_METADATA 
*   Duration 6 months 
*   Description YouTube sets this cookie to store the user's cookie consent state for the current domain. 

*   Cookie session_tracker 
*   Duration session 
*   Description This cookie is set by the Reddit. This cookie is used to identify trusted web traffic. It also helps in adverstising on the website. 

*   Cookie YSC 
*   Duration session 
*   Description YSC cookie is set by Youtube and is used to track the views of embedded videos on Youtube pages. 

*   Cookie VISITOR_INFO1_LIVE 
*   Duration 6 months 
*   Description A cookie set by YouTube to measure bandwidth that determines whether the user gets the new or old player interface. 

*   Cookie ytidb::LAST_RESULT_ENTRY_KEY 
*   Duration Never Expires 
*   Description The cookie ytidb::LAST_RESULT_ENTRY_KEY is used by YouTube to store the last search result entry that was clicked by the user. This information is used to improve the user experience by providing more relevant search results in the future. 

*   Cookie currency 
*   Duration session 
*   Description This cookie is used to store the currency preference of the user. 

*   Cookie cookieyes-consent 
*   Duration 1 year 
*   Description CookieYes sets this cookie to remember users' consent preferences so that their preferences are respected on subsequent visits to this site. It does not collect or store any personal information about the site visitors. 

*   Cookie test_cookie 
*   Duration 15 minutes 
*   Description doubleclick.net sets this cookie to determine if the user's browser supports cookies. 

*   Cookie pxcts 
*   Duration session 
*   Description Description is currently not available. 

*   Cookie JSESSIONID 
*   Duration session 
*   Description New Relic uses this cookie to store a session identifier so that New Relic can monitor session counts for an application. 

*   Cookie _pxvid 
*   Duration 1 year 
*   Description PerimeterX sets this cookie to detect fraud and bot activity. 

*   Cookie _px3 
*   Duration 6 minutes 
*   Description This cookie is set by the Bloomberg to protect the site from BOT attacks. 

*   Cookie cookietest 
*   Duration session 
*   Description The cookietest cookie is typically used to determine whether the user's browser accepts cookies, essential for website functionality and user experience. 

*   Cookie cookie-consent 
*   Duration 1 day 
*   Description No description available. 

*   Cookie _fs_cd_cp_pRdRgnTnF68pCV2F 
*   Duration session 
*   Description Description is currently not available. 

*   Cookie datadome 
*   Duration 1 year 
*   Description This is a security cookie set by Force24 to detect BOTS and malicious traffic. 

*   Cookie __Secure-ROLLOUT_TOKEN 
*   Duration 6 months 
*   Description YouTube sets this cookie to manage feature rollout and experimentation. It helps Google control which new features or interface changes are shown to users as part of testing and staged rollouts, ensuring consistent experience for a given user during an experiment. 

*   Cookie __Secure-YEC 
*   Duration past 
*   Description Description is currently not available. 

Functional

- [x] 

Functional cookies help perform certain functionalities like sharing the content of the website on social media platforms, collecting feedback, and other third-party features.

*   Cookie lidc 
*   Duration 1 day 
*   Description LinkedIn sets the lidc cookie to facilitate data center selection. 

*   Cookie loid 
*   Duration 1 year 1 month 4 days 
*   Description This cookie is set by the Reddit. The cookie enables the sharing of content from the website onto the social media platform. 

*   Cookie lang 
*   Duration session 
*   Description LinkedIn sets this cookie to remember a user's language setting. 

Analytics

- [x] 

Analytical cookies are used to understand how visitors interact with the website. These cookies help provide information on metrics such as the number of visitors, bounce rate, traffic source, etc.

*   Cookie taboola_session_id 
*   Duration session 
*   Description This cookie is owned by trc.taboola.com and is used to create a temporary session ID to prevent duplicate recommendations from being displayed on the page. 

*   Cookie _ga_* 
*   Duration 1 year 1 month 4 days 
*   Description Google Analytics sets this cookie to store and count page views. 

*   Cookie _ga 
*   Duration 1 year 1 month 4 days 
*   Description Google Analytics sets this cookie to calculate visitor, session and campaign data and track site usage for the site's analytics report. The cookie stores information anonymously and assigns a randomly generated number to recognise unique visitors. 

*   Cookie __hstc 
*   Duration 6 months 
*   Description Hubspot set this main cookie for tracking visitors. It contains the domain, initial timestamp (first visit), last timestamp (last visit), current timestamp (this visit), and session number (increments for each subsequent session). 

*   Cookie hubspotutk 
*   Duration 6 months 
*   Description HubSpot sets this cookie to keep track of the visitors to the website. This cookie is passed to HubSpot on form submission and used when deduplicating contacts. 

*   Cookie guid 
*   Duration 1 year 
*   Description Google sets this cookie to store a unique user identifier that helps track user behaviour and preferences across website visits. 

*   Cookie ajs_anonymous_id 
*   Duration Never Expires 
*   Description This cookie is set by Segment to count the number of people who visit a certain site by tracking if they have visited before. 

*   Cookie ajs_user_id 
*   Duration Never Expires 
*   Description This cookie is set by Segment to help track visitor usage, events, target marketing, and also measure application performance and stability. 

*   Cookie _gh_sess 
*   Duration session 
*   Description GitHub sets this cookie for temporary application and framework state between pages like what step the user is on in a multiple step form. 

*   Cookie _clck 
*   Duration 1 year 
*   Description Microsoft Clarity sets this cookie to retain the browser's Clarity User ID and settings exclusive to that website. This guarantees that actions taken during subsequent visits to the same website will be linked to the same user ID. 

*   Cookie _clsk 
*   Duration 1 day 
*   Description Microsoft Clarity sets this cookie to store and consolidate a user's pageviews into a single session recording. 

*   Cookie browser_id 
*   Duration 5 years 
*   Description This cookie is used for identifying the visitor browser on re-visit to the website. 

*   Cookie li_alerts 
*   Duration 1 year 
*   Description LinkedIn sets this cookie to track impressions of LinkedIn alerts, such as the Cookie Banner and to implement cool-off periods for display of alerts. 

*   Cookie vuid 
*   Duration 1 year 1 month 4 days 
*   Description Vimeo installs this cookie to collect tracking information by setting a unique ID to embed videos on the website.  

Performance

Performance cookies are used to understand and analyse the key performance indexes of the website which helps in delivering a better user experience for the visitors.

No cookies to display.

Advertisement

- [x] 

Advertisement cookies are used to provide visitors with customised advertisements based on the pages you visited previously and to analyse the effectiveness of the ad campaigns.

*   Cookie t_pt_gid 
*   Duration 1 year 
*   Description Description is currently not available. 

*   Cookie muc_ads 
*   Duration 1 year 1 month 4 days 
*   Description Twitter sets this cookie to collect user behaviour and interaction data to optimize the website. 

*   Cookie guest_id_marketing 
*   Duration 1 year 1 month 4 days 
*   Description Twitter sets this cookie to identify and track the website visitor. 

*   Cookie guest_id_ads 
*   Duration 1 year 1 month 4 days 
*   Description Twitter sets this cookie to identify and track the website visitor. 

*   Cookie personalization_id 
*   Duration 1 year 1 month 4 days 
*   Description Twitter sets this cookie to integrate and share features for social media and also store information about how the user uses the website, for tracking and targeting. 

*   Cookie guest_id 
*   Duration 1 year 1 month 4 days 
*   Description Twitter sets this cookie to identify and track the website visitor. It registers if a user is signed in to the Twitter platform and collects information about ad preferences. 

*   Cookie bcookie 
*   Duration 1 year 
*   Description LinkedIn sets this cookie from LinkedIn share buttons and ad tags to recognize browser IDs. 

*   Cookie _gcl_au 
*   Duration 3 months 
*   Description Google Tag Manager sets this cookie to experiment advertisement efficiency of websites using their services. 

*   Cookie t_gid 
*   Duration 1 year 
*   Description Taboola sets this cookie by assigning a specific ID for attribution and reporting purposes and to tailor recommendations to the user. 

*   Cookie _fbp 
*   Duration 3 months 
*   Description Facebook sets this cookie to store and track interactions. 

*   Cookie bscookie 
*   Duration 1 year 
*   Description LinkedIn sets this cookie to store performed actions on the website. 

*   Cookie ttwid 
*   Duration 1 year 
*   Description Tiktok sets this cookie to keep track of user authentication and session information. 

Uncategorised

Other uncategorised cookies are those that are being analysed and have not been classified into a category as yet.

No cookies to display.

Reject All Save My Preferences Accept All

 TNS 

 OK 

 SUBSCRIBE 

 Join our community of software engineering leaders and aspirational developers. Always stay in-the-know by getting the most important news and exclusive content delivered fresh to your inbox to learn more about at-scale software development. 

EMAIL ADDRESS 

 REQUIRED 

SUBSCRIBE

RESUBSCRIPTION REQUIRED 

 It seems that you've previously unsubscribed from our newsletter in the past. Click the button below to open the re-subscribe form in a new tab. When you're done, simply close that tab and continue with this form to complete your subscription. 

RE-SUBSCRIBE

 The New Stack does not sell your information or share it with unaffiliated third parties. By continuing, you agree to our [Terms of Use](https://thenewstack.io/terms-of-use/) and [Privacy Policy](https://thenewstack.io/privacy-policy/). 

 Welcome and thank you for joining The New Stack community! 

 Please answer a few simple questions to help us deliver the news and resources you are interested in. 

FIRST NAME 

 REQUIRED 

LAST NAME 

 REQUIRED 

COMPANY NAME 

 REQUIRED 

COUNTRY 

 REQUIRED 

ZIPCODE 

 REQUIRED 

 Great to meet you! 

 Tell us a bit about your job so we can cover the topics you find most relevant. 

What is your job level? 

 REQUIRED 

Which of these most closely describes your job role? 

 REQUIRED 

How many employees are in the organization you work with? 

 REQUIRED 

What option best describes the type of organization you work for? 

 REQUIRED 

Which of the following best describes your organization's primary industry? 

 REQUIRED 

LINKEDIN PROFILE URL 

 Welcome! 

We’re so glad you’re here. You can expect all the best TNS content to arrive Monday through Friday to keep you on top of the news and at the top of your game.

 What’s next? 

Check your inbox for a confirmation email where you can adjust your preferences and even join additional groups.

Follow TNS on your favorite social media networks.

[](https://hachyderm.io/@TheNewStack)[](https://bsky.app/profile/thenewstack.io)[](https://www.threads.net/@thenewstack)[](https://www.linkedin.com/company/the-new-stack)[](https://twitter.com/thenewstack)[](https://www.facebook.com/thenewstack/)[](https://open.spotify.com/show/2nj1mpDb9jxHxi9vjZvDdk)[](https://www.youtube.com/c/thenewstack?sub_confirmation=1)

Become a [TNS follower on LinkedIn](https://www.linkedin.com/company/the-new-stack).

Check out [the latest featured and trending stories](https://thenewstack.io/) while you wait for your first TNS newsletter.

PREV

1 of 2

NEXT

 VOXPOP 

 As a JavaScript developer, what non-React tools do you use most often? 

✓

 Angular 

0%

✓

 Astro 

0%

✓

 Svelte 

0%

✓

 Vue.js 

0%

✓

 Other 

0%

✓

 I only use React 

0%

✓

 I don't use JavaScript 

0%

 Thanks for your opinion! Subscribe below to get the final results, published exclusively in our TNS Update newsletter: 

SUBMIT

[](https://thenewstack.io/)

 NEW! Try Stackie AI 

LOGIN

 ARCHITECTURE 

[Cloud Native Ecosystem](https://thenewstack.io/cloud-native/)[Containers](https://thenewstack.io/containers/)[Databases](https://thenewstack.io/databases/)[Edge Computing](https://thenewstack.io/edge-computing/)[Infrastructure as Code](https://thenewstack.io/infrastructure-as-code/)[Linux](https://thenewstack.io/linux/)[Microservices](https://thenewstack.io/microservices/)[Open Source](https://thenewstack.io/open-source/)[Networking](https://thenewstack.io/networking/)[Storage](https://thenewstack.io/storage/)

 ENGINEERING 

[AI](https://thenewstack.io/ai/)[AI Engineering](https://thenewstack.io/ai-engineering/)[API Management](https://thenewstack.io/api-management/)[Backend development](https://thenewstack.io/backend-development/)[Data](https://thenewstack.io/data/)[Frontend Development](https://thenewstack.io/frontend-development/)[Large Language Models](https://thenewstack.io/llm/)[Security](https://thenewstack.io/security/)[Software Development](https://thenewstack.io/software-development/)[WebAssembly](https://thenewstack.io/webassembly/)

 OPERATIONS 

[AI Operations](https://thenewstack.io/ai-operations/)[CI/CD](https://thenewstack.io/ci-cd/)[Cloud Services](https://thenewstack.io/cloud-services/)[DevOps](https://thenewstack.io/devops/)[Kubernetes](https://thenewstack.io/kubernetes/)[Observability](https://thenewstack.io/observability/)[Operations](https://thenewstack.io/operations/)[Platform Engineering](https://thenewstack.io/platform-engineering/)

 PROGRAMMING 

[C++](https://thenewstack.io/c/)[Developer tools](https://thenewstack.io/developer-tools/)[Go](https://thenewstack.io/go/)[Java](https://thenewstack.io/java/)[JavaScript](https://thenewstack.io/javascript/)[Programming Languages](https://thenewstack.io/programming-languages/)[Python](https://thenewstack.io/python/)[Rust](https://thenewstack.io/rust/)[TypeScript](https://thenewstack.io/typescript/)

 CHANNELS 

[Podcasts](https://thenewstack.io/podcasts/)[Ebooks](https://thenewstack.io/ebooks/)[Events](https://thenewstack.io/events/)[Webinars](https://thenewstack.io/webinars/)[Newsletter](https://thenewstack.io/newsletter/)[TNS RSS Feeds](https://thenewstack.io/rss-feeds/)

 THE NEW STACK 

[About / Contact](https://thenewstack.io/about-and-contact-info/)[Sponsors](https://thenewstack.io/sponsors/)[Advertise With Us](https://thenewstack.io/sponsorship/)[Contributions](https://thenewstack.io/contributions/)

[PODCASTS](https://thenewstack.io/podcasts/)[EBOOKS](https://thenewstack.io/ebooks/)[EVENTS](https://thenewstack.io/events/)[WEBINARS](https://thenewstack.io/webinars/)[NEWSLETTER](https://thenewstack.io/newsletter/)[CONTRIBUTE](https://thenewstack.io/contributions/)

[ARCHITECTURE](https://thenewstack.io/technical-debt-vs-architecture-debt-dont-confuse-them/#)[ENGINEERING](https://thenewstack.io/technical-debt-vs-architecture-debt-dont-confuse-them/#)[OPERATIONS](https://thenewstack.io/technical-debt-vs-architecture-debt-dont-confuse-them/#)[PROGRAMMING](https://thenewstack.io/technical-debt-vs-architecture-debt-dont-confuse-them/#)

[Cloud Native Ecosystem](https://thenewstack.io/cloud-native/)[Containers](https://thenewstack.io/containers/)[Databases](https://thenewstack.io/databases/)[Edge Computing](https://thenewstack.io/edge-computing/)[Infrastructure as Code](https://thenewstack.io/infrastructure-as-code/)[Linux](https://thenewstack.io/linux/)[Microservices](https://thenewstack.io/microservices/)[Open Source](https://thenewstack.io/open-source/)[Networking](https://thenewstack.io/networking/)[Storage](https://thenewstack.io/storage/)

[Greptile, Cursor, and Devin agree that agents should run their code. What they run it against matters. Jun 27th 2026 11:00am, by Arjun Iyer](https://thenewstack.io/runtime-verification-coding-agents/)

[Agentic development hinges on verification. For cloud-native software, that is a runtime problem. Jun 11th 2026 10:00am, by Arjun Iyer](https://thenewstack.io/verifying-async-ai-agents/)

[Vendor neutrality isn’t magic: A hard look at the OpenTelemetry ecosystem May 29th 2026 10:00am, by Adriana Villela and Josh Lee](https://thenewstack.io/opentelemetry-vendor-neutrality-guide/)

[How Jaeger hit 8.6× compression on 10 million spans with ClickHouse May 24th 2026 11:00am, by Mahad Zaryab](https://thenewstack.io/jaeger-clickhouse-storage-backend/)

[After becoming cloud computing’s telemetry standard, OpenTelemetry graduates into the AI infrastructure era May 21st 2026 10:00am, by Paul Sawers](https://thenewstack.io/opentelemetry-hits-general-availability/)

[Why a five-minute sniff test is your secret supply chain defense Jul 9th 2026 12:00pm, by Christian Dupuis](https://thenewstack.io/sbom-sniff-test-hardened-images/)

[AWS can now mathematically prove your VMs are isolated Jun 10th 2026 12:46pm, by Frederic Lardinois](https://thenewstack.io/graviton5-nitro-isolation-engine/)

[Microsoft wants to make service mesh invisible Apr 8th 2026 1:11pm, by Frederic Lardinois](https://thenewstack.io/microsoft-wants-to-make-service-mesh-invisible/)

[Edera spent years calling KVM less secure. Here's why it changed its mind. Mar 25th 2026 2:22pm, by Steven J. Vaughan-Nichols](https://thenewstack.io/edera-adds-kvm-support/)

[Minimus aims to solve one of open-source's long-festering problems Mar 24th 2026 3:00am, by Adrian Bridgwater](https://thenewstack.io/minimus-open-source-container-security/)

[Kubernetes made deploying easy. Nobody warned you about the databases. Jul 21st 2026 11:00am, by Oliver Wolf](https://thenewstack.io/kubernetes-database-operations-platform/)

[Why smarter AI caching sometimes makes everything slower Jul 16th 2026 12:00pm, by Zziwa Raymond Ian](https://thenewstack.io/redis-vector-caching-tradeoffs/)

["The database is the product": What breaks when memory devices scale Jul 15th 2026 8:00am, by Ed Huang](https://thenewstack.io/ai-notetaker-database-architecture/)

[Why most AI projects fail: It’s infrastructure and people Jul 6th 2026 2:19pm, by Meredith Shubel](https://thenewstack.io/why-most-ai-projects-fail-its-infrastructure-and-people/)

[Neoclouds, sovereign AI and Postgres: The new operating model for regulated enterprises Jun 18th 2026 11:00am, by Max Romanenko](https://thenewstack.io/neoclouds-postgres-sovereign-ai/)

[Google Gemma 4 12B nearly matches 26B benchmarks — and runs on your laptop Jun 4th 2026 3:30pm, by Meredith Shubel](https://thenewstack.io/google-gemma-local-ai/)

[How to get operational data off the factory floor without creating an IT breach Jun 3rd 2026 3:55pm, by Alex Wilhelm](https://thenewstack.io/secure-ot-data-movement/)

[Edge-forward: Akamai eyes sweet spot between centralized & decentralized AI inference Apr 1st 2026 7:00am, by Adrian Bridgwater](https://thenewstack.io/akamai-edge-ai-inference/)

[Developers are coding to a moving target, and nobody knows where AI lands next Mar 3rd 2026 7:33am, by Adrian Bridgwater](https://thenewstack.io/developers-coding-moving-target-ai/)

[Cloudflare’s new Markdown support shows how the web is evolving for AI agents Mar 2nd 2026 4:30am, by David Eastman](https://thenewstack.io/intent-engineering-ai-agents/)

[Why Terraform is green when your cloud is broken Apr 28th 2026 9:00am, by Joe Karlsson](https://thenewstack.io/terraform-state-infrastructure-drift/)

[The one Slack message that proved our elite engineering team was flying blind Apr 26th 2026 11:00am, by Joe Karlsson](https://thenewstack.io/multi-cloud-blind-spots/)

[The operational gap is real, and it's getting wider Mar 26th 2026 8:00am, by Yevgeny Pats](https://thenewstack.io/closing-cloud-operational-gap/)

[Why "automated" infrastructure might cost more than you think Feb 24th 2026 4:00am, by Justyn Roberts](https://thenewstack.io/automated-infrastructure-hidden-costs/)

[Why 40% of AI projects will be canceled by 2027 (and how to stay in the other 60%) Feb 13th 2026 6:00am, by Alex Drag](https://thenewstack.io/agentic-ai-connectivity-platform/)

[Linux creator Linus Torvalds tells AI haters to walk away from Linux, or go fork it Jul 16th 2026 11:15am, by Adrian Bridgwater](https://thenewstack.io/torvalds-linux-ai-stance/)

[Why Linux creator Linus Torvalds gets angry hearing "99% of code is AI" May 29th 2026 10:34am, by B. Cameron Gain](https://thenewstack.io/torvalds-ai-programming-productivity/)

[Sparky Linux 9 brings a rolling release to Debian Mar 30th 2026 8:00am, by Jack Wallen](https://thenewstack.io/sparky-linux-9-brings-a-rolling-release-to-debian/)

[Edera spent years calling KVM less secure. Here's why it changed its mind. Mar 25th 2026 2:22pm, by Steven J. Vaughan-Nichols](https://thenewstack.io/edera-adds-kvm-support/)

[Your Kubernetes isn't ready for AI workloads, and drift is the reason Mar 25th 2026 8:43am, by TNS Staff](https://thenewstack.io/ai-workloads-kubernetes-infrastructure-drift/)

[Your merge gate was a compromise. Coding agents are making it a liability. Jul 11th 2026 1:00pm, by Arjun Iyer](https://thenewstack.io/merge-gate-coding-agents/)

[Tetrate launches open source marketplace to simplify Envoy adoption Mar 11th 2026 10:52am, by Adrian Bridgwater](https://thenewstack.io/tetrate-built-on-envoy/)

[OpenTelemetry roadmap: Sampling rates and collector improvements ahead Feb 24th 2026 11:00am, by B. Cameron Gain](https://thenewstack.io/opentelemetry-roadmap-sampling-rates-and-collector-improvements-ahead/)

[Merging To Test Is Killing Your Microservices Velocity Dec 16th 2025 7:00am, by Arjun Iyer](https://thenewstack.io/merging-to-test-is-killing-your-microservices-velocity/)

[IBM’s Confluent Acquisition Is About Event-Driven AI Dec 11th 2025 6:00am, by Joab Jackson](https://thenewstack.io/ibms-confluent-acquisition-is-about-event-driven-ai/)

[When vendor-supplied support matters: How AI is changing the open source security equation Jul 28th 2026 9:00am, by Carly Page](https://thenewstack.io/ai-open-source-security/)

[Moonshot opens Kimi K3 weights — but few can run it Jul 27th 2026 3:10pm, by Amanda Caswell](https://thenewstack.io/kimi-k3-open-weights/)

[Cloudflare open-sources a debugger for privacy protocols used by Apple and Microsoft, with AI agents in mind Jul 27th 2026 9:00am, by Paul Sawers](https://thenewstack.io/cloudflare-pvcli-privacy-debugger-agents/)

[Nvidia, Palantir, Hugging Face join 34 others in race to defend open-weight AI from cyber threats Jul 27th 2026 5:00am, by Adrian Bridgwater](https://thenewstack.io/open-secure-ai-alliance/)

[Block built a Slack for AI agents — and gave each one its own passport Jul 21st 2026 12:30pm, by Frederic Lardinois](https://thenewstack.io/block-buzz-agent-workspace/)

[From intent to enforcement: Lessons from operating Kubernetes controllers at scale Jul 17th 2026 8:00am, by Sri Saran Balaji Vellore Rajakumar and Jayanth Varavani](https://thenewstack.io/kubernetes-controllers-at-scale/)

[What happens when your VPN meets 200 AI agents Jul 14th 2026 2:53pm, by Alex Wilhelm](https://thenewstack.io/unified-access-ai-agents/)

[Cloudflare wants to build the economic layer of the AI web Jul 1st 2026 4:10pm, by Amanda Caswell](https://thenewstack.io/cloudflare-ai-web-economics/)

[From system of record to system of control: How NetBox Labs is making network engineers “masters of intent.” Apr 28th 2026 11:00am, by Doug Sillars](https://thenewstack.io/netbox-labs-network-intent/)

[Beyond the VPN: Cloudflare Mesh builds a private network for the age of AI agents Apr 14th 2026 11:04am, by Adrian Bridgwater](https://thenewstack.io/cloudflare-mesh-agent-networking/)

[Why Postgres wants NVMe on the hot path, and S3 everywhere else Apr 17th 2026 9:00am, by Alasdair Brown](https://thenewstack.io/postgres-nvme-s3-storage/)

[Scaling Btrfs to petabytes in production: a 74% cost reduction story Mar 18th 2026 5:00am, by Motiejus Jakštys](https://thenewstack.io/btrfs-petabyte-cost-reduction/)

[What is KubeVirt and why it’s growing Mar 17th 2026 9:00am, by Tiago Castro](https://thenewstack.io/kubevirt-live-migration-mayastor/)

[S3 is the new network: Rethinking data architecture for the cloud era Feb 2nd 2026 4:00am, by Max Liu](https://thenewstack.io/tidb-x-open-source-database/)

[Agoda’s secret to 50x scale: Getting the database basics right Jan 28th 2026 7:00am, by Cynthia Dunlop](https://thenewstack.io/agodas-secret-to-50x-scale-getting-the-database-basics-right/)

[AI](https://thenewstack.io/ai/)[AI Engineering](https://thenewstack.io/ai-engineering/)[API Management](https://thenewstack.io/api-management/)[Backend development](https://thenewstack.io/backend-development/)[Data](https://thenewstack.io/data/)[Frontend Development](https://thenewstack.io/frontend-development/)[Large Language Models](https://thenewstack.io/llm/)[Security](https://thenewstack.io/security/)[Software Development](https://thenewstack.io/software-development/)[WebAssembly](https://thenewstack.io/webassembly/)

[Sam Altman on model distillation: "This is not in my top ten list of worries"](https://thenewstack.io/altman-security-distillation-scale/)

 Jul 28th 2026 2:15pm, by [Amanda Caswell](https://thenewstack.io/author/amanda-caswell/ "Posts by Amanda Caswell")

["There is a sell-by date on low-code, no-code": What Tines thinks comes next](https://thenewstack.io/tines-ai-workflow-governance/)

 Jul 28th 2026 9:00am, by [Frederic Lardinois](https://thenewstack.io/author/frederic-lardinois/ "Posts by Frederic Lardinois")

[Diagrid gives failed AI agents a way to resume](https://thenewstack.io/diagrid-catalyst-agent-recovery/)

 Jul 28th 2026 9:00am, by [Frederic Lardinois](https://thenewstack.io/author/frederic-lardinois/ "Posts by Frederic Lardinois")

[Anthropic wants tests, not bans, as OpenAI and Google back open weights](https://thenewstack.io/anthropic-wants-tests-not-bans-as-openai-and-google-back-open-weights/)

 Jul 27th 2026 8:02pm, by [Matthew Burns](https://thenewstack.io/author/matthew-burns/ "Posts by Matthew Burns")

[Cloudflare open-sources a debugger for privacy protocols used by Apple and Microsoft, with AI agents in mind](https://thenewstack.io/cloudflare-pvcli-privacy-debugger-agents/)

 Jul 27th 2026 9:00am, by [Paul Sawers](https://thenewstack.io/author/paul-sawers/ "Posts by Paul Sawers")

[Personalization is a ranking problem — architecture makes it work](https://thenewstack.io/vespa-realtime-personalization-ranking/)

 Jul 23rd 2026 12:00pm, by [Jenny Morris](https://thenewstack.io/author/jenny-morris/ "Posts by Jenny Morris")

[How regulated organizations can increase AI code velocity safely](https://thenewstack.io/regulated-ai-continuous-verification/)

 Jul 23rd 2026 10:00am, by [Ekaterina Okuneva](https://thenewstack.io/author/ekaterina-okuneva/ "Posts by Ekaterina Okuneva")

[Can prompt caching tame RAG costs without sacrificing accuracy?](https://thenewstack.io/production-rag-architecture-fixes/)

 Jul 23rd 2026 9:00am, by [Emmanuel Akita](https://thenewstack.io/author/emmanuel-akita/ "Posts by Emmanuel Akita")

[Single-pass AI code isn't dead, but "high-reasoning" is the next frontier](https://thenewstack.io/high-reasoning-ai-coding/)

 Jul 21st 2026 1:13pm, by [Adrian Bridgwater](https://thenewstack.io/author/adrian-bridgwater/ "Posts by Adrian Bridgwater")

[Is retrieval engineering becoming AI's next bottleneck?](https://thenewstack.io/ai-retrieval-engineering-bottleneck/)

 Jul 21st 2026 10:00am, by [Tim Young](https://thenewstack.io/author/tim-young/ "Posts by Tim Young")

[MCP’s biggest update removes the machinery many servers were built around](https://thenewstack.io/mcp-release-candidate-rewrite/)

 Jul 26th 2026 12:00pm, by [Janakiram MSV](https://thenewstack.io/author/janakiram/ "Posts by Janakiram MSV")

[GoDaddy opened its registrar to AI agents. Then it had to build guardrails.](https://thenewstack.io/godaddy-developer-platform-domains/)

 Jul 16th 2026 1:48pm, by [Amanda Caswell](https://thenewstack.io/author/amanda-caswell/ "Posts by Amanda Caswell")

[APIs aren't dead. Here's where MCP fits alongside them.](https://thenewstack.io/api-vs-mcp-incident-management/)

 Jul 12th 2026 2:00pm, by [Hannah Culver](https://thenewstack.io/author/hannah-culver/ "Posts by Hannah Culver")

[Palantir and Nvidia want to change who owns government AI](https://thenewstack.io/palantir-nvidia-sovereign-ai/)

 Jun 29th 2026 1:55pm, by [Amanda Caswell](https://thenewstack.io/author/amanda-caswell/ "Posts by Amanda Caswell")

[Vibe slop is the symptom. Context debt is the disease.](https://thenewstack.io/vibe-coding-context-debt/)

 Jun 27th 2026 6:30am, by [Matt Burns](https://thenewstack.io/author/mattburns/ "Posts by Matt Burns")

[Personalization is a ranking problem — architecture makes it work](https://thenewstack.io/vespa-realtime-personalization-ranking/)

 Jul 23rd 2026 12:00pm, by [Jenny Morris](https://thenewstack.io/author/jenny-morris/ "Posts by Jenny Morris")

[Can prompt caching tame RAG costs without sacrificing accuracy?](https://thenewstack.io/production-rag-architecture-fixes/)

 Jul 23rd 2026 9:00am, by [Emmanuel Akita](https://thenewstack.io/author/emmanuel-akita/ "Posts by Emmanuel Akita")

[How async processing hides latency and improves responsiveness](https://thenewstack.io/async-processing-hides-latency/)

 Jul 12th 2026 1:00pm, by [Pekka Enberg](https://thenewstack.io/author/pekka-enberg/ "Posts by Pekka Enberg")

[Why PHP performance keeps getting bumped from the roadmap](https://thenewstack.io/php-performance-operational-planning/)

 May 6th 2026 10:00am, by [Matthew Weier O’Phinney](https://thenewstack.io/author/matthew-weier-ophinney/ "Posts by Matthew Weier O’Phinney")

[Why Postgres wants NVMe on the hot path, and S3 everywhere else](https://thenewstack.io/postgres-nvme-s3-storage/)

 Apr 17th 2026 9:00am, by [Alasdair Brown](https://thenewstack.io/author/alasdair-brown/ "Posts by Alasdair Brown")

[Spark 4.2 has a feature that could retire your vector database](https://thenewstack.io/spark-4-2-ai-workloads/)

 Jul 19th 2026 12:00pm, by [Amanda Caswell](https://thenewstack.io/author/amanda-caswell/ "Posts by Amanda Caswell")

[Why every AI agent decision needs a receipt](https://thenewstack.io/agent-evidence-packet-analytics/)

 Jul 17th 2026 9:00am, by [Manveer Chawla](https://thenewstack.io/author/manveer-chawla/ "Posts by Manveer Chawla")

[AI can finally read your handwriting — here's why enterprises care](https://thenewstack.io/valantor-eyelevel-document-management/)

 Jul 14th 2026 8:00am, by [Adrian Bridgwater](https://thenewstack.io/author/adrian-bridgwater/ "Posts by Adrian Bridgwater")

[Prefect just bought Dagster, another big Airflow rival — and it's not a data pipeline story](https://thenewstack.io/prefect-acquires-dagster-orchestrator/)

 Jul 13th 2026 6:08pm, by [Paul Sawers](https://thenewstack.io/author/paul-sawers/ "Posts by Paul Sawers")

[The "silent hallucination" loop: how our autonomous data pipeline poisoned its own vector store](https://thenewstack.io/silent-llm-hallucination-loop/)

 Jul 9th 2026 9:00am, by [Emmanuel Akita](https://thenewstack.io/author/emmanuel-akita/ "Posts by Emmanuel Akita")

[Your social login buttons run on third-party cookies. FedCM doesn't.](https://thenewstack.io/fedcm-federated-login-standard/)

 Jul 2nd 2026 10:00am, by [Jeff Hickman](https://thenewstack.io/author/jeff-hickman/ "Posts by Jeff Hickman")

[Anthropic overhauled Claude Design to fix the handoff. A designer and an engineer disagree on whether it worked.](https://thenewstack.io/anthropic-claude-design-overhaul/)

 Jun 19th 2026 9:35am, by [Meredith Shubel](https://thenewstack.io/author/mshubel/ "Posts by Meredith Shubel")

[Google wants to make the web agent-ready](https://thenewstack.io/google-agent-ready-web/)

 May 19th 2026 1:45pm, by [Frederic Lardinois](https://thenewstack.io/author/frederic-lardinois/ "Posts by Frederic Lardinois")

[Expo bets big on React Native’s agentic future](https://thenewstack.io/expo-bets-big-on-react-natives-agentic-future/)

 Apr 16th 2026 11:37am, by [Paul Sawers](https://thenewstack.io/author/paul-sawers/ "Posts by Paul Sawers")

[Digital Experience Monitoring belongs in the modern developer workflow](https://thenewstack.io/digital-experience-monitoring-workflow/)

 Apr 3rd 2026 10:00am, by [Kayla Bondy](https://thenewstack.io/author/kayla-bondy/ "Posts by Kayla Bondy")

[Sam Altman on model distillation: "This is not in my top ten list of worries"](https://thenewstack.io/altman-security-distillation-scale/)

 Jul 28th 2026 2:15pm, by [Amanda Caswell](https://thenewstack.io/author/amanda-caswell/ "Posts by Amanda Caswell")

["Second only to Fable 5:" Alibaba talks the talk with Qwen3.8 without providing any real data](https://thenewstack.io/alibaba-qwen-anthropic-fable/)

 Jul 21st 2026 8:00am, by [Paul Sawers](https://thenewstack.io/author/paul-sawers/ "Posts by Paul Sawers")

[Claude Fable 5 vs. Kimi K3: Same results, one-third the cost, 4x slower](https://thenewstack.io/kimi-k3-fable-coding-benchmark/)

 Jul 20th 2026 2:07pm, by [Jessica Wachtel](https://thenewstack.io/author/jessica-wachtel/ "Posts by Jessica Wachtel")

[Kimi K3 tops Arena's coding leaderboard — and it's open-weight](https://thenewstack.io/kimi-k3-open-weight-coding/)

 Jul 17th 2026 12:07pm, by [Amanda Caswell](https://thenewstack.io/author/amanda-caswell/ "Posts by Amanda Caswell")

[Open-source AI is just "4 months behind" closed frontier models — and 10x cheaper](https://thenewstack.io/open-weight-models-frontier-costs/)

 Jul 14th 2026 12:04pm, by [Adrian Bridgwater](https://thenewstack.io/author/adrian-bridgwater/ "Posts by Adrian Bridgwater")

[Sam Altman on model distillation: "This is not in my top ten list of worries"](https://thenewstack.io/altman-security-distillation-scale/)

 Jul 28th 2026 2:15pm, by [Amanda Caswell](https://thenewstack.io/author/amanda-caswell/ "Posts by Amanda Caswell")

[Mate Security bets a context-first AI architecture can reinvent the SOC as it lands $35M Series A](https://thenewstack.io/mate-security-context-graph/)

 Jul 28th 2026 11:00am, by [Carly Page](https://thenewstack.io/author/carly-page/ "Posts by Carly Page")

[When vendor-supplied support matters: How AI is changing the open source security equation](https://thenewstack.io/ai-open-source-security/)

 Jul 28th 2026 9:00am, by [Carly Page](https://thenewstack.io/author/carly-page/ "Posts by Carly Page")

[Cloudflare open-sources a debugger for privacy protocols used by Apple and Microsoft, with AI agents in mind](https://thenewstack.io/cloudflare-pvcli-privacy-debugger-agents/)

 Jul 27th 2026 9:00am, by [Paul Sawers](https://thenewstack.io/author/paul-sawers/ "Posts by Paul Sawers")

[Nvidia, Palantir, Hugging Face join 34 others in race to defend open-weight AI from cyber threats](https://thenewstack.io/open-secure-ai-alliance/)

 Jul 27th 2026 5:00am, by [Adrian Bridgwater](https://thenewstack.io/author/adrian-bridgwater/ "Posts by Adrian Bridgwater")

[Single-pass AI code isn't dead, but "high-reasoning" is the next frontier](https://thenewstack.io/high-reasoning-ai-coding/)

 Jul 21st 2026 1:13pm, by [Adrian Bridgwater](https://thenewstack.io/author/adrian-bridgwater/ "Posts by Adrian Bridgwater")

[Move code review before the code](https://thenewstack.io/move-code-review-upstream/)

 Jul 19th 2026 10:00am, by [Ankit Jain](https://thenewstack.io/author/ankitjain/ "Posts by Ankit Jain") and [Vanitha Kumar](https://thenewstack.io/author/vanitha-kumar/ "Posts by Vanitha Kumar")

[1Password's new browser integration for Claude changes how AI uses your credentials](https://thenewstack.io/1password-agent-authentication-framework/)

 Jul 17th 2026 12:05pm, by [Amanda Caswell](https://thenewstack.io/author/amanda-caswell/ "Posts by Amanda Caswell")

[AI hasn't shifted the bottleneck from coding to code review](https://thenewstack.io/ai-code-bottleneck-myth/)

 Jul 16th 2026 2:00pm, by [Steve Fenton](https://thenewstack.io/author/steve-fenton/ "Posts by Steve Fenton")

["There are no laws, only suggestions": What AI agents do with your instructions](https://thenewstack.io/ai-agents-no-laws/)

 Jul 16th 2026 9:00am, by [Zeen Rachidi](https://thenewstack.io/author/zeen-rachidi/ "Posts by Zeen Rachidi")

[Edge-forward: Akamai eyes sweet spot between centralized & decentralized AI inference](https://thenewstack.io/akamai-edge-ai-inference/)

 Apr 1st 2026 7:00am, by [Adrian Bridgwater](https://thenewstack.io/author/adrian-bridgwater/ "Posts by Adrian Bridgwater")

[WebAssembly is now outperforming containers at the edge](https://thenewstack.io/webassembly-component-model-future/)

 Mar 29th 2026 9:00am, by [B. Cameron Gain](https://thenewstack.io/author/bruce-gain/ "Posts by B. Cameron Gain")

[WebAssembly could solve AI agents' most dangerous security gap](https://thenewstack.io/webassembly-sandboxing-ai-agents/)

 Mar 24th 2026 9:01am, by [B. Cameron Gain](https://thenewstack.io/author/bruce-gain/ "Posts by B. Cameron Gain")

[How WebAssembly plugins simplify Kubernetes extensibility](https://thenewstack.io/how-webassembly-plugins-simplify-kubernetes-extensibility/)

 Mar 3rd 2026 2:00pm, by [B. Cameron Gain](https://thenewstack.io/author/bruce-gain/ "Posts by B. Cameron Gain")

[WebAssembly is everywhere. Here's how it works](https://thenewstack.io/webassembly-is-everywhere-heres-how-it-works/)

 Feb 25th 2026 11:00am, by [Jessica Wachtel](https://thenewstack.io/author/jessica-wachtel/ "Posts by Jessica Wachtel")

[AI Operations](https://thenewstack.io/ai-operations/)[CI/CD](https://thenewstack.io/ci-cd/)[Cloud Services](https://thenewstack.io/cloud-services/)[DevOps](https://thenewstack.io/devops/)[Kubernetes](https://thenewstack.io/kubernetes/)[Observability](https://thenewstack.io/observability/)[Operations](https://thenewstack.io/operations/)[Platform Engineering](https://thenewstack.io/platform-engineering/)

[Dynatrace’s new agents can reveal the single hardest part of AI operations](https://thenewstack.io/dynatrace-autonomous-sre-agents/)

 Jul 27th 2026 9:00am, by  Adrian Bridgwater 

[5 ways SRE AI agents are set to augment human capabilities](https://thenewstack.io/sre-ai-agents-capabilities/)

 Jul 26th 2026 10:00am, by  Mandi Walls 

[5 steps to build great service architecture and operational resilience](https://thenewstack.io/build-resilient-service-architecture/)

 Jul 25th 2026 12:00pm, by  Debora Cambe 

[Test data wait times are slowing AI adoption more than code ever did](https://thenewstack.io/test-data-ai-bottleneck/)

 Jul 24th 2026 9:00am, by  Woody Evans 

[Agents keep changing their answers. Harness just built delivery pipelines that don't care.](https://thenewstack.io/harness-ai-agent-dlc/)

 Jul 22nd 2026 1:51pm, by  Adrian Bridgwater 

["Every few months, a new model made part of our roadmap unnecessary": Why Mendral's founders gave up their startup for Anthropic](https://thenewstack.io/anthropic-mendral-cicd-acquihire/)

 Jul 22nd 2026 12:45pm, by  Amanda Caswell 

[Your merge gate was a compromise. Coding agents are making it a liability.](https://thenewstack.io/merge-gate-coding-agents/)

 Jul 11th 2026 1:00pm, by  Arjun Iyer 

[Why traditional CI/CD fails for LLMs (and the release gates we built to fix it)](https://thenewstack.io/why-cicd-fails-llms/)

 Jul 2nd 2026 9:00am, by  Freddy Daniel Alvarez Pinto 

[Cordyceps flaw pattern is more proof CI/CD is part of the attack surface](https://thenewstack.io/cordyceps-cicd/)

 Jul 1st 2026 4:29pm, by  Meredith Shubel 

[The call is coming from inside your pipeline: the anatomy of a Codecov attack](https://thenewstack.io/codecov-supply-chain-attack/)

 Jul 1st 2026 10:00am, by  Zeen Rachidi 

[AWS, Google Cloud, Microsoft Azure, and Cloudflare now all offer agent sandboxes. None built them the same way.](https://thenewstack.io/cloud-agent-code-sandboxes/)

 Jul 24th 2026 12:04pm, by  Janakiram MSV 

[Moonshot launched Kimi K3. Then demand shut down subscriptions in 48 hours.](https://thenewstack.io/kimi-k3-inference-bottleneck/)

 Jul 21st 2026 4:48pm, by  Amanda Caswell 

[Microsoft is building an AI stack it doesn't fully own — on purpose](https://thenewstack.io/microsoft-mistral-sovereign-ai/)

 Jul 21st 2026 1:05pm, by  Amanda Caswell 

[The rise of the agent runtime: The compute platform behind production agents](https://thenewstack.io/agent-runtime-application-server/)

 Jul 21st 2026 10:00am, by  Mary Branscombe 

[Meta and the rise of the accidental cloud](https://thenewstack.io/meta-compute-supply-fragmentation/)

 Jul 15th 2026 10:00am, by  Yasmin Rajabi 

[When vendor-supplied support matters: How AI is changing the open source security equation](https://thenewstack.io/ai-open-source-security/)

 Jul 28th 2026 9:00am, by  Carly Page 

[5 ways SRE AI agents are set to augment human capabilities](https://thenewstack.io/sre-ai-agents-capabilities/)

 Jul 26th 2026 10:00am, by  Mandi Walls 

[5 steps to build great service architecture and operational resilience](https://thenewstack.io/build-resilient-service-architecture/)

 Jul 25th 2026 12:00pm, by  Debora Cambe 

[Test data wait times are slowing AI adoption more than code ever did](https://thenewstack.io/test-data-ai-bottleneck/)

 Jul 24th 2026 9:00am, by  Woody Evans 

[Agents keep changing their answers. Harness just built delivery pipelines that don't care.](https://thenewstack.io/harness-ai-agent-dlc/)

 Jul 22nd 2026 1:51pm, by  Adrian Bridgwater 

[Kubernetes made deploying easy. Nobody warned you about the databases.](https://thenewstack.io/kubernetes-database-operations-platform/)

 Jul 21st 2026 11:00am, by  Oliver Wolf 

[Self-healing GPU nodes in Kubernetes: What we learned building the EKS node monitoring agent](https://thenewstack.io/self-healing-gpu-nodes/)

 Jul 19th 2026 9:00am, by  Sajjan Gundapuneedi 

[From intent to enforcement: Lessons from operating Kubernetes controllers at scale](https://thenewstack.io/kubernetes-controllers-at-scale/)

 Jul 17th 2026 8:00am, by  Sri Saran Balaji Vellore Rajakumar and Jayanth Varavani 

[You don't have a deployment problem. You have a validation problem.](https://thenewstack.io/solving-the-validation-problem/)

 Jul 16th 2026 1:00pm, by  Arjun Iyer 

[Kubernetes won the container decade. Google's Agent Substrate wants the next one.](https://thenewstack.io/kubernetes-ai-agent-runtime/)

 Jul 15th 2026 2:17pm, by  Janakiram MSV 

[Dynatrace’s new agents can reveal the single hardest part of AI operations](https://thenewstack.io/dynatrace-autonomous-sre-agents/)

 Jul 27th 2026 9:00am, by  Adrian Bridgwater 

[Alert fatigue is breaking SOCs. Sumo Logic says it has a way out.](https://thenewstack.io/sumo-logic-ai-security-alerts/)

 Jul 24th 2026 10:07am, by  Carly Page 

[Why every AI agent decision needs a receipt](https://thenewstack.io/agent-evidence-packet-analytics/)

 Jul 17th 2026 9:00am, by  Manveer Chawla 

[What an ex-NSA red teamer wants every SOC to stop doing](https://thenewstack.io/ai-soc-alert-fatigue/)

 Jul 13th 2026 9:50am, by  Carly Page 

[Meet Brain, the AI that decides when Azure is officially down](https://thenewstack.io/inside-azure-brain/)

 Jul 12th 2026 11:00am, by  Frederic Lardinois 

[5 steps to build great service architecture and operational resilience](https://thenewstack.io/build-resilient-service-architecture/)

 Jul 25th 2026 12:00pm, by  Debora Cambe 

[What running Kubernetes across millions of clusters taught AWS about zonal failures](https://thenewstack.io/eks-zonal-shift-resilience/)

 Jul 10th 2026 11:00am, by  Raghav Tripathi and Sri Saran Balaji Vellore Rajakumar 

[Why cheaper models alone won't save your AI budget](https://thenewstack.io/agentic-ai-token-costs/)

 Jul 4th 2026 8:02am, by  Amanda Caswell 

[The reason enterprise outages almost never start where ops teams think](https://thenewstack.io/hpe-agentic-ops-copilot/)

 May 26th 2026 9:43am, by  Jennifer Riggins 

[I buried 20 problems in a fake P&L to see if Claude for Small Business could find them](https://thenewstack.io/claude-small-business-test/)

 May 22nd 2026 9:00am, by  Jessica Wachtel 

[Kubernetes made deploying easy. Nobody warned you about the databases.](https://thenewstack.io/kubernetes-database-operations-platform/)

 Jul 21st 2026 11:00am, by  Oliver Wolf 

[Amazon, Microsoft, and Google are converging on the same enterprise agent architecture](https://thenewstack.io/amazon-microsoft-and-google-are-converging-on-the-same-enterprise-agent-architecture/)

 Jul 20th 2026 1:43pm, by  Janakiram MSV 

[Platform engineering's new job: serving environments at agent speed](https://thenewstack.io/serving-environments-agent-speed/)

 Jul 18th 2026 10:00am, by  Arjun Iyer 

[From intent to enforcement: Lessons from operating Kubernetes controllers at scale](https://thenewstack.io/kubernetes-controllers-at-scale/)

 Jul 17th 2026 8:00am, by  Sri Saran Balaji Vellore Rajakumar and Jayanth Varavani 

[You don't have a deployment problem. You have a validation problem.](https://thenewstack.io/solving-the-validation-problem/)

 Jul 16th 2026 1:00pm, by  Arjun Iyer 

[C++](https://thenewstack.io/c/)[Developer tools](https://thenewstack.io/developer-tools/)[Go](https://thenewstack.io/go/)[Java](https://thenewstack.io/java/)[JavaScript](https://thenewstack.io/javascript/)[Programming Languages](https://thenewstack.io/programming-languages/)[Python](https://thenewstack.io/python/)[Rust](https://thenewstack.io/rust/)[TypeScript](https://thenewstack.io/typescript/)

[Open source USearch library jumpstarts ScyllaDB vector search](https://thenewstack.io/open-source-usearch-library-jumpstarts-scylladb-vector-search/)

 Feb 5th 2026 12:00pm, by  Jelani Harper 

[AWS WAF vs. Google Cloud Armor: A Multicloud Security Showdown](https://thenewstack.io/aws-waf-vs-google-cloud-armor-a-multicloud-security-showdown/)

 Nov 25th 2025 10:00am, by  Advait Patel 

[Goodbye Dashboards: Agents Deliver Answers, Not Just Reports](https://thenewstack.io/goodbye-dashboards-agents-deliver-answers-not-just-reports/)

 Nov 23rd 2025 9:00am, by  Ketan Karkhanis 

[Rust vs. C++: a Modern Take on Performance and Safety](https://thenewstack.io/rust-vs-c-a-modern-take-on-performance-and-safety/)

 Oct 22nd 2025 2:00pm, by  Zziwa Raymond Ian 

[Building a Real-Time System Monitor in Rust Terminal](https://thenewstack.io/building-a-real-time-system-monitor-in-rust-terminal/)

 Oct 15th 2025 7:05am, by  Tinega Onchari 

[The 24-hour experiment that helped Anthropic find its identity](https://thenewstack.io/anthropic-evals-replace-prds/)

 Jul 27th 2026 3:14pm, by  Amanda Caswell 

[Microsoft is racing to make OpenAI optional](https://thenewstack.io/microsoft-homegrown-ai-models/)

 Jul 27th 2026 12:24pm, by  Alex Wilhelm 

[MCP’s biggest update removes the machinery many servers were built around](https://thenewstack.io/mcp-release-candidate-rewrite/)

 Jul 26th 2026 12:00pm, by  Janakiram MSV 

[How routing keys isolate Kafka consumer tests on a shared broker](https://thenewstack.io/isolate-kafka-consumer-tests/)

 Jul 25th 2026 9:00am, by  Arjun Iyer 

[OpenAI and Anthropic both speak at once with dueling voice updates](https://thenewstack.io/voice-ai-openai-anthropic/)

 Jul 23rd 2026 3:57pm, by  Amanda Caswell 

[Microsoft joins Google in backing Go for AI agents — OpenAI and Anthropic lag](https://thenewstack.io/microsoft-agent-framework-go/)

 Jul 11th 2026 10:00am, by  Paul Sawers 

[Go Experts: 'I Don't Want to Maintain AI-Generated Code'](https://thenewstack.io/go-experts-i-dont-want-to-maintain-ai-generated-code/)

 Sep 28th 2025 6:00am, by  David Cassel 

[How To Run Kubernetes Commands in Go: Steps and Best Practices](https://thenewstack.io/how-to-run-kubernetes-commands-in-go-steps-and-best-practices/)

 Jun 27th 2025 8:00am, by  Sunny Yadav 

[Prepare Your Mac for Go Development](https://thenewstack.io/prepare-your-mac-for-go-development/)

 Apr 12th 2025 7:00am, by  Damon M. Garn 

[Pagoda: A Web Development Starter Kit for Go Programmers](https://thenewstack.io/pagoda-a-web-development-starter-kit-for-go-programmers/)

 Mar 19th 2025 6:10am, by  Loraine Lawson 

[Azul wants to find your unpatched JVMs before AI does](https://thenewstack.io/azul-java-security-jvm-mythos/)

 Jun 24th 2026 4:53pm, by  Darryl K. Taft 

[Chainguard targets Java's unpatched vulnerability backlog with drop-in remediated libraries](https://thenewstack.io/chainguard-java-libraries-spring-boot-cves/)

 Jun 24th 2026 4:48pm, by  Darryl K. Taft 

[Transform your AI coding agent into a deterministic Java Spring expert](https://thenewstack.io/deterministic-ai-spring-upgrades/)

 Jun 11th 2026 9:00am, by  Raquel Pau 

[Spring is 23 years old. AI just made it a security emergency.](https://thenewstack.io/broadcom-spring-java-cve-security-ai/)

 Jun 9th 2026 2:48pm, by  Darryl K. Taft 

[In the AI age, Java is more relevant than ever](https://thenewstack.io/in-the-ai-age-java-is-more-relevant-than-ever/)

 Apr 8th 2026 5:30pm, by  Mary Branscombe 

[Cloudflare aqui-hires VoidZero: Did a piece of the open web just stabilize, or become more brittle?](https://thenewstack.io/cloudflare-voidzero-acquisition-vite/)

 Jun 5th 2026 3:01pm, by  Adrian Bridgwater 

["Real maturity problems": Not every developer is thrilled with Bun after Anthropic acquisition](https://thenewstack.io/bun-developers-complaints-anthropic/)

 May 5th 2026 1:03pm, by  Adrian Bridgwater 

[TypeScript 6.0 RC arrives as a bridge to a faster future](https://thenewstack.io/typescript-6-0-rc-arrives-as-a-bridge-to-a-faster-future/)

 Mar 14th 2026 9:00am, by  Darryl K. Taft 

[WebAssembly is everywhere. Here's how it works](https://thenewstack.io/webassembly-is-everywhere-heres-how-it-works/)

 Feb 25th 2026 11:00am, by  Jessica Wachtel 

[Wasm vs. JavaScript: Who wins at a million rows?](https://thenewstack.io/wasm-vs-javascript-who-wins-at-a-million-rows/)

 Feb 22nd 2026 6:00am, by  Jessica Wachtel 

[JetBrains kills Kotlin Notebook months after Microsoft's Polyglot exit. But Jupyter is doing just fine.](https://thenewstack.io/kotlin-notebook-jupyter-python-retreat/)

 Jun 29th 2026 1:59pm, by  Paul Sawers 

[Trust in Rust: Foundation debuts official training to tackle steep learning curve](https://thenewstack.io/rust-foundation-training-certification/)

 Jun 25th 2026 12:30pm, by  Darryl K. Taft 

[Who will maintain the web when PHP's veterans retire?](https://thenewstack.io/php-web-skills-hiring-age/)

 Apr 16th 2026 2:53pm, by  Darryl K. Taft 

[Will AI force code to evolve or make it extinct?](https://thenewstack.io/ai-programming-languages-future/)

 Mar 22nd 2026 6:00am, by  David Cassel 

[Java 26 lands without an LTS badge. Here's why developers should care anyway.](https://thenewstack.io/java-26-performance-ai/)

 Mar 18th 2026 9:35am, by  Darryl K. Taft 

[Spark 4.2 has a feature that could retire your vector database](https://thenewstack.io/spark-4-2-ai-workloads/)

 Jul 19th 2026 12:00pm, by  Amanda Caswell 

[JetBrains kills Kotlin Notebook months after Microsoft's Polyglot exit. But Jupyter is doing just fine.](https://thenewstack.io/kotlin-notebook-jupyter-python-retreat/)

 Jun 29th 2026 1:59pm, by  Paul Sawers 

[How to build an AI-powered private document search app with RAG, ChromaDB, and memory](https://thenewstack.io/build-rag-document-search/)

 Apr 10th 2026 12:00pm, by  Teri Eyenike 

[In the AI age, Java is more relevant than ever](https://thenewstack.io/in-the-ai-age-java-is-more-relevant-than-ever/)

 Apr 8th 2026 5:30pm, by  Mary Branscombe 

[OpenAI acquires Astral to bring open source Python developer tools to Codex — but details are still fuzzy](https://thenewstack.io/openai-astral-acquisition/)

 Mar 20th 2026 7:33am, by  Meredith Shubel 

[Grok 4.5 vs. Claude Opus 4.8: Costs and what works, not the spec sheet](https://thenewstack.io/grok-opus-coding-tokens/)

 Jul 20th 2026 9:38am, by  Jessica Wachtel 

[Trust in Rust: Foundation debuts official training to tackle steep learning curve](https://thenewstack.io/rust-foundation-training-certification/)

 Jun 25th 2026 12:30pm, by  Darryl K. Taft 

[The Rust sidecar pattern that fixes Python AI's biggest weakness](https://thenewstack.io/python-rust-ai-sidecar/)

 May 14th 2026 9:00am, by  Boris Chabeda 

[Nearly half of all companies now use Rust in production, survey finds](https://thenewstack.io/rust-enterprise-developers/)

 Mar 6th 2026 10:45am, by  Darryl K. Taft 

[Wasm vs. JavaScript: Who wins at a million rows?](https://thenewstack.io/wasm-vs-javascript-who-wins-at-a-million-rows/)

 Feb 22nd 2026 6:00am, by  Jessica Wachtel 

[From clobbered drafts to real-time sync](https://thenewstack.io/real-time-sync-engine/)

 Apr 14th 2026 10:00am, by  David Moore 

[TypeScript 6.0 RC arrives as a bridge to a faster future](https://thenewstack.io/typescript-6-0-rc-arrives-as-a-bridge-to-a-faster-future/)

 Mar 14th 2026 9:00am, by  Darryl K. Taft 

[Mastra empowers web devs to build AI agents in TypeScript](https://thenewstack.io/mastra-empowers-web-devs-to-build-ai-agents-in-typescript/)

 Jan 28th 2026 11:00am, by  Loraine Lawson 

[Inferno Vet Creates Frontend Framework Built With AI in Mind](https://thenewstack.io/inferno-vet-creates-frontend-framework-built-with-ai-in-mind/)

 Dec 10th 2025 11:00am, by  Loraine Lawson 

[JavaScript Utility Library Lodash Changing Governance Model](https://thenewstack.io/javascript-utility-library-lodash-changing-governance-model/)

 Nov 1st 2025 7:00am, by  Loraine Lawson 

 2025-10-22 06:00:33 

Technical Debt vs. Architecture Debt: Don’t Confuse Them

 contributed, 

[AI](https://thenewstack.io/category/ai/) / [CI/CD](https://thenewstack.io/category/ci-cd/) / [Operations](https://thenewstack.io/category/operations/)

# Technical Debt vs. Architecture Debt: Don’t Confuse Them

 Architecture debt silently sabotages AI, cloud and transformation initiatives. Learn the difference, how to diagnose those systemic issues and fix them. 

 Oct 22nd, 2025 6:00am by [Nadzeya Stalbouskaya](https://thenewstack.io/author/nadzeya-stalbouskaya/ "Posts by Nadzeya Stalbouskaya")

![Image 7: Featued image for: Technical Debt vs. Architecture Debt: Don’t Confuse Them](https://cdn.thenewstack.io/media/2025/10/973705b1-badroad-1024x576.jpg)

 Featured image by Vicente Sargues on Shutterstock. 

Developers, project managers and even executives use the term “technical debt” to explain delays, instability or rising maintenance costs. Its meaning is simple and relatable: We cut corners to deliver faster, take on “debt” and later repay it through bug fixes, refactoring or rewriting code.

Yet, there is another, far more dangerous type of debt: architecture debt. Unlike technical debt, architecture debt is not visible in a pull request. It doesn’t appear as a broken unit test or a security vulnerability in a code scanner. It grows silently when the overall structure of systems, integrations and processes is flawed. It’s systemic rather than local, and it often reveals itself only when a transformation program stalls, a [cloud migration fails](https://thenewstack.io/why-cloud-migrations-fail/) or an AI initiative cannot scale.

So why do companies so often confuse [technical debt](https://thenewstack.io/monoliths-to-microservices-8-technical-debt-metrics-to-know/) with architecture debt? And why does this confusion cost businesses millions?

## **The House vs. City Metaphor**

Imagine a house. If a stair breaks, a pipe leaks or the electrical wiring fails, everyone notices right away. These are visible problems that demand immediate repair.

In IT terms, this is technical debt: a local issue in the codebase, test coverage or infrastructure. One team, or even one engineer, can usually address it. It may be painful, but it is tangible, diagnosable and often well understood.

[![Image 8: Visual damage to house vs. invisible problems with house.](https://cdn.thenewstack.io/media/2025/10/899ff23f-image5-1024x513.jpg) Zoom](https://cdn.thenewstack.io/media/2025/10/899ff23f-image5-1024x513.jpg)

Now imagine an entire city. Every house might be freshly painted, every apartment renovated, every room in perfect condition. Yet, if the city’s road network is poorly designed, if the water supply is fragmented or if zoning rules are inconsistent, the city will gradually descend into dysfunction. Traffic jams will paralyze movement, residents will waste hours commuting and emergency services won’t reach their destinations in time.

This is architecture debt. It doesn’t manifest as a single broken stair — it reveals itself in systemic failures caused by misalignment and lack of coordination across the whole environment.

[![Image 9: Dysfunctional city vs. functional city.](https://cdn.thenewstack.io/media/2025/10/01e29c09-image6-1024x541.jpg) Zoom](https://cdn.thenewstack.io/media/2025/10/01e29c09-image6-1024x541.jpg)

 TRENDING STORIES 

1.   [Groundcover eyes visibility gap in agentic AI monitoring by targeting multi-step workflows](https://thenewstack.io/groundcover-ai-observability-agents/)
2.   [5 steps to build great service architecture and operational resilience](https://thenewstack.io/build-resilient-service-architecture/)
3.   [Andrej Karpathy's 630-line Python script ran 50 experiments overnight without any human input](https://thenewstack.io/karpathy-autonomous-experiment-loop/)
4.   [Durable Execution: Build reliable software in an unreliable world](https://thenewstack.io/temporal-durable-execution-platform/)
5.   [With Claude Managed Agents, Anthropic wants to run your AI agents for you](https://thenewstack.io/with-claude-managed-agents-anthropic-wants-to-run-your-ai-agents-for-you/)

The same principle applies to IT landscapes. A development team might deliver clean, modular code. CI/CD pipelines may run flawlessly, and tests all pass in green. Yet beneath this surface, the enterprise often runs multiple overlapping platforms with fragile, undocumented point-to-point integrations. Architectural principles exist on paper but are inconsistently enforced.

The result is predictable: Every new initiative, from digital transformation to AI adoption, encounters hidden friction and costly delays.

The metaphor matters because it highlights visibility versus invisibility. Technical debt is obvious — like a leaky roof you can’t ignore. Architecture debt is subtle — like poor city planning that only becomes undeniable when gridlock makes life unworkable. And while fixing a broken stair is straightforward, redesigning an entire transportation system takes years, coordination and investment.

## **Why Companies Confuse Technical and Architecture Debt**

*   **The symptoms look deceptively similar.**Both types of debt produce the same visible symptoms: delays, outages and higher costs. But the causes differ: Technical debt stems from code shortcuts, while architecture debt arises from systemic flaws such as platform duplication or broken data governance. Because the outcomes look alike, organizations often mislabel everything as “tech debt,” missing the deeper structural cause.
*   **The focus stays on fixing code.**Executives often fall back on a default response: “If we just hire more developers, we’ll clear the backlog.” This works when the problem is technical debt — adding engineers can indeed accelerate refactoring or bug fixes. But architecture debt doesn’t yield to brute force. Ten extra developers cannot fix platform sprawl, reconcile fragmented data models or redesign an integration landscape. These are structural issues that require governance, architecture boards and cross-domain design, not simply more coding power.
*   **Architecture debt hides in plain sight.**Technical debt has clear indicators: bug density, test coverage, code complexity scores. These appear naturally in developer dashboards and project reports. Architecture debt, however, rarely shows up in Jira tickets or automated scans. Few organizations track duplicate platforms, undocumented interfaces or integration complexity. Without such metrics, architecture debt remains invisible until a major transformation grinds to a halt.
*   **Organizational silos reinforce the confusion.**Most teams optimize for their own scope. A development squad ensures its microservice runs smoothly. A project manager hits local milestones. A vendor delivers a contract. But no one owns the end-to-end structure — the _city_ rather than the _house_. Architecture decisions become scattered: One domain picks a new Software as a Service tool, another adopts its own data model, a third chooses a different cloud provider. Over time, these siloed decisions accumulate into architecture debt that no single team recognizes until it is too late.
*   **Language itself blurs the lines.**“Tech debt” has become a catch-all phrase in corporate vocabulary. Business stakeholders rarely distinguish between fixing a brittle function and untangling a decade of integration spaghetti. The term’s popularity masks important differences: One is tactical and correctable, the other is strategic and deeply structural. By calling everything “technical debt,” companies miss the chance to create practices, funding models and remediation plans specifically designed for architecture debt.

## **Diagnosing Architecture Debt**

For specialists, the key is to make the invisible visible. Techniques include the following.

*   **Duplicate platforms**: Count how many systems perform overlapping functions (five human resources systems, three customer-relationship management tools). High duplication signals structural inefficiency.
*   **Integration complexity**: Measure the number of point-to-point connections versus API gateways, enterprise service buses (ESBs) or event-driven models.
*   **Principle violations**: Track how many systems lack defined owners, documented interfaces or compliance with enterprise standards.
*   **Latency chains**: Calculate end-to-end data flow time across multiple hops. If data must pass through six legacy systems before reaching an AI model, architecture debt is the bottleneck.
*   **Configuration management database (CMDB)****completeness**: Use [ServiceNow](https://www.servicenow.com/products/observability.html?utm_content=inline+mention) or a similar tool to measure the percentage of applications with filled ownership, life cycle and dependency fields.

These metrics help shift architecture debt from abstract concept to quantifiable problem.

## **Real-World Cases**

### AI adoption blocked by data silos

A company builds advanced machine learning (ML) models to forecast demand. The data scientists are skilled, the models promising. But data resides in five separate legacy systems with no unified schema. Integration projects drag on for months. The result: The AI program stalls, not because of poor algorithms, but because of architecture debt in data pipelines.

### Cloud migration and the immovable legacy

During a cloud migration, 30% of applications can’t move. They depend on outdated middleware, proprietary protocols or undocumented dependencies. The migration slows, and costs skyrocket. The issue is architecture debt in integration and platform dependencies, not technical debt in the code.

### Resilience gaps in infrastructure

An enterprise invests heavily in monitoring and incident response. Still, outages persist. The real culprit: an outdated network architecture designed for 2005 traffic patterns, not modern workloads. This is architecture debt in infrastructure design, invisible to dashboards focused only on uptime.

## **The Consequences of Ignoring Architecture Debt**

*   **Financial waste:**Garner and McKinsey studies show that up to 40% of digital transformation budgets are consumed by untangling hidden architectural problems. Because these costs rarely appear in business cases, programs that start with a $50 million budget can balloon to $70 million to $80 million once hidden dependencies surface.
*   **Program delays:**Architectural weaknesses extend timelines dramatically. A 12-month program often [drifts into 24 to 36 months](https://www.bcg.com/publications/2020/how-to-successfully-accelerate-digital-transformation#:~:text=Unfortunately%2C%20legacy%20technology%20complexity%20in,and%20new%20ways%20of%20working.) once hidden silos or outdated middleware emerge, and many deliver only a fraction of their intended value because resources are consumed by firefighting. For specialists, unresolved architecture debt is the single biggest threat to predictable delivery — more damaging than resourcing gaps or shifting requirements.
*   **Technological stagnation:**Architecture debt locks companies into the past. AI, automation and cloud adoption initiatives don’t fail because teams lack skill. They fail because underlying systems are fragmented, unscalable or incompatible. In fact, 70% to 80% of AI projects [fail to scale](https://mlq.ai/media/quarterly_decks/v0.1_State_of_AI_in_Business_2025_Report.pdf)beyond pilot. Without a unified data platform, AI models never leave the lab. Without rationalized applications, automation pilots don’t scale. Without decoupled integration, cloud migrations stall. The result: Organizations spend years talking about innovation while still running critical processes on legacy mainframes or fragile middleware.
*   **Increased risk exposure:**Old integrations and outdated platforms are not just inefficient — they are dangerous. Legacy systems were a contributing factor in [over 60% of major cyber incidents](https://www.enisa.europa.eu/publications/enisa-threat-landscape-2023). Architecture debt creates hidden single points of failure, undocumented dependencies and weak security perimeters. A minor outage in one system can cascade into a businesswide incident. Similarly, fragmented landscapes increase the attack surface for cyber threats, while lack of [resilience planning undermines business continuity](https://thenewstack.io/regional-disaster-recovery-is-vital-to-your-business-continuity-plan/). For highly regulated industries, this also translates into compliance risk: Auditors increasingly expect evidence that architectural controls are in place, not just operational ones.
*   **Erosion of trust _(new, expanded consequence):_**Perhaps the most subtle consequence is the erosion of trust between IT and the business. When every initiative runs over budget, misses deadlines or delivers less than promised, stakeholders lose faith in IT’s ability to execute. This reputational damage is difficult to repair and often leads to shadow IT — business units bypassing enterprise processes altogether. Ironically, this only accelerates the accumulation of new architecture debt.

[![Image 10](https://cdn.thenewstack.io/media/2025/10/d1822104-image2.png) Zoom](https://cdn.thenewstack.io/media/2025/10/d1822104-image2.png)

## **What Can Be Done: 5 Steps**

1.   **Officially define architecture debt.**Organizations must recognize architecture debt as a category distinct from technical debt. This requires clear definitions and communication to both technical and business leaders.

1.   **Build metrics and dashboards.**Track the following:

*   The percentage of systems without owners.
*   Point-to-point integrations.
*   CMDB completeness and accuracy.
*   The percentage of platforms aligned with architectural principles.

1.   **Practice architecture observability.**Just as site reliability engineers monitor service reliability, architects must monitor the structural health of the IT landscape: scalability, modularity, principle adherence.

1.   **Run architecture reviews.**Beyond code reviews, organizations should hold systematic architecture reviews for projects and domains.

1.   **Manage debt as a portfolio.**Not all debt needs immediate repayment. Like managing a financial portfolio, organizations should prioritize by business impact — addressing the costliest blockers first while consciously tolerating manageable inefficiencies.

## **Expanded Specialist Insights**

*   **Integration patterns matter.**The choice of integration architecture is often the difference between manageable complexity and long-term paralysis. Point-to-point integrations may work in the short term, but they scale poorly. Every new system exponentially increases dependencies. By contrast, API-first strategies and event-driven architectures decouple services, reduce [systemic coupling and improve resilience](https://thenewstack.io/develop-a-daily-reporting-system-for-chaos-mesh-to-improve-system-resilience/). For specialists, this isn’t just a design preference, it’s a debt-management strategy. Shifting from legacy ESB spaghetti to asynchronous event hubs or API gateways can lower failure domains, speed up onboarding of new services and cut integration costs by double digits.
*   **Governance is architecture in action.**Architecture isn’t just diagrams; it’s the operational discipline of enforcing standards. Without governance boards, review gates and principal compliance checks, architecture debt grows faster than it can be repaid. Effective governance creates a feedback loop: Each project is reviewed not just for delivery but for alignment with long-term enterprise principles. Specialists know that without governance, every “local optimization” becomes tomorrow’s systemic problem. For example, allowing teams to adopt overlapping SaaS tools without architectural oversight results in fragmented landscapes that later block consolidation and automation.
*   **Link debt to business KPIs.**Architecture debt becomes meaningful to executives only when it connects to business outcomes. Instead of abstract warnings, architects should show how debt directly slows time to market, increases operating cost per transaction or reduces system resilience during incidents. For example, duplicating finance platforms may not look critical until leaders see the effect: increased reconciliation time, higher audit risks and slower financial close — a challenge reported by 42% of CFOs in [Deloitte’s 2023 Finance Transformation Survey](https://www.deloitte.com/content/dam/assets-zone3/us/en/docs/industries/financial-services/2024/us-4q23cfo-signals-full-report.pdf). By translating architectural debt into the same KPIs tracked at the board level, specialists ensure visibility and funding for remediation.

[![Image 11](https://cdn.thenewstack.io/media/2025/10/8e92b741-image3.png) Zoom](https://cdn.thenewstack.io/media/2025/10/8e92b741-image3.png)

*   **Architecture debt and AI.**The rise of AI amplifies the risks of architecture debt. AI models thrive on clean, accessible and governed data, yet architecture debt often means data silos, inconsistent schemas and poor lineage tracking. Even world-class models will fail to scale if pipelines are fragmented or unobservable. For specialists, this means architecture is no longer just an IT foundation, it is a direct enabler of AI success. A single broken data lineage can undermine model explainability, making regulatory compliance impossible. Conversely, organizations that actively reduce architecture debt in their data ecosystems gain a competitive edge: Their AI initiatives reach production faster and deliver measurable business outcomes.
*   **Think of observability beyond code.**Most observability practices today focus on applications and infrastructure — uptime, latency, error rates. But architecture debt requires a new dimension of observability: structural monitoring. This means tracking system dependencies, integration bottlenecks and principal compliance in near-real time. For example, dashboards that show the percentage of undocumented APIs or latency across data pipelines allow architects to detect architecture debt before it cripples delivery. Just as site reliability engineers measure reliability, architects must measure structural health.
*   **Adopt portfolio thinking for debt remediation.**Not all debt can or should be repaid immediately. Treating debt as a portfolio creates discipline: Some items are high-interest and must be resolved quickly (such as undocumented critical integrations), while others can be tolerated if managed (two overlapping SaaS tools in low-risk domains). Using risk-adjusted prioritization allows architects to align remediation with business value, rather than chasing every inefficiency. This approach also helps secure executive funding by linking remediation plans to measurable return on investment.

## **Conclusion**

Technical debt is visible. Everyone can point to buggy code, missing tests or a legacy function that needs rewriting. Architecture debt is hidden, and that makes it far more dangerous. It accumulates quietly in duplicated platforms, fragile integrations and outdated governance models. And while technical debt slows delivery, architecture debt stalls entire transformations.

Looking ahead, organizations that fail to address architecture debt will struggle to adopt AI at scale, modernize for cloud or meet rising cybersecurity and compliance demands. The winners will be those that treat architecture debt as a board-level risk and invest in continuous architecture observability, governance and remediation.

For specialists, the message is clear: Stop treating “tech debt” as a catch-all phrase. Build the practices, metrics and governance to make architecture debt visible and actionable.

In the era of AI and data-driven enterprises, reducing architecture debt will no longer be a technical choice. It will be a strategic differentiator that separates the companies that can transform from those that will fall behind.

[YOUTUBE.COM/THENEWSTACK Tech moves fast, don't miss an episode. Subscribe to our YouTube channel to stream all our podcasts, interviews, demos, and more. SUBSCRIBE](https://youtube.com/thenewstack?sub_confirmation=1)

[![Image 12](https://thenewstack.io/wp-content/uploads/2025/10/55f567cf-cropped-c429ee5b-nadzeya-stalbouskaya-600x600.jpeg) Nadzeya Stalbouskaya is a technology architect, prolific author and international conference speaker. In numerous global publications, she is an emerging voice shaping the future of enterprise architecture and digital transformation. Nadzeya is an active member of leading industry organizations, serving... Read more from Nadzeya Stalbouskaya](https://thenewstack.io/author/nadzeya-stalbouskaya/)

 SHARE THIS STORY 

[](https://twitter.com/intent/tweet?url=https%3A%2F%2Fthenewstack.io%2Ftechnical-debt-vs-architecture-debt-dont-confuse-them%2F&text=Technical+Debt+vs.+Architecture+Debt%3A+Don%E2%80%99t+Confuse+Them:%20&via=thenewstack&related=thenewstack)[](https://news.ycombinator.com/submitlink?t=Technical%20Debt%20vs.%20Architecture%20Debt:%20Don%E2%80%99t%20Confuse%20Them&u=https%3A%2F%2Fthenewstack.io%2Ftechnical-debt-vs-architecture-debt-dont-confuse-them%2F)[](https://www.linkedin.com/sharing/share-offsite/?url=https%3A%2F%2Fthenewstack.io%2Ftechnical-debt-vs-architecture-debt-dont-confuse-them%2F)[](https://reddit.com/submit?url=https%3A%2F%2Fthenewstack.io%2Ftechnical-debt-vs-architecture-debt-dont-confuse-them%2F&title=Technical+Debt+vs.+Architecture+Debt%3A+Don%E2%80%99t+Confuse+Them)[](https://www.facebook.com/sharer/sharer.php?u=https://thenewstack.io/technical-debt-vs-architecture-debt-dont-confuse-them/)

 TRENDING STORIES 

1.   [Groundcover eyes visibility gap in agentic AI monitoring by targeting multi-step workflows](https://thenewstack.io/groundcover-ai-observability-agents/)
2.   [5 steps to build great service architecture and operational resilience](https://thenewstack.io/build-resilient-service-architecture/)
3.   [Andrej Karpathy's 630-line Python script ran 50 experiments overnight without any human input](https://thenewstack.io/karpathy-autonomous-experiment-loop/)
4.   [Durable Execution: Build reliable software in an unreliable world](https://thenewstack.io/temporal-durable-execution-platform/)
5.   [With Claude Managed Agents, Anthropic wants to run your AI agents for you](https://thenewstack.io/with-claude-managed-agents-anthropic-wants-to-run-your-ai-agents-for-you/)

TNS owner Insight Partners is an investor in: Real.

 SHARE THIS STORY 

[](https://twitter.com/intent/tweet?url=https%3A%2F%2Fthenewstack.io%2Ftechnical-debt-vs-architecture-debt-dont-confuse-them%2F&text=Technical+Debt+vs.+Architecture+Debt%3A+Don%E2%80%99t+Confuse+Them:%20&via=thenewstack&related=thenewstack)[](https://news.ycombinator.com/submitlink?t=Technical%20Debt%20vs.%20Architecture%20Debt:%20Don%E2%80%99t%20Confuse%20Them&u=https%3A%2F%2Fthenewstack.io%2Ftechnical-debt-vs-architecture-debt-dont-confuse-them%2F)[](https://www.linkedin.com/sharing/share-offsite/?url=https%3A%2F%2Fthenewstack.io%2Ftechnical-debt-vs-architecture-debt-dont-confuse-them%2F)[](https://reddit.com/submit?url=https%3A%2F%2Fthenewstack.io%2Ftechnical-debt-vs-architecture-debt-dont-confuse-them%2F&title=Technical+Debt+vs.+Architecture+Debt%3A+Don%E2%80%99t+Confuse+Them)[](https://www.facebook.com/sharer/sharer.php?u=https://thenewstack.io/technical-debt-vs-architecture-debt-dont-confuse-them/)

 TRENDING STORIES 

1.   [Groundcover eyes visibility gap in agentic AI monitoring by targeting multi-step workflows](https://thenewstack.io/groundcover-ai-observability-agents/)
2.   [5 steps to build great service architecture and operational resilience](https://thenewstack.io/build-resilient-service-architecture/)
3.   [Andrej Karpathy's 630-line Python script ran 50 experiments overnight without any human input](https://thenewstack.io/karpathy-autonomous-experiment-loop/)
4.   [Durable Execution: Build reliable software in an unreliable world](https://thenewstack.io/temporal-durable-execution-platform/)
5.   [With Claude Managed Agents, Anthropic wants to run your AI agents for you](https://thenewstack.io/with-claude-managed-agents-anthropic-wants-to-run-your-ai-agents-for-you/)

 Insights From Our Sponsors 

[![Image 13](https://cdn.thenewstack.io/media/2024/02/97752c5c-chainguard_logo.svg)](https://www.chainguard.dev/)

[This Shit is Hard: How Chainguard is sandboxing Athena 29 July 2026](https://www.chainguard.dev/unchained/this-shit-is-hard-how-chainguard-is-sandboxing-athena?utm_source=the+new+stack&utm_medium=referral&utm_campaign=tns+platform&utm_content=sponsor+module)[Why zero CVEs matters in mobile airgapped deployments 28 July 2026](https://www.chainguard.dev/unchained/why-zero-cves-matters-in-mobile-airgapped-deployments?utm_source=the+new+stack&utm_medium=referral&utm_campaign=tns+platform&utm_content=sponsor+module)[Mitigating WordPress attacks with containers 27 July 2026](https://www.chainguard.dev/unchained/mitigating-wordpress-attacks-with-containers?utm_source=the+new+stack&utm_medium=referral&utm_campaign=tns+platform&utm_content=sponsor+module)

[![Image 14](https://cdn.thenewstack.io/media/2025/04/867e86f2-yugabyte_logo.svg)](https://www.yugabyte.com/)

[“Where Were We?” Watch Meko Give AI Agents a Shared Context 16 July 2026](https://www.yugabyte.com/blog/watch-meko-give-ai-agents-a-shared-context/?utm_source=the+new+stack&utm_medium=referral&utm_campaign=tns+platform&utm_content=sponsor+module)[Flink CDC for YugabyteDB 9 July 2026](https://www.yugabyte.com/blog/flink-cdc-for-yugabytedb/?utm_source=the+new+stack&utm_medium=referral&utm_campaign=tns+platform&utm_content=sponsor+module)[Meko is Open for Self Sign-Up: Here’s How to Get Started! 6 July 2026](https://www.yugabyte.com/blog/meko-self-sign-up-get-started/?utm_source=the+new+stack&utm_medium=referral&utm_campaign=tns+platform&utm_content=sponsor+module)

[![Image 15](https://cdn.thenewstack.io/media/2022/09/53694172-lightmode_edb_postgres_ai-1.svg)](https://www.enterprisedb.com/products/edb-postgres-ai-for-cloudnativepg)

[Beyond the DBaaS Trap: Claiming Operational Independence for PostgreSQL 26 February 2026](https://enterprisedb.com/blog/beyond-dbaas-trap-claiming-operational-independence-postgresql?utm_source=the+new+stack&utm_medium=referral&utm_campaign=tns+platform&utm_content=sponsor+module)[Why the Future of Postgres Extensions in Kubernetes is Immutable and Flexible 18 March 2025](https://enterprisedb.com/blog/why-future-postgres-extensions-kubernetes-immutable-and-flexible?utm_source=the+new+stack&utm_medium=referral&utm_campaign=tns+platform&utm_content=sponsor+module)[Cloud Neutral Postgres Databases Made Simple | EDB 19 December 2024](https://enterprisedb.com/blog/cloud-neutral-postgres-databases-kubernetes-and-cloudnativepg?utm_source=the+new+stack&utm_medium=referral&utm_campaign=tns+platform&utm_content=sponsor+module)

TNS DAILY NEWSLETTER Receive a free roundup of the most recent TNS articles in your inbox each day. 

 SUBSCRIBE 

 The New Stack does not sell your information or share it with unaffiliated third parties. By continuing, you agree to our [Terms of Use](https://thenewstack.io/terms-of-use/) and [Privacy Policy](https://thenewstack.io/privacy-policy/). 

 ARCHITECTURE 

[Cloud Native Ecosystem](https://thenewstack.io/cloud-native/)[Containers](https://thenewstack.io/containers/)[Databases](https://thenewstack.io/databases/)[Edge Computing](https://thenewstack.io/edge-computing/)[Infrastructure as Code](https://thenewstack.io/infrastructure-as-code/)[Linux](https://thenewstack.io/linux/)[Microservices](https://thenewstack.io/microservices/)[Open Source](https://thenewstack.io/open-source/)[Networking](https://thenewstack.io/networking/)[Storage](https://thenewstack.io/storage/)

 ENGINEERING 

[AI](https://thenewstack.io/ai/)[AI Engineering](https://thenewstack.io/ai-engineering/)[API Management](https://thenewstack.io/api-management/)[Backend development](https://thenewstack.io/backend-development/)[Data](https://thenewstack.io/data/)[Frontend Development](https://thenewstack.io/frontend-development/)[Large Language Models](https://thenewstack.io/llm/)[Security](https://thenewstack.io/security/)[Software Development](https://thenewstack.io/software-development/)[WebAssembly](https://thenewstack.io/webassembly/)

 OPERATIONS 

[AI Operations](https://thenewstack.io/ai-operations/)[CI/CD](https://thenewstack.io/ci-cd/)[Cloud Services](https://thenewstack.io/cloud-services/)[DevOps](https://thenewstack.io/devops/)[Kubernetes](https://thenewstack.io/kubernetes/)[Observability](https://thenewstack.io/observability/)[Operations](https://thenewstack.io/operations/)[Platform Engineering](https://thenewstack.io/platform-engineering/)

 CHANNELS 

[Podcasts](https://thenewstack.io/podcasts/)[Ebooks](https://thenewstack.io/ebooks/)[Events](https://thenewstack.io/events/)[Webinars](https://thenewstack.io/webinars/)[Newsletter](https://thenewstack.io/newsletter/)[TNS RSS Feeds](https://thenewstack.io/rss-feeds/)

 THE NEW STACK 

[About / Contact](https://thenewstack.io/about-and-contact-info/)[Sponsors](https://thenewstack.io/sponsors/)[Advertise With Us](https://thenewstack.io/sponsorship/)[Contributions](https://thenewstack.io/contributions/)

[roadmap.sh Community created roadmaps, articles, resources and journeys for developers to help you choose your path and grow in your career.](https://roadmap.sh/?utm_source=The+New+Stack&utm_medium=Referral&utm_campaign=Footer)[Frontend Developer Roadmap](https://roadmap.sh/frontend?utm_source=The+New+Stack&utm_medium=Referral&utm_campaign=Footer)[Backend Developer Roadmap](https://roadmap.sh/backend?utm_source=The+New+Stack&utm_medium=Referral&utm_campaign=Footer)[Devops Roadmap](https://roadmap.sh/devops?utm_source=The+New+Stack&utm_medium=Referral&utm_campaign=Footer)

 © The New Stack 2026 

[Disclosures](https://thenewstack.io/disclosure-guidelines/)[Terms of Use](https://thenewstack.io/terms-of-use/)[Advertising Terms & Conditions](https://thenewstack.io/advertising-terms-conditions/)[Privacy Policy](https://thenewstack.io/privacy-policy/)[Cookie Policy](https://thenewstack.io/cookie-policy/)

 FOLLOW TNS 

[](https://hachyderm.io/@TheNewStack)[](https://bsky.app/profile/thenewstack.io)[](https://www.threads.net/@thenewstack)[](https://www.linkedin.com/company/the-new-stack)[](https://twitter.com/thenewstack)[](https://www.facebook.com/thenewstack/)[](https://open.spotify.com/show/2nj1mpDb9jxHxi9vjZvDdk)[](https://www.youtube.com/c/thenewstack?sub_confirmation=1)

![Image 18](https://bat.bing.com/action/0?ti=343097026&Ver=2&mid=b3564703-9af3-4436-899d-d00df4ec5943&bo=1&sid=2a6151208bf811f1b87055fab73eb1b6&vid=2a614d408bf811f1897ec937ce2dc422&vids=1&msclkid=N&pi=918639831&lg=en-US&sw=1280&sh=1280&sc=24&tl=Technical%20Debt%20vs.%20Architecture%20Debt%3A%20Don%E2%80%99t%20Confuse%20Them%20-%20The%20New%20Stack&p=https%3A%2F%2Fthenewstack.io%2Ftechnical-debt-vs-architecture-debt-dont-confuse-them%2F&r=&lt=857&evt=pageLoad&sv=2&cdb=AQcT&rn=49107)