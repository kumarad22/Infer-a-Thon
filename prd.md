# PROJECT REQUIREMENT DOCUMENT
## Conversational AI Agent for Group Expense Management

| Attribute | Specification |
| :--- | :--- |
| **Version** | 1.1 |
| **Target** | Infer-a-Thon working MVP |
| **Platform** | Web application |
| **Currency** | INR only |
| **Languages** | English and Hindi/Hinglish |
| **Authentication** | Not required for MVP |

> **Implementation Priority:** Build a reliable end-to-end expense workflow first. Use a modular FastAPI backend with a small number of well-defined AI services and deterministic business logic. Do not spend the MVP timeline building a sophisticated multi-agent architecture.

*This document is intended to be handed directly to a coding assistant. Requirements marked as MVP are the committed scope; future enhancements are explicitly separated.*

---

## 1. Project Overview

### 1.1 Problem
During group trips, different people pay for shared and personal expenses. Some expenses are split equally, others are shared by selected people, assigned item by item, or include guests. Manual entry into expense trackers creates friction. Disagreements also arise over who consumed something, who should bear the cost, and how an amount was allocated.

### 1.2 Proposed Solution
Build a conversational AI agent that converts text messages, voice recordings, and images into structured group expenses. Members interact through a shared web conversation. The agent extracts details, identifies participants, proposes allocations, asks for clarification when information is missing, and presents every expense for approval before it enters the confirmed ledger.

* Maintain a shared expense history and evidence for every expense.
* Calculate member balances and end-of-trip settlement suggestions.
* Explain allocations using stored messages, receipts, and version history.
* Handle rejection, correction, and disputes through explicit approval workflows.

> **Core Principle:** The conversation is the interface; the database is the source of truth. AI interprets inputs and proposes changes. Backend code validates and executes financial operations deterministically.

---

## 2. Users, Groups and Identity

* Any operator using the MVP interface can create a trip group, name it, and set trip start/end dates.
* The operator can create dummy members directly in the web interface and select a member as the sender of each message.
* Real registration and authentication are out of scope for the MVP. Dummy-member selection simulates identity; it is not production-grade security.
* Members have unique internal IDs, display names, optional aliases, and membership statuses.
* Invited members must accept before becoming active. Acceptance can be simulated in the interface.
* Only active members can be selected as participants in new expenses. Guests are temporary identities attached to an expense.
* Distinguish **payer**, **participant**, **guest**, and **guest sponsor**. These roles are not interchangeable.

---

## 3. Functional Requirements

### 3.1 Shared Group Conversation
* Each group has a shared conversation visible to all group members.
* Support text, voice recordings, and image uploads.
* Display sender, timestamp, message/media preview, AI responses, clarification questions, expense proposals, approvals, and dispute updates.
* All expense-related messages, clarifications, and disputes are visible to every group member.
* Every message stores group ID, sender ID, type, original content or media reference, timestamp, and processing status.
* Preserve original messages after processing; do not replace them with AI-generated summaries.

### 3.2 Input Formats and Languages
* **Input formats:** Text, voice recordings, and images.
* **Languages:** English and Hindi/Hinglish.
* Understand conversational expressions, not only fixed commands.
* **Examples:**
  * *"I paid 1200 for dinner. Split it equally between me, Rahul and Rohit"*
  * *"Abhi maine Rahul aur Rohit ke saath pav bhaji khayi. Bill 300 tha, teeno mein barabar baant do"*
  * *"I bought a bottle of water for myself. Don't split it."*

### 3.3 Image and Document Understanding
* Accept restaurant bills, shopping receipts, menu cards, rate charts, price labels, and payment screenshots.
* Classify the image before extracting or using its contents.
* A menu/rate chart is not proof of a purchase. Do not assume its listed price is the amount paid without confirmation.
* For receipts, extract merchant, date/time, items, quantities, prices, taxes/charges, and total where available.
* If the actual amount paid or other required detail is unclear, ask rather than guess.
* Store the original image and link it to the relevant message and expense.

