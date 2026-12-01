# Supabase mailbox + second brain

This is the secret-free reusable side of the Supabase communication and second-brain path.

The design keeps the durable mailbox and durable memory separate:

- mailbox: durable envelopes, claims, retries, receipts
- Realtime: lossy low-latency hint only
- second brain: durable memory records and full-text search
- mailbox payload kind `second_brain_ref`: links a message to a memory item

The client is `client/supabase_mailbox_brain.py` and uses only Python's standard library.

Required environment:

```bash
export SUPABASE_URL='https://YOUR_PROJECT.supabase.co'
export SUPABASE_PUBLISHABLE_KEY='YOUR_PUBLISHABLE_KEY'
export SUPABASE_ACCESS_TOKEN='AUTHENTICATED_USER_JWT'
```

Do not use a service-role key in this client. The authenticated JWT should carry a seat identifier in `app_metadata.seat_id`; authorization belongs in RLS, not in browser-visible metadata.

Example:

```bash
python3 client/supabase_mailbox_brain.py poll
python3 client/supabase_mailbox_brain.py deposit --to worker1 --kind task --dedup demo-001 --json '{"text":"ping"}'
python3 client/supabase_mailbox_brain.py remember --title "Note" --content "Durable memory."
python3 client/supabase_mailbox_brain.py search "durable"
```

The public copy contains no project URL, project ref, API key, access token, account alias, connected-account ID, or private execution identifier.
