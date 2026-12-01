---
title: Free Instagram-Style Likes on a Static Site in 170 Lines
date: 2026-12-01
summary: How I added a free, anonymous Instagram-style like button to a static Next.js site with Firebase Firestore, about 170 lines and no server. Pros, cons and limits.
tags: Firebase, Firestore, Next.js, static site, GitHub Pages
cover: /blog/covers/instagram-style-likes-static-site-firebase.png
coverAlt: The Move Mate Relocations gallery with story highlights and a grid of job photos, next to an Instagram-style post page with a heart like button on a phone
---

A client's website had no backend, no database and a budget of zero, and they wanted an Instagram-style like button whose count is shared between every visitor. I built it with Firebase Firestore's REST API, one `fetch` call and about 170 lines of TypeScript, for **USD 0**. This post covers how it works, what went wrong, the honest pros and cons, and when it is (and is not) the right tool.

The site is [Move Mate Relocations](https://movematerelocations.co.nz), a New Zealand moving company. It is a Next.js project with `output: "export"`, so every page is plain HTML on GitHub Pages. I did the work in one session with an AI coding assistant, and I'll say where it helped and where I had to steer.

## The problem: a static site has nowhere to keep a number

The client gave me real photos and a short video from their jobs and wanted them on the site to help search visibility and to show real work. The idea grew into an Instagram-style gallery: round story highlights for each trip, a grid of posts, a page for every post with a share link, and a heart with a visible count.

![The Move Mate Relocations gallery with round story highlights per trip and a grid of recent job photos.](/blog/images/instagram-likes-gallery.jpg)

The gallery is just HTML. The likes are the interesting part, because a shared counter needs somewhere to live. The requirements were:

- **Free.** The client's budget for this was zero.
- **Manageable by a non-expert.** Someone should be able to look at the counts and fix or reset one.
- **Front end only.** No server for me to run.
- **Feels like Instagram.** Instant response, a count, one like per person per post.

## Options I considered

My first suggestion was a Cloudflare Worker with a D1 (SQLite) database. I then asked for something that needs no code running anywhere on my side, which changed the answer.

| Option | Setup | Catches |
| --- | --- | --- |
| Firebase Firestore (chosen) | Create a project, paste two public values into the code. No CLI, no deploy. | Google lock-in. The key is public, so the security rules are the only protection. |
| Google Sheets + Apps Script | A sheet and a script of about 20 lines, deployed as a web app. | Slower (about a second per call), daily quotas, no atomic counter without locking. |
| Cloudflare Worker + D1 | Worker code plus a database, deployed with a CLI. | Needs a deploy step and an account, so not "everything in the front end". |
| Upstash Redis (REST) | Create a database and call its REST API. | The token would be exposed in the browser, with weak abuse protection. |
| Tiny public counter APIs | None. | No control, no uptime guarantee, no abuse protection. |

Firebase won because it is the only option that needs no code running on my side and still has real access control through security rules. Google Sheets was close on manageability, but Firestore won on speed and on atomic increments.

## How it works

The browser talks straight to Firestore over HTTPS. There is no server of mine in the path.

```text
Visitor's browser (static HTML + a little JS)
   |
   |  1) GET  .../documents/likes            -> every counter, one request
   |  2) POST .../documents:commit (+1 / -1) -> atomic increment on one counter
   v
Firebase Cloud Firestore  <-- SECURITY RULES allow or deny every request
   |
   v
collection "likes": doc id = post slug, one field "likes" = integer
```

The data model is one collection called `likes`, one document per post. The document ID is the post's URL slug and the document has one integer field, `likes`. A document is created automatically the first time anyone likes a post, so there is nothing to pre-create.

### Why the REST API and not the Firebase SDK

Firestore exposes a normal HTTPS API. Calling it with `fetch` meant adding no `firebase` package at all. The like feature shipped to visitors measured about 5.2 KB raw and 2.2 KB gzipped on the live site. The trade-off is that I hand-wrote the request shapes instead of getting them from a library.

### Reading every counter in one request

A module-level cached promise fetches the whole list once per page, and every like button on the page reads from it, so ten buttons do not make ten requests.

```ts
let countsPromise: Promise<Record<string, number>> | null = null;

export function fetchLikeCounts() {
  if (!likesEnabled) return Promise.resolve({});
  if (!countsPromise) {
    countsPromise = fetch(`${BASE}/${DB}/likes?pageSize=300&key=${FIREBASE_API_KEY}`)
      .then((r) => (r.ok ? r.json() : { documents: [] }))
      .then((json) => {
        const out: Record<string, number> = {};
        for (const d of json.documents ?? []) {
          const id = String(d.name).split("/").pop() as string;
          out[id] = Number(d.fields?.likes?.integerValue ?? 0);
        }
        return out;
      })
      .catch(() => ({}));
  }
  return countsPromise;
}
```

### The most important design choice: atomic increments

A naive like button reads the count, adds one and writes it back. When two people tap at the same moment, one like is lost. Firestore has a server-side increment transform instead: the browser says "add 1" and the server applies it, so concurrent likes both count.

```ts
export async function changeLike(postId: string, delta: 1 | -1) {
  if (!likesEnabled || !VALID_ID.test(postId)) return false;
  try {
    const res = await fetch(`${BASE}/projects/${PROJECT}/databases/(default)/documents:commit?key=${KEY}`, {
      method: "POST",
      headers: { "Content-Type": "application/json" },
      body: JSON.stringify({
        writes: [{
          transform: {
            document: `${DB}/likes/${postId}`,
            fieldTransforms: [{ fieldPath: "likes", increment: { integerValue: String(delta) } }],
          },
        }],
      }),
    });
    return res.ok;
  } catch {
    return false;
  }
}
```

The transform also creates the document if it does not exist yet. `PROJECT` and `KEY` stand for the project's public config values.

## Why it feels instant: optimistic UI and localStorage

When someone taps the heart, the page never waits for the network:

1. The heart fills and the number goes up by one immediately.
2. The post's ID is saved in the browser's `localStorage`, so the heart stays filled after a refresh and the same browser can't like the post twice.
3. In the background, one request asks Firestore to add 1 to that post's counter.
4. Unliking does the same with -1 and removes the ID from `localStorage`.
5. If the request fails (offline, blocked), the page does not break and the heart still works locally.

```tsx
const toggle = () => {
  const next = !liked;
  const delta = next ? 1 : -1;
  setLiked(next);                                  // optimistic UI
  setCount((c) => (c === null ? (next ? 1 : null) : Math.max(0, c + delta)));
  const ids = getLikedPosts().filter((i) => i !== postId);
  setLikedPosts(next ? [...ids, postId] : ids);    // remembered per browser
  changeLike(postId, delta);                       // fire and forget
};
```

There are no accounts and no cookies. The only client-side storage is one `localStorage` key holding a list of post IDs.

![An Instagram-style post page on a phone with a heart, comment and share icons under a job photo.](/blog/images/instagram-likes-post-mobile.jpg)

## The security rules are the lock

A Firebase web API key is not a secret. It identifies the project and is embedded in the page, so anyone can copy it. That is by design: the security rules, not the key, are the protection. The rules are 19 lines:

```text
rules_version = '2';
service cloud.firestore {
  match /databases/{database}/documents {
    match /likes/{postId} {
      allow read: if true;
      allow create: if request.resource.data.keys().hasOnly(['likes'])
                    && request.resource.data.likes == 1;
      allow update: if request.resource.data.keys().hasOnly(['likes'])
                    && request.resource.data.likes >= 0
                    && request.resource.data.likes <= 100000
                    && (request.resource.data.likes - resource.data.likes) in [-1, 1];
      allow delete: if false;
    }
    match /{document=**} { allow read, write: if false; }
  }
}
```

In plain English: anyone may read the counters. A write may only touch the `likes` field and may only move it by exactly +1 or -1. A new counter can only start at 1. The value stays between 0 and 100,000. Nobody can delete anything, and every other path in the database is closed.

I tested the refusals with `curl` against the live database, not just the happy path:

| Test | Expected | Result |
| --- | --- | --- |
| Read the likes collection (empty) | 200, empty | Passed |
| Request +5 on a new counter | Refused | Passed (403) |
| Request -1 on a new counter | Refused | Passed (403) |
| Write an extra field | Refused | Passed (403) |
| Read a different collection | Refused | Passed (403) |
| Real like from the local site | Document created with 1 | Passed |
| Real unlike | Counter back to 0 | Passed |

## What went wrong

The code went in cleanly. The platforms did not. Nearly all the lost time was in vendor consoles and in one display rule. Nothing blocked me and everything was solved in the same session, but these are the three stories worth telling.

### The database was right and the screen still looked broken

After launch, the client reported that the counts were not showing. The data layer had been correct from the first test. The cause was a display rule the assistant and I added: hide the number until a post has at least 5 likes, to avoid an awkward "1". In practice that made a working feature look broken. I changed the threshold to show from 1 and shipped it. The lesson: test what the user sees, not just the data.

### Restricting the API key did not do what I assumed

In Google Cloud I restricted the key to my website's referrers and cut its allowed APIs from 25 to just Cloud Firestore. Then I tested it. A request to a different Google API without an allowed referrer was refused with a 403, so the restriction was live. But a Firestore read with a foreign `Referer` header still succeeded, including minutes after saving.

On this project, Firestore data requests were authorised by the security rules, not by the key's website restriction. I have not confirmed whether that is documented behaviour for every setup, so treat it as my observation. The practical lesson is to restrict the key anyway, because it stops the key being reused for other Google APIs, but to treat the rules as the real gate.

### Smaller friction

- **Wrong Google account.** My browser was signed in to a work-managed account, and Firebase would only offer that company's organisation as the parent. I stopped, did not create the project there, and switched to a separate account.
- **Permanent choices.** The Firestore location cannot be changed afterwards, and scheduled backups need a paid plan. I chose Sydney, the nearest region to New Zealand, and skipped backups.
- **A shell quirk, not a Firebase bug.** My rule tests returned 404 instead of 403 because zsh treated `$DOCS:commit` as a modifier and mangled the URL. Writing `${DOCS}:commit` with braces fixed it.
- **Test data in production.** The tests wrote real documents, so a few harmless test counters with values 0 or 1 are still in the live database, and can be deleted in the console.

## Pros and cons, honestly

### Pros

- **Genuinely free at small scale.** No card, no server and nothing to keep running.
- **Tiny.** About 170 lines of application code and 19 lines of rules, about 2.2 KB gzipped, with no SDK dependency.
- **Correct under concurrency** thanks to server-side atomic increments.
- **Instant-feeling** because of optimistic updates.
- **Anonymous and light on privacy.** No accounts, no cookies, and the database holds only a post ID and a total.
- **Fits a static site.** Everything is front end and hosting stays on GitHub Pages.
- **Manageable.** Counts can be viewed, edited or reset in the Firebase console by a non-developer.
- **Portable.** All the backend knowledge lives in one file, so swapping Firebase for another store means rewriting that file only.
- **Degrades gracefully.** If Firebase is down or unconfigured, the site and the button still work locally.

### Cons

- **One like per person is a soft rule.** It is enforced only in the browser. Clearing site data, using a private window or another device allows another like, and a script can inflate a count.
- **No rate limiting or bot protection.** The rules cap a single request, not how many requests one person sends. Unlikes can be scripted too, down to 0.
- **Vendor lock-in.** It depends on Google, and free-tier limits and terms can change.
- **The public key looks alarming** to people unfamiliar with Firebase. The safety is entirely in the rules, so a rules mistake is a real vulnerability.
- **Reads scale with traffic.** Each page view that shows likes fetches the counters.
- **Counts load after the page**, so there can be a brief moment with no number, and counts do not help SEO because they are not in the HTML.
- **Rules are not deployed from the repository automatically.** I published them by hand in the console, so the repo and the live rules can drift. The Firebase CLI could automate this.
- **A privacy disclosure is required.** The browser talks to Google directly, so Google receives the visitor's IP address and browser details.

## Costs and limits

I spent USD 0. The free Spark plan needs no billing account. A free-trial promotion banner appeared in Google Cloud and I ignored it, because nothing paid was needed.

Firestore counts every document returned by a list request as one read. With 12 posts that have counters, one page view that mounts a like button costs up to 12 reads. If the free tier allows about 50,000 reads a day, that is roughly 4,000 views a day before the quota runs out. That is a calculation, not a measurement, and I took the quota from general knowledge, so **check the current Firebase pricing page before relying on it.** I also did not measure behaviour under load or the effect on page-speed scores.

If traffic grew, the fixes are known: keep one aggregate document with all the counts (one read instead of N), cache the list, or move to a paid plan.

## Privacy

This is not legal advice, only what the feature does. The database stores a post identifier and a total, with nothing linking a like to a person. The browser stores a list of liked post IDs in `localStorage`, which is not a cookie and is not sent to me. Because the browser calls Google directly, Google receives technical information such as the IP address. The database region is Sydney, so Google may process data outside New Zealand. I added a "Likes and Sharing" section to the site's privacy policy that says exactly this.

## Is this the right tool? Justifying the use case

It is a good fit when all of these are true:

- **The site is static and there is no backend budget.** You want shared state without running a server.
- **A like is social proof, not a vote.** Nothing important depends on the exact number.
- **Occasional inflation is acceptable.** A small business gallery where nobody has a reason to attack a counter fits.
- **You want something a non-developer can manage** from a console.

It is the wrong tool when:

- **Likes carry money, reputation or voting weight.**
- **One-person-one-vote must be guaranteed.** That needs real sign-in, so use authenticated users.
- **You expect high traffic or hostile users.** Add App Check or a rate-limiting proxy first.

For a moving company's photo gallery, the trade-off is clearly worth it. The cost is zero, the maintenance is zero, and the worst realistic outcome is that someone inflates a heart count.

## What I would improve next

- Add Firebase App Check to reduce scripted abuse.
- Put a thin rate-limiting proxy, for example an edge function, in front of the write call.
- Store one aggregate counts document to cut reads, and add short caching.
- Deploy the rules from the repository with the Firebase CLI in CI so repo and live rules cannot drift.
- Add authentication if one like per person must be real.
- Clean up the test documents.

## Lessons

- On a static site, the question is not "how do I run a server" but "what is the smallest thing that can safely hold a number". Managed databases with rules fit that gap.
- Rules are the product. Spend the effort on the rules and on testing refusals, not on hiding the key.
- Use atomic server-side operations for counters, and never read-modify-write from the client.
- Optimistic UI makes a free, slightly slow backend feel instant.
- Test assumptions about security controls instead of trusting them.

## FAQ

### Can a static website have a like button without a backend?

Yes. Keep the count in a managed database such as Firebase Firestore, call its REST API from the browser, and let security rules decide what a stranger may write. You run no server.

### Is Firebase free for a like counter?

On the Spark plan I paid nothing and needed no billing account. Quotas and terms change, so check the current Firebase pricing page before relying on a specific limit.

### Is it safe to expose a Firebase API key in the browser?

A Firebase web API key is not a secret by design, because it only identifies the project. Your Firestore security rules are what protect the data, so test them by trying to break them.

### Can people cheat by liking a post many times?

Yes, anyone willing to script requests can. The one-like-per-person rule lives in the browser's `localStorage`, and the rules only cap each request at +1 or -1. For a small gallery that is acceptable. For anything that carries trust or money, it is not.

If you want a static site with features like this, [get in touch](https://gursimran.in/#contact) or see [my other work](https://gursimran.in/#work).
