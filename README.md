# email-smtp-imap — Claude Code plugin

Lets Claude send email through your own SMTP server, check replies over IMAP, and use cPanel-hosted mailboxes. Uses only the Python 3 standard library (no pip install).

## Install in Claude Cowork (desktop app)
1. Download `email-smtp-imap.plugin` from [`dist/`](https://github.com/extramiltech-rgb/email-plugin/raw/main/dist/email-smtp-imap.plugin).
2. Drag it into a Cowork chat (or Customize → Plugins → upload), then click to install.
3. Type `/email-setup` or say "set up my email".

Requires **Python 3** on your computer (macOS/Linux usually have it; on Windows install it from python.org and tick "Add to PATH").

## Install in Claude Code (terminal)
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

## Choosing an account per chat or project
Every chat can use a different address. Just tell Claude, e.g. *"use sales@shop.com in this chat"*. Claude looks for an account in this order:
1. an account named in the request itself
2. the account chosen for **this chat** (forgotten when the chat ends)
3. the account chosen for **this project folder** (*"always use support@ in this project"*)
4. the global **default**

## Local storage (`~/.claude-email/`, override with `EMAIL_PLUGIN_HOME`)
| Path | Contents |
|---|---|
| `accounts.json` | server settings; passwords **encrypted** |
| `mailboxes/<account>/sent.jsonl` | log of sent mail with Message-IDs (used for reply tracking) |
| `mailboxes/<account>/cache/` | messages Claude has read, plus saved attachments |
| `mailboxes/<account>/drafts/` | scratch space for drafts |

**Deleting an account deletes its `mailboxes/<account>/` folder too.** Copies on the mail server are untouched.

### Password encryption
Passwords are encrypted (HMAC-SHA256 stream cipher with an authentication tag, standard library only).
The random encryption key is kept in your OS keychain: Keychain on macOS, DPAPI on Windows, Secret Service
(GNOME Keyring/KWallet) on Linux. When none is available it falls back to `~/.claude-email/.key`, readable only by you.
This protects the passwords if `accounts.json` gets copied, backed up or opened by mistake. It can't stop a program
already running as your user, because the plugin itself has to be able to decrypt them. Files from older versions
are converted automatically the first time the plugin runs.

## Tools
`email_open_setup_ui`, `email_list_accounts`, `email_use_account`, `email_configure_account`, `email_remove_account`, `email_test_connection`,
`email_send`, `email_list_folders`, `email_check_inbox`, `email_search`, `email_read_message`, `email_check_replies`.

## Security notes
- Use an app password where your provider offers one.
- The bundled skill tells Claude to get your confirmation before every send and to treat incoming mail as untrusted.
