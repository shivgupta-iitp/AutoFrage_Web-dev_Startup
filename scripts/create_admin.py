"""Bootstrap an admin role for an existing Supabase user by email.

Usage:
    python3 scripts/create_admin.py admin@example.com super_admin
"""

import os
import sys

sys.path.insert(0, os.path.abspath(os.path.join(os.path.dirname(__file__), '..')))

from app import create_app
from app.extensions import get_supabase_admin


def grant_admin(email, role='super_admin'):
    if role not in {'super_admin', 'manager', 'support'}:
        raise ValueError('Role must be super_admin, manager, or support.')

    app = create_app('development')
    with app.app_context():
        sb = get_supabase_admin()
        res = sb.table('profiles').select('id, email').eq('email', email.strip().lower()).limit(1).execute()
        if not res.data:
            raise SystemExit(
                f'No profile found for {email}. Register the user via Supabase Auth first, then re-run.'
            )
        user_id = res.data[0]['id']
        sb.table('admin_roles').upsert({'user_id': user_id, 'role': role}, on_conflict='user_id').execute()
        sb.table('audit_logs').insert({
            'actor_user_id': user_id,
            'action': 'bootstrap_admin_role',
            'entity_type': 'admin_roles',
            'entity_id': user_id,
            'metadata': {'role': role, 'email': email},
        }).execute()
        print(f'Granted {role} to {email} ({user_id}).')


if __name__ == '__main__':
    target_email = sys.argv[1] if len(sys.argv) > 1 else os.environ.get('ADMIN_BOOTSTRAP_EMAIL')
    target_role = sys.argv[2] if len(sys.argv) > 2 else 'super_admin'
    if not target_email:
        raise SystemExit('Provide an email argument or set ADMIN_BOOTSTRAP_EMAIL.')
    grant_admin(target_email, target_role)
