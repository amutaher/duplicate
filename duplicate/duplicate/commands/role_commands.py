import click
import frappe
from frappe.commands import pass_context, get_site


@click.command('duplicate-role')
@click.argument('source-role')
@click.argument('new-role-name')
@click.option('--no-permissions',is_flag=True)
@click.option('--include-pages',is_flag=True,help='Explicitly include Page access.')
@click.option('--no-reports',is_flag=True)
@click.option('--apply',is_flag=True,help='Apply; otherwise preview only.')
@pass_context
def duplicate_role(context,source_role,new_role_name,no_permissions,include_pages,no_reports,apply):
    """Preview or replicate a role on the specified site."""
    with frappe.init_site(get_site(context)):
        frappe.connect(); frappe.set_user('Administrator')
        from duplicate.api.role_utils import preview_replication, duplicate_role as replicate
        p=preview_replication(source_role,new_role_name,not no_permissions,include_pages,not no_reports)
        click.echo(f"{len(p['rows'])} resources, {len(p['skipped'])} skipped")
        for r in p['rows']:
            click.echo(f"{r['kind']} / {r['name']}: {r['after']}")
        for r in p['skipped']:
            click.echo(f"SKIP {r['kind']} / {r['name']}: {r['reason']}")
        if apply:
            try:
                r=replicate(source_role,new_role_name,not no_permissions,include_pages,not no_reports,p['token'])
                frappe.db.commit();click.echo(f"Created {r['new_role']}; log {r['log']}")
            except Exception:
                frappe.db.rollback(); raise


@click.command('list-roles')
@click.option('--with-permissions',is_flag=True)
@pass_context
def list_roles(context,with_permissions):
    with frappe.init_site(get_site(context)):
        frappe.connect(); frappe.set_user('Administrator')
        from duplicate.api.role_utils import get_all_roles_summary
        for row in get_all_roles_summary() if with_permissions else frappe.get_all('Role',fields=['name','disabled'],order_by='name'):
            click.echo(f"{row.name}\t{'Disabled' if row.disabled else 'Active'}"+(f"\t{row.permission_count}" if with_permissions else ''))


@click.command('role-permissions')
@click.argument('role-name')
@pass_context
def role_permissions(context,role_name):
    with frappe.init_site(get_site(context)):
        frappe.connect(); frappe.set_user('Administrator')
        from duplicate.api.role_utils import get_role_details
        from duplicate.services.permissions import RIGHTS
        d=get_role_details(role_name)
        for group in ('doctype_permissions','custom_permissions'):
            for r in d[group]:
                click.echo(f"{group}: {r['parent']} L{r['permlevel']} owner={r['if_owner']}: {', '.join(k for k in RIGHTS if r[k])}")
        for group in ('pages','reports'):
            for name in d[group]: click.echo(f'{group}: {name}')
