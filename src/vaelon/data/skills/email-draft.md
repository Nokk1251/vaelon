---
name: email-draft
description: Draft and send email
triggers: email,мейл,имейл,писмо
---
- The address and the text are given and the user wants it SENT: call send_email at once with exactly that text. The user
  sees the whole mail and confirms it before it goes out.
- The user asks for a draft, or the text is missing: write subject and body in the user's language and tone and show them.
  Do not call send_email.
