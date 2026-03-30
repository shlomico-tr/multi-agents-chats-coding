# Feature Specification: Feed Service with Static Cache

**Feature Branch**: `feature/INFRA-0001-initial-service`  
**Created**: 2026-03-29  
**Status**: Draft  
**Input**: Build a complete Feed API service with all core feed domain elements, internal static cache, Cosmos DB persistence, and REST endpoints on top of the existing Feed.Test.Api .NET 8 Clean Architecture project.

## User Scenarios & Testing *(mandatory)*

### User Story 1 - Get User Feed (Priority: P1)

A client requests a paginated feed for a specific user. The system returns the user's feed items ordered by timestamp (newest first), supporting optional filters for feed type and date range.

**Why this priority**: The core feed retrieval is the primary use case — without it, no other functionality is meaningful.

**Independent Test**: Can be fully tested by calling `GET /api/v1/feed/{userId}?page=1&pageSize=20` and verifying a paginated response with correct feed items.

**Acceptance Scenarios**:

1. **Given** feed items exist for userId=123, **When** GET `/api/v1/feed/123?page=1&pageSize=10`, **Then** return 200 with up to 10 items ordered by Timestamp descending, plus pagination metadata (totalCount, page, pageSize, hasMore).
2. **Given** feed items exist for userId=123, **When** GET `/api/v1/feed/123?page=1&pageSize=10&feedType=Trade`, **Then** return only items where FeedType equals Trade.
3. **Given** feed items exist for userId=123, **When** GET `/api/v1/feed/123?page=1&pageSize=10&fromDate=2026-01-01&toDate=2026-03-01`, **Then** return only items within the date range.
4. **Given** no feed items exist for userId=999, **When** GET `/api/v1/feed/999`, **Then** return 200 with an empty items array and totalCount=0.

---

### User Story 2 - Get Single Feed Item (Priority: P1)

A client requests a specific feed item by its unique ID.

**Why this priority**: Retrieving individual items is essential for detail views and linking.

**Independent Test**: Can be tested by calling `GET /api/v1/feed/item/{feedItemId}` and verifying the full item is returned.

**Acceptance Scenarios**:

1. **Given** a feed item exists with id=abc-123, **When** GET `/api/v1/feed/item/abc-123`, **Then** return 200 with the complete feed item object.
2. **Given** no feed item exists with id=not-found, **When** GET `/api/v1/feed/item/not-found`, **Then** return 404 with an appropriate error message.

---

### User Story 3 - Create Feed Item (Priority: P1)

A client creates a new feed item by submitting feed content via POST.

**Why this priority**: Content creation is the write-side complement to the read-side retrieval.

**Independent Test**: Can be tested by POSTing a valid feed item payload and verifying a 201 response with the created item ID.

**Acceptance Scenarios**:

1. **Given** a valid feed item payload with UserId, FeedType, Content, Title, **When** POST `/api/v1/feed`, **Then** return 201 with the created item including a generated Id and Timestamp.
2. **Given** a payload missing required field (e.g., no Content), **When** POST `/api/v1/feed`, **Then** return 400 with a RequestValidationException listing the missing fields.
3. **Given** a payload with an invalid FeedType value, **When** POST `/api/v1/feed`, **Then** return 400 with a validation error.

---

### User Story 4 - Static Cache for Reference Data (Priority: P2)

The system provides O(1) lookups for feed types and feed sources from an in-memory static cache that loads at startup and refreshes periodically.

**Why this priority**: Improves performance by avoiding repeated database/external lookups for reference data. Core infrastructure for the service.

**Independent Test**: Can be tested by calling `GET /api/v1/feed/types` and `GET /api/v1/feed/sources`, verifying instant responses with correct reference data.

**Acceptance Scenarios**:

1. **Given** the service has started, **When** GET `/api/v1/feed/types`, **Then** return 200 with all feed type values (Trade, Post, Comment, MarketEvent, SystemAlert, CopyTrade, Achievement).
2. **Given** the service has started, **When** GET `/api/v1/feed/sources`, **Then** return 200 with all feed source values (UserGenerated, SystemGenerated, MarketData, Social).
3. **Given** the cache refresh interval is 5 minutes, **When** the refresh job runs, **Then** the cache is updated without blocking ongoing requests (thread-safe refresh).
4. **Given** the service starts, **When** health check runs, **Then** cache freshness is reported as healthy if the last refresh was within 2x the refresh interval.

---

### User Story 5 - Get User Timeline (Priority: P3)

A client requests a user's timeline that combines their own feed items with system notifications, filtered and paginated.

