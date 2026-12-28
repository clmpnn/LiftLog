---
title: Signing in
---

# Signing in

[All docs](index.md)

An account is an email address and a password. Every route except sign-up and
login needs a signed-in user.

## How it works

1. Send `POST /auth/signup` or `POST /auth/login`. Both answer with a cookie
   called `liftlog_login`.
2. Send that cookie with every later request. Browsers do this by themselves.
   With curl, use `-c cookies.txt` to save it and `-b cookies.txt` to send it.
3. Send `POST /auth/logout` to clear it.

The cookie holds your user id, a code that depends on your password, and a signature
made with the server's `SECRET_KEY`. Changing the cookie breaks the signature, so it
cannot be edited into someone else's. It lasts 14 days from the moment you sign in, or
until your password changes.

The cookie is:

- `HttpOnly`, so scripts on a page cannot read it
- `SameSite=Lax`, so it is left out when another website sends a form to this app
- `Secure`, so it only travels over https. Your local `.env` turns this off,
  because `http://localhost` has no https

Passwords are stored as Argon2id hashes. Nobody can read a password back from the
database, so a forgotten one cannot be looked up. You choose a new one instead.

## The demo

**Try the demo** on the sign-in page creates an account with sample workouts and signs you
in to it. There is nothing to fill in.

- **It is yours alone.** Every visitor gets a separate one, so nobody sees what you type.
- **It is a normal account** and follows the same rules. The pages that ask for a password
  tell you what it is.
- **It is deleted after a day**, with everything in it. To keep it, change the email and the
  password under **Account** to your own.

There is no route for this in the API. A site can turn the demo off, see
[Deploying](deploy.md#know-the-limits).

## If you forget your password

Press **Forgot your password?** on the sign-in page and enter your email address. You
get an email with a link to choose a new one. On your own machine the app has no mail
server, so it prints the email in the terminal instead.

- **A link works once, for one hour.** It also stops working when the password or the
  email address of the account changes in the meantime.
- **The new password signs you out everywhere**, this browser included.
- **An account gets one email every five minutes** at most, so nobody can flood your
  mailbox.
- **The link goes to the address of the account.** Nobody checked that address when you
  signed up. If it is not yours, correct it under **Account** while you can still get in.

If the sign-in page has no such link, the site cannot send email yet.
[Deploying](deploy.md#password-emails) has the settings.

With the API, use [`POST /auth/forgot-password`](endpoints.md#post-authforgot-password)
and then [`POST /auth/reset-password`](endpoints.md#post-authreset-password).

## Changing your email or password

Open **Account**, or use [`PATCH /auth/account`](endpoints.md#patch-authaccount). Both
ask for your current password, so nobody can take over your account just because you
left it open.

- **A new password signs you out everywhere else.** It also makes a stolen login
  cookie useless.
- **A new email address is not checked.** The app sends no email, so read the address
  again before you save it. It is the one you sign in with from then on.

**Delete account**, on the same page, deletes the account and everything in it.

## What 401 means

A 401 means the app does not know who you are. There are two kinds.

**"Sign in first."** The request had no valid login cookie. The usual reasons:

- you have not signed in, or curl was run without `-b cookies.txt`
- the 14 days are over, or you signed out
- the password was changed in another browser, or with a link from an email
- the server's `SECRET_KEY` was changed, which signs everyone out
- the account is gone, for example because the database was recreated

Sign in again and repeat the request.

**"Wrong email or password."** Only `POST /auth/login` gives this answer. It is
the same for a wrong password and for an unknown email, so nobody can use it to
find out who has an account.

A 401 is never about permission. If you are signed in and ask for a session that
is not yours, the answer is [403](errors.md).

On the pages there is no 401 to read: without a login, every page leads to the
sign-in form.

## Requests from other websites

Browsers say where a request comes from, in the headers `Sec-Fetch-Site` and
`Origin`. A request that changes something is refused with a 403 if it comes from
another website. This stops that site from changing your log while you are signed in.
Scripts and curl do not send these headers and are not affected.

Next: [Errors](errors.md)
