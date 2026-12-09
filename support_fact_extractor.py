"""Extract evidence-backed facts from short English support messages.

Rules cover the approved support cases. Unrecognized wording is left for review.
"""

import re


ZONE = r"time[ -]?zone"
SCHEDULED = r"(?:scheduled|automatic(?:ally generated)?|timed) (?:csv(?:s| exports?| reports?)?|exports?|reports?)"
MANUAL = r"(?:manual(?:ly generated)?|on[ -]demand) (?:csv(?:s| exports?| reports?)?|exports?)"
WRONG_TIME = rf"(?:wrong (?:{ZONE}|timestamps?|by (?:one|an?|\d+) hours?)|(?:timestamps? )?(?:(?:one|an?|\d+) hours? off|off by (?:one|an?|\d+) hours?))"
BOTH_CSV = r"(?:both )?(?:scheduled and manual|manual and scheduled) csv(?:s| exports?)?"
INVITE = r"(?:(?:pending|outstanding|current|original|existing|workspace) )?invit(?:e|ation)"
ROLE = r"(?P<value>editor|viewer|admin(?:istrator)?|member|owner)"
ORIENTATION = r"(?P<value>portrait|landscape)"
LAST_COLUMN = r"(?:last|final|rightmost)(?: report)? column"
SAVED_VIEW = r"(?:(?:saved )?dashboard (?:view|filters?)|saved (?:dashboard|view|filters?))"
WEEKLY = r"weekly (?:digest|summary|report)"
LANGUAGE_NAMES = r"english|spanish|french|german|italian|portuguese|japanese|korean|chinese"
LANGUAGE = rf"(?P<value>{LANGUAGE_NAMES})"
SNAPSHOT = r"(?:(?:cached|stored)(?: dashboard)? (?:report|snapshot)|(?:dashboard |report )?snapshot)"
HEADER = r"(?:(?:unmapped|csv) )?header(?: cell| field| name)?"
SPACE = r"(?:trailing (?:white\s*space|spaces?)|(?:an? )?(?:extra )?(?:space|blank|tab) at the end)"
SLACK = re.compile(r"\bslack\b", re.I)
TIME_TOPIC = re.compile(r"\b(?:time ?stamps?|time[ -]?zones?|utc|gmt)\b", re.I)
UNCERTAIN = re.compile(
    r"\b(?:if|unless|whether|maybe|perhaps|possibly|probably|hypothetically|"
    r"might|may|could|would|suspect|guess|wonder|assum(?:e|ed|ing|ption)|"
    r"unsure|unclear|unknown|unconfirmed|unverified|not (?:sure|certain|confirmed)|"
    r"(?:cannot|can't|couldn't|don't|didn't) (?:tell|confirm|verify|know|check)|"
    r"(?:no|without) (?:any )?(?:proof|evidence|confirmation)|"
    r"(?:never|didn't|did not|haven't|have not) (?:seen|see|observed|observe|found|find|confirmed|verified|established)|"
    r"used to|(?:supposed|seems?|appears?) to be|no longer|previously|"
    r"(?:for|as|in) (?:an? |the |this )?example|for illustration|"
    r"except|only (?:in|when|for|on|after|before)|in (?:the |a )?(?:csv |file )?preview)\b",
    re.I,
)
SENTENCES = re.compile(r"[^.?!\n]+(?:[.?!]|$)|[^.?!\n]+(?=\n)")
CLAUSE_BREAK = re.compile(r"\s*;\s*|,?\s+(?:but|whereas|while)\s+", re.I)
NEGATED_BEFORE = re.compile(
    r"(?:\b(?:no|not|never|without|neither|cannot|den(?:y|ies|ied)|"
    r"didn't|doesn't|wasn't|weren't|isn't|aren't|hasn't|haven't|can't|don't|should)\b)"
    r"(?:[ \t]+[\w'’-]+){0,3}[ \t]+$",
    re.I,
)
HYPOTHETICAL_OPENING = re.compile(
    r"\A\s*(?:imagine|suppose|consider (?:this|the following) (?:example|scenario)|"
    r"(?:a |an )?(?:hypothetical|illustrative|example)\s*(?:scenario|ticket|case)?\s*:)",
    re.I,
)


