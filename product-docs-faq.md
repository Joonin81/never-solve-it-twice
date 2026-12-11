# ContextCon Support Product Documentation & FAQs

## 1. CSV Exports & Workspace Time Zones

### Why do scheduled CSV exports use UTC after I changed my workspace time zone?
Scheduled CSV exports cache the workspace time zone at the moment the schedule is created or last saved. Manual (on-demand) CSV exports read the current workspace time zone dynamically.
- **Resolution:** Open **Exports > Scheduled Exports**, edit the affected schedule, and click **Save** (without needing to change other fields) to refresh its time zone binding. Verify that the next scheduled CSV uses the updated local time zone.
- **Note:** If **both** manual and scheduled CSV exports show the wrong time zone, the workspace time zone setting itself may not have saved or the user's browser/profile override may be incorrect — escalate to engineering to inspect workspace time zone configuration.

## 2. Slack Alerts & Ticket Routing Rules

### Why are Slack alerts reaching the channel without mentioning an assignee?
Ticket routing rules can specify a destination Slack channel independently of an assignee/owner. When a routing rule has no owner assigned, the alert still posts to the configured channel, but no `@user` mention is included.
- **Resolution:** Open **Settings > Routing Rules**, locate the matching rule, assign an owner, and save. Send a test alert to confirm the assignee is mentioned.
- **Note:** If Slack alerts are not arriving in the channel at all, check the Slack webhook / OAuth integration status rather than the routing rule owner.

## 3. Duplicate Inbound Message Alerts

### Why does one inbound message trigger two alerts?
Legacy inbox rules created before v2.4 are not automatically disabled when a new inbox rule is added. If both the current rule and an obsolete rule match the same inbound message, two alerts fire.
- **Resolution:** Review **Settings > Inbox Rules**, disable the obsolete legacy rule, and verify that a test message produces exactly one alert.

## 4. Workspace Invitations & Roles

### How do I change the role of a pending workspace invitation?
Pending invitations lock the role selected when the invite was sent. Updating the intended role in team settings does not retroactively alter an unaccepted invitation.
- **Resolution:** If the recipient has not accepted the invite yet, **revoke** the pending invitation and **send a new invitation** with the intended role (e.g., Viewer instead of Editor).

## 5. PDF Report Exports

### Why is the rightmost column of a wide report cropped in PDF export?
Portrait PDF exports have a fixed page width that can clip wide tables even though all columns render in the browser's horizontal scroll view.
- **Resolution:** Change the PDF export orientation from **Portrait** to **Landscape** and re-export to confirm the last column is visible.

## 6. Dashboard Views & Archived Items

### Why do archived items appear on my dashboard?
Saved dashboard views store their own status filters. Even when items are properly marked as `Archived` in the underlying project, a saved view that includes the `Archived` status will still display them.
- **Resolution:** Edit the saved dashboard view's status filter to exclude `Archived`, save the view, and verify that only active items remain visible.

## 7. API Rate Limits & Webhook Retries

### What happens when a webhook endpoint returns HTTP 429 or 5xx?
Webhooks retry with exponential backoff up to 5 attempts over 30 minutes. If the endpoint remains unreachable, the webhook is paused and an alert banner appears in **Settings > Webhooks**.
