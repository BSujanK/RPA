# Security

## Report a problem

Please do not open a public issue. Use
[**Report a vulnerability**](https://github.com/BSujanK/CiteFold/security/advisories/new) on the Security tab. If that page is not
available, open an issue that says only that you have a security report, with no details, and a maintainer will arrange a private way
to send it.

Include what an attacker could do, the steps to reproduce it, and the commit you tested. Fixes go to the latest version of the
default branch. This is a small project, so there is no guaranteed response time.

## What matters most here

- A provider key that reaches a log, a trace, a response, or another person's session
- Text inside a PDF that makes the agent do something other than read
- Reading another session's questions or traces
- Getting past the server's API keys, or its time, cost or tool limits

## What the server does already

- It listens on this machine only, unless `RPA_API_KEYS` is set.
- Provider keys stay in memory for the length of a session, and sign-in is refused over plain HTTP from other addresses.
- Papers are treated as untrusted text. The agent's tools can only read.
- Error details stay in the server's own traces and are left out of API responses.

What it does not do: API keys are shared secrets without separate permissions, and traces on disk are not encrypted. Protect the
`runs/` folder. [More on running it safely](docs/GUIDE.md#running-it-as-a-service).
