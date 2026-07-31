---
title: "Does GitHub Copilot improve code quality? Here’s what the data says"
type: source
created: "2026-07-30T09:21:40.329195"
source: "https://github.blog/news-insights/research/does-github-copilot-improve-code-quality-heres-what-the-data-says/"
word_count: 1595
tags: [research-source, web]
anchor_id: "d4b3cac08"
---
AI has fundamentally changed software development in the two years since [GitHub Copilot](https://github.com/features/copilot) was released to the public. In that time, GitHub Copilot has [helped developers code up to 55% faster](https://github.blog/news-insights/research/research-quantifying-github-copilots-impact-on-developer-productivity-and-happiness/). [Prior research](https://github.blog/news-insights/research/research-quantifying-github-copilots-impact-on-code-quality/) also showed that 85% of developers felt more confident in their code and 88% felt more in the flow using GitHub Copilot.

But the question remains: is the quality of code written using GitHub Copilot objectively better or worse?

To answer this, we conducted a randomized controlled trial to understand how **functional, readable, reliable, maintainable, concise**, and **likely to be approved** code authored using GitHub Copilot is.

In the study, we recruited 202 developers with at least five years of experience. Half were randomly assigned GitHub Copilot access and the other half were instructed not to use any AI tools. The participants were all asked to complete a coding task writing API endpoints for a web server. We then evaluated the code with unit tests and with an expert review conducted by developers.

**Our findings overall show that code authored with GitHub Copilot has increased functionality and improved readability, is of better quality, and receives higher approval rates.**

Here’s a deep dive into what we found:

## [Code written using GitHub Copilot was more functional](https://github.blog/news-insights/research/does-github-copilot-improve-code-quality-heres-what-the-data-says/#code-written-using-github-copilot-was-more-functional)

If code doesn’t work, it’s impossible to say it’s high quality. So, we looked at **functionality** and measured it by analyzing how many unit tests the code passed. We found that code authored using GitHub Copilot passed significantly more tests (p<0.01). **In fact, the developers with GitHub Copilot access had a 53.2%% greater likelihood to pass all 10 unit tests in the study** (p<0.01). This means that using GitHub Copilot helps developers write code that is more functional by a wide margin.

![Image 1: Graph indicating percentage that passed all unit tests using and not using GitHub Copilot.](https://github.blog/wp-content/uploads/2024/11/percent-unit-tests-passed-with-copilot.png?resize=1024%2C538)

_**Editor’s note:** The image above was updated to show just the percentage of study participants who passed all 10 unit tests. An earlier version included both those who did and did not pass all unit tests in the study. We also made an additional change after our dataset for the number of unit tests passed by each submission was updated to remove a submission that was found to be invalid. This impacted the statistics for the number of unit tests passed by Copilot access. The findings remained statistically significant and the values have been updated to reflect the final dataset._

## [Developers found code written using GitHub Copilot easier to read](https://github.blog/news-insights/research/does-github-copilot-improve-code-quality-heres-what-the-data-says/#developers-found-code-written-using-github-copilot-easier-to-read)

The 25 developers who authored code that passed all 10 unit tests from the first phase of the study were randomly assigned to do a blind review of the anonymized submissions, both those written with and without GitHub Copilot. What the reviewers found was that code authored using GitHub Copilot had fewer code readability errors.

Our analysis of the developers’ line-by-line code review showed that code written using GitHub Copilot had significantly fewer code errors: developers using GitHub Copilot wrote 18.2 lines of code per code error, but only 16.0 without. That equals 13.6% more lines of code with GitHub Copilot on average without a code error (p=0.002). This can translate into real-time savings, as each of these code errors require action from a developer. For example, without using GitHub Copilot, teams may face up to 13% more comments or suggestions to address, which accumulates over time.

|  | **Mean # of code errors** | **Mean lines of code** | **Avg lines of code per code error** | **% difference** |
| --- | --- | --- | --- | --- |
| **Using GitHub Copilot** | 4.63 | 84.3 | 18.2 | 13.6% |
| **Not using GitHub Copilot** | 5.35 | 85.7 | 16.0 | -11.9% |

![Image 2: Graph indicating the lines of code authored per code error found using and not using GitHub Copilot.](https://github.blog/wp-content/uploads/2024/11/1200x630-copy-3.png?w=1024&resize=1024%2C538)

Furthermore, the differences developers found weren’t limited to the errors per line of code. They also rated the code authored using GitHub Copilot as more **readable**, **reliable**, **maintainable,** and **concise by 1-3%** (p=0.003, p=0.01, p=0.041, p=0.002, respectively). While these differences were small, they were statistically significant and do contribute to a better codebase.

| **Dependent Variable** | **Mean difference** | **P-value** |
| --- | --- | --- |
| **Readable** | 3.62% | 0.003 |
| **Reliable** | 2.94% | 0.01 |
| **Maintainable** | 2.47% | 0.041 |
| **Concise** | 4.16% | 0.002 |

![Image 3: Graph indicating the code submission ratings for readability, reliability, maintainability, and conciseness.](https://github.blog/wp-content/uploads/2024/11/1200x630-copy-2.png?w=1024&resize=1024%2C538)

## [Code authored using GitHub Copilot was more likely to be approved](https://github.blog/news-insights/research/does-github-copilot-improve-code-quality-heres-what-the-data-says/#code-authored-using-github-copilot-was-more-likely-to-be-approved)

Finally, we found that developers were 5% more likely to approve code authored using GitHub Copilot, too (p=0.014). In real-world settings, this means that developers using GitHub Copilot write code that’s ready to be merged sooner, which will speed up the time to fix bugs or deploy new features.

![Image 4: Graph indicating the percent of code submissions approved when authored using and not using GitHub Copilot.](https://github.blog/wp-content/uploads/2024/11/1200x630-copy.png?w=1024&resize=1024%2C538)

## [The bottom line](https://github.blog/news-insights/research/does-github-copilot-improve-code-quality-heres-what-the-data-says/#the-bottom-line)

So, what do these findings say about how GitHub Copilot improves code quality? While the number of commits and lines of code changed was significantly higher for the GitHub Copilot group, the average commit size was slightly smaller. This suggests that GitHub Copilot enabled developers to iterate on the code to improve its quality. Our hypothesis is that because developers spent less time making their code functional, they were able to focus more on refining its quality. This aligns with our previous findings that developers felt more confident using GitHub Copilot. It also demonstrates that with the greater confidence GitHub Copilot gave them, they were likely empowered to iterate without the fear of causing errors in the code.

As the first controlled study to examine GitHub Copilot’s impact on code quality, it shows that GitHub Copilot aids in writing high quality code. We hypothesize that other studies might not have found an improvement in code quality with GitHub Copilot, not because of the tool itself, but because developers may have lacked the opportunity or incentive to focus on quality. This data builds on our previous research indicating that GitHub Copilot is a powerful product that helps developers code quicker and increase job satisfaction, as well as empowers teams to move fast and supercharge their creativity and innovation.

Here, in the GitHub Customer Research team, we’re constantly conducting new research on the efficacy of our products as we work to be the home of 1 billion developers—so, stay tuned for more insights and developments in the near future.

* * *

### [Methodology](https://github.blog/news-insights/research/does-github-copilot-improve-code-quality-heres-what-the-data-says/#methodology)

In the first phase of the study, we recruited 243 developers with at least five years of Python experience. They were randomly assigned to either use GitHub Copilot or not. Each group completed a coding exercise for a web server of fictional restaurant reviews, with 10 unit tests to assess functionality. We received valid submissions from 202 developers: 104 with GitHub Copilot and 98 without.

In the second phase, developers were randomly assigned submissions to review using a provided rubric. They were blind to whether the code was authored with GitHub Copilot. Each submission was reviewed by at least 10 different participants, resulting in 1,293 reviews. The developers used the rubric to provide a line-by-line review that focused on identifying code errors. They also provided an overall evaluation of the submission for **readability, reliability, maintainability, and conciseness,** and if the submission should be **approved.** For additional questions about the methodology, please reach out to [press@github.com](mailto:press@github.com)

#### [How do we define a code error?](https://github.blog/news-insights/research/does-github-copilot-improve-code-quality-heres-what-the-data-says/#how-do-we-define-a-code-error)

In this study, we defined code errors as any code that reduces the ability for the code to be easily understood. This did not include functional errors that would prevent the code from operating as intended, but instead errors that represent poor coding practices. These code errors were derived from academic literature on code readability[1](https://github.blog/news-insights/research/does-github-copilot-improve-code-quality-heres-what-the-data-says/#fn-81151-1 "Read footnote.") and code complexity[2](https://github.blog/news-insights/research/does-github-copilot-improve-code-quality-heres-what-the-data-says/#fn-81151-2 "Read footnote."). The code errors were used in the rubric provided during the code review. They included: inconsistent naming, unclear identifiers, excessive line length, excessive whitespace, missing documentation, repeated code, excessive branching or loop depth, insufficient separation of functionality, and variable complexity.

_**Acknowledgments:** we’d like to thank Lizzie Redford, Ph.D. and [Sida Peng, Ph.D.](https://www.microsoft.com/en-us/research/people/sidpeng/) for their support on the study design and statistical analysis of this research._

**Ready to build high-quality code quickly?**

[Get started with GitHub Copilot >](https://github.com/features/copilot)

#### [Notes](https://github.blog/news-insights/research/does-github-copilot-improve-code-quality-heres-what-the-data-says/#notes)

* * *

1.    Raymond P.L. Buse and Westley R. Weimer. 2008. A metric for software readability. In Proceedings of the 2008 international symposium on Software testing and analysis (ISSTA ’08). Association for Computing Machinery, New York, NY, USA, 121–130. https://doi.org/10.1145/1390630.1390647[↩](https://github.blog/news-insights/research/does-github-copilot-improve-code-quality-heres-what-the-data-says/#fnref-81151-1 "Return to main content.")
2.    D. Beyer and A. Fararooy, “A Simple and Effective Measure for Complex Low-Level Dependencies,” 2010 IEEE 18th International Conference on Program Comprehension, Braga, Portugal, 2010, pp. 80-83, doi: 10.1109/ICPC.2010.49.

 keywords: {Software measurement;Lab-on-a-chip;Size measurement;Length measurement;Application software;Software systems;Frequency;Stability;Guidelines;Program processors;Software Measure;Dependency Analysis;Refactoring;Program Understanding},[↩](https://github.blog/news-insights/research/does-github-copilot-improve-code-quality-heres-what-the-data-says/#fnref-81151-2 "Return to main content.")

## Written by

![Image 5: Jared Bauer](https://avatars.githubusercontent.com/u/5274164?v=4&s=200)

Staff Researcher, GitHub

## Explore more from GitHub

![Image 6: Docs](https://github.blog/wp-content/uploads/2024/07/Icon-Circle.svg)

### Docs

Everything you need to master GitHub, all in one place.

[Go to Docs](https://docs.github.com/)

![Image 7: GitHub](https://github.blog/wp-content/uploads/2024/07/recirculation-github-icon.svg)

### GitHub

Build what’s next on GitHub, the place for anyone from anywhere to build anything.

[Start building](https://github.com/)

![Image 8: Customer stories](https://github.blog/wp-content/uploads/2024/07/Icon_da43dc.svg)

### Customer stories

Meet the companies and engineering teams that build with GitHub.

[Learn more](https://github.com/customer-stories)

![Image 9: GitHub Universe 2024](https://github.blog/wp-content/uploads/2024/04/Icon.svg)

### GitHub Universe 2024

Get tickets to the 10th anniversary of our global developer event on AI, DevEx, and security.

[Get tickets](https://githubuniverse.com/?utm_source=Blog&utm_medium=GitHub&utm_campaign=blog-module)