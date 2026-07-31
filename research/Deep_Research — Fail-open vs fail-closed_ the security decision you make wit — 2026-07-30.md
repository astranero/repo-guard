---
title: "Fail-open vs fail-closed: the security decision you make without realizing it"
type: source
created: "2026-07-30T15:19:27.087747"
source: "https://dev.to/khuepm/fail-open-vs-fail-closed-the-security-decision-you-make-without-realizing-it-15kl"
word_count: 1337
tags: [research-source, web]
anchor_id: "d4cb91115"
---
[Skip to content](https://dev.to/khuepm/fail-open-vs-fail-closed-the-security-decision-you-make-without-realizing-it-15kl#main-content)

[![Image 1: DEV Community](https://media2.dev.to/dynamic/image/quality=100/https://dev-to-uploads.s3.amazonaws.com/uploads/logos/resized_logo_UQww2soKuUsjaOGNB38o.png)](https://dev.to/)

[Powered by Algolia](https://www.algolia.com/developers/?utm_source=devto&utm_medium=referral)

[Log in](https://dev.to/enter?signup_subforem=1)[Create account](https://dev.to/enter?signup_subforem=1&state=new-user)

## DEV Community

![Image 2](https://assets.dev.to/assets/heart-plus-active-9ea3b22f2bc311281db911d416166c5f430636e76b15cd5df6b3b841d830eefa.svg)1 Add reaction 

![Image 3](https://assets.dev.to/assets/sparkle-heart-5f9bee3767e18deb1bb725290cb151c25234768a0e9a2bd39370c382d02920cf.svg)1 Like ![Image 4](https://assets.dev.to/assets/multi-unicorn-b44d6f8c23cdd00964192bedc38af3e82463978aa611b4365bd33a0f1f4f3e97.svg)0 Unicorn ![Image 5](https://assets.dev.to/assets/exploding-head-daceb38d627e6ae9b730f36a1e390fca556a4289d5a41abb2c35068ad3e2c4b5.svg)0 Exploding Head ![Image 6](https://assets.dev.to/assets/raised-hands-74b2099fd66a39f2d7eed9305ee0f4553df0eb7b4f11b01b6b1b499973048fe5.svg)0 Raised Hands ![Image 7](https://assets.dev.to/assets/fire-f60e7a582391810302117f987b22a8ef04a2fe0df7e3258a5f49332df1cec71e.svg)0 Fire 

0 Jump to Comments 0 Save  Boost 

Copy link

Copied to Clipboard

[Share to X](https://twitter.com/intent/tweet?text=%22Fail-open%20vs%20fail-closed%3A%20the%20security%20decision%20you%20make%20without%20realizing%20it%22%20by%20%40khuephamminh%20%23DEVCommunity%20https%3A%2F%2Fdev.to%2Fkhuepm%2Ffail-open-vs-fail-closed-the-security-decision-you-make-without-realizing-it-15kl)[Share to LinkedIn](https://www.linkedin.com/shareArticle?mini=true&url=https%3A%2F%2Fdev.to%2Fkhuepm%2Ffail-open-vs-fail-closed-the-security-decision-you-make-without-realizing-it-15kl&title=Fail-open%20vs%20fail-closed%3A%20the%20security%20decision%20you%20make%20without%20realizing%20it&summary=If%20you%20build%20software%20long%20enough%2C%20you%20eventually%20ship%20a%20bug%20that%20isn%27t%20a%20typo%20or%20a%20logic%20error%20%E2%80%94...&source=DEV%20Community)[Share to Facebook](https://www.facebook.com/sharer.php?u=https%3A%2F%2Fdev.to%2Fkhuepm%2Ffail-open-vs-fail-closed-the-security-decision-you-make-without-realizing-it-15kl)[Share to Mastodon](https://s2f.kytta.dev/?text=https%3A%2F%2Fdev.to%2Fkhuepm%2Ffail-open-vs-fail-closed-the-security-decision-you-make-without-realizing-it-15kl)

[Share Post via...](https://dev.to/khuepm/fail-open-vs-fail-closed-the-security-decision-you-make-without-realizing-it-15kl#)[Report Abuse](https://dev.to/report-abuse)

[![Image 8: Cover image for Fail-open vs fail-closed: the security decision you make without realizing it](https://media2.dev.to/dynamic/image/width=1000,height=420,fit=cover,gravity=auto,format=auto/https%3A%2F%2Fdev-to-uploads.s3.us-east-2.amazonaws.com%2Fuploads%2Farticles%2F9rvge77hxr3s2rwbicgu.png)](https://media2.dev.to/dynamic/image/width=1000,height=420,fit=cover,gravity=auto,format=auto/https%3A%2F%2Fdev-to-uploads.s3.us-east-2.amazonaws.com%2Fuploads%2Farticles%2F9rvge77hxr3s2rwbicgu.png)

[![Image 9: Khue Pham](https://media2.dev.to/dynamic/image/width=50,height=50,fit=cover,gravity=auto,format=auto/https%3A%2F%2Fdev-to-uploads.s3.us-east-2.amazonaws.com%2Fuploads%2Fuser%2Fprofile_image%2F1078012%2Fab02a1a2-8dd0-4df8-851f-2e23df1c8c38.jpeg)](https://dev.to/khuepm)

[Khue Pham](https://dev.to/khuepm)[![Image 10: Subscriber](https://assets.dev.to/assets/subscription-icon-805dfa7ac7dd660f07ed8d654877270825b07a92a03841aa99a1093bd00431b2.png)](https://dev.to/++)
Posted on Jul 3

![Image 11](https://assets.dev.to/assets/sparkle-heart-5f9bee3767e18deb1bb725290cb151c25234768a0e9a2bd39370c382d02920cf.svg)1![Image 12](https://assets.dev.to/assets/multi-unicorn-b44d6f8c23cdd00964192bedc38af3e82463978aa611b4365bd33a0f1f4f3e97.svg)![Image 13](https://assets.dev.to/assets/exploding-head-daceb38d627e6ae9b730f36a1e390fca556a4289d5a41abb2c35068ad3e2c4b5.svg)![Image 14](https://assets.dev.to/assets/raised-hands-74b2099fd66a39f2d7eed9305ee0f4553df0eb7b4f11b01b6b1b499973048fe5.svg)![Image 15](https://assets.dev.to/assets/fire-f60e7a582391810302117f987b22a8ef04a2fe0df7e3258a5f49332df1cec71e.svg)

# Fail-open vs fail-closed: the security decision you make without realizing it

[#lumibase](https://dev.to/t/lumibase)[#headlesscms](https://dev.to/t/headlesscms)[#ai](https://dev.to/t/ai)

If you build software long enough, you eventually ship a bug that isn't a typo or a logic error — it's a _default_. Specifically, it's the answer to a question nobody asked out loud: "What happens when this check fails?"

That question has a name in security engineering: **fail-open vs fail-closed**.

## [](https://dev.to/khuepm/fail-open-vs-fail-closed-the-security-decision-you-make-without-realizing-it-15kl#the-door-analogy) The door analogy

Picture a badge-controlled office door. Normally you need a card to get in. Then the power dies and the lock controller crashes. In that instant the door has to "decide": swing open so people can move freely, or stay locked so no one gets through. Swinging open is **fail-open**. Staying locked is **fail-closed**.

Neither is universally correct. A fire exit is designed to fail-open — in an emergency, human life beats access control. A bank vault is the opposite: it fails closed, because a vault that pops open when the system glitches defeats its entire purpose.

## [](https://dev.to/khuepm/fail-open-vs-fail-closed-the-security-decision-you-make-without-realizing-it-15kl#the-same-choice-in-code) The same choice in code

Say your auth service goes down mid-request. What does your app do?

```
// Fail-open: keep serving, but the door is wide open
async function authorize(req: Request): Promise<boolean> {
  try {
    return await authService.check(req.token);
  } catch (err) {
    logger.warn("auth check failed, allowing request", err);
    return true; // an attacker's dream
  }
}
```

```
// Fail-closed: deny by default when anything is uncertain
async function authorize(req: Request): Promise<boolean> {
  try {
    return await authService.check(req.token);
  } catch (err) {
    logger.error("auth check failed, denying request", err);
    return false; // safe, even if annoying
  }
}
```

Fail-open keeps the site alive at the cost of letting everyone in. Fail-closed keeps attackers out at the cost of locking real users out too. This is the classic trade-off between **availability** and **security**, and the whole point is that you have to pick a side _on purpose_ — not leave it to a stray `catch` block.

## [](https://dev.to/khuepm/fail-open-vs-fail-closed-the-security-decision-you-make-without-realizing-it-15kl#a-rule-of-thumb) A rule of thumb

The more sensitive the thing, the more it should fail-closed. Payment gateways, authentication layers, data-access checks — when these break, the default must be "deny", because a single fail-open here can cost you the whole system.

The inverse is also true. Auxiliary concerns — logging, notifications, analytics — should usually fail-open. If your metrics pipeline goes down, blocking the entire app over it is the actual bug.

## [](https://dev.to/khuepm/fail-open-vs-fail-closed-the-security-decision-you-make-without-realizing-it-15kl#why-this-matters-for-an-ainative-cms) Why this matters for an AI-native CMS

At [LumiBase](https://lumibase.dev/), the Content OS I'm building in public, this decision shows up everywhere — and it gets sharper once **AI agents** operate content on your behalf.

An agent that wants to publish or delete content touches a `schema:write`-class capability. If the approval service or policy check is unavailable, the agent must fail-closed: no write happens, the action lands in an approval queue, and a human keeps the veto. Failing open here would mean an autonomous agent shipping changes to production content while your guardrails are offline — exactly the nightmare scenario a headless CMS should never allow.

Meanwhile, the parts that only observe — provenance logging, reconciliation telemetry, usage stats — fail-open. A hiccup in the audit stream should never stop a legitimate content operation.

## [](https://dev.to/khuepm/fail-open-vs-fail-closed-the-security-decision-you-make-without-realizing-it-15kl#the-takeaway) The takeaway

Fail-open vs fail-closed isn't about which one is "better". It's about whether you chose at all. The scariest vulnerabilities are rarely dramatic — they're the quiet spots where a developer never asked "what happens when this breaks?", and the system silently failed open while everyone assumed it was safe.

Ask the question early. Make the default explicit. Your future incident report will thank you.

[![Image 16: profile](https://media2.dev.to/dynamic/image/width=64,height=64,fit=cover,gravity=auto,format=auto/https%3A%2F%2Fdev-to-uploads.s3.us-east-2.amazonaws.com%2Fuploads%2Forganization%2Fprofile_image%2F3774%2F99e0624e-6fb6-4460-819d-3a0d967519cb.webp) Sentry](https://dev.to/sentry)Promoted

*   [What's a billboard?](https://dev.to/billboards)
*   [Manage preferences](https://dev.to/settings/customization#sponsors)

* * *

*   [Report billboard](https://dev.to/report-abuse?billboard=240687)

[![Image 17: Sentry blog image](https://media2.dev.to/dynamic/image/width=775%2Cheight=%2Cfit=scale-down%2Cgravity=auto%2Cformat=auto/https%3A%2F%2Fmedia.ffycdn.net%2Fus%2Fsentry%2F9Qd6AKtPZM8h6uVb7vnA.jpg%3Fwidth%3D%7Bwidth%7D%26mod%3Dv1%2Fmax%3D1430)](https://blog.sentry.io/introducing-mcp-server-monitoring/?utm_source=devto&utm_medium=paid-community&utm_campaign=ai-fy26q3-mcp&utm_content=static-ad-mcp-server-monitoring-blog-learnmore&bb=240687)

## [](https://dev.to/khuepm/fail-open-vs-fail-closed-the-security-decision-you-make-without-realizing-it-15kl#build-ship-see-it-all-mcp-monitoring-with-sentry)[Build, Ship, See It All: MCP Monitoring with Sentry](https://blog.sentry.io/introducing-mcp-server-monitoring/?utm_source=devto&utm_medium=paid-community&utm_campaign=ai-fy26q3-mcp&utm_content=static-ad-mcp-server-monitoring-blog-learnmore&bb=240687)

Built an MCP server? Now see everything it does. Sentry’s MCP Server Monitoring tracks every client, tool, and request so you can fix issues fast and build with confidence.

[Read more](https://blog.sentry.io/introducing-mcp-server-monitoring/?utm_source=devto&utm_medium=paid-community&utm_campaign=ai-fy26q3-mcp&utm_content=static-ad-mcp-server-monitoring-blog-learnmore&bb=240687)

 Read More 

## Top comments (0)

Subscribe

![Image 18: pic](https://media2.dev.to/dynamic/image/width=256,height=,fit=scale-down,gravity=auto,format=auto/https%3A%2F%2Fdev-to-uploads.s3.amazonaws.com%2Fuploads%2Farticles%2F8j7kvp660rqzt99zui8e.png)

Personal Trusted User[Create template](https://dev.to/settings/response-templates)
Templates let you quickly answer FAQs or store snippets for re-use.

Submit Preview[Dismiss](https://dev.to/404.html)

[Code of Conduct](https://dev.to/code-of-conduct)•[Report abuse](https://dev.to/report-abuse)

Are you sure you want to hide this comment? It will become hidden in your post, but will still be visible via the comment's [permalink](https://dev.to/khuepm/fail-open-vs-fail-closed-the-security-decision-you-make-without-realizing-it-15kl#).

- [x] 
Hide child comments as well

 
Confirm

For further actions, you may consider blocking this person and/or [reporting abuse](https://dev.to/report-abuse)

[![Image 19: profile](https://media2.dev.to/dynamic/image/width=64,height=64,fit=cover,gravity=auto,format=auto/https%3A%2F%2Fdev-to-uploads.s3.us-east-2.amazonaws.com%2Fuploads%2Forganization%2Fprofile_image%2F1%2Fd908a186-5651-4a5a-9f76-15200bc6801f.jpg) The DEV Team](https://dev.to/devteam)Promoted

*   [What's a billboard?](https://dev.to/billboards)
*   [Manage preferences](https://dev.to/settings/customization#sponsors)

* * *

*   [Report billboard](https://dev.to/report-abuse?billboard=263439)

[![Image 20: Google article image](https://media2.dev.to/dynamic/image/width=775%2Cheight=%2Cfit=scale-down%2Cgravity=auto%2Cformat=auto/https%3A%2F%2Fdev-to-uploads.s3.amazonaws.com%2Fuploads%2Farticles%2Fi6mj0yymgm9gmhlz7l4y.png)](https://dev.to/googleai/architect-a-personalized-multi-agent-system-with-long-term-memory-3o15?bb=263439)

## [](https://dev.to/khuepm/fail-open-vs-fail-closed-the-security-decision-you-make-without-realizing-it-15kl#architect-a-personalized-multiagent-system-with-longterm-memory)[Architect A Personalized Multi-Agent System with Long-Term Memory](https://dev.to/googleai/architect-a-personalized-multi-agent-system-with-long-term-memory-3o15?bb=263439)

In support of our mission to accelerate the developer journey on Google Cloud, we built Dev Signal — a multi-agent system designed to transform raw community signals into reliable technical guidance by automating the path from discovery to expert creation.

[Read more →](https://dev.to/googleai/architect-a-personalized-multi-agent-system-with-long-term-memory-3o15?bb=263439)

[![Image 21](https://media2.dev.to/dynamic/image/width=90,height=90,fit=cover,gravity=auto,format=auto/https%3A%2F%2Fdev-to-uploads.s3.us-east-2.amazonaws.com%2Fuploads%2Fuser%2Fprofile_image%2F1078012%2Fab02a1a2-8dd0-4df8-851f-2e23df1c8c38.jpeg) Khue Pham ![Image 22](https://assets.dev.to/assets/subscription-icon-805dfa7ac7dd660f07ed8d654877270825b07a92a03841aa99a1093bd00431b2.png)](https://dev.to/khuepm)

Follow

 Fullstack Developer & aspiring Indie Hacker 🌱 Obsessed with AI, Blockchain - Founder of Genuis.App 

*    Joined  May 6, 2023 

### Trending on [DEV Community](https://dev.to/)

[![Image 23: Adam - The Developer ✨ profile image](https://media2.dev.to/dynamic/image/width=90,height=90,fit=cover,gravity=auto,format=auto/https%3A%2F%2Fdev-to-uploads.s3.us-east-2.amazonaws.com%2Fuploads%2Fuser%2Fprofile_image%2F1002243%2F1dc09100-5c18-4e4d-b1c3-a8fb023506cc.png) Understanding Over Origin #ai#programming#productivity#opensource](https://dev.to/adamthedeveloper/understanding-over-origin-4685)[![Image 24: Cesar Aguirre profile image](https://media2.dev.to/dynamic/image/width=90,height=90,fit=cover,gravity=auto,format=auto/https%3A%2F%2Fdev-to-uploads.s3.us-east-2.amazonaws.com%2Fuploads%2Fuser%2Fprofile_image%2F200521%2Fdc60b2f5-3a14-41dd-b35a-e0f621f126eb.jpg) I Ran an AMA on Dev.to. Here Are My Favorite Questions #coding#beginners#career#top7](https://dev.to/canro91/i-ran-an-ama-on-devto-here-are-my-favorite-questions-56o8)[![Image 25: Dimitris Kyrkos profile image](https://media2.dev.to/dynamic/image/width=90,height=90,fit=cover,gravity=auto,format=auto/https%3A%2F%2Fdev-to-uploads.s3.us-east-2.amazonaws.com%2Fuploads%2Fuser%2Fprofile_image%2F3723233%2F0d42e922-0dff-4ae9-b8b8-f9fcc40130b6.png) "Unlimited context" is not a feature. It's technical debt with better marketing. #ai#architecture#programming#discuss](https://dev.to/cyclopt_dimitrisk/unlimited-context-is-not-a-feature-its-technical-debt-with-better-marketing-4443)

[![Image 26: profile](https://media2.dev.to/dynamic/image/width=64,height=64,fit=cover,gravity=auto,format=auto/https%3A%2F%2Fdev-to-uploads.s3.us-east-2.amazonaws.com%2Fuploads%2Forganization%2Fprofile_image%2F1%2Fd908a186-5651-4a5a-9f76-15200bc6801f.jpg) The DEV Team](https://dev.to/devteam)Promoted

*   [What's a billboard?](https://dev.to/billboards)
*   [Manage preferences](https://dev.to/settings/customization#sponsors)

* * *

*   [Report billboard](https://dev.to/report-abuse?billboard=263438)

[![Image 27: Google article image](https://media2.dev.to/dynamic/image/width=350%2Cheight=%2Cfit=scale-down%2Cgravity=auto%2Cformat=auto/https%3A%2F%2Fdev-to-uploads.s3.amazonaws.com%2Fuploads%2Farticles%2Fi6mj0yymgm9gmhlz7l4y.png)](https://dev.to/googleai/architect-a-personalized-multi-agent-system-with-long-term-memory-3o15?bb=263438)

## [](https://dev.to/khuepm/fail-open-vs-fail-closed-the-security-decision-you-make-without-realizing-it-15kl#architect-a-personalized-multiagent-system-with-longterm-memory)[Architect A Personalized Multi-Agent System with Long-Term Memory](https://dev.to/googleai/architect-a-personalized-multi-agent-system-with-long-term-memory-3o15?bb=263438)

In support of our mission to accelerate the developer journey on Google Cloud, we built Dev Signal — a multi-agent system designed to transform raw community signals into reliable technical guidance by automating the path from discovery to expert creation.

[Read more →](https://dev.to/googleai/architect-a-personalized-multi-agent-system-with-long-term-memory-3o15?bb=263438)

👋 Kindness is contagious

*   [What's a billboard?](https://dev.to/billboards)
*   [Manage preferences](https://dev.to/settings/customization#sponsors)

* * *

*   [Report billboard](https://dev.to/report-abuse?billboard=236876)

Explore this insightful piece, celebrated by the caring DEV Community. **Programmers from all walks of life** are invited to contribute and expand our shared wisdom.

A simple "thank you" can make someone’s day—leave your kudos in the comments below!

On DEV, **spreading knowledge paves the way** and fortifies our camaraderie. Found this helpful? A brief note of appreciation to the author truly matters.

## [](https://dev.to/khuepm/fail-open-vs-fail-closed-the-security-decision-you-make-without-realizing-it-15kl#-cta-httpsdevtoenterstatenewuser-)[Let’s Go!](https://dev.to/enter?state=new-user&bb=236876)

💎 DEV Diamond Sponsors

Thank you to our Diamond Sponsors for supporting the DEV Community

[![Image 28: Google AI - Official AI Model and Platform Partner](https://media2.dev.to/dynamic/image/width=880%2Cheight=%2Cfit=scale-down%2Cgravity=auto%2Cformat=auto/https%3A%2F%2Fdev-to-uploads.s3.amazonaws.com%2Fuploads%2Farticles%2Fxjlyhbdqehj3akhz166w.png)](https://aistudio.google.com/?utm_source=partner&utm_medium=partner&utm_campaign=FY25-Global-DEVpartnership-sponsorship-AIS&utm_content=-&utm_term=-&bb=146443)
Google AI is the official AI Model and Platform Partner of DEV

[![Image 29: Neon - Official Database Partner](https://media2.dev.to/dynamic/image/width=880%2Cheight=%2Cfit=scale-down%2Cgravity=auto%2Cformat=auto/https%3A%2F%2Fdev-to-uploads.s3.amazonaws.com%2Fuploads%2Farticles%2Fbnl88cil6afxzmgwrgtt.png)](https://neon.tech/?ref=devto&bb=146443)
Neon is the official database partner of DEV

[![Image 30: Algolia - Official Search Partner](https://media2.dev.to/dynamic/image/width=880%2Cheight=%2Cfit=scale-down%2Cgravity=auto%2Cformat=auto/https%3A%2F%2Fdev-to-uploads.s3.amazonaws.com%2Fuploads%2Farticles%2Fv30ephnolfvnlwgwm0yz.png)](https://www.algolia.com/developers/?utm_source=devto&utm_medium=referral&bb=146443)
Algolia is the official search partner of DEV

[DEV Community](https://dev.to/) — A space to discuss and keep up software development and manage your software career

*   [Home](https://dev.to/)
*   [DEV Challenges](https://dev.to/challenges)
*   [DEV++](https://dev.to/++)
*   [Videos](https://dev.to/videos)
*   [DEV Education Tracks](https://dev.to/deved)
*   [DEV Help](https://dev.to/help)
*   [Advertise on DEV](https://dev.to/advertise)
*   [Organization Accounts](https://dev.to/organizations)
*   [DEV Showcase](https://dev.to/showcase)
*   [About](https://dev.to/about)
*   [Contact](https://dev.to/contact)
*   [Free Postgres Database](https://dev.to/free-postgres-database-tier)
*   [DEV Shop](https://shop.forem.com/)
*   [MLH](https://mlh.io/)

*   [Code of Conduct](https://dev.to/code-of-conduct)
*   [Privacy Policy](https://dev.to/privacy)
*   [Terms of Use](https://dev.to/terms)

Built on [Forem](https://www.forem.com/) — the [open source](https://dev.to/t/opensource) software that powers [DEV](https://dev.to/) and other inclusive communities.

Made with love and [Ruby on Rails](https://dev.to/t/rails). DEV Community © 2016 - 2026.

![Image 31: DEV Community](https://media2.dev.to/dynamic/image/width=190,height=,fit=scale-down,gravity=auto,format=auto/https%3A%2F%2Fdev-to-uploads.s3.amazonaws.com%2Fuploads%2Farticles%2F8j7kvp660rqzt99zui8e.png)

We're a place where coders share, stay up-to-date and grow their careers.

[Log in](https://dev.to/enter?signup_subforem=1)[Create account](https://dev.to/enter?signup_subforem=1&state=new-user)

![Image 32](https://assets.dev.to/assets/sparkle-heart-5f9bee3767e18deb1bb725290cb151c25234768a0e9a2bd39370c382d02920cf.svg)![Image 33](https://assets.dev.to/assets/multi-unicorn-b44d6f8c23cdd00964192bedc38af3e82463978aa611b4365bd33a0f1f4f3e97.svg)![Image 34](https://assets.dev.to/assets/exploding-head-daceb38d627e6ae9b730f36a1e390fca556a4289d5a41abb2c35068ad3e2c4b5.svg)![Image 35](https://assets.dev.to/assets/raised-hands-74b2099fd66a39f2d7eed9305ee0f4553df0eb7b4f11b01b6b1b499973048fe5.svg)![Image 36](https://assets.dev.to/assets/fire-f60e7a582391810302117f987b22a8ef04a2fe0df7e3258a5f49332df1cec71e.svg)