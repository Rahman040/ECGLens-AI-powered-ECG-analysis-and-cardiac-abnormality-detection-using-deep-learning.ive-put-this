"""Interactive, offline local account maintenance. No default credentials."""
import argparse
from getpass import getpass


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('username')
    parser.add_argument('--init-admin', action='store_true', help='Only for a database without an administrator')
    args = parser.parse_args()
    from backend import app, db, User
    with app.app_context():
        user = User.query.filter_by(username=args.username).first()
        if args.init_admin:
            if user or User.query.filter_by(role='admin').first():
                raise SystemExit('Account or administrator already exists.')
            user = User(username=args.username, role='admin')
            db.session.add(user)
        elif not user:
            raise SystemExit('Unknown account.')
        password = getpass('New password (at least 12 characters): ')
        if len(password) < 12 or password != getpass('Confirm password: '):
            raise SystemExit('Invalid or mismatched password. Nothing changed.')
        user.set_password(password)
        db.session.commit()
        print('Updated one account. Restart the local service with a new signing key.')


if __name__ == '__main__':
    main()