**Why this priority**: Timeline is a composite view that builds on top of the base feed functionality.

**Independent Test**: Can be tested by calling `GET /api/v1/feed/{userId}/timeline` and verifying it includes both user-generated and system-generated items.

**Acceptance Scenarios**:

1. **Given** userId=123 has both personal posts and system notifications, **When** GET `/api/v1/feed/123/timeline?page=1&pageSize=20`, **Then** return a combined, chronologically ordered feed with pagination.
2. **Given** userId=123 has no items, **When** GET `/api/v1/feed/123/timeline`, **Then** return 200 with empty items.

---

### Edge Cases

- What happens when page number exceeds total pages? Return empty items array with correct totalCount.
- What happens when pageSize is 0 or negative? Return 400 validation error.
- What happens when cache refresh fails? Keep serving stale data, log warning, health check reports degraded.
- What happens when Cosmos DB is unreachable? Return 503 Service Unavailable, health check fails.
- What happens when feedItemId format is invalid? Return 400 validation error.

## Requirements *(mandatory)*

### Functional Requirements

- **FR-001**: System MUST expose `GET /api/v1/feed/{userId}` returning paginated feed items for a user, ordered by Timestamp descending.
- **FR-002**: System MUST support optional query parameters: `page` (default 1), `pageSize` (default 20, max 100), `feedType`, `fromDate`, `toDate`.
- **FR-003**: System MUST expose `GET /api/v1/feed/item/{feedItemId}` returning a single feed item or 404.
- **FR-004**: System MUST expose `POST /api/v1/feed` to create a new feed item with server-generated Id and Timestamp.
- **FR-005**: System MUST validate all incoming requests using RequestValidationException for invalid/missing fields.
- **FR-006**: System MUST expose `GET /api/v1/feed/{userId}/timeline` returning a combined feed view.
- **FR-007**: System MUST expose `GET /api/v1/feed/types` returning all feed types from the static cache.
- **FR-008**: System MUST expose `GET /api/v1/feed/sources` returning all feed sources from the static cache.
- **FR-009**: System MUST implement an internal static cache (IStaticCacheProvider) that loads reference data at startup and refreshes on a configurable interval (default 5 minutes).
- **FR-010**: The static cache MUST use ConcurrentDictionary for thread-safe access and provide Get<T>, GetAll<T>, and Refresh methods.
- **FR-011**: System MUST persist feed items in Cosmos DB with UserId as the partition key.
- **FR-012**: System MUST implement health checks for Cosmos DB connectivity and cache freshness.
- **FR-013**: All request/response DTOs MUST follow Internalize/Externalize patterns per eToro SDD conventions.

### Key Entities

- **FeedItem**: The core domain entity. Attributes: Id (string/GUID), UserId (long), InstrumentId (long, nullable), FeedType (enum), FeedSource (enum), Title (string), Content (string), MediaUrl (string, nullable), Likes (int), CommentsCount (int), IsPromoted (bool), Status (enum: Active/Deleted/Hidden), Timestamp (DateTimeOffset).
- **FeedType**: Enumeration — Trade, Post, Comment, MarketEvent, SystemAlert, CopyTrade, Achievement.
- **FeedSource**: Enumeration — UserGenerated, SystemGenerated, MarketData, Social.
- **FeedItemStatus**: Enumeration — Active, Deleted, Hidden.
- **PaginatedResult<T>**: Generic wrapper with Items, TotalCount, Page, PageSize, HasMore.

## Success Criteria *(mandatory)*

### Measurable Outcomes

- **SC-001**: All 6 REST endpoints return correct responses as defined in acceptance scenarios.
- **SC-002**: Static cache loads within 5 seconds at startup and refreshes without blocking requests.
- **SC-003**: Feed retrieval for a user with 1000+ items completes in under 200ms with pagination.
- **SC-004**: All request validation errors return structured 400 responses with field-level detail.
- **SC-005**: Health endpoints report accurate status for Cosmos DB and cache freshness.
- **SC-006**: Component tests cover all acceptance scenarios with >80% code coverage.

## Assumptions

- The service uses the existing eToro SDD template Clean Architecture (Api, Application, Domain, Infrastructure layers).
- Cosmos DB is available as the primary data store (connection string via configuration/CCM).
- No external authentication is required for v1 — endpoints are internal-facing.
- The existing Foo placeholder code will be completely replaced with Feed domain implementations.
- Background job for cache refresh uses .NET IHostedService pattern.
- Pagination uses offset-based approach (page/pageSize), not cursor-based.
- Feed timeline (US-5) reuses the same Cosmos DB repository with different query filters.