def rule(key, value, *patterns, context=None):
    return key, value, tuple(re.compile(rf"\b(?:{pattern})\b", re.I) for pattern in patterns), context


RULES = (
    rule("scheduled_csv_wrong_timezone", True,
         rf"{SCHEDULED} (?:still )?(?:uses?|shows?|has|have|exports? (?:in|with)) (?:the )?{WRONG_TIME}",
         rf"{SCHEDULED} (?:is|are) (?:still )?{WRONG_TIME}",
         rf"{SCHEDULED} still (?:uses?|shows?|has|have) (?:utc|gmt) after (?:yesterday's |the |our )?(?:workspace(?:'s)? {ZONE} (?:change(?:d)?|was changed|was updated)|(?:we |I )?(?:changed|updated) (?:the |our )?workspace {ZONE})",
         rf"{SCHEDULED} (?:is|are) wrong (?:after|since) [^;]*\b{ZONE}\b",
         rf"(?:{BOTH_CSV}|{SCHEDULED} and {MANUAL}|{MANUAL} and {SCHEDULED}) (?:are|both are) {WRONG_TIME}"),
    rule("scheduled_csv_wrong_timezone", True,
         rf"{SCHEDULED} (?:is|are) (?:still |also )?wrong", context=TIME_TOPIC),
    rule("scheduled_csv_wrong_timezone", False,
         rf"{SCHEDULED} (?:now |already )?(?:uses?|shows?|has|have) (?:the )?(?:new local time|correct (?:{ZONE}|timestamps?)|right timestamps?)",
         rf"{SCHEDULED} (?:is|are) (?:now |already )?in (?:the )?(?:correct|new local) {ZONE}"),
    rule("manual_csv_correct_timezone", True,
         rf"{MANUAL} (?:already |now )?(?:uses?|shows?|has|have) (?:the )?(?:(?:new )?local time|(?:correct|right) (?:{ZONE}|time ?stamps?))",
         rf"{MANUAL} (?:is|are) (?:already |now )?(?:correct|in (?:the )?(?:correct|new local) {ZONE})"),
    rule("manual_csv_correct_timezone", False,
         rf"{MANUAL} (?:is|are) (?:also |still )?{WRONG_TIME}",
         rf"{MANUAL} (?:still )?(?:uses?|shows?|has|have) (?:the )?{WRONG_TIME}",
         rf"(?:{BOTH_CSV}|{SCHEDULED} and {MANUAL}|{MANUAL} and {SCHEDULED}) (?:are|both are) {WRONG_TIME}"),
    rule("manual_csv_correct_timezone", False,
         rf"{MANUAL} (?:is|are) (?:still |also )?wrong", context=TIME_TOPIC),
    rule("workspace_timezone_recently_changed", True,
         rf"workspace(?:'s)? {ZONE} (?:recently |just )?(?:changed|was changed|was updated|moved)(?:\b|$)",
         rf"(?:recently|yesterday(?:'s)?) (?:changed (?:the |our )?workspace {ZONE}|(?:workspace )?{ZONE} change)",
         rf"(?:changed|updated|switched) (?:the |our )?workspace(?:'s)? {ZONE}",
         rf"workspace (?:recently )?(?:moved|switched|changed) to a new {ZONE}"),
    rule("workspace_timezone_recently_changed", False,
         rf"workspace(?:'s)? {ZONE} (?:did not|didn't|has not|hasn't|never) change(?:d)?",
         rf"workspace(?:'s)? {ZONE} (?:is|was|remains|has remained) unchanged",
         rf"no (?:recent )?(?:change to (?:the |our )?workspace {ZONE}|workspace {ZONE} change)"),
    rule("slack_alert_delivered", True,
         r"(?:slack )?(?:ticket )?(?:alerts?|messages?|notifications?) (?:show(?:s| up)? in|land(?:s|ed)? in|reach(?:es|ed)?|arrive[sd]? in|were delivered to|are delivered to) (?:the |our )?(?:right|correct|selected|destination|intended) (?:slack )?channel",
         r"(?:right|correct|slack|selected|destination|intended) channel received (?:every |all |the )?(?:ticket )?alerts?",
         context=SLACK),
    rule("slack_alert_delivered", False,
         r"no (?:slack |ticket )?(?:messages?|alerts?|notifications?) (?:reach|arrive in|land in) (?:the |our )?(?:slack |right |destination )?channel",
         r"(?:ticket |slack )?alerts? (?:stopped being delivered|(?:never|do not|don't|didn't) (?:reach|arrive in|land in) (?:the |our )?(?:slack |right |destination )?channel)",
         r"slack (?:alerts?|notifications?) (?:are|were|is|was) not (?:being )?delivered",
         r"(?:slack )?(?:ticket )?(?:alerts?|notifications?) (?:are delivered to|were delivered to|land in|reach|arrive in) (?:the |a )?(?:wrong|incorrect|different) channel",
         context=SLACK),
    rule("slack_assignee_mentioned", False,
         r"(?:nobody|no one|no assignee) (?:is|was|gets?|got) (?:mentioned|tagged|pinged)",
         r"(?:the )?(?:ticket )?assignee (?:isn't|wasn't|is not|was not|is never|never gets) (?:mentioned|tagged|pinged)",
         r"(?:alerts?|notifications?) (?:never|do not|don't|did not|didn't) (?:mention|tag|ping) (?:the |any |an? )?assignee",
         r"(?:alerts?|notifications?) (?:has|have|show) no assignee mention", context=SLACK),
    rule("slack_assignee_mentioned", True,
         r"(?:the )?(?:ticket )?assignee (?:is|was|gets?|got) (?:mentioned|tagged|pinged)",
         r"(?:alerts?|notifications?) (?:mention|tag|ping)(?:s|ged)? (?:the |an? )?assignee", context=SLACK),
    rule("routing_rule_owner_empty", True,
         r"(?:routing|matching) rule(?:'s)? (?:has a[n]? (?:blank|empty|unset) owner(?: field)?|has no owner|(?:owner|assignment) (?:field )?(?:is|was) (?:blank|empty|unset|unassigned))",
         r"(?:owner|assignment) field (?:in|of) (?:the )?(?:matching |routing )?rule (?:has no value|is blank|is empty|is unset)"),
    rule("routing_rule_owner_empty", False,
         r"(?:routing|matching) rule(?:'s)? (?:already has (?:an? )?owner|has an? (?:assigned|configured) owner|(?:owner|assignment) (?:field )?(?:is|was) (?:filled|set|populated|assigned|not (?:blank|empty)))",
         r"(?:already filled|filled in) the owner field[^;]*\brouting rule"),
    rule("same_message_duplicate_alerts", True,
         r"(?:the same|a single|one|each) (?:inbound |incoming |partner )?(?:message|email) (?:generates?|triggers?|produces?|sends?) (?:two|duplicate|multiple|2) (?:alerts?|notifications?)",
         r"(?:two|duplicate|multiple|2) (?:alerts?|notifications?) (?:for|from) (?:the same|a single|one|each) (?:inbound |incoming |partner )?(?:message|email)"),
    rule("same_message_duplicate_alerts", False,
         r"(?:the same|a single|one|each) (?:inbound |incoming |partner )?(?:message|email) (?:only )?(?:generates?|triggers?|produces?|sends?) (?:only |exactly )?one (?:alert|notification)",
         r"(?:no duplicate (?:alerts?|notifications?)|(?:alerts?|notifications?) (?:are|came) from different messages)"),
    rule("current_and_legacy_rules_both_match", True,
         r"(?:(?:old|legacy|obsolete) and (?:new|current)|(?:new|current) and (?:old|legacy|obsolete)) (?:inbox |routing |notification )?rules both match",
         r"(?:current|new) (?:inbox |routing |notification )?rule and (?:the |an? )?(?:old|legacy|obsolete) (?:inbox |routing |notification )?rule both match",
         r"both (?:the )?(?:current|new) (?:inbox |routing |notification )?rule and (?:the |an? )?(?:old|legacy|obsolete) (?:inbox |routing |notification )?rule match"),
    rule("current_and_legacy_rules_both_match", False,
         r"only the (?:current|new|legacy|old|obsolete) (?:inbox |routing |notification )?rule matches",
         r"(?:legacy|old|obsolete|current|new) (?:inbox |routing |notification )?rule (?:does not|doesn't|did not|didn't) match"),
    rule("invitation_accepted", False,
         rf"{INVITE} (?:has never been|has not been|hasn't been|was never|was not|wasn't|isn't|is not) accepted",
         rf"{INVITE} (?:is still|is|remains) (?:unaccepted|pending(?=\s*(?:[,.!?;]|$)|\s+acceptance\b))",
         rf"(?:recipient|invitee|user) (?:has never|never|has not|hasn't|did not|didn't|has yet to) accept(?:ed)? (?:the |their )?{INVITE}",
         rf"{INVITE} (?:still )?(?:says|shows|displays) (?:editor|viewer|admin(?:istrator)?|member|owner) and (?:the )?(?:recipient|invitee|user) (?:has yet to accept|hasn't accepted|has not accepted|never accepted)",
         rf"(?:pending|outstanding) invit(?:e|ation) (?:still )?(?:says|shows|displays) (?:editor|viewer|admin(?:istrator)?|member|owner) and (?:has never been|hasn't been|has not been) accepted"),
    rule("invitation_accepted", True,
         rf"{INVITE} (?:has been|was|is|is already) accepted",
         rf"(?:recipient|invitee|user) (?:has |already )?accepted (?:the |their )?{INVITE}"),
    rule("current_invitation_role", None,
         rf"{INVITE} (?:still )?(?:says|shows|displays|lists|reads) {ROLE}",
         rf"(?:current |pending |existing )?invit(?:e|ation)(?:'s)? role (?:is|still is|is still|remains) {ROLE}"),
    rule("intended_invitation_role", None,
         rf"(?:intended|desired|correct) (?:invitation )?role (?:is|changed to|was changed to|should be) {ROLE}",
         rf"(?:changed|updated|set) (?:the )?(?:intended|desired) role to {ROLE}",
         rf"(?:recipient|invitee) (?:should (?:be|have)|was meant to (?:be|have)) {ROLE}",
         rf"{INVITE} (?:should (?:be|say)|was meant to (?:be|say)) {ROLE}"),
    rule("last_report_column_visible_in_browser", True,
         rf"{LAST_COLUMN} (?:is|was|remains) visible in (?:the |a )?(?:browser|web report)",
         rf"(?:can see|can view) (?:the )?{LAST_COLUMN} in (?:the |a )?(?:browser|web report)",
         rf"(?:browser|web report) (?:shows?|displays?) (?:the )?{LAST_COLUMN}"),
    rule("last_report_column_visible_in_browser", False,
         rf"{LAST_COLUMN} (?:is|was) (?:also )?(?:empty|missing|hidden|not visible|blank) in (?:the |a )?(?:browser|web report)",
         rf"(?:browser|web report) (?:does not|doesn't|didn't) (?:show|display) (?:the )?{LAST_COLUMN}"),
    rule("last_report_column_cropped_in_pdf", True,
         rf"{LAST_COLUMN} (?:is|was|gets?) (?:cropped|cut off|clipped|truncated) in (?:the |a )?(?:(?:portrait|landscape) )?pdf",
         rf"(?:(?:portrait|landscape) )?pdf(?: export| download)? (?:crops?|cuts? off|clips?|truncates?) (?:the )?{LAST_COLUMN}"),
    rule("last_report_column_cropped_in_pdf", False,
         rf"{LAST_COLUMN} (?:is|was) (?:fully visible|not cropped|not cut off|not clipped) in (?:the |a )?(?:(?:portrait|landscape) )?pdf",
         r"(?:the )?entire (?:report |pdf )?table fits (?:in (?:the )?pdf)?"),
    rule("pdf_orientation", None,
         rf"(?:pdf (?:paper )?orientation|(?:the )?pdf(?: export| download)?) (?:is|was|already is|is already|is set to|set to|uses) {ORIENTATION}",
         rf"(?:selected|current) (?:pdf )?(?:paper )?orientation is {ORIENTATION}",
         rf"(?:exports?|downloads?) (?:as|in) (?:a )?{ORIENTATION} pdf",
         rf"{ORIENTATION} pdf(?: export| download)? (?:crops?|cuts? off|clips?|truncates?) (?:the )?{LAST_COLUMN}"),
    rule("archived_items_visible_in_dashboard", True,
         r"archived (?:items|projects|records) (?:are visible|show up|are showing|show|appear) (?:on|in) (?:the |our )?dashboard",
         r"dashboard (?:still )?(?:shows|includes|displays|lists) archived (?:items|projects|records)"),
    rule("archived_items_visible_in_dashboard", False,
         r"archived (?:items|projects|records) (?:are hidden|are not visible|don't show up|do not appear) (?:on|in) (?:the |our )?dashboard",
         r"dashboard (?:does not|doesn't) (?:show|display|list) archived (?:items|projects|records)"),
    rule("dashboard_view_includes_archived", True,
         rf"{SAVED_VIEW} (?:still )?(?:includes?|allows?|has|contains?) (?:the status |the )?archived(?: status)?",
         rf"(?:filter list|filters?) in (?:the |our )?{SAVED_VIEW} (?:includes?|has|contains?) archived"),
    rule("dashboard_view_includes_archived", False,
         rf"{SAVED_VIEW} (?:excludes?|omits?|filters? out|does not include|doesn't include) (?:the status |the )?archived"),
    rule("underlying_project_statuses_correct", True,
         r"(?:underlying |actual |source )?project statuses (?:are|remain|look) correct",
         r"(?:verified|confirmed|checked) (?:that )?(?:the )?(?:underlying |actual |source )?project statuses (?:are|remain) (?:correct|accurate)"),
    rule("underlying_project_statuses_correct", False,
         r"(?:underlying |actual |source )?project statuses (?:are|remain) (?:wrong|incorrect|inaccurate|not correct)"),
    rule("weekly_digest_language_wrong", True,
         rf"{WEEKLY} (?:is|was|arrives?|comes?) in (?:the )?(?:wrong|incorrect|unexpected|unwanted) language",
         rf"{WEEKLY}(?:'s)? language (?:is|was) (?:wrong|incorrect|unexpected|unwanted)"),
    rule("_wrong_digest_language", None,
         rf"{WEEKLY} (?:is|was|arrives?|comes?) in {LANGUAGE} instead of (?!\1\b)(?:{LANGUAGE_NAMES})",
         rf"{WEEKLY} (?:is|was|arrives?|comes?) in (?:the )?(?:wrong|incorrect|unwanted) language[, :]+{LANGUAGE}"),
    rule("_notification_language", None,
         rf"notification language(?: preference)? (?:is|says|is set to|uses) (?:also )?{LANGUAGE}"),
    rule("weekly_digest_language_wrong", False,
         rf"{WEEKLY} (?:is|was|arrives?|comes?) in (?:the )?(?:correct|expected|intended|right) language",
         rf"{WEEKLY}(?:'s)? language (?:is|was) (?:correct|expected|right|intended)"),
    rule("notification_language_matches_wrong_digest", True,
         r"notification language(?: preference)? (?:matches|is the same as) (?:the )?(?:wrong|unwanted|incorrect) (?:weekly )?(?:digest|summary)(?: language)?",
         r"notification language(?: preference)? matches (?:the )?(?:weekly )?(?:digest|summary)(?:'s)? (?:wrong|unwanted|incorrect) language"),
    rule("notification_language_matches_wrong_digest", False,
         r"notification language(?: preference)? (?:differs from|doesn't match|does not match|is different from) (?:the )?(?:(?:wrong|unwanted|incorrect) )?(?:weekly )?(?:digest|summary)(?: language)?"),
    rule("team_region_recently_changed", True,
         r"(?:team|we) (?:recently |just )?(?:moved|relocated|switched) (?:regions|to (?:a )?(?:different|new|another) region)",
         r"team(?:'s)? region (?:recently |just )?(?:changed|was changed|was updated)"),
    rule("_team_relocated", True,
         r"(?:the team|we) (?:recently |just )?(?:moved|relocated) to (?:(?-i:[A-Z][a-z]+)(?: (?-i:[A-Z][a-z]+))?)\s*(?=[.!;,]|$)"),
    rule("team_region_recently_changed", False,
         r"(?:team|we) (?:didn't|did not|hasn't|has not|haven't|have not|never) (?:move|moved|relocate|relocated|switch|switched) regions",
         r"team(?:'s)? region (?:did not change|didn't change|is unchanged|stayed the same)"),
    rule("workspace_holiday_calendar_uses_previous_region", True,
         r"workspace(?:'s)? (?:holiday )?calendar (?:still )?(?:uses|shows|is set to|is configured for|lists holidays for) (?:the |our )?(?:old|previous|prior|former) region",
         r"workspace (?:still )?uses (?:the |our )?(?:old|previous|prior|former)(?: region's)? holiday calendar"),
    rule("workspace_holiday_calendar_uses_previous_region", False,
         r"workspace(?:'s)? (?:holiday )?calendar (?:already |now )?(?:uses|shows|is set to|is configured for|lists holidays for) (?:the |our )?(?:new|correct|current) region",
         r"workspace (?:already |now )?uses (?:the |our )?(?:new|correct|current)(?: region's)? holiday calendar"),
    rule("csv_preview_column_count_correct", True,
         r"(?:csv |file |import )?preview (?:reads|shows|has|finds|displays|recognizes|detects) (?:the )?(?:(?:expected|correct|right) (?:number of |count of )?(?:\w+ )?columns|all (?:\w+ )?columns)",
         r"(?:csv |file |import )?preview(?:'s)? column count (?:is|was|matches) (?:the )?(?:correct|expected|right)(?: count)?"),
    rule("csv_preview_column_count_correct", False,
         r"(?:csv |file |import )?preview (?:reads|shows|has|finds|displays|recognizes|detects) (?:the )?(?:wrong|incorrect) (?:number of |count of )?columns",
         r"(?:csv |file |import )?preview(?:'s)? column count (?:is|was) (?:wrong|incorrect|not correct)",
         r"(?:csv |file |import )?preview(?:s)? (?:as|shows) (?:a )?single (?:column|string)"),
    rule("csv_header_mapping_failed", True,
         rf"{HEADER}(?: (?:has|with) {SPACE} and)? (?:fails?|failed) (?:field )?mapping",
         rf"{HEADER} (?:is|was|remains) (?:unmapped|not mapped)",
         rf"(?:csv )?import(?:er)? (?:cannot|can't|couldn't|doesn't|failed to) (?:map|match) (?:the |an? )?{HEADER}",
         rf"(?:field )?mapping (?:failed|fails) (?:for|on) (?:the |an? )?{HEADER}"),
    rule("csv_header_mapping_failed", False,
         rf"{HEADER} (?:maps? (?:successfully|correctly)|is mapped correctly|was successfully mapped)"),
    rule("unmapped_header_has_trailing_whitespace", True,
         rf"(?:unmapped|unmatched) header(?: cell| field| name)? (?:has|contains|ends with) {SPACE}",
         rf"{HEADER} (?:has|contains|ends with) {SPACE} and (?:fails?|failed) (?:field )?mapping",
         rf"{HEADER} (?:with {SPACE} )?(?:fails?|failed) (?:field )?mapping (?:and (?:has|contains)|because (?:it )?has) {SPACE}"),
    rule("unmapped_header_has_trailing_whitespace", False,
         rf"{HEADER} (?:has no|does not have|doesn't have|contains no) {SPACE}"),
    rule("report_snapshot_stale", True,
         rf"{SNAPSHOT} (?:is|was|remains) (?:still )?(?:stale|outdated|out of date|old)",
         rf"{SNAPSHOT} (?:still )?(?:shows|displays|contains) (?:the )?(?:old|stale|outdated|previous) (?:numbers|data|values|results)",
         r"cached report (?:is|was|remains) (?:still )?(?:stale|outdated|out of date)"),
    rule("report_snapshot_stale", False,
         rf"{SNAPSHOT} (?:is|was|remains) (?:now |already )?(?:current|up to date|fresh|not stale)",
         rf"{SNAPSHOT} (?:now |already )?(?:shows|displays|contains) (?:the )?(?:current|updated|latest|new) (?:numbers|data|values|results)"),
    rule("source_rows_current", True,
         r"(?:source|underlying) rows (?:are|remain) (?:current|up to date|updated)",
         r"(?:source|underlying) rows (?:show|reflect|have|contain) (?:the )?(?:update|current values|updated (?:data|values|numbers)|latest (?:data|values|numbers))",
         r"(?:source|underlying) rows and (?:the )?live report both (?:show|reflect|have) (?:the )?(?:update|current values|updated (?:data|values|numbers)|latest (?:data|values|numbers))"),
    rule("source_rows_current", False,
         r"(?:source|underlying) rows (?:are|remain) (?:stale|outdated|out of date|not current)"),
    rule("live_report_current", True,
         r"live report (?:is|remains) (?:current|up to date|updated)",
         r"live report (?:shows|reflects|has|contains) (?:the )?(?:update|current values|updated (?:data|values|numbers)|latest (?:data|values|numbers))",
         r"(?:source|underlying) rows and (?:the )?live report both (?:show|reflect|have) (?:the )?(?:update|current values|updated (?:data|values|numbers)|latest (?:data|values|numbers))"),
    rule("live_report_current", False,
         r"live report (?:is|remains) (?:stale|outdated|out of date|not current)"),
)


