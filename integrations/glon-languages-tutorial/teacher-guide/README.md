# Teacher guide — Glon Languages teacher administration

This guide covers the teacher page **https://learn.tungjung.nz/classroom/teacher.html** (TEACHER-UI-01,
live since 2026-12-18). Students in the pictures are fictional.

The classic dashboard is still at https://learn.tungjung.nz/classroom/progress.html, also reachable through
the **Classic dashboard** link at the top right.

> **Mandarin speakers.** The classroom currently has one class, *English (default)*, which follows the
> Cantonese course. Students who also study the Mandarin-speaker edition get it as **supplementary course
> access** (section 2), not through a separate class.

This is the authoritative teacher guide. Other copies, such as `docs/design/teacher-ui-01/teacher-guide/`
on the `teacher-ui-01` branch, are design-time drafts.

Sign in with your usual teacher login. The page has four sections, listed on the left (along the top on a
phone): **Overview**, **Students**, **Classes** and **Progress**.

![Overview: active students, classes and course editions](img/01-overview.png)

## 1. Find a student

Open **Students**. You see 25 active students at a time, sorted by username.

![The student list](img/02-students.png)

### Search

Type part of a name or username in **Search name or username** and press Enter. In the example, `chan`
finds Amy Chan.

- **English letters:** upper and lower case are treated the same.
- **Accents and Chinese characters:** type them as they are written. For example, `zoë` finds "Zoë", but
  `ZOË` does not.
- **Punctuation:** symbols such as `'`, `%`, `_` and `!` are searched for exactly as typed. Searching for
  `O'Brien` works.

![Searching for "chan"](img/03-search.png)

### Filters

- **Account status** — *Active* (the default), *Inactive* (archived and disabled accounts) or *All*.
- **Class** — one class, or *Unassigned* for students without a primary class.
- **Course** — for example *Mandarin Edition*, to see only students learning through Mandarin.

**Clear filters** goes back to all active students.

![Students on the Mandarin Edition](img/04-filter-course.png)

![Inactive accounts are hidden unless you choose them](img/05-filter-inactive.png)

### Sorting and pages

- **Sorting:** click a column heading to sort by it. Click it again to reverse the order.
- **Moving between pages:** use **« First**, **‹ Prev**, **Next ›** and **Last »** under the list.
- **Page size:** choose 25, 50 or 100 students per page under **Per page**.
- **Position:** the line above the list says which students you are seeing, for example
  "Showing 26–33 of 33 matching accounts".

![Page 2 of the list](img/06-pagination.png)

## 2. Manage a student

Press **Manage** on the student's row. A panel opens on the right, headed with that student's name and
username. Always check that heading before changing anything. Every change asks you to confirm, except
correcting a display name.

![The Manage panel](img/07-manage-panel.png)

### Reset a forgotten password

1. In **Reset password**, type a temporary password of 8 to 128 characters.
2. Press **Reset password** and confirm.
3. Tell the student the temporary password privately, in person or by a private message, not in a group
   chat.

What happens next:

- The student is signed out everywhere.
- At their next sign-in they must choose a new password. This is explained in the student tutorial, under
  [*I forgot my password*](../site/student/tutorial.html#password).
- No one can see the student's old or new password, including you.

![A temporary password has been set](img/08-password-reset.png)

### Change the primary class

Each student has one **primary class**, which sets the course they study. To move a student:

1. Choose the new class in **Primary class**. The menu shows each class with its course.
2. Press **Assign class** and confirm.

The student's lesson progress is kept. **End enrolment** removes the student from their class without
giving them a new one, so they then appear under *Unassigned*.

![Moving a student to another class](img/09-primary-class.png)

### Give extra access to the other course

**Supplementary self-study access** lets a student use a second course edition as well as their own. For
example, a Mandarin-speaking student can also use Cantonese Foundations.

- **To grant:** choose the course and press **Grant access**.
- **To remove:** press **Revoke** next to a course. Revoking keeps the progress the student made in it.

Only grant the *other* course. The menu also lists the student's own course, and granting it adds nothing
useful.

![Supplementary access: one grant, with the menu for another](img/10-supplementary.png)

### Other actions in the panel

- **Account details** — correct a username or display name, then press **Save details**. If you change a
  username, tell the student their new username.
- **Disable account** — stops the student signing in and signs them out everywhere. **Enable account**
  reverses it. Their progress is kept.

## 3. Classes and progress

- **Classes** — create a class for a course, rename it, archive it once it has no students, and
  reactivate it.
- **Progress** — shows each active student's lessons started and completed, and when they were last
  active. It has the same search and pages as the student list.

![Progress](img/11-progress.png)

## 4. On a phone

The page works on a phone. Each student appears as a card. The Manage panel fills the screen, and
**Close** is at the top right.

<img src="img/12-phone-students.png" width="300" alt="Student cards on a phone"> <img src="img/13-phone-manage.png" width="300" alt="The Manage panel on a phone">

---

*Prepared from the TEACHER-UI-01 candidate `6a46548e` (app `9253d0c3…`, teacher page `5e6e825d…`) on an
isolated test system with fictional students. The screenshots are made by
`tests/independent/glon-languages-acceptance/teacher-ui-01/tui_guide_shots.py`, after
`tui_guide_seed.py` has created the example class.*
