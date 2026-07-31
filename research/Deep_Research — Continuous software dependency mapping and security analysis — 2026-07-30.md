---
title: "Continuous software dependency mapping and security analysis with open source tools"
type: source
created: "2026-07-30T15:20:34.590407"
source: "https://medium.com/@fablev/continuous-software-dependency-mapping-and-security-analysis-with-open-source-tools-fa92e636c834"
word_count: 2192
tags: [research-source, web]
anchor_id: "da07e41ae"
---
[![Image 1: Fabien Levy](https://miro.medium.com/v2/resize:fill:32:32/1*r8XAXLvpWl3VjZytSFvHgQ.jpeg)](https://medium.com/@fablev?source=post_page---byline--fa92e636c834---------------------------------------)

10 min read

Oct 16, 2023

> Never run after a critical vulnerability in a dependency again!

## The Problem

📖 There’s nothing worse for a security team than having to bring out the heavy artillery with scanners, scripts, `grep`, office door-breaking, etc… to make an inventory of all the applications affected by a critical vulnerability in its dependencies (this may bring you back memories😊).

So the **question**is: _How can you map your software’s dependencies and ensure continuous security analysis using open source tools?_

The solution I’m sharing with you combines open source, efficient and **FREE**continuous integration (**CI**) and Software Component Analysis**(SCA)**tools that can save hours of unnecessary stress and suffering.

It consists of the magic trio: **Trivy + Gitlab CI + Dependency-Track**

> SCA + CI = effortless mapping 🤩

## SCA (Software Composition Analysis)

**Software Component Analysis** (**SCA**) is the analysis of the software components of an application (or system), to identify the **risks**associated with the use of external components (vulnerabilities, obsolescence, licenses, origin, etc.).

To be able to analyze software components, it is important to be able to list them. This is the role of **SBOMs**(Software Bills of Materials).

An **SBOM**is a file that lists all the dependencies of an application. It is generated from all the metadata supplied by package managers (npm, composer, pip …), mainly using their “lockfiles” (composer.lock, package-lock.json, …). Each dependency is assigned an identifier in a variety of formats, the most commonly used being _purl_(package URL), _CPE_(Common Platform Enumeration) or _SWID_(Software ID).

There are several specifications for the **SBOM**format, including **CycloneDX**and SPDX. **CycloneDX**is **OWASP’s**preferred format, as it is more security-oriented than the others.

## Dependency-Track

[Dependency-Track](https://dependencytrack.org/) is a tool developed by the OWASP community that features **continuous SBOM analysis** to identify **vulnerabilities**present in dependencies, but not only.

The tool also provides risk analysis for each project, searches for components common to several applications, dependency graphs, notifications, access management, and many other features!

## Trivy

[Trivy](https://github.com/aquasecurity/trivy) is a versatile command-line tool for **generating SBOM**s in CycloneDX format (but not only).

It offers the following features:

*   **Vulnerability scanning** of all application dependencies (no need to run `npm audit`+ `local-php-security-checker`+ …). With the exclusion of development dependencies in most languages (see [here](https://aquasecurity.github.io/trivy/v0.46/docs/coverage/language/)).
*   Container analysis
*   Analysis of infrastructure as code (Dockerfiles, Kubernetes, Terraform …)
*   Secret detection
*   SBOM cryptographic signature
*   Integration with Visual Studio Code via a [plugin](https://marketplace.visualstudio.com/items?itemName=AquaSecurityOfficial.trivy-vulnerability-scanner)
*   Highly configurable
*   Excellent performance (compared to [Syft](https://github.com/anchore/syft), for example)
*   Uses a very comprehensive vulnerability database

In short, a huge number of use cases.

## Gitlab CI

[Gitlab CI](https://docs.gitlab.com/ee/ci/) is the language of Gitlab’s continuous integration platform. The idea is to be able to **automate**the execution of scripts so that our code undergoes a series of tests before being deployed.

In our context, each time code is modified on important branches (prod, preprod, …), the CI executes the SBOM generation command in CycloneDX format with Trivy, then uploads it to a Dependency-Track server via its API.

Thanks to this system, we obtain an SBOM every time our application is updated, and so a map of our dependencies that is **always up to date!**

## Flow Chart

Let me sum it all up in this little diagram:

Press enter or click to view image in full size

![Image 2](https://miro.medium.com/v2/resize:fit:700/1*GuousngrDQLnJfzNkagHYg.png)

The solution flow chart

## Pros and cons of this solution

### Pros

*   Open source, free and unrestricted
*   Very little configuration
*   Easy to use
*   Based on highly maintained projects (including OWASP’s “Flagship”)
*   Equivalent to the functionalities offered by commercial alternatives (Snyk, JFrog Xray …)

### Cons

*   Slightly more complex than an “all-in-one” solution (but still).
*   Works only for applications you develop

## Demonstration

This demonstration consists of creating a Gitlab repository containing the code for the Symfony demo application. This code has the advantage of using several dependency managers (composer and yarn), demonstrating how easy it is to generate an SBOM with Trivy.

Next, you’ll need to create a team in Dependency-Track with an API key and minimum permissions to perform the task of SBOM upload (and possibly project creation).

Next, code the continuous integration pipeline on Gitlab to launch Trivy and upload the SBOM to a Dependency-Track server (via the API), then add rules so that this pipeline only runs on specific branches (prod and staging). This will avoid polluting Dependency-Track with branches that only last a few days.

Finally, have fun adding vulnerable dependencies and see how Dependency-Track detects and lists them.

Let’s get started! 😁

## Test application : symfony demo app

As a test application, I’m using the [Symfony demo application](https://github.com/symfony/demo). This requires a PHP development environment, the [Symfony CLI](https://symfony.com/download) and [all the elements required to run a Symfony application](https://symfony.com/doc/current/setup.html#technical-requirements).

_Note: I could also fork the code from the Github repository to my Gitlab repository and stop there, but I haven’t tested this and it would prevent me from testing the addition of vulnerable components with composer._

### Generating the Symfony demo application

I generate a new demo application:

`symfony new --dir=symfony-demo --php 8.2 --demo`

## Get Fabien Levy’s stories in your inbox

Join Medium for free to get updates from this writer.

Remember me for faster sign in

The `symfony-demo`folder tree looks like this:

![Image 3](https://miro.medium.com/v2/resize:fit:157/1*LSPissRcy0hefI4dILAy4Q.png)

Tree structure of the Symfony demo application

_Note: You can test that the application is running correctly with_`symfony server:start`_, but this is not essential for the demonstration._

### [OPTIONAL] Install Trivy on local environment

Installing [Trivy](https://aquasecurity.github.io/trivy)on your local environment will enable you to generate an SBOM and scan for vulnerabilities in your dependencies. Even better, if you’re using VS Code, you can also install the [plugin](https://marketplace.visualstudio.com/items?itemName=AquaSecurityOfficial.trivy-vulnerability-scanner). To install Trivy, I recommend the [script](https://aquasecurity.github.io/trivy/v0.46/getting-started/installation/#install-script)-based method. Here are the two commands you’ll need all the time:

*   Generate an SBOM : `trivy fs --format cyclonedx --output sbom.json .`
*   Run a vulnerability scan : `trivy fs --scanners vuln .`

## Setting up continuous integration with Gitlab-CI

In Gitlab, I create an empty project and follow the instructions to integrate an existing Git repository into the project and push the code.

Then, still in Gitlab, I create a `.gitlab-ci.yml` file, by going to `Build > Pipeline editor`(you can use the “hello world” template if you like). Then I add the following code:

trivy_sbom_generation:

 stage: test

 image:

 name: docker.io/aquasec/trivy:latest

 entrypoint: [""]

 variables:

 TRIVY_NO_PROGRESS: "true"

 before_script:

 - trivy --version

 script:

 - trivy fs --format cyclonedx --output sbom.json .

 artifacts:

 when: always

 paths:

 - sbom.json

 rules:

 - if: $CI_COMMIT_BRANCH == $CI_DEFAULT_BRANCH || $CI_COMMIT_BRANCH == "staging"
sbom_upload:

 stage: test

 needs:

 - trivy_sbom_generation

 variables:

 GIT_STRATEGY: none 

 script:

 - | 

 curl -X "POST" --fail "https://${DEPENDENCY_TRACK_API_HOST}/api/v1/bom" \

 -H "Content-Type: multipart/form-data" \

 -H "X-Api-Key: ${DEPENDENCY_TRACK_API_KEY}" \

 -F "autoCreate=true" \

 -F "projectName=gilab-ci-test" \

 -F "projectVersion=${CI_COMMIT_BRANCH}" \

 -F "bom=@sbom.json"

 rules:

 - !reference [trivy_sbom_generation, rules]

This code, directly inspired by [Trivy’s documentation](https://aquasecurity.github.io/trivy/v0.46/tutorials/integrations/gitlab-ci/), creates a `trivy_sbom_generation` job and uses Trivy’s Docker image to launch its commands with the code on our repository. The SBOM file (`sbom.json`) is then published as an [artifact](https://docs.gitlab.com/ee/ci/jobs/job_artifacts.html)on the Gitlab server and can be retrieved by later jobs. The `rules`directive allows the job to be run on the main or staging branch.

I commit this code, the pipeline runs, the `trivy_sbom_generation` job works and downloads `sbom.json` as an artifact (`Build > Pipelines > [pipeline number] > trivy_sbom_generation > "job artifacts"`). If you have installed Trivy locally, you can check that you get the same SBOM.

Press enter or click to view image in full size

![Image 4](https://miro.medium.com/v2/resize:fit:700/1*r9QQgz-51RFk4THsoRPGCw.png)

Great! The only problem is that the `sbom_upload`job fails, which is normal because I haven’t set up a Dependency-Track server and the variables enabling the CI to send the SBOM (API key and host). That’s what I’ll do next.

## Deploying a Dependency-Track server

Dependency-Track deploys with Docker. For this demonstration, I install Docker, follow the [documentation](https://docs.dependencytrack.org/getting-started/deploy-docker/#quickstart-docker-compose)and have a Dependency-Track server running locally on my machine in 5 minutes. The default admin login is `admin/admin`, but then you can set it to whatever you like.

Then, to use the API, I go to `Administration > Access Management > Teams`, add a CI team and the minimum permissions for my test (see image below). I get an API key.

Press enter or click to view image in full size

![Image 5](https://miro.medium.com/v2/resize:fit:700/1*qd7HGIBdW6w1WvQO9oyczA.png)

Set up a team for API use

_Note: For my test, I’m allowing project auto-creation to avoid having to manually create projects in Dependency-Track. In terms of security, this has a cost, as it can “pollute” the Dependency-Track server if the CI is misconfigured (or poisoned) by launching pipelines with a different_`projectVersion`_and/or_`projectName`_. It’s up to you to analyze the risks and decide, more information_[_here_](https://docs.dependencytrack.org/usage/cicd/)_. If you choose to do as I did, you can implement a risk-reduction measure by_[_limiting the number of pipelines running on your Gitlab server_](https://docs.gitlab.com/ee/administration/instance_limits.html)_(and it’s also a way of avoiding DOSing your server 😉 )._

### Uploading an SBOM

For ease of use, and given that I’m using the SaaS version of Gitlab, I need to expose my Dependency-Track API on the Internet. To do this, I use a [Cloudflare tunnel](https://developers.cloudflare.com/cloudflare-one/connections/connect-networks/do-more-with-tunnels/trycloudflare/) (**don’t do this with vulnerable applications, or you risk having your machine hacked**; in this case, it’s not vulnerable, but I prefer to say so).

Cloudflare tunnel on the API:

`cloudflared tunnel --url http://localhost:8081`

Then I can test uploading an SBOM with `curl`:

curl -X "POST" "https://<SUBDOMAIN>.trycloudflare.com/api/v1/bom" \

 -H 'Content-Type: multipart/form-data' \

 -H "X-Api-Key: <API_KEY>" \

 -F "autoCreate=true" \

 -F "projectName=clooudflared" \

 -F "projectVersion=test" \

 -F "bom=@sbom.json"
In Dependency-Track, the `clooudflared` project appeared, we’re good.

Press enter or click to view image in full size

![Image 6](https://miro.medium.com/v2/resize:fit:700/1*Ya0jHxZpItqLjzaj1tAqvw.png)

### Configuring Gitlab CI for SBOM uploads

To make the `sbom_upload`job work, we need to define some variables that will be used by the CI. To do this, I go to the Gitlab project, then `Settings > CI/CD > Variables > Add variable` and add the variables `DEPENDENCY_TRACK_API_HOST` and `DEPENDENCY_TRACK_API_KEY`, respectively the full domain name of your Dependency-Track API and the API key. The API key is a secret, and must have the `masked` property.

To test that everything is working: `Build > Pipelines > Run pipeline > Master > run pipeline`. If all goes well, the pipeline succeeds and the project is displayed in Dependency-Track.

![Image 7](https://miro.medium.com/v2/resize:fit:283/1*hEfc77eDqQZj0Fggk1xE7g.png)

Successful completion of CI jobs

Press enter or click to view image in full size

![Image 8](https://miro.medium.com/v2/resize:fit:700/1*aZZx3GBBiP-5SyS_BbV90A.png)

Component view after SBOM upload

Now that everything is working, I can have fun adding vulnerable dependencies and see how Dependency-Track detects them without any further configuration.

### Adding a vulnerable component

The `guzzlehttp/guzzle:7.4.4` component is currently affected by [2 vulnerabilities](https://packagist.org/packages/guzzlehttp/guzzle/advisories?version=6324344).

In the application’s local repository folder, I create a `staging`branch and add the vulnerable component with `composer require guzzlehttp/guzzle:7.4.4`.

I commit and push, the pipeline runs and we see the result in Dependency-Track.

Press enter or click to view image in full size

![Image 9](https://miro.medium.com/v2/resize:fit:700/1*vhW_HNKMu87_hw2DICoLAQ.png)

List of dependency vulnerabilities from Dependency-Track

Superb, isn’t it? All we have to do now is ask the development team to update Guzzle. And if ever a new vulnerability appears in the future, **we’ll know about it!**

## Conclusion

The Dependency-Track + Continuous Integration capabilities ensure that you always have an up-to-date mapping of software components and their **VULNERABILITIES**through daily analysis.

**It’s now very easy to respond to a critical vulnerability** affecting our applications, just like Log4Shell. Just go to your Dependency-Track server, **filter and fix => no time wasted**. Scanners and other scripts will be left in the closet for the time being.

It is also possible to set up notifications, but be careful not to drown under the mass of information. Don’t hesitate to check out all the great [Dependency-Track](https://dependencytrack.org/) features not mentioned here.

And best of all, if you combine [Dependency-Track](https://dependencytrack.org/) with a vulnerability manager such as [DefectDojo](https://www.defectdojo.org/), all your application’s vulnerabilities can be grouped together in one place! 🤯. Not just vulnerabilities in dependencies, but also those found by SAST, DAST, penetration testing, etc….

In addition, I can only recommend that you explore the features of [Trivy](https://aquasecurity.github.io/trivy), which could become your best friend in many cases.

In complement to this, it’s important to remember that security is not just a matter for domain experts; it’s the cooperation between different teams that guarantees a high level of security, hence the fact that **DevOps**culture is moving towards a **DevSecOps**culture. In this context, it is useful to train “**security champions**” within development teams, who can easily handle the detection and remediation of vulnerabilities in dependencies.

Finally, the automation generated by this solution frees up the cyber engineer’s time to code the malware for his next red team audit (what, you don’t do that ? 🤔 ).

However, SBOM generation technologies are still limited, and cannot reliably list all the dependencies of an application or system.

However, as recommended by OWASP, this is an essential part of a good software supply chain security policy.

To find out more about the use cases where SBOMs can lose their effectiveness, read this [article](https://zebracatzebra.com/oss/curl-is-seen-everywhere-except-your-sbom-why-is-it-missing-even-though-you-use-it/).

#devsecops #cyber #sca #sbom #devsec #infosec #sdl #ssdl #owasp

## References

*   [https://owasp.org/www-community/Component_Analysis](https://owasp.org/www-community/Component_Analysis)
*   [https://aquasecurity.github.io/trivy](https://aquasecurity.github.io/trivy)
*   [https://github.com/anchore/syft](https://github.com/anchore/syft)
*   [https://dependencytrack.org/](https://dependencytrack.org/)
*   [https://gitlab.com/](https://gitlab.com/)
*   [https://symfony.com/](https://symfony.com/)
*   [https://cyclonedx.org/](https://cyclonedx.org/)
*   [https://csrc.nist.gov/projects/security-content-automation-protocol/specifications/cpe](https://csrc.nist.gov/projects/security-content-automation-protocol/specifications/cpe)
*   [https://csrc.nist.gov/projects/Software-Identification-SWID](https://csrc.nist.gov/projects/Software-Identification-SWID)
*   [https://github.com/package-url/purl-spec](https://github.com/package-url/purl-spec)
*   [https://www.defectdojo.org/](https://www.defectdojo.org/)