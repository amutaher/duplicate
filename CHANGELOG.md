# v0.1.2 — simplified Bulk Role Permissions

Incremental update to v0.1.1. No changes to permission-writing engine, Replicate Role, User Permission Manager, schemas, hooks or migrations.

## Changes

- Modern, theme-aware responsive layout with numbered sections, a clear role mode indicator, grouped resource controls, cleaner filter panels, improved preview metrics/table, and an Apply action after the preview with live selected-change count.
- Edit Existing (unchecked by default) appears before the role field. New mode uses an empty Data field; existing mode uses a native Role Link. Server rejects existing role names in New mode and missing names in Existing mode. After creation, switch to Existing mode for verification. Legacy API create-if-missing behavior is preserved for clients omitting role_mode.
- Removed static Application, Module, Target Role State, Custom Override State, Resource Origin and Include inactive domains controls. Dynamic resource filters are the only resource-scope controls on Desk. Legacy API options remain supported; inactive domains remain excluded by default.
- Corrected native FilterGroup metadata: first field ID (`name` internally), Link with options equal to the resource type. Native Link defaults to Equals. Applies to DocType, Report and Page. No global Frappe changes. Empty groups clearly indicate All eligible; reset clears all groups. Add/remove counts and focusout handling improved.
- Added explicit mode tests, including collision during preview/apply, new role creation and subsequent idempotency, and backwards compatibility.

## Manifest (relative to repository root)

Modified (6):
- `duplicate/duplicate/page/bulk_role_permissions/bulk_role_permissions.js` — layout, role mode, filter metadata, selection and preview UX.
- `duplicate/api/bulk_permissions.py` — explicit role-mode enforcement while preserving legacy API.
- `tests/test_permission_engine.py` — five additional offline regression tests.
- `duplicate/__init__.py` — version 0.1.2.
- `README.md` — updated usage and compatibility.
- `CHANGELOG.md` — this release record.

Total modified: 6. Added: 0. Removed: 0.

## Verification and staging acceptance

24/24 offline Python tests passed, including the 19 prior regression tests. JS syntax, Python syntax, JSON and package integrity checked. Native ID behavior verified against Frappe v15 source (`model.js`, `field_select.js`, `filter.js`, `filter_list.js`). No live Frappe browser, Link-search or database tests were performed for this release; visual styling and runtime client integration need staging verification.

1. Open Bulk Role Permissions as System Manager. Verify Edit Existing is off, above an empty Role Name Data field; toggle on to see a Role Link. Preview an existing name in New mode: it must be rejected.
2. Select DocTypes only. Add a Filter. Verify ID, Equals and a native DocType Link selector; search and choose Sales Invoice. Verify Add a Filter again, Module Link, In, and Clear Filters; ensure an empty group reads All eligible. Test equivalent ID behavior for Report and Page. Confirm static filter controls are absent.
3. Preview a narrowly filtered disposable new role, select only desired rows, apply, and confirm the role switches to Existing mode. Repeat Preview to check idempotency. Verify old role permissions and standard definitions remain unchanged.
4. Verify light/dark modes and narrow viewport layout, result search/pagination and selection counts. Confirm Page acknowledgement and stale-preview rejection. No migrations required for upgrading from v0.1.1; build, clear cache, restart, hard refresh. For older releases, follow full migration procedure.

---

# v0.1.1 — Bulk Role Permissions: native dynamic filtering and UX

Scope: incremental update to v0.1.0; the existing permission write engine, Replicate Role, User Permission Manager, schemas, hooks and migrations are unchanged.

## Changes

- Replaced the fixed resource-specific filter controls with page-local, scoped subclasses of Frappe v15's native FilterGroup and Filter, following Data Export. One group per active resource type; field/type-aware value controls; supported operators are Equals, Not Equals, Like, Not Like, In, Not In and Is (depending on field type). The metadata allowlist excludes arbitrary query text, script fields, child-table conditions, and business-record filtering. AND within each group; common scope intersects each type. No arbitrary nested OR support.
- Added validated server-side metadata filters, bound to the preview token. Frappe's parameterized get_all queries resolve matching resource names. Repeated conditions are preserved; empty matches never fall back to an unrestricted query. Invalid and incomplete conditions fail closed. Existing API filters still work. Target-role and custom-override states are independently selectable. Explicit resource names must satisfy all active filters.
- Redesigned the page into three sections (target/permissions, resource filters, preview). Existing-role Link control; explicit creation mode; conditionally visible rights and Page acknowledgement; app/module dependency; collapsible type filter builders; reset controls; summary metrics; searchable/paginated result table, sticky headings, action/type filtering, selected-change counts and cross-page selection. Apply disabled until a valid preview has selected changes. Settings edits and stale responses invalidate preview; server verification remains authoritative.

