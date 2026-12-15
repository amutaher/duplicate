# Duplicate — Frappe v15 permission administration

Version 0.1.2. A Frappe custom app for bulk role permissions, role replication and managed User Permissions. The target framework is Frappe v15; other major versions have not been validated. ERPNext is not required by the core permission engine.

## Bulk Role Permissions

As Administrator or System Manager, open Desk at `/app/bulk-role-permissions` (also available from a Role form). New Role is the default; enter a unique role name. Enable **Edit Existing** above the role field to select an existing Role using the native Link control. The server enforces this distinction. After creating a role, the page switches to Edit Existing for verification. The Audit preset grants Read, Report and Export at level 0; Single DocTypes receive Read only. Optional higher field levels receive Read only. The Custom preset allows supported permission flags to be selected explicitly. Preview first, select the desired resources, then apply. The preview shows the target role's before/after permissions, change actions, skips and pre-existing duplicates. A changed snapshot requires a fresh preview. An operation log records the plan and actor.

### Data Export-style dynamic filters (v0.1.2)

The tool uses Frappe v15's native `frappe.ui.FilterGroup`, `Filter` and field controls, scoped to metadata on the selected resource types. Choose resource types first; each active type has a separate collapsible filter builder with **Add a Filter** and **Clear Filters**. Select a field, operator and value for each condition. The fields and value controls depend on the selected resource and field type.

The Desk interface has no static resource filters. All filtering is done through the selected types’ dynamic groups. Add a Filter starts with **ID / Equals / native Link** (DocType, Report or Page). Underlying fieldname is `name`. Each group uses AND, just like Data Export. Use `In` for alternatives within one field; there are no arbitrary OR groups or child-table joins. An empty group explicitly displays “All eligible” and matches every eligible resource of that type. Deselect any resource type you do not intend to modify. Inactive domains remain excluded by default; framework exclusions and Page opt-in remain enforced. Incomplete or unsupported filter conditions are rejected server-side.

Example: choose DocTypes and Reports, then set DocType `Module In Accounts, Stock` and `Is Single Equals No`; separately set Report `Report Type Equals Script Report` and `Ref DocType In Sales Invoice, Purchase Invoice`. To select a single resource, use `ID Equals` and choose its name from the Link suggestions. Metadata filters do not filter transaction records, such as Sales Invoices themselves.

The preview defaults to changed resources, with summary counts, search by resource name/type/module, action and resource-type filters, 25/50/100-row pages, selection across all pages, and an expandable exclusion list. Only selected changed rows can be applied. Changing scope, rights or role invalidates the preview. The server recalculates and validates the filtered scope during apply. The old API filter keys remain supported for callers from v0.1.0; `resource_filters` is an optional map from resource type to native `[doctype, fieldname, operator, value]` tuples. Legacy scope keys, including `target_state`, `override_state` and `include_inactive`, remain API-only for backwards compatibility. The new optional `role_mode` key is `New` or `Existing`; if omitted, the old `create_role` semantics are retained.

Child tables, framework-protected DocTypes, system pages and disabled reports are excluded. Page access is off by default and requires explicit acknowledgement. Existing unrestricted Pages/Reports are not restricted by creating a custom override. Ambiguous override records are skipped for manual review.

### Permission semantics

* Standard DocPerm rows are never edited. Native `setup_custom_perms` copies the standard baseline only when no Custom DocPerm rows exist. Existing effective custom rows are preserved for other roles, including their owner-only rules and existing duplicates.
* Audit normalizes the selected role to a single permission row per level, removes duplicate target rows, and removes additional rights in selected DocTypes. Existing higher-level Audit rows are normalized to Read only; enabling higher field levels also grants Read at additional levels defined in metadata. Custom mode applies the chosen rules at selected levels. Audit is not an explicit deny against permissions from other roles.
* Page and Report overrides use Custom Role with Has Role child rows. Existing custom roles are retained. When creating an override, copy the existing standard roles first. Reports keep their reference DocType; Prepared Report configuration is untouched. Page and Report access are not per-action read-only grants.
* Identical-key source DocType rules during replication are merged using the union of flags; owner-only and unrestricted rows remain separate. Duplicate source Page/Report role entries do not produce duplicate target assignments. Existing unrelated duplicates are reported, not repaired. Replication uses effective source permissions, not the union of standard and custom DocPerm.
* No permissions are automatically assigned to users, role profiles, workspaces or user types. Data-level permissions, report-specific checks and custom app methods still apply. Review sensitive reports and Page server methods before granting access.

