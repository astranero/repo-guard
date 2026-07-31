---
title: "Dependency scanning | GitLab Docs"
type: source
created: "2026-07-30T15:20:27.757484"
source: "https://docs.gitlab.com/user/application_security/dependency_scanning/"
word_count: 1480
tags: [research-source, web]
anchor_id: "dda5012f9"
---
[Skip to main content](https://docs.gitlab.com/user/application_security/dependency_scanning/#skipTarget)[Go to GitLab Docs homepage](https://docs.gitlab.com/)

/

[What's new?](https://about.gitlab.com/releases/whats-new/)

English

*   Language
*   English
*   日本語

v19.3

*       *   [19.3 (Upcoming release)](https://docs.gitlab.com/user/application_security/dependency_scanning/)

*       *   [19.2 (Current release)](https://docs.gitlab.com/19.2/user/application_security/dependency_scanning/)
    *   [19.1](https://docs.gitlab.com/19.1/user/application_security/dependency_scanning/)
    *   [19.0](https://archives.docs.gitlab.com/19.0/user/application_security/dependency_scanning/)

*       *   [18.11](https://archives.docs.gitlab.com/18.11/user/application_security/dependency_scanning/)
    *   [17.11](https://archives.docs.gitlab.com/17.11/user/application_security/dependency_scanning/)

*       *   [Archives](https://docs.gitlab.com/archives)

Select theme and layout

*   Light mode
*   Dark mode
*   Auto

*   Fixed width
*   Fluid width

[What's new?](https://about.gitlab.com/releases/whats-new/)[Get free trial](https://gitlab.com/-/trial_registrations/new?glm_source=docs.gitlab.com&amp;glm_content=navigation-cta-docs)

Toggle menu

*   [Use GitLab](https://docs.gitlab.com/user/)
*   [GitLab Duo](https://docs.gitlab.com/user/gitlab_duo/)
*   [GitLab Orbit](https://docs.gitlab.com/orbit/)
*   [Extend](https://docs.gitlab.com/api/)
*   [Install](https://docs.gitlab.com/install/)
*   [Administer](https://docs.gitlab.com/administration/)
*   [Subscribe](https://docs.gitlab.com/subscriptions/)
*   [Contribute](https://docs.gitlab.com/development/)
*   [Solutions](https://docs.gitlab.com/solutions/)

Select a topic 

[Getting started](https://docs.gitlab.com/user/get_started/)

[Tutorials](https://docs.gitlab.com/tutorials/)

[Manage your organization](https://docs.gitlab.com/topics/set_up_organization/)

[Organize work with projects](https://docs.gitlab.com/user/project/organize_work_with_projects/)

[Plan and track work](https://docs.gitlab.com/topics/plan_and_track/)

[Manage authentication and authorization](https://docs.gitlab.com/auth/)

[Use Git](https://docs.gitlab.com/topics/git/)

[Manage your code](https://docs.gitlab.com/topics/manage_code/)

[Use CI/CD to build your application](https://docs.gitlab.com/topics/build_your_application/)

[Secure your application](https://docs.gitlab.com/user/application_security/secure_your_application/)

[Getting started](https://docs.gitlab.com/user/application_security/get-started-security/)

[Tutorials](https://docs.gitlab.com/tutorials/secure_application/)

[Application security](https://docs.gitlab.com/user/application_security/)

[Compliance](https://docs.gitlab.com/user/compliance/)

[Detect](https://docs.gitlab.com/user/application_security/detect/)

[Security configuration](https://docs.gitlab.com/user/application_security/detect/security_configuration/)

[Roll out security scanning](https://docs.gitlab.com/user/application_security/detect/roll_out_security_scanning/)

[SARIF reports](https://docs.gitlab.com/user/application_security/detect/sarif/)

[Security scanning results](https://docs.gitlab.com/user/application_security/detect/security_scanning_results/)

[Container scanning](https://docs.gitlab.com/user/application_security/container_scanning/)

[Dependency scanning](https://docs.gitlab.com/user/application_security/dependency_scanning/)

[Dependency scanning by using SBOM](https://docs.gitlab.com/user/application_security/dependency_scanning/dependency_scanning_sbom/)

[Migrating to dependency scanning using SBOM](https://docs.gitlab.com/user/application_security/dependency_scanning/migration_guide_to_sbom_based_scans/)

[Continuous dependency scanning](https://docs.gitlab.com/user/application_security/dependency_scanning/continuous_dependency_scanning/)

[Legacy Dependency scanning](https://docs.gitlab.com/user/application_security/dependency_scanning/legacy_dependency_scanning/)

[Analyze dependency behavior](https://docs.gitlab.com/user/application_security/dependency_scanning/experiment_libbehave_dependency/)

[Agentic breaking change resolution](https://docs.gitlab.com/user/application_security/dependency_scanning/agentic-breaking-change-resolution/)

[Comparison: Dependency scanning and container scanning](https://docs.gitlab.com/user/application_security/comparison_dependency_and_container_scanning/)

[Dependency list](https://docs.gitlab.com/user/application_security/dependency_list/)

[Continuous vulnerability scanning](https://docs.gitlab.com/user/application_security/continuous_vulnerability_scanning/)

[Static application security testing (SAST)](https://docs.gitlab.com/user/application_security/sast/)

[Infrastructure as Code (IaC) scanning](https://docs.gitlab.com/user/application_security/iac_scanning/)

[Secret detection](https://docs.gitlab.com/user/application_security/secret_detection/)

[Dynamic Application Security Testing (DAST)](https://docs.gitlab.com/user/application_security/dast/)

[API security](https://docs.gitlab.com/user/application_security/api_security/)

[Web API fuzz testing](https://docs.gitlab.com/user/application_security/api_fuzzing/)

[Coverage-guided fuzz testing (deprecated)](https://docs.gitlab.com/user/application_security/coverage_fuzzing/)

[Offline environments](https://docs.gitlab.com/user/application_security/offline_deployments/)

[Scanner maintenance](https://docs.gitlab.com/user/application_security/detect/vulnerability_scanner_maintenance/)

[Triage](https://docs.gitlab.com/user/application_security/triage/)

[Analyze](https://docs.gitlab.com/user/application_security/analyze/)

[Remediate](https://docs.gitlab.com/user/application_security/remediate/)

[GitLab advisory database](https://docs.gitlab.com/user/application_security/gitlab_advisory_database/)

[CVE ID requests](https://docs.gitlab.com/user/application_security/cve_id_request/)

[Policies](https://docs.gitlab.com/user/application_security/policies/)

[Security glossary](https://docs.gitlab.com/user/application_security/terminology/)

[Deploy and release your application](https://docs.gitlab.com/topics/release_your_application/)

[Manage your infrastructure](https://docs.gitlab.com/user/infrastructure/)

[Monitor your application](https://docs.gitlab.com/operations/)

[Analyze GitLab usage](https://docs.gitlab.com/user/analytics/)

[Release notes](https://docs.gitlab.com/releases/)

[Feature support](https://docs.gitlab.com/policy/development_stages_support/)

[Find your GitLab version](https://docs.gitlab.com/user/version/)

/

1.   [GitLab Docs](https://docs.gitlab.com/)
2.   [Use GitLab](https://docs.gitlab.com/user/)
3.   [Secure your application](https://docs.gitlab.com/user/application_security/secure_your_application/)
4.   [Detect](https://docs.gitlab.com/user/application_security/detect/)
5.   [Dependency scanning](https://docs.gitlab.com/user/application_security/dependency_scanning/)

* * *

# Dependency scanning

*   Tier: Ultimate
*   Offering: GitLab.com, GitLab Self-Managed, GitLab Dedicated

Dependency scanning identifies known security vulnerabilities in your project’s dependencies, including runtime, development, and transitive (nested) packages. GitLab offers several dependency scanning methods, each suited to a different workflow. Use the summary below to choose the method that fits your project.

## Available scanning methods[](https://docs.gitlab.com/user/application_security/dependency_scanning/#available-scanning-methods "Permalink")

### Dependency Scanning using SBOM[](https://docs.gitlab.com/user/application_security/dependency_scanning/#dependency-scanning-using-sbom "Permalink")

Scans the CycloneDX SBOM artifacts produced in your pipeline by the Dependency Scanning analyzer against the GitLab Advisory Database. This is the recommended method for new projects and the long-term direction for dependency scanning in GitLab.

For details, see [Dependency Scanning using SBOM](https://docs.gitlab.com/user/application_security/dependency_scanning/dependency_scanning_sbom/).

### Continuous Dependency Scanning[](https://docs.gitlab.com/user/application_security/dependency_scanning/#continuous-dependency-scanning "Permalink")

Continuously rescans the SBOM components from your default branch’s latest successful pipeline whenever the GitLab Advisory Database is updated, so newly disclosed vulnerabilities surface without re-running a pipeline.

For details, see [Continuous Dependency Scanning](https://docs.gitlab.com/user/application_security/dependency_scanning/continuous_dependency_scanning/).

### Dependency Scanning with Gemnasium[](https://docs.gitlab.com/user/application_security/dependency_scanning/#dependency-scanning-with-gemnasium "Permalink")

The original pipeline-based analyzer that detects dependencies and matches them against the GitLab Advisory Database in a CI/CD job.

Dependency scanning based on the Gemnasium analyzer is deprecated in GitLab 17.9 and proposed for removal in GitLab 20.0. For migration guidance, see the [migration guide](https://docs.gitlab.com/user/application_security/dependency_scanning/migration_guide_to_sbom_based_scans/). For more information, see [epic 15961](https://gitlab.com/groups/gitlab-org/-/epics/20456).

For details, see the [legacy dependency scanning page](https://docs.gitlab.com/user/application_security/dependency_scanning/legacy_dependency_scanning/).

### Analyze dependencies for behaviors (Libbehave)[](https://docs.gitlab.com/user/application_security/dependency_scanning/#analyze-dependencies-for-behaviors-libbehave "Permalink")

An experiment that analyzes the runtime behavior of your dependencies to surface suspicious or malicious activity beyond known CVEs.

For details, see [Analyze dependencies for behaviors](https://docs.gitlab.com/user/application_security/dependency_scanning/experiment_libbehave_dependency/).

## Comparison of scanning methods[](https://docs.gitlab.com/user/application_security/dependency_scanning/#comparison-of-scanning-methods "Permalink")

| Method | Status | Trigger | Best for |
| --- | --- | --- | --- |
| Dependency Scanning using SBOM | General Availability | Pipeline | New projects, SBOM-first workflows |
| Continuous Dependency Scanning | General Availability | Advisory DB update | Catching newly disclosed CVEs without re-running pipelines |
| Dependency Scanning with Gemnasium | Deprecated (17.9) | Pipeline | Existing projects pending migration |
| Analyze dependencies for behaviors | Experiment | Pipeline | Detecting malicious package behavior |

## AI-native features[](https://docs.gitlab.com/user/application_security/dependency_scanning/#ai-native-features "Permalink")

### Agentic breaking change resolution[](https://docs.gitlab.com/user/application_security/dependency_scanning/#agentic-breaking-change-resolution "Permalink")

When a merge request that bumps a dependency has a failed pipeline, GitLab Duo can analyze the failure and provide fixes to resolve it.

For more information, see [agentic breaking change resolution (for dependency bumps)](https://docs.gitlab.com/user/application_security/dependency_scanning/agentic-breaking-change-resolution/).

## Contributing to the vulnerability database[](https://docs.gitlab.com/user/application_security/dependency_scanning/#contributing-to-the-vulnerability-database "Permalink")

To find a vulnerability, you can search the [`GitLab advisory database`](https://advisories.gitlab.com/). You can also [submit new vulnerabilities](https://gitlab.com/gitlab-org/security-products/gemnasium-db/blob/master/CONTRIBUTING.md).

Was this page helpful?Yes No

Edit this page

*       *   [View page source Edit this file only.](https://gitlab.com/gitlab-org/gitlab/-/blob/master/doc/user/application_security/dependency_scanning/_index.md)
    *   [Open in Web IDE Edit multiple files.](https://gitlab.com/-/ide/project/gitlab-org/gitlab/edit/master/-/doc/user/application_security/dependency_scanning/_index.md)
    *   Create an issue Suggest improvements. 

Copy for LLM

*   [Available scanning methods](https://docs.gitlab.com/user/application_security/dependency_scanning/#available-scanning-methods)
*   [Dependency Scanning using SBOM](https://docs.gitlab.com/user/application_security/dependency_scanning/#dependency-scanning-using-sbom)
*   [Continuous Dependency Scanning](https://docs.gitlab.com/user/application_security/dependency_scanning/#continuous-dependency-scanning)
*   [Dependency Scanning with Gemnasium](https://docs.gitlab.com/user/application_security/dependency_scanning/#dependency-scanning-with-gemnasium)
*   [Analyze dependencies for behaviors (Libbehave)](https://docs.gitlab.com/user/application_security/dependency_scanning/#analyze-dependencies-for-behaviors-libbehave)
*   [Comparison of scanning methods](https://docs.gitlab.com/user/application_security/dependency_scanning/#comparison-of-scanning-methods)
*   [AI-native features](https://docs.gitlab.com/user/application_security/dependency_scanning/#ai-native-features)
*   [Agentic breaking change resolution](https://docs.gitlab.com/user/application_security/dependency_scanning/#agentic-breaking-change-resolution)
*   [Contributing to the vulnerability database](https://docs.gitlab.com/user/application_security/dependency_scanning/#contributing-to-the-vulnerability-database)

[![Image 1: GitLab Docs logo](https://docs.gitlab.com/gitlab-logo-footer.svg)](https://docs.gitlab.com/)

*   [Facebook](https://www.facebook.com/gitlab)
*   [LinkedIn](https://www.linkedin.com/company/gitlab-com)
*   [Twitter](https://twitter.com/gitlab)
*   [YouTube](https://www.youtube.com/channel/UCnMGQ8QHMAnVIsI3xJrihhg)

[![Image 2: Creative Commons License](https://docs.gitlab.com/by-sa.svg)](https://creativecommons.org/licenses/by-sa/4.0/)

Company

*   [About GitLab](https://about.gitlab.com/company/)
*   [View pricing](https://about.gitlab.com/pricing/)
*   [Try GitLab for free](https://about.gitlab.com/free-trial/)

Feedback

*   [View page source](https://gitlab.com/gitlab-org/gitlab/-/blob/master/doc/user/application_security/dependency_scanning/_index.md)
*   [Edit in Web IDE](https://gitlab.com/-/ide/project/gitlab-org/gitlab/edit/master/-/doc/user/application_security/dependency_scanning/_index.md)
*   [Contribute to GitLab](https://about.gitlab.com/community/contribute/)
*   [Suggest updates](https://gitlab.com/gitlab-org/gitlab/-/issues/new?issuable_template=Documentation)

Help & Community

*   [Get certified](https://university.gitlab.com/pages/certifications)
*   [Get support](https://about.gitlab.com/support/)
*   [Post on the GitLab forum](https://forum.gitlab.com/new-topic?title=topic%20title&body=topic%20body&tags=docs-feedback)

Resources

*   [Terms](https://about.gitlab.com/terms/)
*   [Privacy statement](https://about.gitlab.com/privacy/)
*   [Use of generative AI](https://docs.gitlab.com/legal/use_generative_ai/)
*   [Acceptable use of user licenses](https://docs.gitlab.com/legal/licensing_policy/)
*   Cookie Preferences

![Image 4](https://cdn.bizible.com/ipv?_biz_r=&_biz_h=-1777621992&_biz_u=420017eaed9842f7e17e69681d17e5c3&_biz_l=https%3A%2F%2Fdocs.gitlab.com%2Fuser%2Fapplication_security%2Fdependency_scanning%2F&_biz_t=1785424825278&_biz_i=Dependency%20scanning%20%7C%20GitLab%20Docs&_biz_n=0&rnd=357422&cdn_o=a&_biz_z=1785424825279)![Image 5](https://cdn.bizibly.com/u?_biz_u=420017eaed9842f7e17e69681d17e5c3&_biz_l=https%3A%2F%2Fdocs.gitlab.com%2Fuser%2Fapplication_security%2Fdependency_scanning%2F&_biz_t=1785424825280&_biz_i=Dependency%20scanning%20%7C%20GitLab%20Docs&rnd=466119&cdn_o=a&_biz_z=1785424825280)![Image 6](https://beacon.lynx.cognitivlabs.com/pixel/capture?tags=6a25ad15-65bd-43f9-acbd-08ba928d19f9&page_url=https%3A%2F%2Fdocs.gitlab.com%2Fuser%2Fapplication_security%2Fdependency_scanning%2F&event=page_view)

| Method | Status | Trigger | Best for |
| --- | --- | --- | --- |

![Image 7: Company Logo](https://cdn.cookielaw.org/logos/aa14a5c8-79e3-442a-8177-464ad850b19d/e46c1d0d-1f66-481f-bc06-5427671431da/253e6fee-c4c0-4b60-bc35-79cdae5dda32/gitlab-logo-100.png)

## Privacy Preference Center

## Privacy Preference Center

*   ### Your Privacy 
*   ### Strictly Necessary Cookies 
*   ### Functionality Cookies 
*   ### Performance and Analytics Cookies 
*   ### Targeting and Advertising Cookies 
*   ### Ad User Data 
*   ### Ad Personalization 

#### Your Privacy

When you visit any website, it may store or retrieve information on your browser, mostly in the form of cookies. This information might be about you, your preferences, or your device, and is mostly used to make the site work as you expect. The information does not usually identify you directly, but it can give you a more personalized web experience. Because we respect your right to privacy, you can choose not to allow some types of cookies. Click on the different category headings to learn more and change our default settings. Blocking some types of cookies may impact your experience of the site and the services we are able to offer. 

[Cookie Policy](https://about.gitlab.com/privacy/cookies/)

**Timestamp:** --

_This User ID will be used as a unique identifier while storing and accessing your preferences for future._

**User ID:** 4ea6c6ae-5e60-4443-b991-6a0998f72a95

#### Strictly Necessary Cookies

Always Active

These cookies are necessary for the website to function and cannot be switched off in our systems. They are usually only set in response to actions made by you which amount to a request for services, such as setting your privacy preferences, enabling you to securely log into the site, filling in forms, or using the customer checkout. GitLab processes any personal data collected through these cookies on the basis of our legitimate interest.

Cookies Details

#### Functionality Cookies

- [x] Functionality Cookies 

These cookies enable helpful but non-essential website functions that improve your website experience. By recognizing you when you return to our website, they may, for example, allow us to personalize our content for you or remember your preferences. If you do not allow these cookies then some or all of these services may not function properly. GitLab processes any personal data collected through these cookies on the basis of your consent

Cookies Details

#### Performance and Analytics Cookies

- [x] Performance and Analytics Cookies 

These cookies allow us and our third-party service providers to recognize and count the number of visitors on our websites and to see how visitors move around our websites when they are using it. This helps us improve our products and ensures that users can easily find what they need on our websites. These cookies usually generate aggregate statistics that are not associated with an individual. To the extent any personal data is collected through these cookies, GitLab processes that data on the basis of your consent.

Cookies Details

#### Targeting and Advertising Cookies

- [x] Targeting and Advertising Cookies 

These cookies enable different advertising related functions. They may allow us to record information about your visit to our websites, such as pages visited, links followed, and videos viewed so we can make our websites and the advertising displayed on it more relevant to your interests. They may be set through our website by our advertising partners. They may be used by those companies to build a profile of your interests and show you relevant advertisements on other websites. GitLab processes any personal data collected through these cookies on the basis of your consent.

Cookies Details

#### Ad User Data

- [x] Ad User Data 

Sets consent for sending user data to Google for advertising purposes.

Cookies Details

#### Ad Personalization

- [x] Ad Personalization 

Sets consent for personalized advertising.

Cookies Details

### Cookie List

Consent Leg.Interest

- [x] checkbox label label

- [x] checkbox label label

- [x] checkbox label label

Clear
*   - [x] checkbox label label 

Apply Cancel

Confirm My Choices

Allow All

[![Image 8: Powered by Onetrust](https://cdn.cookielaw.org/logos/static/powered_by_logo.svg)](https://www.onetrust.com/solutions/consent-and-preferences/)