## File manifest (relative to repository root)

Added (1):
- `duplicate/services/resource_filters.py` — metadata fields, operators, strict validation and Frappe query adapter.

Modified (6):
- `duplicate/api/bulk_permissions.py` — integrate native filter tuples and combined state filters into planning and preview/apply verification.
- `duplicate/duplicate/page/bulk_role_permissions/bulk_role_permissions.js` — native filtering and redesigned interface; scoped styles.
- `tests/test_permission_engine.py` — 8 additional offline tests and list-condition support in test DB.
- `duplicate/__init__.py` — 0.1.1.
- `README.md` — usage, examples and API compatibility.
- `CHANGELOG.md` — this release record.

No removed files.

## Verification

19/19 offline tests passed (11 existing + 8 new). New tests cover independent groups, AND and In, repeated fields, empty results, invalid fields/operators/values, stale scope/metadata changes, explicit selection, combined state filters, unchanged framework exclusions and normalized values. Python and JS syntax checked; ZIP integrity verified. These are not live Frappe integration or browser tests. Native API integration was reviewed against Frappe v15.130.0 FilterGroup and Filter source. The page-local subclasses depend on v15 internals; review on major framework upgrades.

## Staging acceptance

1. Open `/app/bulk-role-permissions` as System Manager. Select Super Audit (or a disposable role). Confirm role Link, creation toggle, Audit/Custom options, page opt-in and app/module dependency.
2. Select DocTypes and Reports; use Add a Filter to create several conditions in each group. Verify that metadata field choices and typed controls are appropriate. Remove one condition and clear a group; check the counts. Select Pages; confirm a separate Page group appears. Test In, Not In, Like and checkbox conditions. Blank filter values must be rejected.
3. Preview and compare matched names against native lists. Verify AND behavior, a zero-result filter, mixed types, common filters intersecting each group, and independent target/override states.
4. Verify preview action/type/search filters and pagination; change selections across pages; verify the selected count. Modify a scope filter after preview; Apply must become unavailable until re-preview. Apply to a disposable role using selected resources; verify other roles and standard definitions unchanged; repeat preview to verify idempotency.
5. Check Page opt-in and excluded resources. Test at desktop/mobile widths and light/dark themes. Confirm existing Replicate Role and User Permission Manager still work.

---

# Duplicate 0.1.0 — change and validation manifest

Target: Frappe v15. Baseline: user-supplied duplicate-main.zip (0.0.1).

## Findings and changes

- Original role-copy entry points inserted standard DocPerm rows, and the Role Duplicate preview could collapse owner/level distinctions. All paths now use a single effective-permission engine, native custom initialization, per-level and ownership-aware replication, and post-write verification.
- Bulk Role Permissions is a new System Manager Desk page with cascading app/module filters, resource type, origin, name, DocType type, report type/reference, permission-state and inactive-domain filters; Audit and Custom presets, preview, selection, stale-plan detection and explicit Page opt-in.
- Page and Report assignments use Custom Role, preserving existing roles and avoiding duplicate target rows. No changes to the original Page, Report, Prepared Report configuration or standard DocPerm.
- Native Role controller replication, app Role actions, Role Duplicate form, website and CLI use the same engine. The form preview is read-only; no replication into an existing role. CLI preview is default.
- Permission Operation Log records actor, operation, role, plan, before/after target permissions, skips and settings. No automatic rollback tool is implemented.
- User Permission Manager and its APIs: explicit administrator and document checks, atomic transactions, managed-row ownership, safe synchronization, explicit scope, no manual row adoption, corrected deletion hook, safer UI rendering, and tracking field setup during installation/migration.
- Version bumped, v15 CI pinned, tests updated. Original license, screenshots and unrelated files retained.

## Validation and deployment gate

