# Existing data and recovery

## Moving from MySQL

This branch prepares a new PostgreSQL installation. The SQL file never reads, modifies or imports a MySQL database. Back up your data first. Use an isolated project for rehearsal and keep the original database until you have verified ownership, reports and photos.

1. Initialize a new database with this branch's db_init.sql. Import data only through a trusted owner connection.
2. Preserve user IDs and Werkzeug password hashes. Normalize emails to lowercase and resolve duplicate addresses before importing. These accounts remain local to Flask.
3. Copy photos as binary data into kaplag.item_photos, preserving filenames. Copy items after users. Preserve item IDs, convert approval and claim flags to booleans, verify user IDs and normalize timestamps with the original time zone. Leave unassigned records unassigned.
4. Map the old log fields user and timestamp to actor and recorded_at. Omit password reset records. Advance identity sequences past the greatest imported IDs before allowing writes.
5. Compare record counts and check representative reports and photos. Test a sign-in, a new report, an approval and a claim on the staging copy. Plan a final sync before switching traffic.

## Missing setup result

The generated password is displayed once. If it is lost, do not delete the schema or rerun the full setup. As the project owner, inspect the role with this read-only query.

```sql
SELECT rolname, rolcanlogin FROM pg_roles WHERE rolname = 'kaplag_app';
```

If the role exists, reset the password for **kaplag_app** through your database administration tools and ensure LOGIN is enabled. Update DB_PASSWORD for the matching environment. Generate an independent SECRET_KEY locally if needed with `python -c "import secrets; print(secrets.token_hex(32))"`. Changing SECRET_KEY signs out existing sessions. Redeploy after changing settings.

Keep the kaplag schema out of exposed Data API schemas. The role is a backend credential shared by Flask requests. The Flask routes enforce access to individual member records. Never include the role password in client-side JavaScript.
