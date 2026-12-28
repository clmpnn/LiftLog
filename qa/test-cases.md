# Test cases

Twenty-six checks to do by hand in a browser. They cover what a person sees. The
rules behind them are also covered by the automated tests in `tests/`.

**Before you start:** the app is running on <http://localhost:8000>, and each test
case begins signed in, on Today, with no workout open, unless it says otherwise.

| # | Test case | Type |
| --- | --- | --- |
| [TC-01](#tc-01-log-a-workout-and-finish-it) | Log a workout and finish it | Happy path |
| [TC-02](#tc-02-skip-a-workout) | Skip a workout | Happy path |
| [TC-03](#tc-03-follow-the-exercise-links) | Follow the exercise links | Happy path |
| [TC-04](#tc-04-open-history-on-a-new-account) | Open History on a new account | Empty |
| [TC-05](#tc-05-save-the-set-form-without-filling-it-in) | Save the set form without filling it in | Empty |
| [TC-06](#tc-06-finish-a-workout-that-has-no-sets) | Finish a workout that has no sets | Empty |
| [TC-07](#tc-07-enter-weight-0-and-reps--1) | Enter weight 0 and reps -1 | Bad input |
| [TC-08](#tc-08-enter-a-reference-url-that-is-not-https) | Enter a reference URL that is not https | Bad input |
| [TC-09](#tc-09-open-another-users-workout) | Open another user's workout | Bad input |
| [TC-10](#tc-10-start-a-second-workout-from-an-old-tab) | Start a second workout from an old tab | Boundary |
| [TC-11](#tc-11-save-the-smallest-and-largest-sets) | Save the smallest and largest sets | Boundary |
| [TC-12](#tc-12-close-the-same-workout-twice) | Close the same workout twice | Boundary |
| [TC-13](#tc-13-clear-everything) | Clear everything | Happy path |
| [TC-14](#tc-14-clear-everything-with-a-wrong-password) | Clear everything with a wrong password | Bad input |
| [TC-15](#tc-15-change-everything-about-a-finished-workout) | Change everything about a finished workout | Happy path |
| [TC-16](#tc-16-add-a-workout-you-forgot-to-log) | Add a workout you forgot to log | Happy path |
| [TC-17](#tc-17-open-a-finished-workout-again) | Open a finished workout again | Happy path |
| [TC-18](#tc-18-delete-one-workout) | Delete one workout | Happy path |
| [TC-19](#tc-19-save-an-edit-page-with-mistakes) | Save an edit page with mistakes | Bad input |
| [TC-20](#tc-20-save-an-edit-page-that-is-out-of-date) | Save an edit page that is out of date | Boundary |
| [TC-21](#tc-21-change-the-email-and-the-password) | Change the email and the password | Happy path |
| [TC-22](#tc-22-delete-the-account) | Delete the account | Happy path |
| [TC-23](#tc-23-replace-a-forgotten-password) | Replace a forgotten password | Happy path |
| [TC-24](#tc-24-use-a-password-link-twice) | Use a password link twice | Boundary |
| [TC-25](#tc-25-look-around-in-the-demo) | Look around in the demo | Happy path |
| [TC-26](#tc-26-open-two-demos-side-by-side) | Open two demos side by side | Boundary |

## TC-01 Log a workout and finish it

**Type:** Happy path

1. Press **Start workout**.
   - The page turns yellow and says "Open since" with the current time.
   - The only buttons under it are **Done** and **Skip**. **Start workout** is gone.
2. Press **Add a set**. Enter `Bench press`, weight `82.5`, reps `5`. Leave the
   reference URL empty. Press **Save set**.
   - Today lists set 1, "Bench press", "82.5 × 5".
3. Press **Done**.
   - The page is white again and says "No workout open", with **Start workout**.
4. Open **History**.
   - The workout is at the top, marked "Done", with its one set and an **Edit** link.

## TC-02 Skip a workout

**Type:** Happy path

1. Press **Start workout**, then **Skip**.
   - Today says "No workout open".
2. Open **History**.
   - The workout is at the top, marked "Skipped". It was not deleted.

## TC-03 Follow the exercise links

**Type:** Happy path

1. Start a workout. Add `Barbell row`, `60`, `10`, with no reference URL.
2. Add `Bent-over row`, `60`, `10`, with the reference URL
   `https://en.wikipedia.org/wiki/Bent-over_row`.
3. On Today, press "Barbell row".
   - A new tab opens a Google search for "Barbell row form".
4. On Today, press "Bent-over row".
   - A new tab opens the Wikipedia page, not Google.
5. Press **Done**, open **History**, and press both names again.
   - They lead to the same two places.

## TC-04 Open History on a new account

**Type:** Empty

1. Open **Account** and press **Sign out**. Sign up with an email you have not used
   before.
2. Open **History**.
   - It says "No closed workouts yet" and explains how a workout gets there.
   - There is no empty table and no error.

## TC-05 Save the set form without filling it in

**Type:** Empty

1. Start a workout and press **Add a set**.
2. Press **Save set** straight away.
   - Exercise name, weight and reps each show a red message right under the field.
   - The reference URL shows no error, because it is optional.
   - The cursor is in the first wrong field, exercise name.
3. Press **Back to Today**.
   - No set was saved.

## TC-06 Finish a workout that has no sets

**Type:** Empty

1. Press **Start workout**, then **Done**.
2. Open **History**.
   - The workout is there, marked "Done", and says "No sets."

## TC-07 Enter weight 0 and reps -1

**Type:** Bad input

1. Start a workout and press **Add a set**.
2. Enter `Squat`, weight `0`, reps `-1`. Press **Save set**.
   - Weight says "Enter 0.01 to 9999.99, with up to 2 decimals."
   - Reps says "Enter a whole number from 1 to 9999."
   - All three fields still hold what you typed.
3. Correct them to `100` and `5` and press **Save set**.
   - The set is saved once.

## TC-08 Enter a reference URL that is not https

**Type:** Bad input

1. Start a workout and press **Add a set**.
2. Enter `Squat`, `100`, `5`, and the reference URL `javascript:alert(1)`. Press
   **Save set**.
   - The URL field says "Use a full https:// link, or leave it out."
   - No alert box appears and no set is saved.
3. Repeat with `http://example.com` and with `example.com`.
   - Both are refused in the same way.
4. Clear the URL field and press **Save set**.
   - The set is saved.

## TC-09 Open another user's workout

**Type:** Bad input

1. Start a workout and press **Add a set**. Copy the address from the address bar.
2. In a private window, sign up as someone else.
3. In the private window, open the copied address.
   - It says "This session does not exist or is not yours."
   - Nothing from the first user's workout is visible.

## TC-10 Start a second workout from an old tab

**Type:** Boundary. The limit is one open workout.

1. Open Today in two tabs. Both show **Start workout**.
2. Press **Start workout** in the first tab.
3. Press **Start workout** in the second tab, which still shows the old page.
   - It says "This workout was already open. Finish or skip it before starting
     another."
   - It now shows the workout from the first tab, with **Done** and **Skip**.
4. Press **Done** and open **History**.
   - There is one new workout, not two.

## TC-11 Save the smallest and largest sets

**Type:** Boundary

1. Start a workout and add these two sets. Both are saved.

   | Exercise name | Weight | Reps |
   | --- | --- | --- |
   | `Smallest` | `0.01` | `1` |
   | `Largest` | `9999.99` | `9999` |

2. Try each of these values with everything else valid. Each is refused next to
   its field.

   | Field | One step too far |
   | --- | --- |
   | Weight | `0`, `0.001`, `10000` |
   | Reps | `0`, `2.5`, `10000` |

3. Go back to Today.
   - Only the two valid sets are listed, and the page does not scroll sideways on
     a phone.

## TC-12 Close the same workout twice

**Type:** Boundary. A workout can be closed once.

1. Start a workout. Open Today in a second tab, so both tabs show it.
2. Press **Done** in the first tab.
3. Press **Skip** in the second tab, which still shows the old page.
   - It says "That workout was already closed, so nothing changed."
4. Open **History**.
   - The workout is still marked "Done", with its original end time.

## TC-13 Clear everything

**Type:** Happy path

**Before you start:** have a second account with at least one closed workout, signed
in in a private window.

1. Log a workout with one set and press **Done**. Press **Start workout** again and
   leave that one open.
2. Open **History** and press **Clear everything** at the bottom.
   - The page names your email address, 2 workouts and 1 set, and says that the open
     workout is included.
   - Nothing is deleted yet. **Back to History** still shows the workout.
3. Go back to that page, tick **Yes, delete all of this**, enter your password and
   press the red **Clear everything** button.
   - History is white and says "Everything is cleared. Your account is still here."
   - The **Clear everything** link is gone, because there is nothing left to clear.
4. Open **Today** and press **Start workout**.
   - It works, and the new workout has no sets.
5. In the private window, open **History**.
   - The second account still has its workout.

## TC-14 Clear everything with a wrong password

**Type:** Bad input

1. Log a workout and press **Done**. Open **History** and press **Clear everything**.
2. Press the red **Clear everything** button without filling anything in.
   - The box says "Tick this box to go ahead."
   - The password says "Enter a password of 8 to 128 characters."
3. Enter your correct password, leave the box empty and press the button.
   - The box still says "Tick this box to go ahead." The password alone is not enough.
4. Tick the box, enter a wrong password and press the button.
   - The password says "Wrong password. Nothing was changed."
   - The box is still ticked. The password you typed is not shown or kept.
5. Press **Back to History**.
   - The workout is still there.

## TC-15 Change everything about a finished workout

**Type:** Happy path

1. Start a workout. Add `Squat`, `100`, `5`, then `Bench press`, `80`, `5`, then
   `Row`, `60`, `10`. Press **Done**.
2. Open **History** and press **Edit** next to the workout.
   - Every value is in a field. **Started** and **Ended** show the time on your clock.
3. Change the status to **Skipped**, the start to yesterday at 18:00 and the end to
   yesterday at 19:00.
4. Change the weight of the squat to `102.5`. Tick **Delete** at the bench press. Change
   the number of the row to `1`.
   - The set with the tick is crossed out.
5. In the empty row, enter `Plank`, `1`, `60`.
   - Another empty row appears under it.
6. Press **Save changes**.
   - History shows the workout as "Skipped", with yesterday's times.
   - Its sets are Row 60 × 10, Squat 102.5 × 5, Plank 1 × 60, numbered 1 to 3.
7. Press **Edit** again, change nothing, and press **Save changes**.
   - Nothing is different.

## TC-16 Add a workout you forgot to log

**Type:** Happy path

1. Log a workout today and press **Done**.
2. Open **History** and press **Add a past workout**.
   - The status is already **Done**.
3. Enter a start and an end last week, and two sets. Press **Save workout**.
   - History shows it below today's workout, because it is older.

## TC-17 Open a finished workout again

**Type:** Happy path

1. Log a workout with one set and press **Done**.
2. On History, press **Edit**, choose **Open** and save.
   - **Ended** disappears as soon as you choose **Open**.
   - After saving you are on Today, which is yellow and shows the workout.
3. Press **Add a set** and add one more.
   - It becomes set 2.
4. Press **Done**, then **Start workout**. On History, press **Edit** next to the first
   workout, choose **Open** and save.
   - The status says "Another workout is open. Close that one first, or choose Done
     here."
   - The first workout is still marked "Done" on History.

## TC-18 Delete one workout

**Type:** Happy path

1. Log two workouts, each with one set.
2. On History, press **Edit** next to the newer one, then **Delete workout**.
   - The page names the start of that workout and 1 set. Nothing is deleted yet.
3. Press **Back without deleting**, and then go to the page again and press the red
   **Delete workout** button.
   - History says "The workout is deleted." and shows only the older one.
4. Reload the page.
   - The message is gone.

## TC-19 Save an edit page with mistakes

**Type:** Bad input

1. Log a workout with two sets, press **Done**, and open its edit page.
2. Enter a weight of `0` and reps of `five` in set 1, clear the exercise name of set 2,
   and set the end to a time before the start. Press **Save changes**.
   - Each wrong field has a red frame and a red message under it.
   - The cursor is in the first wrong field, **Ended**.
   - Everything still says what you typed.
3. Press **Back without saving**.
   - The workout is unchanged.

## TC-20 Save an edit page that is out of date

**Type:** Boundary. An edit must not undo a change it does not know about.

1. Start a workout and press **Edit workout**. Leave this tab open.
2. In a second tab, open Today and add a set.
3. In the first tab, change the start by an hour and press **Save changes**.
   - It says that the workout was changed in another tab and that nothing was saved.
   - It now shows the set from the second tab, and the old start.
4. Change the start again and press **Save changes**.
   - It is saved, and the set is still there.

## TC-21 Change the email and the password

**Type:** Happy path

**Before you start:** be signed in with the same account in a private window.

1. Open **Account**. Change the email address, enter a new password, and enter a wrong
   current password. Press **Save changes**.
   - The current password says "Wrong password. Nothing was changed."
   - The new email address is still in its field. Both passwords are empty.
2. Enter the new password and the right current password. Press **Save changes**.
   - It says "Your changes are saved." and you are still signed in.
3. Reload the private window.
   - It is signed out.
4. Sign in there with the new email address and the new password.
   - It works, and the workouts are the same.

## TC-22 Delete the account

**Type:** Happy path

1. Log a workout. Open **Account** and press **Delete account**.
   - The page names your email address, 1 workout and its sets.
2. Enter your password, leave the box empty and press the red **Delete account** button.
   - The box says "Tick this box to go ahead."
3. Tick the box, enter your password again and press the button.
   - The sign-in page says "Your account is deleted, with everything in it."
4. Try to sign in with the same email and password.
   - It says "Wrong email or password."

## TC-23 Replace a forgotten password

**Type:** Happy path

**Before you start:** have the terminal in view where the app runs. On your own machine,
the email is printed there.

1. Log a workout. Open **Account** and press **Sign out**.
2. Press **Forgot your password?**, enter your email address and press **Send link**.
   - It says that there is now a link in the terminal, if this address has an account.
   - The terminal shows an email to your address.
3. Open the link from that email.
   - The page names your email address and asks only for a new password.
4. Enter `short` and press **Save password**.
   - The field says "Enter a password of 8 to 128 characters."
5. Enter a new password and press **Save password**.
   - The sign-in page says "Your password is changed. Sign in with the new one."
6. Sign in with the new password.
   - It works, and your workout is still in **History**.
7. Sign out, and press **Forgot your password?** again. Enter an address that has no
   account.
   - The page says the same as in step 2, but no email appears in the terminal.

## TC-24 Use a password link twice

**Type:** Boundary. A link works once, for one hour.

1. Get a link as in TC-23 and choose a new password with it.
2. Open the same link again.
   - It says "This link is too old or was already used. Ask for a new one."
   - The form to ask for a new link is right below.
3. Sign in with the password you chose in step 1.
   - It still works.

## TC-25 Look around in the demo

**Type:** Happy path. Begin signed out.

1. Open the sign-in page and press **Try the demo**.
   - The page turns yellow. It says "Open since" with a time about half an hour ago.
   - A notice says that this demo is yours alone. Two sets of `Bench press` are listed.
2. Press **Done**, then open **History**.
   - The page is white. Four workouts are listed, three of them "Done" and one "Skipped".
3. Open **Account**.
   - It says that this is a demo account, and that its password is `demo-password`.
4. Go back to **History** and press **Clear everything**. Tick the box, enter the password
   from step 3 and press **Clear everything**.
   - History says "Everything is cleared. Your account is still here."

## TC-26 Open two demos side by side

**Type:** Boundary. Every visitor has a demo of their own.

1. Press **Try the demo** in a normal window, and again in a private window.
   - Under **Account**, the two windows show different email addresses.
2. In the private window, press **Skip**.
   - It says "No workout open".
3. Reload **Today** in the normal window.
   - It is still yellow, with the workout open.

## Results

| Date | Version | Browser | Passed | Failed |
| --- | --- | --- | --- | --- |
| Dec 26, 2026 | First version | Chromium 159, phone size | 12 | 0 |
| Dec 26, 2026 | With Clear everything | Chromium 159, phone size | 14 | 0 |
| Dec 26, 2026 | With editing | Chromium 159, phone size | 22 | 0 |
| Dec 26, 2026 | With password emails | Chromium 159, phone size | 24 | 0 |
| Dec 28, 2026 | With the demo, only TC-25 and TC-26 | Chromium 159, phone size | 2 | 0 |

All five runs were done with a script that followed the steps. For TC-03 it checked
the two addresses that open, not the pages behind them.
