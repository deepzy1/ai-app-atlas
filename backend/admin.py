"""Grant/revoke admin access locally: python -m backend.admin --email you@example.com."""
import argparse
from sqlalchemy import select
from .database import Base, Session, engine
from .models import Administrator, User

def main():
    parser = argparse.ArgumentParser(description='Grant an existing Atlas account developer dashboard access. Requires server access.')
    parser.add_argument('--email', required=True)
    parser.add_argument('--revoke', action='store_true')
    args = parser.parse_args()
    Base.metadata.create_all(engine)
    with Session.begin() as db:
        user = db.scalar(select(User).where(User.email == args.email.strip().lower()))
        if not user:
            parser.error('Account not found. Create your ordinary account first.')
        role = db.get(Administrator, user.id)
        if args.revoke:
            if role: db.delete(role)
        elif not role:
            db.add(Administrator(user_id=user.id))
        # Invalidate outstanding cookies after either privilege change.
        user.token_version += 1
    print('Administrator access revoked.' if args.revoke else 'Administrator access granted. Sign in again to open /admin/leads.')

if __name__ == '__main__':
    main()
