# AI-use statement

CSS 225 Web Programming Fundamentals, final project, topic 11: Internship Application Tracker.

The course allows AI tools on the condition that every member understands, tests and can explain the submitted code, and that no secrets or private data are shared with AI services. This statement describes the significant AI assistance in this project.

## Two different things

| | Development assistance | Next Move feature in the application |
|---|---|---|
| What it is | AI assistants used by the team while building the project | An optional endpoint, `POST /api/applications/{id}/next-move`, that end users can call |
| When it runs | During planning, coding, testing and writing | At runtime, only when a user asks for advice |
| Required to run the app | No | No; without `ANTHROPIC_API_KEY` and `ANTHROPIC_MODEL` it returns rule-based advice |
| Data involved | Course handbook, project code and documents | Only the application's stage, the stages allowed next, and the number of days to its deadline |

The rest of this document is about development assistance. The runtime feature is documented in the [README](README.md#optional-next-move-advice).

## Where AI assisted development

AI coding assistants, mainly Anthropic Claude models used through Claude Code, assisted with:

- **Planning:** reading the course handbook, comparing candidate topics and architectures, and proposing the split into database, backend and frontend parts with an API contract and a schema contract.
- **Code:** drafting substantial parts of the backend (configuration, security, schemas, services, the Next Move service) and reference material for the database and frontend parts.
- **Later features:** drafting priority, search and sort, the documents checklist, interviews, the profile and password change, company logos, insights, and the Docker deployment, each with its tests and documentation.
- **Tests:** drafting automated tests and the verification checklists.
- **Documentation:** drafting this statement, the README, the ER diagram text, the task briefs for each member, and a study guide for the defence.
- **Slides:** drafting the defence presentation and speaker notes.

## Responsibility of the members

- AI output is a draft. Each member must read, run, test and understand every file they submit under their name, and be able to explain any line of it in the defence.
- This statement does not claim that every line was written by hand, nor that all AI-drafted code has already been reviewed and tested. Reviews and test runs are recorded in the pull requests when they happen.
- Members add their own notes below on how they used AI in their part and how they checked the result.

## Data shared with AI services

- Secrets: members do not paste real database passwords, `JWT_SECRET`, `DEMO_PASSWORD` or API keys into AI assistants. Assistants that ran commands on a member's computer may have created or seen local development values in `.env`; those values are local-only and must never be reused for a deployment. `.env.example` contains placeholders only.
- No real personal data: demo accounts use `example.com` addresses and invented company names.
- At runtime, the Next Move feature sends no company, position, notes, email or ids, only the stage, the stages allowed next and the number of days to the deadline.

## Member notes

| Member | Part | How AI was used and how the result was checked |
|---|---|---|
| Islambek | Backend and integration | to be completed by Islambek |
| Asem | Frontend | to be completed by Asem |
| Eraly | Database | to be completed by Eraly |
