---
title: "Polyglot AST: Towards Enabling Polyglot Code Analysis"
type: source
created: "2026-07-29T16:52:24.119541"
source: "https://www.computer.org/csdl/proceedings-article/iceccs/2023/400400a116/1ShzlzeWZHO"
word_count: 879
tags: [research-source, web]
anchor_id: "d9aa4b6c5"
---
Opens in a new window Opens an external website Opens an external website in a new window

This website utilizes technologies such as cookies to enable essential site functionality, as well as for analytics, personalization, and targeted advertising. To learn more, view the following link: [Privacy Policy](https://www.ieee.org/security-privacy.html)

Manage Preferences 

*   ![Image 2: CSDL Logo](https://csdl-images.ieeecomputer.org/website/csdl-logos/logo-white.png)    
*   [Join Us](https://www.ieee.org/profile/public/createwebaccount/showCreateAccount.html?sourceCode=cs&autoSignin=Y&signinurl=https://www.computer.org/wp-json/global/login&url=https://www.computer.org/wp-json/global/login)
*   [Sign In](javascript: void(0))
*   [My Subscriptions](https://www.computer.org/csdl/my-subscriptions)
*   [Magazines](https://www.computer.org/csdl/magazines)
*   [Journals](https://www.computer.org/csdl/journals)
*   [Video Library](https://www.computer.org/csdl/video-library)
*   [Conference Proceedings](https://www.computer.org/csdl/proceedings)
*   [Individual CSDL Subscriptions](javascript: void(0);)
*   [Institutional CSDL Subscriptions](https://www.computer.org/digital-library/institutional-subscriptions)
*   [Resources](javascript: void(0);)
    *   [Career Center](https://jobs.computer.org/)
    *   [Tech News](https://www.computer.org/publications/tech-news)
    *   [Resource Center](https://www.computer.org/resources)
    *   [Press Room](https://www.computer.org/press-room)
    *   [Advertising](https://www.computer.org/advertising)
    *   [Librarian Resources](https://www.computer.org/digital-library/librarian-resources)

*   [IEEE.org](https://www.ieee.org/)
*   [IEEE CS Standards](https://www.computer.org/volunteering/boards-and-committees/standards-activities/home)
*   [Career Center](https://jobs.computer.org/)
*   [About Us](https://www.computer.org/about)
*   [Subscribe to Newsletter](https://www.computer.org/resources/newsletters?source=utility)

*   [0](javascript: void(0);)
*   [Sign In](javascript: void(0);)

Toggle navigation[![Image 3: IEEE Computer Society Digital Library](https://csdl-images.ieeecomputer.org/website/csdl-logos/IEEE-CS_DigitalLibrary_LogoTM_White.svg)![Image 4: IEEE Computer Society Digital Library](https://csdl-images.ieeecomputer.org/website/csdl-logos/IEEE-CS_DigitalLibrary_LogoTM_White.svg)](https://www.computer.org/csdl/)

[![Image 5: IEEE Computer Society](https://csdl-images.ieeecomputer.org/website/csdl-logos/cs-logo.svg)](https://www.computer.org/)[![Image 6: IEEE](https://csdl-images.ieeecomputer.org/website/csdl-logos/ieee-logo.svg)](https://www.ieee.org/)

*   [My Subscriptions](https://www.computer.org/csdl/my-subscriptions)
*   Browse Content
*   Resources

 All 

[0](https://www.computer.org/csdl)

![Image 7: Conference Cover Image](https://csdl-images.ieeecomputer.org/website/default-covers/proceedings/proceedings.jpg)

*   [Previous](https://www.computer.org/csdl/proceedings-article/iceccs/2023/400400a108/1ShznrcEPjW "Previous Article")[Next](https://www.computer.org/csdl/proceedings-article/iceccs/2023/400400a126/1ShzoeiYJlS "Next Article")
*   [Table of Contents](https://www.computer.org/csdl/proceedings/iceccs/2023/1ShzkUXTIsg)
*   [Similar Articles](https://www.computer.org/csdl)

1.   [Home](https://www.computer.org/csdl/home)
2.   [Proceedings](https://www.computer.org/csdl/proceedings)
3.   [ICECCS](https://www.computer.org/csdl/proceedings/1000271)
4.   [ICECCS 2023](https://www.computer.org/csdl/proceedings/iceccs/2023/1ShzkUXTIsg)

2023 27th International Conference on Engineering of Complex Computer Systems (ICECCS)

# Polyglot AST: Towards Enabling Polyglot Code Analysis

Year: 2023, Pages: 116-125

DOI Bookmark: [10.1109/ICECCS59891.2023.00023](https://doi.ieeecomputersociety.org/10.1109/ICECCS59891.2023.00023)

#### Authors

[Philémon Houdaille](https://www.computer.org/csdl/search/default?type=author&givenName=Phil%C3%A9mon&surname=Houdaille), Univ. Rennes, IRISA, INRIA,Rennes,France

[Djamel Eddine Khelladi](https://www.computer.org/csdl/search/default?type=author&givenName=Djamel%20Eddine&surname=Khelladi), Univ. Rennes, IRISA, INRIA,CNRS,Rennes,France

[Romain Briend](https://www.computer.org/csdl/search/default?type=author&givenName=Romain&surname=Briend), Univ. Rennes, ESIR,Rennes,France

[Robbert Jongeling](https://www.computer.org/csdl/search/default?type=author&givenName=Robbert&surname=Jongeling), Mälardalen University,Västerås,Sweden

[Benoit Combemale](https://www.computer.org/csdl/search/default?type=author&givenName=Benoit&surname=Combemale), Univ. Rennes, IRISA, INRIA,Rennes,France

[Download PDF](javascript:void(0))

 SHARE ARTICLE 

 Generate Citation 

* * *

#### Abstract

Today, a plethora of programming languages exists, each better suited for a particular concern. For example, Python is suited for data analysis but not web development, whereas JavaScript is the inverse. As software complexity grows and needs to address multiple concerns, different programming languages are often used in combination, despite the burden of bridging them (e.g., using Java Native Interface). Polyglot programming emerged as a solution allowing the seamless mixing of multiple programming languages. GraalVM and PolyNote are examples of runtimes allowing polyglot programming. However, there is a striking lack of support at design time for building and analyzing polyglot code. To the best of our knowledge, there is no uniform language-agnostic way of reasoning over multiple languages to provide seamless code analysis, since each language comes with its own form of Abstract Syntax Trees (AST). In this paper, we present an approach to build a uniform yet polyglot AST over polyglot code, so that it is easier to perform global analysis. We first motivate this challenge and identify the main requirements for building a polyglot AST. We then propose a proof of concept implementation of our solutions on GraalVM’s polyglot API. On top of the polyglot AST, we demonstrate the ability to implement several polyglot-specific analysis services, namely auto-completion, consistency checking, type inference, and rename refactoring. Our evaluation on three polyglot projects taken from GitHub, and involving JavaScript and Python code, shows that we can build a polyglot AST without significant overhead. We also demonstrate the usefulness of the polyglot analysis services through the provided automation, as well as their scalability.

Like what you’re reading?

_Already a member?_ Sign In

 Non-Member 

36.00

 Member 

16.00

 Add to Cart  Sign In 

 Get this article **FREE** with a [new membership](https://www.computer.org/membership/join)! 

* * *

#### Similar Articles

*   [Automatically Extracting Instances of Code Change Patterns with AST Analysis](https://www.computer.org/csdl/proceedings-article/icsm/2013/4981a388/12OmNrIaelo)

2013 IEEE International Conference on Software Maintenance (ICSM)
*   [Translating Gaussian03 AST into DLTK AST](https://www.computer.org/csdl/proceedings-article/gcc/2009/3766a050/12OmNy2rRZz)

2009 Eighth International Conference on Grid and Cooperative Computing (GCC)
*   [Extensible Polyglot Programming Support in Existing Component Frameworks](https://www.computer.org/csdl/proceedings-article/seaa/2011/06068329/12OmNzuZUyU)

2011 37th EUROMICRO Conference on Software Engineering and Advanced Applications
*   [AST-Transformer: Encoding Abstract Syntax Trees Efficiently for Code Summarization](https://www.computer.org/csdl/proceedings-article/ase/2021/033700b193/1AjT5UWEG52)

2021 36th IEEE/ACM International Conference on Automated Software Engineering (ASE)
*   [AST-Trans: Code Summarization with Efficient Tree-Structured Attention](https://www.computer.org/csdl/proceedings-article/icse/2022/922100a150/1EmrVKRariU)

2022 IEEE/ACM 44th International Conference on Software Engineering (ICSE)
*   [Polyglot and Distributed Software Repository Mining with Crossflow](https://www.computer.org/csdl/proceedings-article/msr/2020/751700a374/1O8eNPjaxrO)

2020 IEEE/ACM 17th International Conference on Mining Software Repositories (MSR)
*   [ACER: An AST-based Call Graph Generator Framework](https://www.computer.org/csdl/proceedings-article/scam/2023/050600a254/1T3d2JuaKOY)

2023 IEEE 23rd International Working Conference on Source Code Analysis and Manipulation (SCAM)
*   [DAG-based Scheduling with Resource Sharing for Multi-task Applications in a Polyglot GPU Runtime](https://www.computer.org/csdl/proceedings-article/ipdps/2021/406600a111/1uOw6GhyjqE)

2021 IEEE International Parallel and Distributed Processing Symposium (IPDPS)
*   [BabelRTS: Polyglot Regression Test Selection](https://www.computer.org/csdl/journal/ts/2025/05/10944548/25qHVvDVwcg)

IEEE Transactions on Software Engineering
*   [Towards Analyzing N-Language Polyglot Programs](https://www.computer.org/csdl/proceedings-article/saner/2026/858200a992/2hNePJTltvy)

2026 IEEE International Conference on Software Analysis, Evolution and Reengineering (SANER)

![Image 8: IEEE Computer Society logo](https://ieeecs-media.computer.org/wp-media/2022/04/28195553/IEEE-CS_Logo-177x61-2x-orange-white.png)

[Sign up for our newsletter](https://www.computer.org/resources/newsletters "Newsletter Sign Up")

[![Image 9: Facebook](https://cdn.computer.org/common/images/icons/Icon_Facebook.png)](https://www.facebook.com/ieeecomputersociety)

[![Image 10: Twitter](https://cdn.computer.org/common/images/icons/Icon_Twitter-x.png)](https://www.twitter.com/computersociety)

[![Image 11: LinkedIn](https://cdn.computer.org/common/images/icons/Icon_LinkedIn.png)](https://www.linkedin.com/company/8433838?trk=vsrp_companies_res_name&trkInfo=VSRPsearchId%3A33726151422570149105%2CVSRPtargetId%3A8433838%2CVSRPcmpt%3Aprimary)

[![Image 12: Instagram](https://cdn.computer.org/common/images/icons/Icon_Instagram.png)](https://www.instagram.com/ieee_computer_society/)

[![Image 13: YouTube](https://cdn.computer.org/common/images/icons/Icon_YouTube.png)](https://www.youtube.com/user/ieeeComputerSociety)

IEEE COMPUTER SOCIETY

*   [About Us](https://www.computer.org/about)
*   [Board of Governors](https://www.computer.org/volunteering/board-of-governors)
*   [Newsletters](https://www.computer.org/resources/newsletters)
*   [Press Room](https://www.computer.org/press-room)
*   [IEEE Support Center](https://supportcenter.ieee.org/)
*   [Contact Us](https://www.computer.org/about/contact)

DIGITAL LIBRARY

*   [Magazines](https://www.computer.org/csdl/magazines)
*   [Journals](https://www.computer.org/csdl/journals)
*   [Conference Proceedings](https://www.computer.org/csdl/proceedings)
*   [Video Library](https://www.computer.org/csdl/video-library)

COMPUTING RESOURCES

*   [Jobs Board](https://jobs.computer.org/)
*   [Courses & Certifications](https://www.computer.org/education)
*   [Webinars](https://www.computer.org/video-library)
*   [Podcasts](https://www.computer.org/resources/podcasts)
*   [Tech News](https://www.computer.org/publications/tech-news)
*   [Membership](https://www.computer.org/membership/)

COMMUNITY RESOURCES

*   [Conference Organizers](https://www.computer.org/conferences/organize-a-conference/organizer-resources)
*   [Authors](https://www.computer.org/publications/author-resources)
*   [Chapters](https://www.computer.org/communities/professional-chapters/resources)
*   [Communities](https://www.computer.org/communities)

BUSINESS SOLUTIONS

*   [Corporate Partnerships](https://www.computer.org/corporate-programs)
*   [Conference Sponsorships & Exhibits](https://www.computer.org/advertising-and-sponsorship-opportunities/conference-sponsorship-and-exhibit-sales?source=advertise)
*   [Advertising](https://www.computer.org/advertising-and-sponsorship-opportunities)
*   [Recruiting](https://www.computer.org/advertising/recruitment)
*   [Digital Library Institution Subscriptions](https://www.computer.org/digital-library/institutional-subscriptions)

POLICIES

*   [Privacy](https://www.ieee.org/security-privacy.html)
*   [Accessibility Statement](https://www.ieee.org/accessibility-statement.html)
*   [IEEE Nondiscrimination Policy](https://www.ieee.org/nondiscrimination)
*   [XML Sitemap](https://www.computer.org/sitemap_index.xml)

Copyright 2026 IEEE - All rights reserved. A public charity, IEEE is the world’s largest technical professional organization dedicated to advancing technology for the benefit of humanity.