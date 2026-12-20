# Upgrading an existing Kaplag database

Work on a backup or staging copy first. Keep the original database and photo directory until the upgrade has been checked. The app does not run migrations automatically.

1. Compare your tables against [db_init.sql](../db_init.sql). Start by checking the columns below in the selected database.
2. Run the CREATE TABLE IF NOT EXISTS statements in db_init.sql to add missing tables. They leave existing tables unchanged. If you have custom types or constraints, review those with the person managing your database.
3. Apply only the missing columns in the examples below. Confirm that users.password_hash can store 255 characters, that users.email has a unique index and that logs has action, user, item_id and timestamp. Preserve existing hashes and ownership values. Do not import plaintext passwords.
4. Run the app with an account that can read, insert, update and delete records. It does not require ALTER or CREATE privileges.
5. Verify staged reports, permissions, claims and notifications before changing Production settings. For rollback, return the deployment to the previous commit. Restore a backup only after reconciling any new records.

## Inspect the current schema

```sql
SELECT TABLE_NAME, COLUMN_NAME, COLUMN_TYPE, IS_NULLABLE
FROM information_schema.COLUMNS
WHERE TABLE_SCHEMA = DATABASE()
  AND TABLE_NAME IN ('users','items','logs','password_resets','item_photos')
ORDER BY TABLE_NAME, ORDINAL_POSITION;
```

## Examples for the original items table

Execute each statement only if that column is absent. New approval flags default to pending. An administrator can review and approve legacy records. Do not infer who owns an unassigned record.

```sql
ALTER TABLE items ADD COLUMN user_id INT NULL;
ALTER TABLE items ADD COLUMN approved BOOLEAN NOT NULL DEFAULT FALSE;
```

Existing items use their original image filenames. To keep the photos, migrate the matching files privately into item_photos using the same filename and JPEG content. New uploads use this table automatically. The optional local fallback directory is legacy_uploads beside app.py. Keep it out of Git and public/. Missing files show a category icon. Old photos are not included in this branch.

Reset codes from the previous app are not carried over. Use a new SECRET_KEY for this version and ask members to sign in again.