### 3.4 Expense Proposal Extraction
Extract a structured proposal containing, where available:
* Title/description
* Total amount and currency
* Date/time
* Payer, participants, guests, and sponsors
* Item details
* Allocation method and each proposed share
* Evidence and source message IDs
* Uncertainty indicators

**Extraction Rules:**
* Do not invent missing values or identities.
* Ask clarification questions when required fields are missing or ambiguous.
* Create a proposal only when there is enough information to calculate and validate allocations.
* Use strict JSON schemas for model outputs and validate them before backend use.

### 3.5 Supported Allocation Types

| Type | Rule | Example |
| :--- | :--- | :--- |
| **Equal** | Divide total equally among selected members. | ₹900 across A, B and C = ₹300 each. |
| **Personal** | Assign entire expense to one person. | Rohit's ₹30 water bottle is charged only to Rohit. |
| **Custom amount** | User specifies exact amount per person; sum must equal total. | ₹1,000: A ₹500, B ₹300, C ₹200. |
| **Percentage** | User specifies percentages totalling 100%. | A 50%, B 30%, C 20%. |
| **Item-wise** | Assign each item to one or more people. Shared items are split equally by default. | Pizza ₹600 to A/B; burger ₹200 to A. |
| **Guest** | Record guest consumption separately and optionally charge a member as sponsor. | Guest's share is charged to Rohit if explicitly specified. |

**Allocation Rules:**
* If an item is shared by multiple selected people, split its cost equally by default.
* If the user intends a different item split, ask for clarification.
* Use integer paise internally; never use binary floating-point for money.
* Validate that allocations sum exactly to the total, percentages total 100%, and no share is negative.
* Use a deterministic rounding policy and never silently discard a difference.
* For guest accounting, retain both the guest identity and the responsible sponsor where specified.

### 3.6 Proposal and Initial Approval
1. Member submits an expense-related message.
2. AI extracts details; backend validates the proposal and allocations.
3. If information is missing, agent asks a clarification question.
4. When complete, display an expense proposal with total, payer, participants, items, allocation, individual shares, and evidence.
5. The payer approves or rejects the proposal.
6. Only after payer approval does the expense become confirmed and enter the ledger.

> **Initial Approval Rule:** Only the payer needs to approve a new expense. If someone other than the payer submitted it, request approval from the payer.

### 3.7 Rejection and Correction
1. Payer rejects the proposal.
2. Agent asks the payer what needs to be corrected.
3. Payer provides the correction or clarification.
4. Agent updates the proposal; backend recalculates and validates allocations.
5. Backend compares old and new allocations to identify every member whose financial share changed.
6. Request approval from the payer and every member whose share changed.
7. Confirm only after all required approvals. Preserve the original proposal, rejection, correction, and approvals.

### 3.8 Disputes
* Any member can question or dispute a confirmed expense.
* Agent retrieves the expense, original messages, allocation details, and evidence before explaining it.
* If a correction is requested, create a revised proposal and recalculate allocations.
* Every member whose financial share changes must approve the dispute resolution.
* Unaffected members do not need to approve.
* The original confirmed expense remains unchanged until all required approvals are received.
* If resolution is rejected or not approved, retain the original expense.
* Preserve dispute description, evidence, proposed change, approvals, and final resolution.

### 3.9 History and Explanations
* Answer questions such as *"Why was I charged 250?"*, *"Who shared this dinner?"*, and *"What changed after the dispute?"*
* Use stored records and evidence, not unsupported recollection.
* Maintain original input, extracted fields, proposal versions, approvals, evidence, disputes, and final allocation.

