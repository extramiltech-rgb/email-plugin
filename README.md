# email-smtp-imap — Claude Code plugin

Lets Claude send email through your own SMTP server, check replies over IMAP, and use cPanel-hosted mailboxes. Uses only the Python 3 standard library (no pip install).

## Install
```bash
claude plugin marketplace add extramiltech-rgb/email-plugin
claude plugin install email-smtp-imap@email-plugin
```
Or test a local clone without installing: `claude --plugin-dir /path/to/email-plugin`

## Set up an account
In Claude Code, run `/email-setup` (or just say "set up my email"). A setup page opens in your browser at
`127.0.0.1`. There you can add, edit, test, delete or choose the default account. Passwords go straight from the page
to a local file and never into the chat. The page only works from your own computer, and only with the one-time link Claude gives you.

No Claude handy? `python3 server/email_mcp.py setup` opens the same page; `setup --cli` asks the questions in the terminal instead.

**cPanel:** pick provider `cpanel` and enter the full address, e.g. `you@yourdomain.com`, plus the mailbox password.
Defaults: `mail.yourdomain.com`, SMTP 465 SSL, IMAP 993 SSL, with the full address as the username. If your host's
certificate only covers the server's hostname (see cPanel → Email Accounts → Connect Devices), enter that hostname instead.

## Local storage (`~/.claude-email/`, override with `EMAIL_PLUGIN_HOME`)
| Path | Contents |
|---|---|
| `accounts.json` | settings and passwords (chmod 600, plain text) |
| `sent.jsonl` | log of sent mail with Message-IDs (used for reply tracking) |
| `cache/<account>/<folder>/<uid>.eml` | messages Claude has read, plus saved attachments |
| `drafts/` | scratch space for drafts |

## Tools
`email_open_setup_ui`, `email_list_accounts`, `email_configure_account`, `email_remove_account`, `email_test_connection`,
`email_send`, `email_list_folders`, `email_check_inbox`, `email_search`, `email_read_message`, `email_check_replies`.

## Security notes
- Passwords are stored unencrypted in a file only you can read. Use an app password where your provider offers one.
- The bundled skill tells Claude to get your confirmation before every send and to treat incoming mail as untrusted.