Passed: 11 offline permission-engine regression tests; Python compilation; JS syntax checks; JSON and Jinja syntax parsing. These tests use simulated Frappe data/services and do not establish real database, Redis, permission-cache, browser or migration compatibility. Frappe integration tests are included but not run. No production site or database was changed.

Before deploying to production, on a staging copy:

1. Back up database, files and source; inspect competing Role controller overrides. Migrate and build; confirm new Desk route, operation log and Role actions appear for System Manager and are inaccessible to ordinary users.
2. Preview Super Audit with DocTypes and Reports enabled; verify original custom and standard rules, child-table exclusions, Single DocType handling, optional field levels and excluded pages/reports. Apply a small selection, rerun preview, then apply the intended full scope. Verify other roles and original standard rows did not change.
3. Clone a test role with mixed standard/custom rules, owner restrictions, higher levels, Page and Report assignments. Verify target rows match effective source access, no duplicate assignments are created and no existing role is overwritten. Test original Role Duplicate form, native Role action and CLI.
4. Confirm stale previews, ambiguous overrides, failed validation and unauthorized requests do not commit partial changes. Exercise real Redis transaction locking and cache refresh. Avoid concurrent edits in core or other apps during operation.
5. Test a dedicated audit user with no other privileged roles: document access, report export, user restrictions, no unintended modifications, and selected Pages' server-side actions. Review all custom reports and pages before granting them.
6. Test User Permission Manager create/update/bulk assignment, manual permission conflict, legacy invalid scope, deactivation and deletion. Verify no unrelated rows change and a failed bulk operation rolls back.
7. Review operation logs and verify an independent database backup can be restored. Existing unrelated duplicates and historical standard permission mutations require separate review; the upgrade intentionally does not repair them automatically.

## Exact file manifest

Compared by file bytes against the original uploaded ZIP: **23 modified, 15 added, 0 removed**. Generated caches excluded.

## Modified files

- `.github/workflows/ci.yml`
- `README.md`
- `duplicate/__init__.py`
- `duplicate/api/role_utils.py`
- `duplicate/api/user_permission_utils.py`
- `duplicate/duplicate/commands/role_commands.py`
- `duplicate/duplicate/doctype/role_duplicate/role_duplicate.js`
- `duplicate/duplicate/doctype/role_duplicate/role_duplicate.json`
- `duplicate/duplicate/doctype/role_duplicate/role_duplicate.py`
- `duplicate/duplicate/doctype/role_duplicate/test_role_duplicate.py`
- `duplicate/duplicate/doctype/role_duplicate_permissions/role_duplicate_permissions.json`
- `duplicate/duplicate/doctype/user_permission_details/user_permission_details.json`
- `duplicate/duplicate/doctype/user_permission_manager/test_user_permission_manager.py`
- `duplicate/duplicate/doctype/user_permission_manager/user_permission_manager.js`
- `duplicate/duplicate/doctype/user_permission_manager/user_permission_manager.py`
- `duplicate/fixtures/demo_user_permission_manager.py`
- `duplicate/hooks.py`
- `duplicate/public/js/role.js`
- `duplicate/public/js/user.js`
- `duplicate/www/duplicate-role/index.html`
- `duplicate/www/duplicate-role/index.py`
- `duplicate/www/user-permission-manager/index.html`
- `duplicate/www/user-permission-manager/index.py`

## Added files

- `CHANGELOG.md`
- `duplicate/api/bulk_permissions.py`
- `duplicate/commands/__init__.py`
- `duplicate/duplicate/doctype/permission_operation_log/__init__.py`
- `duplicate/duplicate/doctype/permission_operation_log/permission_operation_log.json`
- `duplicate/duplicate/doctype/permission_operation_log/permission_operation_log.py`
- `duplicate/duplicate/page/__init__.py`
- `duplicate/duplicate/page/bulk_role_permissions/__init__.py`
- `duplicate/duplicate/page/bulk_role_permissions/bulk_role_permissions.js`
- `duplicate/duplicate/page/bulk_role_permissions/bulk_role_permissions.json`
- `duplicate/overrides/__init__.py`
- `duplicate/overrides/role.py`
- `duplicate/services/__init__.py`
- `duplicate/services/permissions.py`
- `tests/test_permission_engine.py`

## Removed files

None.
