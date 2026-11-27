---
description: Add or update an email account (SMTP/IMAP or cPanel)
---
Help the user configure an email account for the email plugin.

1. Recommend the secure path first: tell the user to run this in their own terminal (or with the `!` prefix in Claude Code) so the password never enters the chat:
   `python3 ${CLAUDE_PLUGIN_ROOT}/server/email_mcp.py setup`
2. If they would rather do it in chat, collect: account name, email address, and either
   - provider `cpanel` + their domain (hosts become mail.<domain>, SMTP 465 SSL, IMAP 993 SSL), or
   - custom SMTP host/port/security and IMAP host/port/security.
   Then call `email_configure_account`. Warn them that a password typed in chat ends up in the conversation transcript.
3. Call `email_test_connection` and report the result.

Arguments: $ARGUMENTS