## Replicate Role

Open a Role and choose Actions → Replicate Role (or the existing Easy Duplicate Role entry). Preview the source permissions, choose a new name, and decide whether to include Pages and Reports. Pages are opt-in in the Desk interface. The existing Role Duplicate DocType remains available; its permission preview is now read-only and the operation uses live source permissions rather than stale child rows. Existing role names cannot be overwritten by replication. The native Role controller replication method delegates to the same service; the legacy website is also retained with administrator checks. Role-level metadata is copied where appropriate; user assignments are not copied.

CLI (preview is default):

```bash
bench --site SITE duplicate-role "Source Role" "Target Role"
bench --site SITE duplicate-role "Source Role" "Target Role" --apply
# Optional: --include-pages, --no-reports, --no-permissions
```

## User Permission Manager

Existing records are retained. Managed User Permissions are tracked by the app's custom link field, created idempotently during install/migrate. Assignments require System Manager access and explicit scope (all DocTypes or one applicable DocType). The manager does not silently adopt manually created permissions or those owned by another manager. Conflicts abort the operation. Synchronization removes stale rows owned by the manager for its primary user; deactivation does not silently remove existing restrictions. Explicit bulk assignment remains available. Review legacy rows with neither scope selected before saving. Sample fixtures are for disposable test sites only.

## Installation and upgrade

**Test on a staging copy first.** Back up the site database and existing app source. Confirm the installed app and framework with `bench --site SITE list-apps` and `bench version`. If Duplicate is already present, merge the package into its existing `apps/duplicate` checkout, retaining `.git` and local changes. Review the diff before replacing locally customized files. For a fresh install, place the supplied source in a Git repository, install it using the usual `bench get-app` workflow, then `bench --site SITE install-app duplicate`.

For an existing installation, from the bench directory after updating the source:

```bash
bench --site SITE backup --with-files
# Back up apps/duplicate separately before replacing source.
# After extracting and reviewing the package:
rsync -a --exclude=.git /path/to/extracted/duplicate/ apps/duplicate/
bench --site SITE migrate
bench build --app duplicate
bench --site SITE clear-cache
bench restart
```

Use the appropriate restart procedure for your deployment. Review other apps' `override_doctype_class` hooks for Role before deployment: Frappe v15 does not compose multiple overrides. The app serializes its own permission operations but does not lock out the native manager or other apps; use a maintenance window and avoid concurrent permission edits. The operation log is not a one-click rollback feature; restore from a verified backup if required. Historical standard permission mutations cannot be reconstructed from this app alone.

## Validation

Offline regression tests: `PYTHONPATH=. python tests/test_permission_engine.py`. Python syntax, JavaScript syntax, JSON and template parsing were checked. Frappe integration tests are included for a test site with this app installed; they have not been run in a live bench in the package-building environment. Use the acceptance checklist in CHANGELOG.md before production.

## Frappe v15 references

- https://github.com/frappe/frappe/blob/v15.130.0/frappe/core/doctype/data_export/data_export.js
- https://github.com/frappe/frappe/blob/v15.130.0/frappe/public/js/frappe/ui/filters/filter_list.js
- https://github.com/frappe/frappe/blob/v15.130.0/frappe/public/js/frappe/ui/filters/filter.js
- https://github.com/frappe/frappe/blob/version-15/frappe/permissions.py
- https://github.com/frappe/frappe/blob/version-15/frappe/model/meta.py
- https://github.com/frappe/frappe/blob/version-15/frappe/core/doctype/role/role.py
- https://github.com/frappe/frappe/blob/version-15/frappe/core/doctype/role_permission_for_page_and_report/role_permission_for_page_and_report.py
- https://github.com/frappe/frappe/blob/version-15/frappe/core/doctype/page/page.py
- https://github.com/frappe/frappe/blob/version-15/frappe/core/doctype/report/report.py

Original app license: MIT (see license.txt).
