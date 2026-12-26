# Test cases

Fourteen checks to do by hand in a browser. They cover what a person sees. The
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
   - The workout is at the top, marked "Done", with its one set.
   - Nothing in it can be edited, and it cannot be deleted on its own.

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

1. Sign out and sign up with an email you have not used before.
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
   - The password says "Wrong password. Nothing was deleted."
   - The box is still ticked. The password you typed is not shown or kept.
5. Press **Back to History**.
   - The workout is still there.

## Results

| Date | Version | Browser | Passed | Failed |
| --- | --- | --- | --- | --- |
| Dec 26, 2026 | First version | Chromium 159, phone size | 12 | 0 |
| Dec 26, 2026 | With Clear everything | Chromium 159, phone size | 14 | 0 |

Both runs were done with a script that followed the steps. For TC-03 it checked the
two addresses that open, not the pages behind them.
