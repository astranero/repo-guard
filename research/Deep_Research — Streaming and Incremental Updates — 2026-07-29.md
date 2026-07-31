---
title: "Streaming and Incremental Updates"
type: source
created: "2026-07-29T17:10:12.625134"
source: "https://deepwiki.com/miaotouy/aio-hub/10.2-streaming-and-incremental-updates"
word_count: 965
tags: [research-source, web]
anchor_id: "d8a2860a5"
---
Relevant source files
*   [src/tools/llm-chat/components/message/MessageContent.vue](https://github.com/miaotouy/aio-hub/blob/39198fa3/src/tools/llm-chat/components/message/MessageContent.vue)
*   [src/tools/llm-chat/components/settings/ChatSettingsDialog.vue](https://github.com/miaotouy/aio-hub/blob/39198fa3/src/tools/llm-chat/components/settings/ChatSettingsDialog.vue)
*   [src/tools/llm-chat/components/settings/settings-types.ts](https://github.com/miaotouy/aio-hub/blob/39198fa3/src/tools/llm-chat/components/settings/settings-types.ts)
*   [src/tools/llm-chat/components/settings/settingsConfig.ts](https://github.com/miaotouy/aio-hub/blob/39198fa3/src/tools/llm-chat/components/settings/settingsConfig.ts)
*   [src/tools/llm-chat/types/settings.ts](https://github.com/miaotouy/aio-hub/blob/39198fa3/src/tools/llm-chat/types/settings.ts)
*   [src/tools/rich-text-renderer/RichTextRenderer.vue](https://github.com/miaotouy/aio-hub/blob/39198fa3/src/tools/rich-text-renderer/RichTextRenderer.vue)
*   [src/tools/rich-text-renderer/components/AstNodeRenderer.tsx](https://github.com/miaotouy/aio-hub/blob/39198fa3/src/tools/rich-text-renderer/components/AstNodeRenderer.tsx)
*   [src/tools/rich-text-renderer/components/HtmlInteractiveViewer.vue](https://github.com/miaotouy/aio-hub/blob/39198fa3/src/tools/rich-text-renderer/components/HtmlInteractiveViewer.vue)
*   [src/tools/rich-text-renderer/components/nodes/CodeBlockNode.vue](https://github.com/miaotouy/aio-hub/blob/39198fa3/src/tools/rich-text-renderer/components/nodes/CodeBlockNode.vue)
*   [src/tools/rich-text-renderer/components/nodes/HardBreakNode.vue](https://github.com/miaotouy/aio-hub/blob/39198fa3/src/tools/rich-text-renderer/components/nodes/HardBreakNode.vue)
*   [src/tools/rich-text-renderer/components/nodes/code-block/CodeBlockHeader.vue](https://github.com/miaotouy/aio-hub/blob/39198fa3/src/tools/rich-text-renderer/components/nodes/code-block/CodeBlockHeader.vue)
*   [src/tools/rich-text-renderer/components/nodes/code-block/CodeMirrorSourceViewer.vue](https://github.com/miaotouy/aio-hub/blob/39198fa3/src/tools/rich-text-renderer/components/nodes/code-block/CodeMirrorSourceViewer.vue)
*   [src/tools/rich-text-renderer/components/nodes/code-block/MonacoSourceViewer.vue](https://github.com/miaotouy/aio-hub/blob/39198fa3/src/tools/rich-text-renderer/components/nodes/code-block/MonacoSourceViewer.vue)
*   [src/tools/rich-text-renderer/components/nodes/code-block/PreCodeNode.vue](https://github.com/miaotouy/aio-hub/blob/39198fa3/src/tools/rich-text-renderer/components/nodes/code-block/PreCodeNode.vue)
*   [src/tools/rich-text-renderer/composables/useMarkdownAst.ts](https://github.com/miaotouy/aio-hub/blob/39198fa3/src/tools/rich-text-renderer/composables/useMarkdownAst.ts)
*   [src/tools/rich-text-renderer/core/CustomParser.ts](https://github.com/miaotouy/aio-hub/blob/39198fa3/src/tools/rich-text-renderer/core/CustomParser.ts)
*   [src/tools/rich-text-renderer/core/StreamController.ts](https://github.com/miaotouy/aio-hub/blob/39198fa3/src/tools/rich-text-renderer/core/StreamController.ts)
*   [src/tools/rich-text-renderer/core/StreamProcessor.ts](https://github.com/miaotouy/aio-hub/blob/39198fa3/src/tools/rich-text-renderer/core/StreamProcessor.ts)
*   [src/tools/rich-text-renderer/core/StreamProcessorV2.ts](https://github.com/miaotouy/aio-hub/blob/39198fa3/src/tools/rich-text-renderer/core/StreamProcessorV2.ts)
*   [src/tools/rich-text-renderer/presets/html-game-snake.ts](https://github.com/miaotouy/aio-hub/blob/39198fa3/src/tools/rich-text-renderer/presets/html-game-snake.ts)
*   [src/tools/rich-text-renderer/types.ts](https://github.com/miaotouy/aio-hub/blob/39198fa3/src/tools/rich-text-renderer/types.ts)

This document explains how the Rich Text Rendering system handles streaming content and applies incremental updates to the Abstract Syntax Tree (AST). Streaming and incremental updates enable real-time rendering of LLM responses as they arrive, providing a smooth "typewriter effect" without re-parsing the entire content on each chunk.

* * *

## Overview

The streaming system addresses two core challenges:

1.   **Real-time rendering**: As LLM tokens arrive, they must be parsed and displayed immediately without blocking the UI.
2.   **Performance**: Full re-parsing and re-rendering on every chunk would be prohibitively expensive for long responses.

The solution uses a **patch-based incremental update system**:

*   Incoming chunks are processed by `StreamProcessorV2`, which uses a `CustomParser` to manage the parsing logic [src/tools/rich-text-renderer/core/StreamProcessorV2.ts 7-11](https://github.com/miaotouy/aio-hub/blob/39198fa3/src/tools/rich-text-renderer/core/StreamProcessorV2.ts#L7-L11)
*   The `StreamController` manages the flow of content, ensuring that tokens are delivered at a consistent pace rather than in unpredictable bursts [src/tools/rich-text-renderer/core/StreamController.ts 4-9](https://github.com/miaotouy/aio-hub/blob/39198fa3/src/tools/rich-text-renderer/core/StreamController.ts#L4-L9)
*   The `useMarkdownAst` composable maintains the AST state and applies incremental updates (patches) to the tree [src/tools/rich-text-renderer/composables/useMarkdownAst.ts 11-12](https://github.com/miaotouy/aio-hub/blob/39198fa3/src/tools/rich-text-renderer/composables/useMarkdownAst.ts#L11-L12)
*   Vue's reactivity system (via `shallowRef`) triggers targeted re-renders of changed branches based on the updated AST [src/tools/rich-text-renderer/composables/useMarkdownAst.ts 27-28](https://github.com/miaotouy/aio-hub/blob/39198fa3/src/tools/rich-text-renderer/composables/useMarkdownAst.ts#L27-L28)

**Sources**: [src/tools/rich-text-renderer/core/StreamProcessorV2.ts 1-12](https://github.com/miaotouy/aio-hub/blob/39198fa3/src/tools/rich-text-renderer/core/StreamProcessorV2.ts#L1-L12)[src/tools/rich-text-renderer/core/StreamController.ts 1-9](https://github.com/miaotouy/aio-hub/blob/39198fa3/src/tools/rich-text-renderer/core/StreamController.ts#L1-L9)[src/tools/rich-text-renderer/composables/useMarkdownAst.ts 1-12](https://github.com/miaotouy/aio-hub/blob/39198fa3/src/tools/rich-text-renderer/composables/useMarkdownAst.ts#L1-L12)

* * *

## Streaming Architecture

The architecture uses a multi-layered approach to transform raw LLM chunks into a rendered UI, employing a `StreamController` for smoothing and a `MarkdownBoundaryDetector` for syntax safety.

### Streaming Data Flow and Entity Mapping

This diagram associates high-level streaming concepts with the specific code entities that implement them.

Title: "Streaming Data Flow and Code Entity Mapping"

**Sources**: [src/tools/rich-text-renderer/core/StreamController.ts 35-41](https://github.com/miaotouy/aio-hub/blob/39198fa3/src/tools/rich-text-renderer/core/StreamController.ts#L35-L41)[src/tools/rich-text-renderer/core/StreamProcessorV2.ts 10-12](https://github.com/miaotouy/aio-hub/blob/39198fa3/src/tools/rich-text-renderer/core/StreamProcessorV2.ts#L10-L12)[src/tools/rich-text-renderer/composables/useMarkdownAst.ts 27-33](https://github.com/miaotouy/aio-hub/blob/39198fa3/src/tools/rich-text-renderer/composables/useMarkdownAst.ts#L27-L33)[src/tools/rich-text-renderer/RichTextRenderer.vue 4-12](https://github.com/miaotouy/aio-hub/blob/39198fa3/src/tools/rich-text-renderer/RichTextRenderer.vue#L4-L12)[src/tools/rich-text-renderer/components/AstNodeRenderer.tsx 150-160](https://github.com/miaotouy/aio-hub/blob/39198fa3/src/tools/rich-text-renderer/components/AstNodeRenderer.tsx#L150-L160)

* * *

## Stream Processing Pipeline

### Boundary Detection Logic

The `MarkdownBoundaryDetector` prevents the parser from emitting incomplete nodes while the LLM is in the middle of a sensitive syntax structure [src/tools/rich-text-renderer/core/StreamProcessorV2.ts 21-28](https://github.com/miaotouy/aio-hub/blob/39198fa3/src/tools/rich-text-renderer/core/StreamProcessorV2.ts#L21-L28) It ensures that `isSafeParsePoint` returns false if content is incomplete [src/tools/rich-text-renderer/core/StreamProcessorV2.ts 28-47](https://github.com/miaotouy/aio-hub/blob/39198fa3/src/tools/rich-text-renderer/core/StreamProcessorV2.ts#L28-L47)

| Detection Type | Implementation Detail | File Reference |
| --- | --- | --- |
| **Code Blocks** | Checks for unclosed fence markers (backticks) | [src/tools/rich-text-renderer/core/StreamProcessorV2.ts 105-113](https://github.com/miaotouy/aio-hub/blob/39198fa3/src/tools/rich-text-renderer/core/StreamProcessorV2.ts#L105-L113) |
| **HTML Attributes** | Tracks quotes to avoid parsing while inside a tag's attribute | [src/tools/rich-text-renderer/core/StreamProcessorV2.ts 52-77](https://github.com/miaotouy/aio-hub/blob/39198fa3/src/tools/rich-text-renderer/core/StreamProcessorV2.ts#L52-L77) |
| **KaTeX Formula** | Counts `$$` markers to detect unclosed block formulas | [src/tools/rich-text-renderer/core/StreamProcessorV2.ts 85-103](https://github.com/miaotouy/aio-hub/blob/39198fa3/src/tools/rich-text-renderer/core/StreamProcessorV2.ts#L85-L103) |
| **VCP Protocol** | Detects unclosed `<<<[TOOL_REQUEST]>>>` or result blocks | [src/tools/rich-text-renderer/core/StreamProcessorV2.ts 228-250](https://github.com/miaotouy/aio-hub/blob/39198fa3/src/tools/rich-text-renderer/core/StreamProcessorV2.ts#L228-L250) |
| **Links & Images** | Prevents parsing incomplete `<FileRef file-url="https://github.com/miaotouy/aio-hub/blob/39198fa3/text" undefined file-path="text">Hii</FileRef>` structures | [src/tools/rich-text-renderer/core/StreamProcessorV2.ts 196-225](https://github.com/miaotouy/aio-hub/blob/39198fa3/src/tools/rich-text-renderer/core/StreamProcessorV2.ts#L196-L225) |
| **HTML Tags** | Tracks unclosed tags and specific LLM thinking tags | [src/tools/rich-text-renderer/core/StreamProcessorV2.ts 140-188](https://github.com/miaotouy/aio-hub/blob/39198fa3/src/tools/rich-text-renderer/core/StreamProcessorV2.ts#L140-L188) |

**Sources**: [src/tools/rich-text-renderer/core/StreamProcessorV2.ts 21-47](https://github.com/miaotouy/aio-hub/blob/39198fa3/src/tools/rich-text-renderer/core/StreamProcessorV2.ts#L21-L47)[src/tools/rich-text-renderer/core/StreamProcessorV2.ts 52-250](https://github.com/miaotouy/aio-hub/blob/39198fa3/src/tools/rich-text-renderer/core/StreamProcessorV2.ts#L52-L250)

### Smoothing and Pacing

The `StreamController` acts as a buffer to prevent "jittery" rendering [src/tools/rich-text-renderer/core/StreamController.ts 4-9](https://github.com/miaotouy/aio-hub/blob/39198fa3/src/tools/rich-text-renderer/core/StreamController.ts#L4-L9)

*   **Semantic Chunking**: Text is split into units (Chinese word groups, English words, punctuation) via `splitIntoSemanticChunks` to ensure meaningful output [src/tools/rich-text-renderer/core/StreamController.ts 173-191](https://github.com/miaotouy/aio-hub/blob/39198fa3/src/tools/rich-text-renderer/core/StreamController.ts#L173-L191)
*   **Rhythm Awareness**: The controller tracks upstream chunk arrival times and recalculates emit intervals (typically 25ms to 120ms) to match the LLM's speed [src/tools/rich-text-renderer/core/StreamController.ts 141-166](https://github.com/miaotouy/aio-hub/blob/39198fa3/src/tools/rich-text-renderer/core/StreamController.ts#L141-L166)
*   **Emergency Flush**: If the backlog exceeds a threshold, the controller bypasses smoothing to catch up [src/tools/rich-text-renderer/core/StreamController.ts 21-22](https://github.com/miaotouy/aio-hub/blob/39198fa3/src/tools/rich-text-renderer/core/StreamController.ts#L21-L22)

**Sources**: [src/tools/rich-text-renderer/core/StreamController.ts 35-80](https://github.com/miaotouy/aio-hub/blob/39198fa3/src/tools/rich-text-renderer/core/StreamController.ts#L35-L80)[src/tools/rich-text-renderer/core/StreamController.ts 141-191](https://github.com/miaotouy/aio-hub/blob/39198fa3/src/tools/rich-text-renderer/core/StreamController.ts#L141-L191)

* * *

## Incremental AST Updates

The `useMarkdownAst` composable manages the lifecycle of the AST using a patch queue [src/tools/rich-text-renderer/composables/useMarkdownAst.ts 35-39](https://github.com/miaotouy/aio-hub/blob/39198fa3/src/tools/rich-text-renderer/composables/useMarkdownAst.ts#L35-L39)

### Patch Operations

The system supports several incremental operations to update the tree without a full rebuild:

| Operation | Description | Implementation |
| --- | --- | --- |
| `text-append` | Appends text to an existing node's content | [src/tools/rich-text-renderer/composables/useMarkdownAst.ts 107-135](https://github.com/miaotouy/aio-hub/blob/39198fa3/src/tools/rich-text-renderer/composables/useMarkdownAst.ts#L107-L135) |
| `set-prop` | Updates a specific property on a node | [src/tools/rich-text-renderer/composables/useMarkdownAst.ts 137-159](https://github.com/miaotouy/aio-hub/blob/39198fa3/src/tools/rich-text-renderer/composables/useMarkdownAst.ts#L137-L159) |
| `replace-node` | Replaces an entire node with a new version | [src/tools/rich-text-renderer/composables/useMarkdownAst.ts 161-177](https://github.com/miaotouy/aio-hub/blob/39198fa3/src/tools/rich-text-renderer/composables/useMarkdownAst.ts#L161-L177) |
| `insert-after` | Inserts a new node after a target ID | [src/tools/rich-text-renderer/composables/useMarkdownAst.ts 179-201](https://github.com/miaotouy/aio-hub/blob/39198fa3/src/tools/rich-text-renderer/composables/useMarkdownAst.ts#L179-L201) |
| `remove-node` | Removes a node from the tree | [src/tools/rich-text-renderer/composables/useMarkdownAst.ts 229-255](https://github.com/miaotouy/aio-hub/blob/39198fa3/src/tools/rich-text-renderer/composables/useMarkdownAst.ts#L229-L255) |

### Batching and Performance

To maintain 60FPS, updates are batched using `requestAnimationFrame` (rAF) [src/tools/rich-text-renderer/composables/useMarkdownAst.ts 36-38](https://github.com/miaotouy/aio-hub/blob/39198fa3/src/tools/rich-text-renderer/composables/useMarkdownAst.ts#L36-L38) Continuous `text-append` patches targeting the same node are coalesced into a single update to reduce the number of Vue reactivity triggers [src/tools/rich-text-renderer/composables/useMarkdownAst.ts 60-96](https://github.com/miaotouy/aio-hub/blob/39198fa3/src/tools/rich-text-renderer/composables/useMarkdownAst.ts#L60-L96) Users can configure `rendererThrottleMs` (default 80ms) in `ChatSettings` to adjust this balance [src/tools/llm-chat/types/settings.ts 102](https://github.com/miaotouy/aio-hub/blob/39198fa3/src/tools/llm-chat/types/settings.ts#L102-L102)[src/tools/rich-text-renderer/RichTextRenderer.vue 119](https://github.com/miaotouy/aio-hub/blob/39198fa3/src/tools/rich-text-renderer/RichTextRenderer.vue#L119-L119)

**Sources**: [src/tools/rich-text-renderer/composables/useMarkdownAst.ts 60-255](https://github.com/miaotouy/aio-hub/blob/39198fa3/src/tools/rich-text-renderer/composables/useMarkdownAst.ts#L60-L255)[src/tools/rich-text-renderer/RichTextRenderer.vue 119](https://github.com/miaotouy/aio-hub/blob/39198fa3/src/tools/rich-text-renderer/RichTextRenderer.vue#L119-L119)[src/tools/llm-chat/types/settings.ts 102](https://github.com/miaotouy/aio-hub/blob/39198fa3/src/tools/llm-chat/types/settings.ts#L102-L102)

* * *

## Component-Specific Streaming Behavior

### Code Blocks and HTML Preview

The system handles streaming code blocks using specialized components and supports automatic HTML previewing during the stream.

Title: "Code Editor Streaming Implementation"

*   **Monaco**: Uses a `PreCodeNode` fallback while the editor is initializing to prevent layout shifts [src/tools/rich-text-renderer/components/nodes/code-block/MonacoSourceViewer.vue 13-20](https://github.com/miaotouy/aio-hub/blob/39198fa3/src/tools/rich-text-renderer/components/nodes/code-block/MonacoSourceViewer.vue#L13-L20) It applies an `is-streaming` class when the block is not yet `closed`[src/tools/rich-text-renderer/components/nodes/code-block/MonacoSourceViewer.vue 7-8](https://github.com/miaotouy/aio-hub/blob/39198fa3/src/tools/rich-text-renderer/components/nodes/code-block/MonacoSourceViewer.vue#L7-L8)
*   **Automatic Preview**: If `defaultRenderHtml` is enabled, the `CodeBlockNode` will automatically switch to `preview` mode via `HtmlInteractiveViewer` as soon as it detects a full HTML page or SVG content [src/tools/rich-text-renderer/components/nodes/CodeBlockNode.vue 204-219](https://github.com/miaotouy/aio-hub/blob/39198fa3/src/tools/rich-text-renderer/components/nodes/CodeBlockNode.vue#L204-L219)
*   **Streaming Indicator**: `HtmlInteractiveViewer` displays a `Loader2` spinner when `immediate` is false, indicating the content is still arriving [src/tools/rich-text-renderer/components/HtmlInteractiveViewer.vue 7-12](https://github.com/miaotouy/aio-hub/blob/39198fa3/src/tools/rich-text-renderer/components/HtmlInteractiveViewer.vue#L7-L12)
*   **Safety Guard**: The renderer includes a `wrapBareHtmlPage` function to automatically wrap raw HTML output (detected via `<!DOCTYPE html`) in a code block if the model fails to use markdown fences, preventing UI disruption [src/tools/rich-text-renderer/RichTextRenderer.vue 33-72](https://github.com/miaotouy/aio-hub/blob/39198fa3/src/tools/rich-text-renderer/RichTextRenderer.vue#L33-L72)

### LLM Thinking Nodes

`LlmThinkNode` handles the `<think>` tag commonly used by reasoning models. During streaming, the `isThinking` prop is set to true, which triggers an animation or "thinking" state in the UI [src/tools/rich-text-renderer/types.ts 140-141](https://github.com/miaotouy/aio-hub/blob/39198fa3/src/tools/rich-text-renderer/types.ts#L140-L141) Unlike standard nodes, thinking nodes are excluded from enter animations to ensure content appears immediately as it's parsed [src/tools/rich-text-renderer/components/AstNodeRenderer.tsx 98-108](https://github.com/miaotouy/aio-hub/blob/39198fa3/src/tools/rich-text-renderer/components/AstNodeRenderer.tsx#L98-L108) The `MessageContent` component tracks `isReasoning` based on the message status and metadata to manage the overall thinking UI state [src/tools/llm-chat/components/message/MessageContent.vue 187-195](https://github.com/miaotouy/aio-hub/blob/39198fa3/src/tools/llm-chat/components/message/MessageContent.vue#L187-L195)

**Sources**: [src/tools/rich-text-renderer/components/nodes/code-block/MonacoSourceViewer.vue 7-20](https://github.com/miaotouy/aio-hub/blob/39198fa3/src/tools/rich-text-renderer/components/nodes/code-block/MonacoSourceViewer.vue#L7-L20)[src/tools/rich-text-renderer/components/nodes/CodeBlockNode.vue 204-219](https://github.com/miaotouy/aio-hub/blob/39198fa3/src/tools/rich-text-renderer/components/nodes/CodeBlockNode.vue#L204-L219)[src/tools/rich-text-renderer/components/HtmlInteractiveViewer.vue 7-12](https://github.com/miaotouy/aio-hub/blob/39198fa3/src/tools/rich-text-renderer/components/HtmlInteractiveViewer.vue#L7-L12)[src/tools/rich-text-renderer/components/AstNodeRenderer.tsx 98-108](https://github.com/miaotouy/aio-hub/blob/39198fa3/src/tools/rich-text-renderer/components/AstNodeRenderer.tsx#L98-L108)[src/tools/rich-text-renderer/types.ts 132-143](https://github.com/miaotouy/aio-hub/blob/39198fa3/src/tools/rich-text-renderer/types.ts#L132-L143)[src/tools/rich-text-renderer/RichTextRenderer.vue 33-72](https://github.com/miaotouy/aio-hub/blob/39198fa3/src/tools/rich-text-renderer/RichTextRenderer.vue#L33-L72)[src/tools/llm-chat/components/message/MessageContent.vue 187-195](https://github.com/miaotouy/aio-hub/blob/39198fa3/src/tools/llm-chat/components/message/MessageContent.vue#L187-L195)