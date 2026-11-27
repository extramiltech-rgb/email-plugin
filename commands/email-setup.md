---
description: Open the email account setup page (add, edit, test or delete accounts)
---
Call the `email_open_setup_ui` tool. Tell the user a setup page has opened in their browser (give them the returned URL in case no tab appeared) and that their password goes straight to a local file on their computer, never into this chat.

When they say they're done, call `email_list_accounts` and `email_test_connection` and report the result.

Only if the page can't be used (for example, no browser on that machine), offer `email_configure_account` in chat and warn that a password typed in chat ends up in the conversation history.

Arguments: $ARGUMENTS