### 3.10 Balances and Settlement
* For each confirmed expense, credit the payer for the amount paid and debit responsible members for their allocated shares.
* Attribute a guest's share to the designated sponsor for group balance calculations when specified.
* Only confirmed expenses affect balances; pending proposals and disputes do not.
* At trip end, calculate net balances and suggest transfers that settle all balances, minimising transfers where practical.
* **Example:** Rahul $+1,000$, Sourav $-600$, Rohit $-400 \implies$ Sourav pays Rahul ₹600; Rohit pays Rahul ₹400.
* Display settlement suggestions only. Do not initiate UPI payments or transfer money.

### 3.11 Date and Currency
* INR only for MVP.
* Expense dates must fall within the group's trip start and end dates.
* Use the trip date range as context; ask for clarification if a required date is unclear.
* Store timestamps consistently and display in the appropriate local time zone.

---

## 4. Technical Architecture

Use a modular monolithic architecture. A small number of well-defined services is sufficient. Do not build a sophisticated multi-agent system for the MVP.

| Step | Component | Responsibility |
| :--- | :--- | :--- |
| **1** | Next.js web app | Group chat, member selector, uploads, proposals, and approvals. |
| **2** | FastAPI backend | API, orchestration, business rules, and persistence. |
| **3** | Input processing | Text normalisation, speech transcription, image classification, and OCR. |
| **4** | AI understanding | Intent, extraction, participant candidates, ambiguity, and response drafting. |
| **5** | Context resolver | Retrieve group members, aliases, relevant messages, and pending expenses. |
| **6** | Proposal + validation | Schema validation, deterministic split engine, and completeness checks. |
| **7** | Workflow engine | Clarification, payer approval, correction, and dispute approvals. |
| **8** | PostgreSQL ledger | Confirmed expenses, versions, allocations, and audit history. |
| **9** | Financial engine | Balances and settlement suggestions. |
| **10** | SIE guardrails | Check every outgoing AI-generated message before delivery. |

### 4.1 AI vs Backend Responsibilities

| AI May Do | Backend Must Do |
| :--- | :--- |
| Understand natural language and Hindi/Hinglish. | Store and retrieve authoritative records. |
| Extract items, amounts, and possible participants. | Validate member identities and expense data. |
| Interpret media and draft clarifications. | Calculate allocations, balances, and settlements. |
| Retrieve relevant context and draft explanations. | Enforce approval rules and state transitions. |
| Generate user-facing response drafts. | Maintain ledger, versions, evidence, and audit history. |

> **Prohibited:** The LLM must never directly update confirmed ledger records, independently calculate final balances, approve expenses, bypass approval rules, invent missing values, or silently rewrite historical records.

### 4.2 Recommended Technology Stack

| Layer | Technology | Purpose |
| :--- | :--- | :--- |
| **Frontend** | Next.js, React, TypeScript | Web application. |
| **UI** | Tailwind CSS | Responsive interface. |
| **Backend** | Python, FastAPI | API and business logic. |
| **AI Orchestration** | Python modular services | Coordinate model calls and workflows. |
| **Database** | PostgreSQL | Authoritative application data. |
| **Vector Search** | pgvector or SIE-supported retrieval | Semantic context retrieval only. |
| **Specialist AI** | Superlinked SIE | Required hackathon infrastructure for relevant specialist capabilities. |
| **General LLM** | OpenAI or compatible provider | Language understanding and response drafting. |
| **Speech/OCR** | SIE-supported capabilities | Voice transcription and image/document extraction. |
| **File Storage** | Local during development; S3-compatible in deployment | Receipts, images, and recordings. |
| **Background Jobs** | FastAPI background tasks initially; Celery + Redis if needed | Asynchronous processing. |
| **Deployment** | Render, Railway, or VPS | Host frontend and backend. |
| **API Docs** | FastAPI OpenAPI/Swagger | Developer testing. |

### 4.3 SIE Integration Requirements
* Use SIE for relevant specialist capabilities such as speech, OCR/image extraction, structured extraction, embeddings, retrieval/reranking, and outgoing-message guardrails.
* Inspect current official SIE documentation before coding. Verify supported APIs, model names, SDK methods, authentication, and request/response formats.
* Do not invent endpoint names or assume unsupported third-party models are callable through SIE.
* Build a dedicated SIE service layer so integrations can change without rewriting business logic.
* Use SIE Serverless initially if it is the fastest supported path. Keep credentials in environment variables.
* Run a guardrail check on every outgoing AI-generated message.

