# Security policy

OpenToolroom will handle customer drawings, so security reports are welcome from the start.

## Reporting a problem

**Please do not open a public issue.** Use one of these instead:

1. [Report it privately on GitHub](https://github.com/opentoolroom/opentoolroom/security/advisories/new)
2. Email [hello@deepakbuildsai.com](mailto:hello@deepakbuildsai.com?subject=OpenToolroom%20security) with "OpenToolroom security" in the subject

Tell us what you found, how to repeat it, and what someone could do with it. Do not attach a confidential drawing. If a drawing is needed to show the problem, describe it and we will agree on a safe way to share one.

This is a small project, so there is no guaranteed response time. You will be told when the problem is confirmed and when a fix is out, and you will be credited unless you prefer not to be.

## Supported versions

| Version | Supported |
| :-- | :-- |
| None released yet | Not applicable <!-- before-release --> |

From the first release, fixes go into the latest version only.

## How the app is designed

These are the design rules for version 0.1:

- It is for one user on one computer, and answers only that computer. Access from other computers, with user accounts, is planned for version 0.2.
- It refuses requests that a web page sends to it from another site.
- PDF, image and STEP files are opened in a separate process, with time and memory limits.
- A switch blocks every hosted AI model, for shops that must stay offline.
- API keys are read from the server's environment. They are never stored in the database or shown in the dashboard.
- Text in a drawing is treated as content, never as instructions to the AI model.
- Before a drawing goes to a hosted model, the app says which company will receive it.

## If you shared a confidential drawing by mistake

Email the address above straight away with the link. We will remove what we can, but a public upload may already have been copied, so tell the owner of the drawing too.
