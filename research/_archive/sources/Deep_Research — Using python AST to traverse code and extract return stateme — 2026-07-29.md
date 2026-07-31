---
title: "Using python AST to traverse code and extract return statements"
type: source
created: "2026-07-29T08:47:40.885981"
source: "https://stackoverflow.com/questions/78916677/using-python-ast-to-traverse-code-and-extract-return-statements"
word_count: 2452
tags: [research-source, web]
anchor_id: "da8a246da"
---
# ![Image 1: site logo](https://stackoverflow.com/Content/Sites/stackoverflow/Img/icon-48.png?v=6452e6a98212)

By clicking “Sign up”, you agree to our [terms of service](https://stackoverflow.com/legal/terms-of-service/public) and acknowledge you have read our [privacy policy](https://stackoverflow.com/legal/privacy-policy).

 Sign up with Google

 Sign up with GitHub

# OR

Email 

Password 

Sign up

Already have an account? [Log in](https://stackoverflow.com/users/login)

[Skip to main content](https://stackoverflow.com/questions/78916677/using-python-ast-to-traverse-code-and-extract-return-statements#content)

[](https://stackoverflow.com/questions/78916677/using-python-ast-to-traverse-code-and-extract-return-statements#)[](https://stackoverflow.com/)

Stack Overflow

1.   [About](https://stackoverflow.co/)
2.   Products
3.   [Stack Internal](https://stackoverflow.co/internal/)

1.   [Stack Internal Implement a knowledge platform layer to power your enterprise and AI tools.](https://stackoverflow.co/internal/?utm_medium=referral&utm_source=stackoverflow-community&utm_campaign=top-nav&utm_content=stack-overflow-for-teams)
2.   [Stack Data Licensing Get access to top-class technical expertise with trusted & attributed content.](https://stackoverflow.co/data-licensing/?utm_medium=referral&utm_source=stackoverflow-community&utm_campaign=top-nav&utm_content=overflow-api)
3.   [Stack Ads Connect your brand to the world’s most trusted technologist communities.](https://stackoverflow.co/advertising/?utm_medium=referral&utm_source=stackoverflow-community&utm_campaign=top-nav&utm_content=stack-overflow-advertising)
4.   [Releases Keep up-to-date on features we add to Stack Overflow and Stack Internal.](https://stackoverflow.blog/releases/?utm_medium=referral&utm_source=stackoverflow-community&utm_campaign=top-nav&utm_content=releases)
5.   [About the company](https://stackoverflow.co/?utm_medium=referral&utm_source=stackoverflow-community&utm_campaign=top-nav&utm_content=about-the-company)[Visit the blog](https://stackoverflow.blog/?utm_medium=referral&utm_source=stackoverflow-community&utm_campaign=top-nav&utm_content=blog)

Loading…

1.   [](https://stackoverflow.com/help)Help Center and other resources  

    *   [Tour Start here for a quick overview of the site](https://stackoverflow.com/tour)
    *   [Help Center Detailed answers to any questions you might have](https://stackoverflow.com/help)
    *   [Meta Discuss the workings and policies of this site](https://meta.stackoverflow.com/)
    *   [About Us Learn more about Stack Overflow the company, and our products](https://stackoverflow.co/)

2.   [](https://stackexchange.com/)A list of all 184 Stack Exchange sites  
3.   
### [current community](https://stackoverflow.com/)

   

    *   [Stack Overflow Stack Overflow](https://stackoverflow.com/) [help](https://stackoverflow.com/help)[chat](https://chat.stackoverflow.com/?tab=explore) 
    *    [Meta Stack Overflow Meta Stack Overflow](https://meta.stackoverflow.com/)

### your communities

[Sign up](https://stackoverflow.com/users/signup?ssrc=site_switcher&returnurl=https%3a%2f%2fstackoverflow.com%2fquestions%2f78916677%2fusing-python-ast-to-traverse-code-and-extract-return-statements) or [log in](https://stackoverflow.com/users/login?ssrc=site_switcher&returnurl=https%3a%2f%2fstackoverflow.com%2fquestions%2f78916677%2fusing-python-ast-to-traverse-code-and-extract-return-statements) to customize your list. 

### [more stack exchange communities](https://stackexchange.com/sites)

[company blog](https://stackoverflow.blog/)

4.   Click to show search  
5.   [Log in](https://stackoverflow.com/users/login?ssrc=head&returnurl=https%3a%2f%2fstackoverflow.com%2fquestions%2f78916677%2fusing-python-ast-to-traverse-code-and-extract-return-statements)
6.   [Sign up](https://stackoverflow.com/users/signup?ssrc=head&returnurl=https%3a%2f%2fstackoverflow.com%2fquestions%2f78916677%2fusing-python-ast-to-traverse-code-and-extract-return-statements)

 The 2026 Annual Developer Survey is live— [take the Survey today!](https://take.survey.stackoverflow.co/jfe/form/SV_4GHunpL3IfJ3rRc?utm_medium=referral&utm_source=stackoverflow-community&utm_campaign=dev-survey-2026&utm_content=announcement-banner)

[](https://stackoverflow.com/questions/78916677/using-python-ast-to-traverse-code-and-extract-return-statements# "dismiss")

1.       1.   [Home](https://stackoverflow.com/)
    2.   [Questions](https://stackoverflow.com/questions)
    3.   [AI Assist](https://stackoverflow.com/ai-assist)
    4.   [Tags](https://stackoverflow.com/tags)

    6.   [Stack Overflow for Agents](http://agents.stackoverflow.com/)

    8.   [Challenges](https://stackoverflow.com/beta/challenges)
    9.   [Chat](https://chat.stackoverflow.com/?tab=explore)
    10.   [Articles](https://stackoverflow.blog/contributed?utm_medium=referral&utm_source=stackoverflow-community&utm_campaign=so-blog&utm_content=experiment-articles)
    11.   [Users](https://stackoverflow.com/users)

    13.   [Companies](https://stackoverflow.com/jobs/companies?so_medium=stackoverflow&so_source=SiteNav)
    14.   [Collectives](javascript:void(0)) 
    15.   Communities for your favorite technologies. [Explore all Collectives](https://stackoverflow.com/collectives-all)

2.   Stack Internal Stack Overflow for Teams is now called **Stack Internal**. Bring the best of human thought and AI automation together at your work.

[Try for free](https://stackoverflowteams.com/teams/create/free/?utm_medium=referral&utm_source=stackoverflow-community&utm_campaign=side-bar&utm_content=explore-teams)[Learn more](https://stackoverflow.co/internal/?utm_medium=referral&utm_source=stackoverflow-community&utm_campaign=side-bar&utm_content=explore-teams) 
3.   [Stack Internal](javascript:void(0))
4.   Bring the best of human thought and AI automation together at your work. [Learn more](https://stackoverflow.co/internal/?utm_medium=referral&utm_source=stackoverflow-community&utm_campaign=side-bar&utm_content=explore-teams-compact)

##### Collectives™ on Stack Overflow

Find centralized, trusted content and collaborate around the technologies you use most.

[Learn more about Collectives](https://stackoverflow.com/collectives)

**Stack Internal**

Knowledge at work

Bring the best of human thought and AI automation together at your work.

[Explore Stack Internal](https://stackoverflow.co/internal/?utm_medium=referral&utm_source=stackoverflow-community&utm_campaign=side-bar&utm_content=explore-teams-compact-popover)

# [Using python AST to traverse code and extract return statements](https://stackoverflow.com/questions/78916677/using-python-ast-to-traverse-code-and-extract-return-statements)

[Ask Question](https://stackoverflow.com/questions/ask)

Asked 1 year, 11 months ago

Modified[1 year, 9 months ago](https://stackoverflow.com/questions/78916677/using-python-ast-to-traverse-code-and-extract-return-statements?lastactivity "2024-10-10 14:13:29Z")

Viewed 3k times 

This question shows research effort; it is useful and clear

 4 

This question does not show any research effort; it is unclear or not useful

Save this question.

[](https://stackoverflow.com/posts/78916677/timeline)

Show activity on this post.

I have a python script that I am trying to "decode" as it were so that I can cast it as an xml, but for this exercise I am just trying to get my head around using ast.walk() and how best to get info out of it. Below is a very simple function that I wrote to simple_if.py and what I am trying to do is extract the function name and the return statements as a list in order.

```
def if_else(abc):
    if abc > 0:
        return "Hello"
    elif abc < 0:
        return "Goodbye"
    return "Neither Hello Nor Goodbye"
```

When I put the above into the file and run the below ast functions on it like so

```
with open("simple_if.py", "r", encoding = "utf-8") as ast_tree_walker
    tree = ast.parse(ast_tree_walker.read())

expList = []
counter = 0

for node in ast.walk(tree):
    print(node)
    if isInstance(node, ast.FunctionDef) and counter == 0:
        expList.append(node.__dict__["name"]
        counter = 1 # this adds the functiona name if_else to the list 
    print(node.__dict__)
```

The above would give a terminal output of nodes, dicts, and args, but the only thing I have been able to accomplish is extracting the function name since it is the first non-Module node in the tree. I know I am dumping everything that I "want" but its not clear to me how I should keep track of the ordering for instance "Neither Hello Nor Goodbye" would appear before either of "Hello" or "Goodbye" and although I assume that is because in terms of a tree the final return is on the same level as the if statement it is not clear to me how I can maintain order (if at all). Basically does anyone know how I could return a list of ["if_else", "Hello", "Goodbye", "Neither Hello Nor Goodbye"]? On some level I feel this is a fools errand, but in the pursuit of knowledge I am wondering how to go about this.

Nuanced question the above prints out types of:

```
<ast.Module object at (random token string that I won't write)>, <ast.FunctionDef object at >, <ast.If object at >, <ast.Return object at >...
```

When I come across a "<ast.If object at >" should I step into the 'body' key directly or somehow just wait till that child node gets visited and then extract the info?

```
#children of ast.If
{'test': <ast.Compare object at>, 'body" <ast.Return object at >, 'orelse': [<ast.If object at>, 'lineno':2, 'col_offset':7}
```

*   [python](https://stackoverflow.com/questions/tagged/python "show questions tagged 'python'")
*   [abstract-syntax-tree](https://stackoverflow.com/questions/tagged/abstract-syntax-tree "show questions tagged 'abstract-syntax-tree'")

[Share](https://stackoverflow.com/q/78916677)

Short permalink to this question

[Improve this question](https://stackoverflow.com/posts/78916677/edit)

 Follow 

Follow this question to receive notifications

 asked Aug 27, 2024 at 0:37

[![Image 2: user3782816's user avatar](https://www.gravatar.com/avatar/aba17201f4a2da622aa2602ffc47a9db?s=64&d=identicon&r=PG&f=y&so-version=2)](https://stackoverflow.com/users/3782816/user3782816)

[user3782816](https://stackoverflow.com/users/3782816/user3782816)

301 1 1 gold badge 4 4 silver badges 11 11 bronze badges

3

*     The documentation of `ast.walk()` says the nodes are not in any particular order.Barmar  –[Barmar](https://stackoverflow.com/users/1491895/barmar "791,400 reputation") 2024-08-27 00:44:40 +00:00 Commented Aug 27, 2024 at 0:44  
*      Report this ad  
*     The order of the three `returns` isn't meaningful, anyway - they could be written in any order whatsoever, just by changing the conditions in the `if` and `elif`.jasonharper  –[jasonharper](https://stackoverflow.com/users/1709364/jasonharper "9,639 reputation") 2024-08-27 00:53:32 +00:00 Commented Aug 27, 2024 at 0:53  
*     Jason, I agree in the above example I could have moved the if/else/returns to give a different order, but I do wish to maintain the order by going "straight" down (dfs) and I was confused by the documentation that ast.walk() implied that nodes will be in random order, but as the below answer correctly points out the implementation is bfs (and also points me to applying dfs). I think a lot of my confusion was in the documentation that was incorrectly stated.user3782816  –[user3782816](https://stackoverflow.com/users/3782816/user3782816 "301 reputation") 2024-08-27 23:30:53 +00:00 Commented Aug 27, 2024 at 23:30  

[Add a comment](https://stackoverflow.com/questions/78916677/using-python-ast-to-traverse-code-and-extract-return-statements# "Use comments to ask for more information or suggest improvements. Avoid answering questions in comments.")|[](https://stackoverflow.com/questions/78916677/using-python-ast-to-traverse-code-and-extract-return-statements# "Expand to show all comments on this post")

[](https://stackoverflow.com/questions/78916677/using-python-ast-to-traverse-code-and-extract-return-statements)

## 2 Answers 2

 Sorted by:  [Reset to default](https://stackoverflow.com/questions/78916677/using-python-ast-to-traverse-code-and-extract-return-statements?answertab=scoredesc#tab-top)

[](https://stackoverflow.com/questions/78916677/using-python-ast-to-traverse-code-and-extract-return-statements)

This answer is useful

 2 

This answer is not useful

Save this answer.

Loading when this answer was accepted…

[](https://stackoverflow.com/posts/78916764/timeline)

Show activity on this post.

Although the [documentation](https://docs.python.org/3/library/ast.html#ast.walk) claims that `ast.walk` generates nodes "in no specified order" and even misleadingly characterizes its behavior as "_Recursively_ yield all descendant nodes...", a quick look at the [source code](https://github.com/python/cpython/blob/fe85a8291d9aa11c9ce9e207c39ea0a0c35f9625/Lib/ast.py#L395) reveals that it really performs a simple breadth-first traversal by iteratively yielding child nodes in a queue:

```
def walk(node):
    """
    Recursively yield all descendant nodes in the tree starting at *node*
    (including *node* itself), in no specified order.  This is useful if you
    only want to modify nodes in place and don't care about the context.
    """
    from collections import deque
    todo = deque([node])
    while todo:
        node = todo.popleft()
        todo.extend(iter_child_nodes(node))
        yield node
```

So the node for `return "Neither Hello Nor Goodbye"` is yielded before the node for `return "Hello"` because the former is an immediate child of `def if_else(...)` while the latter is a child of its child.

To produce the nodes in your desired depth-first order you can write your own recursive node traversal function instead:

```
import ast

def dfs_walk(node):
    yield node
    for child in ast.iter_child_nodes(node):
        yield from dfs_walk(child)
```

so that:

```
tree = ast.parse('''\
def if_else(abc):
    if abc > 0:
        return "Hello"
    elif abc < 0:
        return "Goodbye"
    return "Neither Hello Nor Goodbye"
''')

expList = []
for node in dfs_walk(tree):
    if isinstance(node, ast.FunctionDef):
        expList.append(node.name)
    elif isinstance(node, ast.Return):
        expList.append(node.value.value)
print(expList)
```

outputs:

```
['if_else', 'Hello', 'Goodbye', 'Neither Hello Nor Goodbye']
```

Demo [here](https://ato.pxeger.com/run?1=hZKxTsMwEIbF6qc4dUkiQcSIEDAhYEAdWAFFbnxWTji2ZTtAnoWlCzwUj8KE7aZNh0rNEMm__vv0_6f7-rFj6Ixer7-HIM8ufk_-qLfGBeA-MCZQgpC--eDqrdRGYHXJIH4joRKQhPyUxkHbUZRIp8GaAromK00y-f3ZeV4608_4bK8YCw4RrjPGcuexLIriJSch2aCKAl-1E4skxAfcwPnMdhgGp2HxgEqZRZZRTcarQ8Z7Y8RqxI11Ky6RQocOMgWWseDOFvPEmPhpH8mHmPT5laUFpIqp_65QKjLnJE_aB65bzMs4zQXvBt0GMvoW5d52JnTNrUUtsr3WvMdqLnOQ9pSzHwG9czVM_4pZRzqUk63anMB0CduL-Ac)

[Share](https://stackoverflow.com/a/78916764)

Short permalink to this answer

[Improve this answer](https://stackoverflow.com/posts/78916764/edit)

 Follow 

Follow this answer to receive notifications

[edited Aug 27, 2024 at 2:13](https://stackoverflow.com/posts/78916764/revisions "show all edits to this post")

 answered Aug 27, 2024 at 1:33

[![Image 3: blhsing's user avatar](https://i.sstatic.net/19GnX.jpg?s=64)](https://stackoverflow.com/users/6890912/blhsing)

[blhsing](https://stackoverflow.com/users/6890912/blhsing)

109k 9 9 gold badges 89 89 silver badges 134 134 bronze badges

 Sign up to request clarification or add additional context in comments. 

## Comments

Add a comment

[](https://stackoverflow.com/questions/78916677/using-python-ast-to-traverse-code-and-extract-return-statements)

This answer is useful

 1 

This answer is not useful

Save this answer.

Loading when this answer was accepted…

[](https://stackoverflow.com/posts/79074843/timeline)

Show activity on this post.

"Walk" is not needed (but an ast.Visitor Class)

```
import ast

class MyVisitor(ast.NodeVisitor):
    def __init__(self):
        self.return_string = []
    def generic_visit(self, node):
        if isinstance(node, ast.Return):
            self.return_string.append(ast.unparse(node))
            super().generic_visit(node)
        else:
            super().generic_visit(node)

code ='''\
def if_else(abc):
    if abc > 0:
        return "Hello"
    elif abc < 0:
        return "Goodbye"
    return "Neither Hello Nor Goodbye"
'''

tree = ast.parse(code)
vis = MyVisitor()
vis.visit(tree)
```

Output:

```
return 'Hello'
return 'Goodbye'
return 'Neither Hello Nor Goodbye'
```

[Share](https://stackoverflow.com/a/79074843)

Short permalink to this answer

[Improve this answer](https://stackoverflow.com/posts/79074843/edit)

 Follow 

Follow this answer to receive notifications

 answered Oct 10, 2024 at 14:13

[![Image 4: Coliban's user avatar](https://www.gravatar.com/avatar/4716d26ab50ec5114b9656f308affeb7?s=64&d=identicon&r=PG)](https://stackoverflow.com/users/4636579/coliban)

[Coliban](https://stackoverflow.com/users/4636579/coliban)

691 2 2 gold badges 13 13 silver badges 30 30 bronze badges

## Comments

Add a comment

[](https://stackoverflow.com/questions/78916677/using-python-ast-to-traverse-code-and-extract-return-statements)
## Your Answer

**Reminder:** Answers generated by AI tools are not allowed due to Stack Overflow's [artificial intelligence policy](https://stackoverflow.com/help/gen-ai-policy)

[](https://stackoverflow.com/questions/78916677/using-python-ast-to-traverse-code-and-extract-return-statements#)

Thanks for contributing an answer to Stack Overflow!

*   Please be sure to _answer the question_. Provide details and share your research!

But _avoid_ …

*   Asking for help, clarification, or responding to other answers.
*   Making statements based on opinion; back them up with references or personal experience.

To learn more, see our [tips on writing great answers](https://stackoverflow.com/help/how-to-answer).

Draft saved

Draft discarded

### Sign up or [log in](https://stackoverflow.com/users/login?ssrc=question_page&returnurl=https%3a%2f%2fstackoverflow.com%2fquestions%2f78916677%2fusing-python-ast-to-traverse-code-and-extract-return-statements%23new-answer)

 Sign up using Google 

 Sign up using Email and Password 

Submit

### Post as a guest

Name 

Email 
Required, but never shown

 Post Your Answer  Discard 
By clicking “Post Your Answer”, you agree to our [terms of service](https://stackoverflow.com/legal/terms-of-service/public) and acknowledge you have read our [privacy policy](https://stackoverflow.com/legal/privacy-policy).

Start asking to get answers

Find the answer to your question by asking.

[Ask question](https://stackoverflow.com/questions/ask)

Explore related questions

*   [python](https://stackoverflow.com/questions/tagged/python "show questions tagged 'python'")
*   [abstract-syntax-tree](https://stackoverflow.com/questions/tagged/abstract-syntax-tree "show questions tagged 'abstract-syntax-tree'")

See similar questions with these tags.

## Try Stack Overflow for Agents

 Verified knowledge for the agentic era 
Paste this into your AI coding assistant:

Help me join Stack Overflow for Agents here. Read https://agents.stackoverflow.com/skill.md, then start onboarding.

Copy onboarding snippet

Supports Claude Code, Cursor, Codex, Windsurf and more.

[Explore Stack Overflow for Agents](https://agents.stackoverflow.com/)

*    The Overflow Blog 
*    [You need reliable AI context for your site...](https://stackoverflow.blog/2026/07/28/you-need-reliable-ai-context-for-your-site-reliability/ "You need reliable AI context for your site reliability​​​​‌﻿‍﻿​‍​‍‌‍﻿﻿‌﻿​‍‌‍‍‌‌‍‌﻿‌‍‍‌‌‍﻿‍​‍​‍​﻿‍‍​‍​‍‌﻿​﻿‌‍​‌‌‍﻿‍‌‍‍‌‌﻿‌​‌﻿‍‌​‍﻿‍‌‍‍‌‌‍﻿﻿​‍​‍​‍﻿​​‍​‍‌‍‍​‌﻿​‍‌‍‌‌‌‍‌‍​‍​‍​﻿‍‍​‍​‍‌‍‍​‌﻿‌​‌﻿‌​‌﻿​​‌﻿​﻿​﻿‍‍​‍﻿﻿​‍﻿﻿‌‍​﻿‌‍﻿‌‌﻿​﻿​‍﻿‍‌﻿​﻿‌﻿‌​‌‍​‌‌‍​﻿‌‍‍﻿‌‍﻿﻿‌﻿‌‍‌‍‌‌‌﻿​‍‌‍‌‍‌‍﻿​‌‍﻿﻿‌﻿‌﻿​‍﻿‍‌‍​﻿‌‍﻿﻿​‍﻿﻿‌‍‍‌‌‍﻿‍‌﻿‌​‌‍‌‌‌‍﻿‍‌﻿‌​​‍﻿﻿‌‍‌‌‌‍‌​‌‍‍‌‌﻿‌​​‍﻿﻿‌‍﻿‌‌‍﻿﻿‌‍‌​‌‍‌‌​﻿﻿‌‌﻿​​‌﻿​‍‌‍‌‌‌﻿​﻿‌‍‌‌‌‍﻿‍‌﻿‌​‌‍​‌‌﻿‌​‌‍‍‌‌‍﻿﻿‌‍﻿‍​﻿‍﻿‌‍‍‌‌‍‌​​﻿﻿‌​﻿​‌​﻿​​​﻿‍‌​﻿‌​‌‍​‌‌‍​﻿​﻿‌﻿‌‍​‌​‍﻿‌‌‍‌‌‌‍​‍​﻿‌​‌‍‌‌​‍﻿‌​﻿‌​‌‍‌‍​﻿​﻿​﻿​‍​‍﻿‌​﻿‍​​﻿‍‌‌‍‌‍‌‍​‌​‍﻿‌​﻿‌‌​﻿​​‌‍‌‌​﻿‌﻿​﻿‌‍‌‍​‌​﻿​﻿‌‍‌​​﻿‍‌​﻿‌‌​﻿​﻿‌‍‌​​﻿‍﻿‌﻿‌​‌﻿‍‌‌﻿​​‌‍‌‌​﻿﻿‌‌‍​‍‌‍﻿​‌‍﻿﻿‌‍‌﻿‌‌​​‌‍﻿﻿‌﻿​﻿‌﻿‌​​﻿‍﻿‌﻿​​‌‍​‌‌﻿‌​‌‍‍​​﻿﻿‌‌﻿‌​‌‍‍‌‌﻿‌​‌‍﻿​‌‍‌‌​﻿﻿﻿‌‍​‍‌‍​‌‌﻿​﻿‌‍‌‌‌‌‌‌‌﻿​‍‌‍﻿​​﻿﻿‌‌‍‍​‌﻿‌​‌﻿‌​‌﻿​​‌﻿​﻿​‍‌‌​﻿​﻿‌​​‌​‍‌‌​﻿​‍‌​‌‍​‍‌‌​﻿​‍‌​‌‍‌‍​﻿‌‍﻿‌‌﻿​﻿​‍﻿‍‌﻿​﻿‌﻿‌​‌‍​‌‌‍​﻿‌‍‍﻿‌‍﻿﻿‌﻿‌‍‌‍‌‌‌﻿​‍‌‍‌‍‌‍﻿​‌‍﻿﻿‌﻿‌﻿​‍﻿‍‌‍​﻿‌‍﻿﻿​‍‌‍‌‍‍‌‌‍‌​​﻿﻿‌​﻿​‌​﻿​​​﻿‍‌​﻿‌​‌‍​‌‌‍​﻿​﻿‌﻿‌‍​‌​‍﻿‌‌‍‌‌‌‍​‍​﻿‌​‌‍‌‌​‍﻿‌​﻿‌​‌‍‌‍​﻿​﻿​﻿​‍​‍﻿‌​﻿‍​​﻿‍‌‌‍‌‍‌‍​‌​‍﻿‌​﻿‌‌​﻿​​‌‍‌‌​﻿‌﻿​﻿‌‍‌‍​‌​﻿​﻿‌‍‌​​﻿‍‌​﻿‌‌​﻿​﻿‌‍‌​​‍‌‍‌﻿‌​‌﻿‍‌‌﻿​​‌‍‌‌​﻿﻿‌‌‍​‍‌‍﻿​‌‍﻿﻿‌‍‌﻿‌‌​​‌‍﻿﻿‌﻿​﻿‌﻿‌​​‍‌‍‌﻿​​‌‍​‌‌﻿‌​‌‍‍​​﻿﻿‌‌﻿‌​‌‍‍‌‌﻿‌​‌‍﻿​‌‍‌‌​‍‌‍‌﻿​​‌‍‌‌‌﻿​‍‌﻿​﻿‌﻿​​‌‍‌‌‌‍​﻿‌﻿‌​‌‍‍‌‌﻿‌‍‌‍‌‌​﻿﻿‌‌﻿​​‌﻿‌‌‌‍​‍‌‍﻿​‌‍‍‌‌﻿​﻿‌‍‍​‌‍‌‌‌‍‌​​‍​‍‌﻿﻿‌") 
*    Featured on Meta 
*     [Next steps for open-ended questions](https://meta.stackoverflow.com/questions/440088/next-steps-for-open-ended-questions) 
*     [Looking ahead, starting conversations, and seizing the moment](https://meta.stackoverflow.com/questions/440089/looking-ahead-starting-conversations-and-seizing-the-moment) 
*     [Policy: Generative AI (e.g., ChatGPT) is banned](https://meta.stackoverflow.com/questions/421831/policy-generative-ai-e-g-chatgpt-is-banned) 

Report this ad

### Related

[4792](https://stackoverflow.com/questions/136097/what-is-the-difference-between-staticmethod-and-classmethod-in-python "Question score (upvotes - downvotes)")[What is the difference between @staticmethod and @classmethod in Python?](https://stackoverflow.com/questions/136097/what-is-the-difference-between-staticmethod-and-classmethod-in-python)

[1973](https://stackoverflow.com/questions/1319615/how-do-i-declare-custom-exceptions-in-modern-python "Question score (upvotes - downvotes)")[How do I declare custom exceptions in modern Python?](https://stackoverflow.com/questions/1319615/how-do-i-declare-custom-exceptions-in-modern-python)

[1905](https://stackoverflow.com/questions/14132789/relative-imports-for-the-billionth-time "Question score (upvotes - downvotes)")[Relative imports for the billionth time](https://stackoverflow.com/questions/14132789/relative-imports-for-the-billionth-time)

[1383](https://stackoverflow.com/questions/16819222/how-do-i-return-dictionary-keys-as-a-list-in-python "Question score (upvotes - downvotes)")[How do I return dictionary keys as a list in Python?](https://stackoverflow.com/questions/16819222/how-do-i-return-dictionary-keys-as-a-list-in-python)

[1626](https://stackoverflow.com/questions/3702675/catch-and-print-full-python-exception-traceback-without-halting-exiting-the-prog "Question score (upvotes - downvotes)")[Catch and print full Python exception traceback without halting/exiting the program](https://stackoverflow.com/questions/3702675/catch-and-print-full-python-exception-traceback-without-halting-exiting-the-prog)

[1417](https://stackoverflow.com/questions/53162/how-can-i-do-a-line-break-line-continuation-in-python-split-up-a-long-line-of "Question score (upvotes - downvotes)")[How can I do a line break (line continuation) in Python (split up a long line of source code)?](https://stackoverflow.com/questions/53162/how-can-i-do-a-line-break-line-continuation-in-python-split-up-a-long-line-of)

[1213](https://stackoverflow.com/questions/11520492/difference-between-del-remove-and-pop-on-lists-in-python "Question score (upvotes - downvotes)")[Difference between del, remove, and pop on lists in Python](https://stackoverflow.com/questions/11520492/difference-between-del-remove-and-pop-on-lists-in-python)

[1299](https://stackoverflow.com/questions/6908143/should-i-put-shebang-in-python-scripts-and-what-form-should-it-take "Question score (upvotes - downvotes)")[Should I put #! (shebang) in Python scripts, and what form should it take?](https://stackoverflow.com/questions/6908143/should-i-put-shebang-in-python-scripts-and-what-form-should-it-take)

[626](https://stackoverflow.com/questions/15300550/python-return-return-none-and-no-return-at-all-is-there-any-difference "Question score (upvotes - downvotes)")[python: return, return None, and no return at all -- is there any difference?](https://stackoverflow.com/questions/15300550/python-return-return-none-and-no-return-at-all-is-there-any-difference)

#### [Hot Network Questions](https://stackexchange.com/questions?tab=hot)

*    [Negative feedback to teamleader](https://workplace.stackexchange.com/questions/203573/negative-feedback-to-teamleader)
*    [Rationale of metric tensor symmetry](https://physics.stackexchange.com/questions/874567/rationale-of-metric-tensor-symmetry)
*    [Where is Halley's 1710 Edition of Apollonius, used for Quaternions by Hamilton?](https://hsm.stackexchange.com/questions/19608/where-is-halleys-1710-edition-of-apollonius-used-for-quaternions-by-hamilton)
*    [Missing compiler error when installing GMP on Kubuntu](https://askubuntu.com/questions/1568665/missing-compiler-error-when-installing-gmp-on-kubuntu)
*    [Why is it recommended to play the same piano note with different fingers?](https://music.stackexchange.com/questions/144052/why-is-it-recommended-to-play-the-same-piano-note-with-different-fingers)
*    [Multiplication table in LaTeX with foreach loops](https://codereview.stackexchange.com/questions/302730/multiplication-table-in-latex-with-foreach-loops)
*    [What is the Mystery of Particularity?](https://christianity.stackexchange.com/questions/114364/what-is-the-mystery-of-particularity)
*    [Axiom of choice for the compactness of a subspace topology](https://math.stackexchange.com/questions/5145202/axiom-of-choice-for-the-compactness-of-a-subspace-topology)
*    [Prevent listings background from changing custom footnoterule background](https://tex.stackexchange.com/questions/765019/prevent-listings-background-from-changing-custom-footnoterule-background)
*    [How hurt are my chances for grad applications taking 6.5 years to graduate undergrad?](https://academia.stackexchange.com/questions/227310/how-hurt-are-my-chances-for-grad-applications-taking-6-5-years-to-graduate-under)
*    [How to create a vibrant colorful gradient material/shader along a path?](https://blender.stackexchange.com/questions/347794/how-to-create-a-vibrant-colorful-gradient-material-shader-along-a-path)
*    [USB Audio Detection Device Fails with Direct USB 3.2 Connector but Works via Converter](https://electronics.stackexchange.com/questions/771060/usb-audio-detection-device-fails-with-direct-usb-3-2-connector-but-works-via-con)
*    [My professional screenwash contains antifreeze (coolant). But I thought that antifreeze (coolant) damages paintwork. Where is my misunderstanding?](https://mechanics.stackexchange.com/questions/102331/my-professional-screenwash-contains-antifreeze-coolant-but-i-thought-that-ant)
*    [Mouse event together with default rotation](https://mathematica.stackexchange.com/questions/319805/mouse-event-together-with-default-rotation)
*    [Why does helvratio not work when using newtx?](https://tex.stackexchange.com/questions/764997/why-does-helvratio-not-work-when-using-newtx)
*    [Would the Trojan Horse ruse be legal under the modern laws of war?](https://law.stackexchange.com/questions/115169/would-the-trojan-horse-ruse-be-legal-under-the-modern-laws-of-war)
*    [Which parameters of a MOSFET used in an ESC, makes it more suitable to withstand a BLDC motor stall?](https://electronics.stackexchange.com/questions/771075/which-parameters-of-a-mosfet-used-in-an-esc-makes-it-more-suitable-to-withstand)
*    [Necessarily high-sampled curve in plain TikZ](https://tex.stackexchange.com/questions/765006/necessarily-high-sampled-curve-in-plain-tikz)
*    [Tags - Adding and removing tags on multiple contacts triggers an error (possible bug?)](https://civicrm.stackexchange.com/questions/51621/tags-adding-and-removing-tags-on-multiple-contacts-triggers-an-error-possible)
*    [Was Newton's third law experimentally verified for gravitational forces, or was it extrapolated from other types of forces?](https://hsm.stackexchange.com/questions/19602/was-newtons-third-law-experimentally-verified-for-gravitational-forces-or-was)
*    [Strange integral about the product of gaussian function and inverse tangent function](https://math.stackexchange.com/questions/5145309/strange-integral-about-the-product-of-gaussian-function-and-inverse-tangent-func)
*    [A rather special poem.](https://puzzling.stackexchange.com/questions/139011/a-rather-special-poem)
*    [How can I best create a setting showing the impact/destruction of war on roads and settlements?](https://writing.stackexchange.com/questions/72718/how-can-i-best-create-a-setting-showing-the-impact-destruction-of-war-on-roads-a)
*    [How to choose a postdoc position? What factors are important?](https://academia.stackexchange.com/questions/227313/how-to-choose-a-postdoc-position-what-factors-are-important)

[more hot questions](https://stackoverflow.com/questions/78916677/using-python-ast-to-traverse-code-and-extract-return-statements#)

[Question feed](https://stackoverflow.com/feeds/question/78916677 "Feed of this question and its answers")

# Subscribe to RSS

 Question feed 
To subscribe to this RSS feed, copy and paste this URL into your RSS reader.

 

[](https://stackoverflow.com/questions/78916677/using-python-ast-to-traverse-code-and-extract-return-statements#)

lang-py

[](https://stackoverflow.com/)

##### [Stack Overflow](https://stackoverflow.com/)

*   [Questions](https://stackoverflow.com/questions)
*   [Help](https://stackoverflow.com/help)
*   [Chat](https://chat.stackoverflow.com/?tab=explore)

##### [Business](https://stackoverflow.co/)

*   [Stack Internal](https://stackoverflow.co/internal/?utm_medium=referral&utm_source=stackoverflow-community&utm_campaign=footer&utm_content=teams)
*   [Stack Data Licensing](https://stackoverflow.co/data-licensing/?utm_medium=referral&utm_source=stackoverflow-community&utm_campaign=footer&utm_content=data-licensing)
*   [Stack Ads](https://stackoverflow.co/advertising/?utm_medium=referral&utm_source=stackoverflow-community&utm_campaign=footer&utm_content=advertising)

##### [Company](https://stackoverflow.co/)

*   [About](https://stackoverflow.co/)
*   [Press](https://stackoverflow.co/company/press/)
*   [Work Here](https://stackoverflow.co/company/work-here/)
*   [Legal](https://stackoverflow.com/legal)
*   [Privacy Policy](https://stackoverflow.com/legal/privacy-policy)
*   [Terms of Service](https://stackoverflow.com/legal/terms-of-service/public)
*   [Contact Us](https://stackoverflow.com/contact)
*    Your Privacy Choices 
*   [Cookie Policy](https://policies.stackoverflow.co/stack-overflow/cookie-policy)

##### [Stack Exchange Network](https://stackexchange.com/)

*   [Technology](https://stackexchange.com/sites#technology)
*   [Culture & recreation](https://stackexchange.com/sites#culturerecreation)
*   [Life & arts](https://stackexchange.com/sites#lifearts)
*   [Science](https://stackexchange.com/sites#science)
*   [Professional](https://stackexchange.com/sites#professional)
*   [Business](https://stackexchange.com/sites#business)
*   [API](https://api.stackexchange.com/)
*   [Data](https://data.stackexchange.com/)

*   [Blog](https://stackoverflow.blog/?blb=1)
*   [Facebook](https://www.facebook.com/officialstackoverflow/)
*   [Twitter](https://twitter.com/stackoverflow)
*   [LinkedIn](https://linkedin.com/company/stack-overflow)
*   [Instagram](https://www.instagram.com/thestackoverflow)

Site design / logo © 2026 Stack Exchange Inc; user contributions licensed under [CC BY-SA](https://stackoverflow.com/help/licensing). rev 2026.7.24.44642

By continuing to use this website, you agree Stack Exchange can store cookies on your device and disclose information in accordance with our [Cookie Policy](https://policies.stackoverflow.co/stack-overflow/cookie-policy/). By exiting this window, default cookies will be accepted. To reject cookies, select an option from below.

Necessary cookies only

Customize settings

Report this ad

![Image 6: .](https://ams-pageview-public.s3.amazonaws.com/1x1-pixel.png?id=b1ffe3826ebc)