### 4.4 Repository Structure

```text
group-expense-agent/
├── frontend/
│   ├── app/
│   ├── components/
│   ├── hooks/
│   ├── services/
│   ├── types/
│   └── public/
├── backend/
│   ├── app/
│   │   ├── main.py
│   │   ├── api/
│   │   ├── core/
│   │   ├── models/
│   │   ├── schemas/
│   │   ├── database/
│   │   ├── services/
│   │   │   ├── group_service.py
│   │   │   ├── conversation_service.py
│   │   │   ├── input_service.py
│   │   │   ├── ai_service.py
│   │   │   ├── sie_service.py
│   │   │   ├── context_service.py
│   │   │   ├── expense_service.py
│   │   │   ├── split_engine.py
│   │   │   ├── approval_service.py
│   │   │   ├── dispute_service.py
│   │   │   ├── balance_service.py
│   │   │   └── settlement_service.py
│   │   └── utils/
│   └── tests/
├── storage/
├── scripts/
├── docs/
├── .env.example
├── docker-compose.yml
└── README.md
```

---

## 5. Database Design

Use PostgreSQL with UUID primary keys. The following entities form the recommended MVP schema; add fields and constraints as needed, but preserve the relationships and financial invariants.

| Table | Important Fields / Purpose |
| :--- | :--- |
| `users` | `id`, `display_name`, `created_at`. MVP operator records only; no real authentication. |
| `groups` | `id`, `name`, `trip_start_date`, `trip_end_date`, `currency`, `status`, `created_at`. Currency is INR. |
| `group_members` | `id`, `group_id`, nullable `user_id`, `display_name`, `membership_status`, `created_at`. Status: `INVITED`, `ACTIVE`, `DECLINED`, `REMOVED`. |
| `member_aliases` | `id`, `member_id`, `alias`, `created_at`. |
| `invitations` | `id`, `group_id`, `member_id`, simulated invitation reference/token, `status`, `created_at`, `accepted_at`. |
| `messages` | `id`, `group_id`, `sender_member_id`, `message_type`, `text_content`, nullable `media_id`, `timestamp`, `processing_status`, nullable `related_expense_id`. |
| `media_assets` | `id`, `group_id`, `message_id`, `storage_path`, `media_type`, `mime_type`, `file_size`, `uploaded_at`. |
| `expenses` | `id`, `group_id`, `title`, `description`, `total_amount_paise`, `currency`, `payer_member_id`, `expense_date`, `allocation_type`, `status`, `current_version`, `created_by_member_id`, `created_at`, `confirmed_at`. |
| `expense_versions` | `id`, `expense_id`, `version_number`, `expense_snapshot_json`, `change_reason`, `created_by`, `created_at`. |
| `expense_items` | `id`, `expense_version_id`, `item_name`, `quantity`, `unit_price_paise`, `total_price_paise`. |
| `expense_allocations` | `id`, `expense_version_id`, nullable `item_id`, nullable `member_id`, nullable `guest_id`, nullable `guest_sponsor_member_id`, `share_amount_paise`, `allocation_method`. Enforce valid responsible identity. |
| `guests` | `id`, `group_id`, `display_name`, `created_at`. |
| `approvals` | `id`, `expense_id`, `expense_version_id`, `member_id`, `approval_type`, `status`, `comments`, `created_at`, `responded_at`. Types: `INITIAL_PAYER_APPROVAL`, `CORRECTION_APPROVAL`, `DISPUTE_APPROVAL`. Status: `PENDING`, `APPROVED`, `REJECTED`. |
| `disputes` | `id`, `expense_id`, `raised_by_member_id`, `description`, `proposed_changes_json`, `status`, `created_at`, `resolved_at`. |
| `audit_logs` | `id`, `group_id`, nullable `expense_id`, nullable `actor_member_id`, `action_type`, `previous_state_json`, `new_state_json`, `related_message_id`, `created_at`. |

