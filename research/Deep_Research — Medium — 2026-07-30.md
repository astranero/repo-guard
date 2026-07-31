---
title: "Medium"
type: source
created: "2026-07-30T15:19:19.156354"
source: "https://blog.stackademic.com/designing-apps-for-failure-fail-open-vs-fail-closed-systems-1dce298696f8"
word_count: 690
tags: [research-source, web]
anchor_id: "de848b3b8"
---
Medium
Designing Apps for Failure: Fail-Open vs Fail-Closed Systems | by Myshaaa | Stackademic
Sitemap
Open in app
Sign up
Sign in
Medium Logo
Get app
Write
Search
Sign up
Sign in
Stackademic
·
Stackademic is a learning hub for programmers, devs, coders, and engineers. Our goal is to democratize free coding education for the world.
System Failure
Software Design Principle
Designing Apps for Failure: Fail-Open vs Fail-Closed Systems
Myshaaa
3 min read
·
Apr 23, 2026
--
Listen
Share
Press enter or click to view image in full size
Two very important system design patterns when it comes to how a system should behave is fail-open and fail-close.
What is fail-open and fail-close?
Fail-open
defines a system behaviour where, upon failure, the application continues to allow operations or access.
Fail-closed
, on the other hand, ensures that when a failure occurs, the system blocks operations or denies access to prevent unintended consequences.
When to use which pattern and the trade-offs
Get
Myshaaa
’s stories in your inbox
Join Medium for free to get updates from this writer.
Subscribe
Subscribe
Remember me for faster sign in
The decision of which pattern to use when depends on the applications use-case. Fail-open pattern values availability over security or strict correctness. On the other hand, fail-close values security and correctness over availability.
Here are two examples of how I applied these patterns in a review system application. The platform allows employees to submit reviews about their coworkers, which are intended to be visible only to the PnC department. In this case, the system prioritizes
security over availability
. It is acceptable for PnC users to temporarily lose access to reviews, but it is not acceptable for unauthorized users to gain access due to a failure in authorization checks. For this reason, the system follows a
fail-closed
approach when returning reviews. If the user’s role cannot be reliably determined due to an error in the authentication or authorization layer the request is denied. Reviews are only returned when the system can explicitly confirm that the user holds the required role. Here, failure cases could be auth service fails, role check fails or even token verification fails. And Apps handles this by fail-closing and thus:
Denying access (403 / 401)
NOT returning any data
If we used a fail-open pattern here, non-admin users could see private submissions, which defeats the use-case of the application.
Another key area of this application is setting up employee/user accounts. In our user creation modal we link other user acounts as said users supervisor or sub-supervisor. One logic the application maintains is in order to be someones supervisor one must have a higher grade than his subordinate. However, if the supervisor’s grade information is temporarily unavailable due to incomplete data or a service failure the system does not block the entire employee creation process. Instead, it allows the employee creation to proceed, treating the missing grade check as a
fail-open condition,
informing the user that supervisor assignment failed but employee creation succeeded. This ensures that user workflows are not unnecessarily blocked due to partial data unavailability. Here, this decision is acceptable because the risk is operational rather than security-related. Any inconsistencies can be corrected later through validation checks or administrative review, whereas blocking employee creation would disrupt core workflows.
No system can guarantee full availability or 100% uptime. Failures are inevitable, and applications must be designed to handle them in a way that minimizes impact on the system’s use case and user experience. For this reason, applications should be built to handle failure gracefully. Depending on the context, a system may
fail open
via prioritising availability when there are no security or data integrity concerns or
fail closed
by prioritising security and correctness when the risk of unintended behaviour is unacceptable.
System Failure
Software Design Principle
Published in
Stackademic
86K followers
·
Last published
1 hour ago
Stackademic is a learning hub for programmers, devs, coders, and engineers. Our goal is to democratize free coding education for the world.
Written by
Myshaaa
0 followers
·
59 following
Help
Status
About
Careers
Press
Blog
Store
Privacy
Rules
Terms
Text to speech