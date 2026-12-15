"""Validated metadata filters for the Bulk Role Permissions planner (Frappe v15)."""

# Only actual scalar fields on the resource definitions; never child tables,
# executable report contents, arbitrary SQL, or fields on business documents.
FIELDS = {
    'DocType': {
        'name': 'text', 'module': 'text', 'restrict_to_domain': 'text',
        'document_type': 'text', 'custom': 'check', 'issingle': 'check',
        'istable': 'check', 'is_submittable': 'check', 'is_tree': 'check',
        'is_virtual': 'check', 'track_changes': 'check', 'allow_import': 'check',
        'read_only': 'check', 'quick_entry': 'check', 'autoname': 'text',
    },
    'Page': {
        'name': 'text', 'page_name': 'text', 'title': 'text', 'module': 'text',
        'restrict_to_domain': 'text', 'standard': 'text', 'system_page': 'check',
    },
    'Report': {
        'name': 'text', 'report_name': 'text', 'module': 'text',
        'ref_doctype': 'text', 'reference_report': 'text', 'report_type': 'text',
        'is_standard': 'text', 'disabled': 'check', 'prepared_report': 'check',
        'add_total_row': 'check',
    },
}
OPERATORS = ('=', '!=', 'like', 'not like', 'in', 'not in', 'is')


def normalize_filters(raw, kinds):
    """Accept native FilterGroup tuples, preserving repeated fields and AND logic.

    Return canonical lists of [field, operator, value] for DatabaseQuery.
    Invalid or unfinished conditions fail closed; nothing is silently dropped.
    """
    if not isinstance(raw, dict) or not set(raw) <= set(kinds):
        raise ValueError('Invalid filter groups or filter for an unselected resource type.')
    result = {}
    for kind, rows in raw.items():
        if not isinstance(rows, list) or len(rows) > 40:
            raise ValueError('Use at most 40 conditions per resource type.')
        cleaned = []
        for row in rows:
            if not isinstance(row, list) or len(row) != 4:
                raise ValueError('Invalid filter row.')
            parent, field, op, value = row
            if parent != kind or not isinstance(field, str) or field not in FIELDS[kind]:
                raise ValueError('Invalid or unsupported metadata filter field.')
            if not isinstance(op, str) or op not in OPERATORS:
                raise ValueError('Unsupported filter operator.')
            if FIELDS[kind][field] == 'check':
                if op != '=' or type(value) not in (int, bool, str) or str(value) not in ('0', '1', 'True', 'False'):
                    raise ValueError('Checkbox filters require Equals and Yes or No.')
                value = int(value in (1, True, '1', 'True'))
            elif op in ('in', 'not in'):
                if not isinstance(value, list) or not 1 <= len(value) <= 250:
                    raise ValueError('In and Not In require 1–250 values.')
                if any(not isinstance(v, str) or not v.strip() or len(v) > 1000 for v in value):
                    raise ValueError('Enter a nonempty value for every list item.')
                value = sorted(set(value))
            elif op == 'is':
                if value not in ('set', 'not set'):
                    raise ValueError('Is requires Set or Not Set.')
            elif not isinstance(value, str) or not value.strip() or len(value) > 1000 or value == '%':
                raise ValueError('Complete every filter value or remove the condition.')
            cleaned.append([field, op, value])
        if cleaned:
            result[kind] = cleaned
    return result


def matching_names(get_all, filters):
    """Use Frappe's parameterized query and database filter semantics, not raw SQL."""
    return {kind: set(get_all(kind, filters=rows, pluck='name')) for kind, rows in filters.items()}
