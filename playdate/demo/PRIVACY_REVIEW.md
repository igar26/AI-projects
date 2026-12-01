# Submission privacy review

Review date: November 30, 2026.

## Scope and findings

The review covers the Little Plans files under `playdate/` selected for the new Week 3 check-in, including source, tests, dependency files, documentation, and the contents and metadata of the generated Word document. It does not certify unrelated Week 1/Week 2 content, past commits, screenshots, or future recordings.

- Removed a locally entered profile name from the README and removed development-session wording.
- A source and DOCX-content scan found no matching embedded private keys, OpenAI-style secret keys, GitHub tokens, AWS access keys, email addresses, personal home-directory paths, or checked local account/profile identifiers.
- The project intentionally includes its public GitHub username and repository URLs so reviewers can find the submitted source.
- Test fixtures use fictional names, synthetic accounts, and test-only passwords. Runtime demo credentials are deliberately local demonstration credentials. They are not personal account credentials or production secrets.
- The Word document uses neutral title/creator metadata, with no local username, personal author name, filesystem path, or email in the package.

This is a best-effort source and metadata review, not a guarantee that all possible sensitive information has been detected.

## Excluded from the check-in

Git ignore checks verified exclusions for the local account/calendar database, LangGraph checkpoint database, virtual environments, `.env` configuration and variants, authentication files, logs, private keys, calendar exports, spreadsheet exports, screenshots, and video recordings. Existing local family records remain on the computer; they are not part of the source check-in. Do not force-add runtime databases or exported personal calendars.

## Git author identity

The new Week 3 commit uses the verified GitHub account's no-reply email and public handle. Existing commits in the parent repository contain their original author email metadata. Those earlier commits are outside this check-in and have not been rewritten or removed. A source-only scan does not remove personal information from existing Git history.

## Model and recording privacy

Real AI planning sends the selected child/friend names, parent messages, search constraints, and tool results through Codex. This is not a fully offline model workflow. Availability tools do not expose another parent's private event descriptions. Local authentication material is used by the CLI and is not copied into the repository.

For the submission video, use only fictional profiles and sample activities. Do not show real calendar details, account credentials, authentication output, personal email addresses, browser account menus, or identifying shell paths. This source review does not certify a recording that has not been made.

## Verification

Sixteen Python workflow tests, JavaScript syntax/render checks, and desktop/mobile browser workflows passed during the build. The privacy review also validated the Word archive/XML and neutral document metadata, and verified Git exclusions. Before publication, the staged file list and patch are checked to ensure only `playdate/` source and submission documentation are included.