def extract_facts(subject: str, message: str) -> dict:
    """Return known values, verbatim body evidence, and sorted conflicting keys."""
    if HYPOTHETICAL_OPENING.match(message):
        return {"facts": {}, "evidence": {}, "conflicts": []}
    # Normalize typographic apostrophes without changing character positions.
    normalized = message.replace("’", "'")
    topic = f"{subject}\n{message}"
    observations = {}
    for sentence in SENTENCES.finditer(normalized):
        body = sentence.group()
        if body.endswith("?") or UNCERTAIN.search(body):
            continue
        for key, value, patterns, context in RULES:
            if context is not None and not context.search(topic):
                continue
            for pattern in patterns:
                for match in pattern.finditer(body):
                    if NEGATED_BEFORE.search(CLAUSE_BREAK.split(body[:match.start()])[-1]):
                        continue
                    matched_value = match["value"].lower() if value is None else value
                    if matched_value == "administrator":
                        matched_value = "admin"
                    start = sentence.start() + match.start()
                    end = sentence.start() + match.end()
                    observations.setdefault(key, {}).setdefault(matched_value, set()).add((start, end))

    digest_languages = observations.pop("_wrong_digest_language", {})
    notification_languages = observations.pop("_notification_language", {})
    for digest_language, digest_spans in digest_languages.items():
        observations.setdefault("weekly_digest_language_wrong", {}).setdefault(True, set()).update(digest_spans)
        for notification_language, notification_spans in notification_languages.items():
            equal = digest_language == notification_language
            matches = observations.setdefault("notification_language_matches_wrong_digest", {})
            matches.setdefault(equal, set()).update(digest_spans | notification_spans)

    relocation = observations.pop("_team_relocated", {}).get(True, set())
    old_calendar = observations.get("workspace_holiday_calendar_uses_previous_region", {}).get(True, set())
    if relocation and old_calendar:
        region = observations.setdefault("team_region_recently_changed", {})
        region.setdefault(True, set()).update(relocation | old_calendar)

    facts = {}
    evidence = {}
    conflicts = []
    for key, values in sorted(observations.items()):
        if len(values) == 1:
            facts[key] = next(iter(values))
        else:
            conflicts.append(key)
        spans = sorted({span for matches in values.values() for span in matches})
        evidence[key] = list(dict.fromkeys(message[start:end] for start, end in spans))
    return {"facts": facts, "evidence": evidence, "conflicts": conflicts}
