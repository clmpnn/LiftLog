<!--
Template: something goes wrong on a page.
This is a filled-in example. The bug is not in the current version.
For a new report, copy this file and replace the text under each heading.
-->

# BUG-001 A double tap on "Save set" saves the set twice

| | |
| --- | --- |
| **Reported** | December 26, 2026 |
| **Severity** | High. The extra set is permanent, because this version has no way to delete a single set. |
| **How often** | Every time on a slow connection, never on a fast one |
| **Where** | Add a set, in the browser |
| **Environment** | Chromium 159, phone size (390 × 844), 800 ms network delay |

## Before you start

Signed in, with a workout open that has no sets.

## Steps

1. In the browser's developer tools, set the network to a slow mobile connection.
2. Press **Add a set** and enter `Bench press`, `82.5`, `5`.
3. Tap **Save set** twice, about a quarter of a second apart.

## Expected

Today lists one set: Bench press, 82.5 × 5.

## Actual

Today lists the same set twice, as set 1 and set 2.

## Evidence

The server log shows two separate requests from one double tap:

```text
"POST /today/23/add-set HTTP/1.1" 303 See Other
"POST /today/23/add-set HTTP/1.1" 303 See Other
```

## Likely cause

The browser sends the form again on the second tap, because the page has not
changed yet. The server cannot tell this from two real sets with the same numbers.

## Check after the fix

Repeat the steps. Then add two identical sets on purpose, one after the other, and
confirm that both are saved.
