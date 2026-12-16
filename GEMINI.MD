# Project rules

Read and follow these files as well:

@AGENTS.md
@SKILLS.md
@frontend/my-app/AGENTS.md

## Language

- All code is written in English: identifiers, keys, file and folder names, comments.
- Polish text stays only in values (not keys) and in content between HTML tags. Do not translate it.
- Rule files (CLAUDE.md, AGENTS.md, SKILLS.md) are written in English.

## Architecture and design

- Write code using design patterns. The preferred pattern is Singleton.
- Use the MVC architecture.
- Follow good coding principles:
  - DRY
  - SOLID

## Dead code — zero tolerance

- No dead code in the program: frontend files and backend files.
- No dead code in the database, when the project uses one.
- Dead code is removed.

## Code quality and tests

- Code checks: ESLint (frontend), Black and PEP 8 (Python).
- E2E tests: Playwright.
- Work in TDD.
- Write unit tests, integration tests, E2E tests in headed mode, and mutation tests. No mutant may survive the tests.