*Additional tables may be introduced for processing jobs, model outputs, message-to-message references, settlements, and notifications. Avoid unnecessary schema complexity before required use cases exist.*

---

## 6. State Transitions and Financial Invariants

### 6.1 Expense States

| State | Meaning / Allowed Next Step |
| :--- | :--- |
| `PROPOSED` | Proposal generated; can need clarification or proceed to approval. |
| `NEEDS_CLARIFICATION` | Awaiting missing information; return to proposal after clarification. |
| `PENDING_APPROVAL` | Awaiting payer approval. |
| `REJECTED` | Payer rejected; agent asks what to correct. |
| `PENDING_CORRECTION_APPROVAL` | Corrected version awaiting payer and changed-share member approvals. |
| `CONFIRMED` | Approved and included in the ledger. |
| `DISPUTED` | A confirmed expense has an open dispute. |
| `PENDING_DISPUTE_APPROVAL` | Revised version awaiting approval from every member whose share changes. |
| `SETTLED` | Expense/group settlement has been recorded, if settlement tracking is implemented. |

### 6.2 Approval Rules

| Scenario | Required Approval |
| :--- | :--- |
| **New expense** | Payer. |
| **Correction after rejection** | Payer and every member whose financial share changed. |
| **Dispute resolution** | Every member whose financial share changes. |
| **Unaffected member** | No approval required. |

### 6.3 Mandatory Financial Invariants
1. Sum of allocations equals expense total.
2. Every allocation has a valid responsible member or guest sponsor.
3. No allocation is negative.
4. Percentages total 100% when percentage allocation is used.
5. Only confirmed expenses affect balances.
6. Pending proposals and disputes do not change confirmed balances.
7. Every revision preserves previous versions.
8. Only eligible members can approve a proposal.
9. Approval refers to the exact expense version being reviewed.
10. Approval of an older version cannot approve a newer version.
11. Confirm expense and associated ledger changes in a database transaction.

---

## 7. Context and Message Association

Correctly associating a new message with the right expense is a major engineering challenge. Multiple proposals may be pending in the same group.

* Maintain group-level message history and explicit expense/proposal IDs.
* Link a message to an expense when the association is clear.
* Use recent context and semantic retrieval only as supporting evidence.
* If several expenses are plausible, ask the member which one they mean.
* Never associate messages solely because names, amounts, or item descriptions look similar.
* Support multiple simultaneous pending expense proposals without cross-linking.

---

## 8. API Design

| Area | Method and Endpoint | Purpose |
| :--- | :--- | :--- |
| **Groups** | `POST /groups` | Create group. |
| **Groups** | `GET /groups`; `GET /groups/{group_id}` | List groups and retrieve details. |
| **Members** | `POST /groups/{group_id}/members`; `GET /groups/{group_id}/members` | Add/list dummy members. |
| **Invitations** | `POST /groups/{group_id}/invitations`; `POST /invitations/{invitation_id}/accept` | Create and accept invitations. |
| **Aliases** | `POST /members/{member_id}/aliases` | Add member alias. |
| **Messages** | `POST /groups/{group_id}/messages`; `GET /groups/{group_id}/messages` | Submit and retrieve conversation messages. |
| **Expenses** | `POST /groups/{group_id}/expenses`; `GET /groups/{group_id}/expenses` | Create proposals and list expenses. |
| **Expense Details** | `GET /expenses/{expense_id}`; `GET /expenses/{expense_id}/history` | Retrieve expense and version history. |
| **Approval** | `POST /expenses/{expense_id}/approve`; `POST /expenses/{expense_id}/reject` | Approve or reject proposal. |
| **Correction** | `POST /expenses/{expense_id}/correct` | Submit correction details. |
| **Disputes** | `POST /expenses/{expense_id}/disputes`; `POST /disputes/{dispute_id}/approve`; `POST /disputes/{dispute_id}/reject` | Raise and resolve disputes. |
| **Finance** | `GET /groups/{group_id}/balances`; `GET /groups/{group_id}/settlement` | Get balances and settlement suggestions. |

