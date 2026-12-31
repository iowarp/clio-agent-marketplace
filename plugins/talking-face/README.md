# Talking face

A tab with a face that reads the agent's answers aloud as they are written, and a **Talk** button
that listens with CLIO's own dictation. **Full view** lets it cover the conversation. The face and
the voice are [Anam](https://anam.ai)'s, with the person's own key.

## Use it

Add the plugin to a conversation or a workspace, and give it an API key from
[lab.anam.ai](https://lab.anam.ai) on its card. Open the **Face** tab and choose **Start**. CLIO asks
once whether the plugin may send a `POST` to `api.anam.ai`.

Anam counts the minutes of an open session: a free key has 30 in all, and one session at a time. A
session starts with **Start** alone. It ends with **Stop**, when the page is closed or another
conversation opened, after 60 seconds in which nobody spoke and the agent was not at work, and after
5 minutes. A tab that is behind another one goes on talking until one of these. Both times, the
avatar, its model and the voice are settings of the plugin.

## What is read

Whole sentences, from **Start** on: prose, headings and list items (with the number of a numbered
one). Of a link its words, of a bare address its host. Not read: code blocks, tables, block formulas,
tool calls and their results, and an answer that had ended before. Visible thinking is read when its
switch is on, and the rest of it is dropped when the answer begins.

It falls silent when the person presses **Talk**, and within about a second and a half of a message
they send.

## How it works

| Part | Where |
|---|---|
| The key | A `SignIn`. CLIO adds it to the request, so neither the plugin's code nor the page has it |
| The session token | The data function `session` of `ai.iowarp.clio/source/plugin.py`. `llmId` is `CUSTOMER_CLIENT_V1`: Anam's own model is off |
| The page | `viewer/`, built into `ai.iowarp.clio/source/views/` with `pnpm install && pnpm build` |
| Anam's SDK | `@anam-ai/js-sdk` 4.31.0 (MIT), bundled into `views/anam-sdk.js`. Nothing comes from a CDN, and its usage metrics are off |

`viewer/src/reader.ts` makes sentences of Markdown, `speech.ts` hands them to a talk stream a few
seconds ahead of the voice (Anam closes a stream after 15 seconds without words), `face.ts` is one
session, and `main.ts` holds the rules of the tab.

The page needs WebRTC, which the Linux desktop app does not have. It then says so.

The journey `web/e2e/journey-talking-face.spec.ts` of gact-tui drives the page in a real CLIO, with
a stand-in for `anam-sdk.js` and a local service for the token.
