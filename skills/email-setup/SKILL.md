---
name: email-setup
description: Opens the email account setup page so the user can add, edit, test or delete SMTP/IMAP or cPanel email accounts. Use when the user says "set up my email", "add an email account", "connect my cPanel mailbox", "change my email password", or runs /email-setup.
---
# Email account setup

1. Call the `email_open_setup_ui` tool (email MCP server).
2. Tell the user a setup page opened in their browser and give them the returned URL in case no tab appeared. Explain that the password goes straight from that page to an encrypted file on their computer, never into this chat.
3. When they say they're done, call `email_list_accounts` and `email_test_connection`, then report which address is active and whether sending and reading work.

If the email tools are missing, tell the user the plugin's email server didn't start, and that it needs Python 3 installed on the computer (python.org). Do not ask for a password in chat unless the user insists. If they do, use `email_configure_account` and warn them that the password stays in the conversation history.