*These are proposed endpoints, not immutable names. Keep API contracts RESTful, documented, and consistent. Validate all request and response bodies with typed schemas.*

---

## 9. Frontend Requirements

### 9.1 Group Dashboard
* List groups, trip dates, member counts, and status; provide create-group action.

### 9.2 Group Creation and Member Management
* Enter group name and trip dates; add dummy members; edit names; add aliases; invite members; simulate acceptance; show active and invited members.

### 9.3 Group Conversation
* Shared history; sender/member selector; text input; voice record/upload; image upload; timestamps; AI responses; proposal cards; clarification prompts; approval controls.

### 9.4 Expense Proposal Card
* Show description, payer, total, participants, guests/sponsors, item breakdown, allocation method, each share, evidence preview, and approval status. Show approve/reject controls only for eligible selected member.

### 9.5 Expense History
* List expenses with confirmed, pending, disputed, rejected, and settled filters. Open an expense to inspect versions, evidence, and approvals.

### 9.6 Balances and Settlement
* Show each member's net balance, total paid, total share, and suggested transfers. Actual payment integration is excluded.

---

## 10. Stage-wise Implementation Plan

The stages below are implementation milestones, not a requirement that every advanced feature be completed before the hackathon. Prioritise a working end-to-end core workflow. Each stage should be independently testable; defer lower-priority features if the deadline requires it.

### Stage 1: Foundation and Core Web App
* **Tasks:** Create repository; Next.js frontend; FastAPI backend; PostgreSQL and migrations; group creation; dummy members; aliases; simulated invitations/acceptance; dashboard; shared text conversation; sender selector.
* **Deliverable:** Working app where groups and dummy members can be created and text messages sent in a shared conversation.

### Stage 2: AI Input Processing and SIE
* **Tasks:** Read current SIE docs; configure credentials; build SIE service layer; speech transcription; image classification/OCR; English and Hindi/Hinglish normalisation; LLM extraction into strict JSON; ambiguity detection; clarification questions; guardrail checks on outgoing messages.
* **Deliverable:** Agent accepts text, voice, and images in two languages, extracts expense details, and asks rather than guessing.

### Stage 3: Expense Engine and Approvals
* **Tasks:** Create proposals; implement all split types; deterministic paise calculations; allocation validation; payer approval; rejection/correction; detect changed shares; request required approvals; confirm only after approvals; version history and evidence links.
* **Deliverable:** A complete reliable flow from expense input to approved, confirmed ledger entry.

### Stage 4: Disputes and Context
* **Tasks:** Dispute creation; revised proposals; identify changed shares; approval workflow; preserve original until approved; evidence-backed explanations; message-to-expense association; multiple pending proposals; semantic retrieval/reranking if useful.
* **Deliverable:** Members can question expenses, dispute them, and approve/reject resolutions.

### Stage 5: Balances and Settlement
* **Tasks:** Balance engine; guest sponsor accounting; settlement optimisation; balances/settlement UI; loading and error states; media retrieval; end-to-end testing.
* **Deliverable:** Working trip workflow through balances and settlement suggestions.

### Stage 6: Testing, Deployment and Demo
* **Tasks:** Test splits, rounding, approvals, disputes, guests, concurrency, languages, and formats; verify SIE guardrails; deploy; prepare synthetic demo data; README and demo recording/script.
* **Deliverable:** Deployed, reproducible MVP demonstration.

---

## 11. Scope Prioritisation and Definition of a Successful MVP

