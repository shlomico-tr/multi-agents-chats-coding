## speckit.specify output

The spec has **1 [NEEDS CLARIFICATION]** marker remaining. This is a critical scope decision that I need your input on:

---

## Question 1: External Country Data Source

**Context**: The existing internal eToro services (KYCProxy, static-resources-api, Wallet, BackOffice) provide country IDs, names, ISO codes, phone prefixes, risk groups, and provinces/regions — but **none** provide capital cities, population figures, currencies, or languages. Your feature requires all of these.

**What we need to know**: Which external data source should provide the enriched country data (capital, population, currencies, languages)?

**Suggested Answers**:

| Option | Answer                                                    | Implications                                                                                                                                                   |
|--------|-----------------------------------------------------------|----------------------------------------------------------------------------------------------------------------------------------------------------------------|
| A      | Public REST API (e.g., REST Countries / restcountries.com) | Free, well-documented, rich data. Adds external dependency outside eToro network. Needs caching for reliability. No auth required.                              |
| B      | Aggregate from internal services + static dataset          | Use KYCProxy for base country list, enrich with a static JSON/CSV bundled in the service for capital/population/currency/languages. No external dependency.      |
| C      | Internal data team provides a new data source              | Richest integration but depends on another team's timeline. Would need a new internal API or database.                                                          |
| Custom | Provide your own answer                                    | Describe your preferred data source and any constraints.                                                                                                        |

**Your choice**: _[Waiting for your response]_

---

Everything else in the spec passes validation. Once you answer this question, I'll update the spec, clear the NEEDS CLARIFICATION marker, and the spec will be ready for `/speckit.clarify` or `/speckit.plan`.


## speckit.clarify output

I've loaded the spec and completed the ambiguity/coverage scan. Here's the internal assessment summary:

- **Functional Scope**: Clear
- **Domain & Data Model**: Clear
- **Non-Functional Quality Attributes**: Partial (vague latency target)
- **Integration & External Dependencies**: Partial (external data source unresolved)
- **Edge Cases**: Clear
- **Constraints & Tradeoffs**: Clear
- **Terminology**: Clear
- **Completion Signals**: Clear

I have up to 5 clarification questions queued. Let's begin.

---

**Question 1 of up to 5** — *Integration & External Dependencies*

The spec notes an unresolved external data source for enriched country data (capital, population, currencies, languages). Which source should the service consume?

**Recommended:** Option A — RestCountries is the de facto standard free API for this exact data shape (name, codes, capital, population, currencies, languages, region). It matches every field in FR-009 out of the box with no API key required, minimizing infrastructure overhead.

| Option | Description |
|--------|-------------|
| A | RestCountries public API (restcountries.com) — free, no auth, exact data shape match |
| B | Embed a static JSON dataset in the service (no external dependency, fully self-contained) |
| C | Internal eToro service (specify which) |
| Short | Provide a different short answer (<=5 words) |

You can reply with the option letter (e.g., "A"), accept the recommendation by saying "yes" or "recommended", or provide your own short answer.
