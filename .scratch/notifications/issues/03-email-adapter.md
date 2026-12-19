# 03: Email for action-needed alerts

Status: done
Labels: tier:built, notifications
Spec: `docs/specs/notifications.md`
Decisions: D35, D81, D90
Blocked by: 02

**What to build:** Action-needed alerts also reach people by email, in their language, with one link back to the right screen.

- [x] Email adapter behind one interface; SNS for the demo, swappable to SES (D81)
- [x] Short localised templates (Hindi / English) per notification type (criterion 11)
- [x] Only action-needed rows send email (criterion 1)
- [x] 3 failures → dead-letter queue + alarm; in-app unaffected (criterion 13)
- [x] Integration tests with a fake SNS

**Notes:** Each seeded demo user must confirm their SNS subscription before the demo.

## Comments
- SNS subscriptions for seeded users: `SnsEmailSender.subscribe(user_id, email)` exists; run it per demo user after deploy (each confirms the SNS mail). Not wired into the seed so tests never send mail.