> **Do Not Over-Engineer:** A modular FastAPI backend with a few well-defined AI services and deterministic workflow logic is the recommended architecture. Do not spend the limited MVP timeline building a sophisticated multi-agent architecture. Avoid unnecessary microservices and multiple autonomous agents. The goal is a reliable workflow that can be understood, tested, and debugged.

### 11.1 Minimum Successful Demonstration
The minimum successful demonstration is a group conversation that can turn text, voice, and image inputs into validated, approved expenses and calculate settlement suggestions. Prioritise this end-to-end path over completing every advanced feature.

* Create a group and dummy members.
* Submit expense inputs as text, voice, and image.
* Understand English and Hindi/Hinglish.
* Generate a structured proposal and ask clarification when needed.
* Apply deterministic splits and validate totals.
* Obtain payer approval before confirming an expense.
* Calculate balances and settlement suggestions.
* Demonstrate at least one ambiguous case where the agent asks instead of guessing.

### 11.2 MVP Included
* Web app, group creation, dummy members, and simulated invitation acceptance.
* Shared conversation; text, voice, and image input; English and Hindi/Hinglish.
* SIE integration; expense extraction; all specified split types; clarification.
* Proposal cards; payer approval; rejection/correction; changed-share approvals.
* Disputes and changed-share approvals, subject to implementation time.
* Expense history, evidence storage, balances, and settlement suggestions.
* Outgoing AI-message guardrails.

### 11.3 Explicitly Out of Scope
* Real authentication; real WhatsApp or phone integration; actual UPI payments; bank integration.
* Multi-currency; automatic payment collection; production identity verification.
* Complex recurring expenses; advanced analytics; multi-trip personal finance dashboard.
* Automatic media deletion policy after trip.

### 11.4 Priority if Time Is Limited
1. Group, dummy members, and shared chat.
2. Text-based expense extraction and proposal generation.
3. Deterministic split engine and payer approval.
4. Image OCR and voice processing through SIE.
5. Balances and settlement suggestions.
6. Disputes, versioning, and evidence-backed explanations.
7. UI polish, deployment, and demo preparation.

*Do not delay the core flow to implement sophisticated agent orchestration, advanced analytics, or real-world integrations.*

---

## 12. Testing Requirements

### 12.1 Functional Tests

| Test Case | Expected Result |
| :--- | :--- |
| **Equal split among three** | Correct equal allocations. |
| **Personal expense** | Entire share assigned to one person. |
| **Custom and percentage split** | Amounts/percentages validated. |
| **Item-wise split** | Shared items split equally among selected people by default. |
| **Guest expense** | Guest share charged to specified sponsor. |
| **Missing payer / unclear participants** | Agent asks for clarification. |
| **Menu image** | Not treated as proof of purchase or payment. |
| **Receipt image** | Extract available bill details. |
| **Voice input** | Transcribe and process expense. |
| **Payer approval** | Expense enters confirmed ledger. |
| **Payer rejection** | Agent asks what needs correction. |
| **Corrected proposal** | Payer and changed-share members approve. |
| **Dispute** | Original remains unchanged until resolution approvals. |
| **Expense explanation** | Uses stored evidence and history. |
| **Settlement** | Suggested transfers clear net balances. |

### 12.2 Financial and Reliability Tests
* Test unequal splits, fractional paise, multiple items, multiple participants, guest sponsors, and zero-share participants.
* Test invalid percentages, mismatched allocation totals, negative values, and rounding.
* Test duplicate messages/retries, duplicate approvals, stale approvals, and model/API failures.
* Prevent unauthorised member approvals and cross-group record access.
* Ensure pending expenses never affect balances and unrelated messages are not linked.
* Use automated unit tests for financial calculations and state transitions.

---

## 13. Security, Privacy and Data Handling

* No real authentication in MVP, but enforce group/member business rules in backend.
* Never expose API keys in frontend code; use environment variables.
* Validate uploaded file types and sizes; associate every file with a group and message.
* Prevent normal application APIs from exposing another group's records.
* Validate the selected dummy member for every action.
* Maintain audit history for expense changes and approvals.
* Retain receipts, images, and voice recordings for the entire trip; post-trip retention policy remains for later decision.
* Clearly label dummy-member selection as a simulation, not production-grade security.

