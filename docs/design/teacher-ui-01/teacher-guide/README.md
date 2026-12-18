# Teacher administration — illustrated guide

This guide covers the new scalable teacher page at `/classroom/teacher.html`.
It is release documentation only: it is **not** part of the three-file
deployment overlay and does not modify student pages, courses or tutorials.
The classic dashboard remains available at `/classroom/progress.html`.

The guide follows Claude's illustrated teacher guide in `acct-r/runtime`
commit `f2dfda62` (`integrations/glon-languages-tutorial/teacher-guide/README.md`);
the screenshots below were captured from the isolated synthetic preview.

## 1. Overview

Sign in with your teacher credentials and open **Teacher administration**.
The Overview section shows active students, archived/quarantined accounts,
active and archived classes, course editions, and a class summary. Use the
section buttons on the left (top navigation on a phone) to switch between
**Overview**, **Students**, **Classes** and **Progress**.

![Overview](img/01-overview.png)

## 2. Students: search, filters, sorting and pages

**Students** shows active accounts by default in compact rows; archived and
quarantined accounts are hidden until you choose **Archived / quarantined** or
**All accounts**. Each student has one **Manage** button.

![Students list](img/02-students-list.png)

Search by display name or username and press Enter. Matching is a literal
substring search; `%`, `_`, `!` and apostrophes are searched literally. Search
is case-insensitive for ASCII letters; non-ASCII case variants are not folded
(for example, `ZOË` does not match `Zoë`).

![Search for a student](img/03-search.png)

Use the filters to narrow by account status, primary class or course edition.
Clear filters returns to the default active list.

![Filters](img/04-filters.png)

Click a column heading to sort (click again to reverse). Use the pager to move
between pages and choose 25, 50 or 100 rows per page. On a phone these controls
appear in the compact toolbar above the cards; the same page/25/50/100 choices
apply.

![Sorting and pagination](img/05-sort-pages.png)

## 3. Student detail panel

Select **Manage** on a student row. The panel opens from the right on desktop
and fills the phone screen on mobile.

![Student account panel](img/06-account-panel.png)

### Account details

Edit the display name or username and select **Save details**. Changing the
username asks for confirmation because the login name changes.

### Password reset

Enter a temporary password (8–128 bytes) and select **Reset password**.
Confirm the operation. Existing sessions are revoked and the student must
choose a new password at the next sign-in; passwords are never displayed.
For the student's view of this flow, see the student guide's password section
at `/student/tutorial.html#password` (Mandarin edition:
`/courses/mandarin/student/tutorial.html#password`).

![Password reset](img/07-password-reset.png)

### Primary class

Choose an active class and select **Assign class** to transfer the student, or
**End enrolment** to leave the account active and unassigned. Both operations
ask for confirmation; previous progress is preserved.

![Primary class](img/08-primary-class.png)

### Supplementary self-study access

Select a course edition and choose **Grant access**, or select **Revoke** on an
existing grant. Both actions ask for confirmation; the primary class and
historical progress are preserved. Use the other edition for supplementary
study; granting the primary course again is redundant.

![Supplementary access](img/09-supplementary.png)

### Disable and enable

**Disable account** revokes existing sessions and blocks sign-in; **Enable
account** restores access. Both ask for confirmation and preserve progress.

![Disable and enable](img/10-disable-enable.png)

## 4. Classes

The **Classes** section lists classes with course, status and enrolment counts.
Use **Rename**, **Archive** or **Reactivate** on a row, or open **Create class**
to add a class in an active course edition. Classes with active enrolments
cannot be archived.

![Classes](img/11-classes.png)

## 5. Progress

The **Progress** section lists active students with started/completed lesson
counts, last update, primary class and course. Search by name or username,
filter by class view or course history, choose 25/50/100 rows per page, and use
the pager. Progress history remains available after transfers, supplementary
revocation, password resets, disable/enable and rollback of this teacher UI.

![Progress](img/12-progress.png)

## 6. On a phone

On a phone the Students table becomes a card list. Long names wrap without
widening the page; the **Manage** button opens a full-width panel with a
visible **Close** button, scrollable content and reachable **Grant access** /
**Revoke** controls. All sections remain available from the top navigation.

![Phone view](img/13-phone.png)

## 7. Classic fallback

The **Classic dashboard** link in the page header opens
`/classroom/progress.html`. It remains the existing teacher progress,
student-management and class dashboard; deployment preserves it alongside the
new page.
