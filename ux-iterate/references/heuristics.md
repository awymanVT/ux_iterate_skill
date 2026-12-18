# Nielsen Norman Group's 10 Usability Heuristics

Source: Jakob Nielsen / Nielsen Norman Group,
https://www.nngroup.com/articles/ten-usability-heuristics/ — fetch the
current page rather than relying on this summary when precision matters
(NN/g revises their articles' examples and framing over time). This file is
a working reference for applying each heuristic, not a replacement for the
source.

For each heuristic below: what it means, what to look for, and an example of
a violation on a government web application.

## 1. Visibility of system status

The system should always keep users informed about what is going on,
through appropriate feedback within reasonable time.

Look for: does every action (submit, search, save, upload, filter) produce
immediate, visible feedback? Are loading/processing states shown for
anything that takes more than ~1 second? Does the user always know where
they are in a multi-step flow (e.g. "Step 2 of 4")?

Example violation: a benefits application form has a "Submit" button that
gives no feedback while the request processes, leaving the user unsure if
their click registered — they click again, risking a duplicate submission.

## 2. Match between system and the real world

The system should speak the users' language, with words, phrases, and
concepts familiar to the user, rather than system-oriented terms. Follow
real-world conventions, making information appear in a natural and logical
order.

Look for: plain language vs. agency/internal jargon or statute references
in UI copy; icons and metaphors that mean what a general public user would
expect; field order that matches how a person naturally thinks through the
task (not how the backend database is structured).

Example violation: a form field labeled "EIN/TIN" with no explanation, when
the audience includes individual applicants who know "Social Security
Number" but not tax-ID terminology.

## 3. User control and freedom

Users often perform actions by mistake. They need a clearly marked
"emergency exit" to leave the unwanted action without having to go through
an extended process.

Look for: is there always a way back (cancel, back button, "save and exit")
that doesn't lose entered data? Can a user undo a destructive action? Are
multi-step flows escapable without starting over?

Example violation: a multi-page application has no way to go back to a
previous step to fix an earlier answer without restarting the entire form.

## 4. Consistency and standards

Users should not have to wonder whether different words, situations, or
actions mean the same thing. Follow platform and industry conventions.

Look for: same component used for the same kind of interaction throughout
(not a mix of custom dropdowns and native selects for the same purpose);
consistent terminology for the same concept across screens; conventions a
web user already expects (underlined/colored text implies a link,
primary-looking button implies the primary action) honored rather than
repurposed.

Example violation: one page uses "Submit" and another uses "Send" for the
functionally identical action of finalizing a form, within the same
application.

## 5. Error prevention

Even better than good error messages is a careful design which prevents a
problem from occurring in the first place. Eliminate error-prone
conditions, or check for them and present a confirmation option before
users commit to the action.

Look for: input constraints/formatting hints given before submission, not
only rejected after; confirmation step before destructive or irreversible
actions; inline validation that catches a problem while the field still has
focus rather than after a full-form submit.

Example violation: a date field accepts free text with no format hint,
guaranteeing a share of users submit an unparseable date and only find out
after submitting the whole form.

## 6. Recognition rather than recall

Minimize the user's memory load by making elements, actions, and options
visible. The user should not have to remember information from one part of
the interface to another.

Look for: are options/instructions visible at the point of decision, rather
than requiring the user to remember something from an earlier screen or a
separate instructions page? Are previously entered values shown back to the
user at a review/confirm step rather than just asserting "submitted"?

Example violation: a form tells the user on page 1 "you will need your case
number for page 3" instead of simply asking for it on page 3, or carrying it
forward if already provided.

## 7. Flexibility and efficiency of use

Accelerators — unseen by the novice user — may often speed up the
interaction for the expert user such that the design can cater to both
inexperienced and experienced users. Allow users to tailor frequent actions.

Look for: for a surface with repeat/power users (internal staff tools,
daily-use dashboards), are there shortcuts, bulk actions, saved
filters/searches, or sensible defaults that spare an expert the full novice
path? This heuristic weighs much less for a one-time-visit public form — say
so in the finding rather than flagging its absence as a problem where it
doesn't apply.

Example violation: an internal caseworker tool requires the same 6-click
path to process every single case with no bulk action, despite staff doing
this dozens of times a day.

## 8. Aesthetic and minimalist design

Interfaces should not contain information that is irrelevant or rarely
needed. Every extra unit of information competes with the relevant units and
diminishes their relative visibility.

Look for: visual noise, competing calls to action, unnecessary fields on a
form, decorative elements that crowd the actual task. This is not "make it
pretty" — it's "does anything here steal attention from the task" — so
tie findings back to the top tasks in `CONTEXT.md`, not personal taste.

Example violation: a page has three different visually-prominent CTAs
("Apply Now," "Learn More," "Contact Us") above the fold with no visual
hierarchy indicating which one actually matters for this user's task.

## 9. Help users recognize, diagnose, and recover from errors

Error messages should be expressed in plain language (no error codes),
precisely indicate the problem, and constructively suggest a solution.

Look for: does every error message say what went wrong, in plain language,
near the field/action that caused it, with a concrete next step? Avoid
generic messages ("An error occurred") and raw system/error codes shown to
end users.

Example violation: a failed submission shows only "Error: Code 500" with no
indication of what the user should do next.

## 10. Help and documentation

Even though it's better if the system can be used without documentation, it
may be necessary to provide help and documentation. Any such information
should be easy to search, focused on the user's task, list concrete steps,
and not be too large.

Look for: is help available at the point of need (inline hint, tooltip,
contextual link) rather than only a separate help page the user has to find
and leave the task for? If a help page exists, is it task-focused and
scannable rather than a wall of policy text?

Example violation: a complex multi-select field has no inline guidance, and
the only help is a generic "Contact Us" link at the bottom of the site that
isn't task-specific.

## Severity rating scale (Nielsen)

Rate every finding — severity drives how findings are ordered, not the
order issues were found in. (The ledger uses high/medium/low: high = 3-4,
medium = 2, low = 0-1.)

| Rating | Meaning |
|---|---|
| 0 | Not a usability problem at all |
| 1 | Cosmetic problem — fix if time permits |
| 2 | Minor usability problem — low priority |
| 3 | Major usability problem — important to fix, high priority |
| 4 | Usability catastrophe — imperative to fix before release |

Severity is a combination of three factors, not just gut feel: how
*frequently* the problem occurs, how *hard* it is for the user to recover
from, and how *persistent* it is (a one-time confusion vs. a recurring
annoyance every single use). A rare but unrecoverable problem (e.g. silent
data loss) can outrank a frequent but trivial one.