---

## 14. Hackathon Demonstration Plan

Prepare synthetic data and demonstrate at least five cases covering three input formats and two languages:

1. **Hindi/Hinglish text:** Meal shared by three; extract, split, propose, and obtain payer approval.
2. **Receipt image:** Extract items and prices; assign participants item by item; ask if allocation is unclear.
3. **Voice input:** Transcribe a personal expense, create proposal, and obtain approval.
4. **Ambiguous menu image:** Recognise menu is not proof of payment; ask for actual amount or confirmation.
5. **Correction/dispute:** Retrieve original evidence, create revised proposal, identify changed shares, collect approvals, and preserve history.

**Additional Demo Checklist:**
* Show a messy alias/member reference resolved correctly.
* Show one ambiguous case where the agent asks instead of guessing.
* Show one expense held for approval.
* Show structured JSON output and SIE guardrail validation.
* Show final settlement suggestions.

---

## 15. Closest Existing Product and Differentiation

The closest product category is shared expense trackers such as Splitwise. Expense splitting and settlement calculation are not new. The differentiation is conversational, multimodal, evidence-backed expense processing and a structured correction/approval workflow.

| Existing Expense Trackers | Proposed Application |
| :--- | :--- |
| Manual expense entry | Natural-language, voice, and image input. |
| Manual participant selection | AI-assisted participant identification. |
| User-configured splits | AI-generated proposals with deterministic validation. |
| Basic expense records | Evidence-linked records and shared conversation context. |
| Manual correction | Conversational correction workflow. |
| Limited dispute workflow | Versioned disputes with changed-share approvals. |
| Basic expense details | Evidence-backed explanations and auditable history. |

> **Core Value Proposition:** A conversational financial agent that turns unstructured group conversations into verified financial agreements and manages shared expenses.

---

## 16. Instructions to the Coding Assistant

1. Inspect the existing repository before making changes.
2. Build incrementally according to the stages; do not attempt the entire product in one pass.
3. Before Stage 1 coding, propose folder structure, database schema, core API contracts, dependencies, and a short implementation plan.
4. Implement Stage 1 first and verify group creation, dummy-member creation, and shared text messaging before proceeding.
5. Use a modular monolithic backend with clear service boundaries; do not build a complex multi-agent system.
6. Keep all monetary calculations deterministic and independent of the LLM.
7. Use typed schemas for model outputs and validate every AI-generated proposal.
8. Never let the LLM directly modify confirmed ledger records.
9. Preserve original messages, evidence, versions, and approvals.
10. Implement approval rules as explicit backend logic and use database transactions for confirmation.
11. Add automated tests for financial calculations and state transitions.
12. Verify SIE integrations against current official documentation; isolate them behind a service layer.
13. Do not add authentication, WhatsApp integration, or payment processing to the MVP.
14. Prioritise a working end-to-end flow over visual complexity.
15. Use synthetic development/demo data and document setup, environment variables, and API usage.
16. At the end of each stage, verify the deliverable before starting the next.

---

## 17. MVP Definition of Done

1. Create a trip group and add dummy members.
2. Select a member and send text, voice, or image input.
3. Understand the input in English or Hindi/Hinglish.
4. Generate a validated expense proposal with appropriate allocations.
5. Ask clarification when required rather than guessing.
6. Obtain payer approval before adding a new expense to the confirmed ledger.
7. Handle rejection by asking the payer for corrections, updating the proposal, and collecting required approvals.
8. Support disputes with approval from every member whose financial share changes.
9. View expense history and supporting evidence.
10. Calculate accurate member balances and settlement suggestions.

> **Final Success Criterion:** A reliable, demonstrable end-to-end financial workflow. The quality of validation, approval handling, and ledger correctness matters more than the number of AI features or agents.