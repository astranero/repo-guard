---
title: "Managing generated files in GitHub"
type: source
created: "2026-07-30T15:19:53.268958"
source: "https://medium.com/@clarkbw/managing-generated-files-in-github-1f1989c09dfd"
word_count: 475
tags: [research-source, web]
anchor_id: "d8de91772"
---
Git

Github

[![Image 1: Bryan Clark](https://miro.medium.com/v2/resize:fill:32:32/1*cNyM4HSym2pp8MauxiXoqg.png)](https://medium.com/@clarkbw?source=post_page---byline--1f1989c09dfd---------------------------------------)

3 min read

Aug 22, 2018

Is this actually a large Pull Request or are you just looking at too many generated files? Are those generated files even reviewed?

![Image 2](https://miro.medium.com/v2/resize:fit:1318/1*hqWNzA7R8jV9WDtilG5dnw.png)

You made it! That was a long diff to scroll through…

If you’re using GitHub and work with generated files in your repository you may be seeing large diffs and merge conflicts as you update your newly generated files. I’m going to show you how you can use the `.gitattributes` file in your repository to suppress the display and merge conflicts of generated files in code review, the command line, and the desktop app.

GitHub uses [Linguist](https://github.com/github/linguist) to understand and work with languages in repositories. So you can add Linguist options like `linguist-generated=true` to your `.gitattributes` file which will suppress the display of diffs in your pull requests.

Here’s an example `.gitattributes`file that will prevent any HTML or XML files in the root directory from being displayed in code review diffs

*.html linguist-generated=true

*.xml linguist-generated=true 

Press enter or click to view image in full size

![Image 3](https://miro.medium.com/v2/resize:fit:700/1*2OBxUDOrFpH0SbN4B1VKfA.png)

The same PR but now the generated files are hidden by default

As you can see the generated files are now collapsed by default, they can still be expanded if you want to look but you’ll be able to ignore them more easily in your code review.

## Get Bryan Clark’s stories in your inbox

Join Medium for free to get updates from this writer.

Remember me for faster sign in

If you’re a command line git user you can add this additional line to your `.gitattributes`file to prevent generated files from appearing when you run `git diff`.

Press enter or click to view image in full size

![Image 4](https://miro.medium.com/v2/resize:fit:1000/1*Fh3ZS2pVI9lmheygh84wsg.png)

git command line diff displaying generated files

The `-diff` option tells git to treat this file like a binary file. The diff output will indicate that the file has changed but won't display the differences. The `-merge` option tells Git to treat merging like a binary, too. It will accept the latest version and avoid any conflict resolution.

*.html -diff -merge

*.html linguist-generated=true

*.xml -diff -merge

*.xml linguist-generated=true

Press enter or click to view image in full size

![Image 5](https://miro.medium.com/v2/resize:fit:1000/1*pZ-0YiNmYFECvvnuuLUVsQ.png)

git command line diff indicating generated files changed but not displaying them

So now you can see in the command line git lets you know that the files have changed but doesn’t show the contents. Also the merge option will prevent git from prompting you about merge conflicts which can happen with generated files. The linguist options are ignored by the git command line client.

And if you’re a GitHub Desktop user it will also will also recognize the command line `.gitattributes` changes and suppress diff view as well.

Press enter or click to view image in full size

![Image 6](https://miro.medium.com/v2/resize:fit:1000/1*FPd6EQEG3rr1Uno12EemqA.png)