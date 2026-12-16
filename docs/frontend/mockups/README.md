# Mockups

These are the design boards for the TenantAid frontend, exported from the design canvas. There are 26 boards on 8 pages, drawn at 390×844 for phone and 1440 wide for desktop. Each file is one HTML board with inline styles; the `support.js` it loads is not included, so open a file directly in a browser to see a rough render, or read the markup. `canvas.json` gives the page layout and board titles.

These are the reference for layout and copy. Where they disagree with `../build-spec.md`, the spec wins. The data shown is one sample story, used on every board: hot water out since Sat Dec 13, a 311 complaint on Dec 15 at 104°F at the kitchen sink, and the letter and 311 text drafted Dec 16. "Today" is Dec 21, the HPD inspection is Dec 23, and the repair is Jan 2. A mold issue started Dec 3, and the 3F violation is from Oct 6.

**Entry**
- `Main.dc.html`: First visit: the chat is the entry
- `HomeCases.dc.html`: Returning: your issues (chosen)
- `HomeThread.dc.html`: Option B, one thread (not chosen; don't build)
- `SignIn.dc.html`: Sign in to save the issue (Phase 3)
- `EmptyHome.dc.html`: No issues yet
- `GuestToAccount.dc.html`: Guest to signed in (Phase 3 sketch)

**Reporting**
- `ReportText.dc.html`: Report by describing it (the main path)
- `CaseThread.dc.html`: Report with a photo
- `Address.dc.html`: Setting your home address
- `Evidence.dc.html`: Photos as evidence
- `SeveralProblems.dc.html`: Several problems in one photo
- `NothingFound.dc.html`: Nothing found, out of scope, all declined
- `Waiting.dc.html`: Waiting states

**Outcomes**
- `Outcomes.dc.html`: Notice card, all six outcomes
- `NoticeVariant.dc.html`: Notice card, current (chosen) vs official form (not chosen)

**Escalation**
- `Tracking.dc.html`: An issue, tracking the escalation
- `Letter.dc.html`: 311 and the letter
- `CaseFile.dc.html`: Case file on a phone
- `IssueLife.dc.html`: An issue's life: HPD update, fixed, reopen

**Chat**
- `ChatLaw.dc.html`: General law questions

**Errors**
- `Errors.dc.html`: Errors and weak photos
- `MoreErrors.dc.html`: Limits, wrong file, offline, service down

**Desktop**
- `DesktopHome.dc.html`: First visit
- `Desktop.dc.html`: Issues, chat, issue panel
- `CaseFileDesktop.dc.html`: Case file

**How it works**
- `HowItWorks.dc.html`: How it works
