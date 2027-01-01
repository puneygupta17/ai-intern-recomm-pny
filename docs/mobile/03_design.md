# Mobile 03 — Design of the Android App

**Status:** v1.0, Phase 12, 24 December 2026. The backend changes in §4 add to the frozen web design (`docs/03_design.md` §10.2).

## 1. Architecture

| Part | Choice | Why |
|---|---|---|
| Framework | React Native 0.88 with Expo SDK 58, JavaScript | Same language and React as the website |
| Navigation | Expo Router: files in `mobile/src/app` are screens | Little configuration |
| State | React context for the user; `useApi` for server data | The website's approach, no extra library |
| HTTP | One Axios instance (`src/api/client.js`) | Same error shape as the website |
| Storage | `expo-secure-store` for the refresh token | Encrypted by Android's key store |

```mermaid
flowchart TD
    subgraph app[mobile/src]
        Screens[app: screens] --> Comp[components]
        Screens --> Hooks[hooks: useApi, useMetaOptions, useReloadOnFocus]
        Screens --> Auth[context: AuthContext]
        Hooks --> Client[api/client.js]
        Auth --> Client
        Client --> Session[api/session.js]
        Comp --> Utils[utils and theme.js]
    end
    Session --> Store[(Encrypted storage)]
    Client -->|HTTPS| API[FastAPI /api/v1]
```

The API address is the live site unless `EXPO_PUBLIC_API_BASE_URL` is set when the app is bundled.

## 2. Components and shared code

| File | Contents |
|---|---|
| `components/Frame.js` | Around every screen: the glass header and the glass under the tab bar |
| `components/Logo.js`, `Icon.js`, `FieldArt.js` | The website's logo, outline icons and field posters, drawn with `react-native-svg` |
| `components/ui.js` | `Txt`, `Screen`, `PageTitle`, `Card`, `Button`, `IconButton`, `ProgressBar`, `Row`, `Field`, `PasswordField`, `Chip`, `Alert`, `ErrorAlert`, `Loading`, `Message`, `LoadError`. Touch targets are 48 dp |
| `components/Select.js` | A field that opens a list in a bottom sheet |
| `components/SkillSearch.js` | Dictionary search with a 250 ms pause |
| `components/internships.js` | `Meta`, `Skills`, `Score`, `ScoreBar`, `RecommendationCard`, `ListingCard` |
| `theme.js` | Design tokens (§3.1): four text sizes, and the colours, light and dark, chosen by the phone's setting |
| `utils/format.js`, `sources.js`, `profile.js`, `internships.js`, `fields.js`; `hooks/useApi.js`, `useMetaOptions.js` | **Copies of the website's files.** A test compares them, so a change on one side is noticed |

Copies were chosen over a shared package because the Docker builds of the website copy only `frontend/`.

## 3. Navigation and screens

```mermaid
flowchart TD
    Start{Logged in?} -- no --> Login --> Register & Forgot[Forgot password]
    Start -- yes --> Tabs
    Tabs --> Home & Match[For you] & Search & Apps[Applications] & Profile
    Home --> Saved
    Home & Match & Search & Saved & Apps --> Detail[Internship]
    Profile --> Education & Skills & Preferences & Resume & Account
```

| Screen | File in `src/app` | API calls |
|---|---|---|
| Login, Register, Forgot password | `(auth)/` | `/auth/login`, `/auth/register`, `/auth/forgot-password` |
| Home | `(tabs)/index.js` | profile, recommendations (3), skill gap, applications |
| For you | `(tabs)/matches.js` | recommendations, save, dismiss |
| Search | `(tabs)/search.js` | `/internships`, `/meta/options`, `/skills`, profile (for the quick filters) |
| Applications | `(tabs)/applications.js` | applications, withdraw |
| Profile | `(tabs)/profile.js` | profile; links to the sections, log out |
| Internship | `internship/[id].js` | detail, skill gap, save, apply |
| Saved | `saved.js` | saved |
| Education, Skills, Preferences, Resume, Account | `profile/` | matching `/students/me/…` endpoints |

```text
 For you                      Internship                   Resume
+--------------------------+ +--------------------------+ +--------------------------+
| Recommended for you (10) | | < Back                   | | < Resume                 |
| +----------------------+ | | Title                    | | cv.pdf · 84 KB · 2 pages |
| | Title                | | | Company · category       | | [Replace]  [Delete]      |
| | Company   [82% match]| | | [82% match]              | |                          |
| | Pune · Rs 15,000/mo  | | | (You are eligible)       | | We found these skills    |
| | Why this fits        | | | About the role ...       | | [x] Python  [x] SQL      |
| |  - reason            | | | Your skill gap           | | [ ] Excel                |
| | You have  [Python]   | | |  have / missing chips    | | Add another skill [    ] |
| | Missing   [Docker]   | | | Score breakdown [=====]  | |                          |
| | [====score bar====]  | | | Cover note [           ] | | [ Add 2 skills ]         |
| | [ View and apply   ] | | | [Save]  [Apply]          | +--------------------------+
| | [Save][Not interested| | +--------------------------+
| +----------------------+ |
+--------------------------+
| Home ForYou Search Apps Me|
+--------------------------+
```

The figures in the wireframes are examples. Screens that load data show `Loading`, `Message` (empty) or `LoadError`. Tabs stay in memory, so data is loaded again when a student returns to a screen. The wireframes show the content; §3.1 describes the look.

### 3.1 Visual design (1 January 2027)

| Pattern | Rule in this app |
|---|---|
| Visual hierarchy | One focal point per screen and, in normal use, one filled button. Home starts with the best match, or with the next profile step until there is one. Other actions are outlined, text or icon buttons |
| 8-point grid | Spaces, sizes and corner radii are multiples of 8. 4 is the half step, for text lines and things that belong together |
| Four text sizes | 32 title, 20 heading, 16 body, 14 small. Weight and colour make the other differences |
| Layered glass | Page → card → field or button on a card → floating bar. Each layer is see-through with a bright edge |

Only the floating bars blur what is behind them (`expo-blur`, Android 12 and later; older versions get a plain see-through bar). Cards lie on a plain background, so blurring there would cost time and change nothing. `src/__tests__/design.test.js` checks the grid, the text sizes, and a contrast of at least 4.5:1 for text on glass.

From the website: the logo on Log in, Home and the start screen; the blue heading band on the best match; field posters on internship cards and in "Browse by field" on Home, which opens Search with that category; icon tiles; the "Internships in India only" note; ✓ and ✗ on skills; status colours; loading placeholders. A category without a poster shows the logo. `scripts/make_icons.py` draws the app icon and splash image from `frontend/public/favicon.svg`.

The tab is called "Applied" because "Applications" does not fit; the page keeps its full title.

Session handling (1 January 2027): a renewal from an ended session is ignored, a deactivated account is signed out, the refresh request times out after 45 s and is retried once (inside the server's 60 s grace), and a retry retires the token whose answer was lost. Outside deep links lose their query and fragment. The cached resume copy is deleted after upload and at logout.

### 3.2 Interaction patterns (1 January 2027)

No change to the API. Movements are in `components/motion.js`; each has a still version for phones set to reduce motion. Tests: `src/__tests__/patterns.test.js`.

| Pattern | Where in this app |
|---|---|
| Sticky action bar, Fitts's law | Save and Apply stay at the bottom of the internship page (`Screen footer`), in reach of the thumb |
| Stage the focus | Apply opens a sheet over a dimmed page with the cover note and "Send application". An application cannot be repeated, so it takes two taps |
| Price upfront | The stipend is first and bold on cards. The internship page shows it with the total for the whole duration, or "Stipend not listed" |
| Hick's law, expand the same element | In For you, only the best match is open. Other cards show the strongest reason and grow in place. Filters and application history do the same |
| Icons need labels | Save and Hide show their word below the icon |
| Forgiving search | When a search finds two results or fewer, the app offers the nearest known skill, field or city (`utils/suggest.js`, edit distance). Skill search and lists of ten or more options forgive typos too |
| Live preview, Doherty threshold | Results follow the typing after 350 ms; the filter panel's button counts the results; Save changes at once and goes back if the server refuses (`utils/saveNow.js`) |
| Smart defaults | Quick filters in Search come from the student's preferred cities and interests |
| Inline validation | The e-mail address is checked on leaving the field; the password shows how many characters are missing |
| Recently viewed | The last five internships, on Home (`recent.js`) |
| Pulse to confirm, cross-fade with blur | The Save icon, and the tick after an application is sent |
| Reveal with a mask | Score bars and progress bars |
| Rubber band | A sheet pulled up gives a little and springs back; dragged down it closes. Page edges use Android's own stretch |
| Rolling numbers | The result count in Search, "N recommended", and the completeness percentage (`Roll` in `motion.js`) |
| Touch feedback | Save, a sheet dragged closed, an application sent or refused (`haptics.js`, `expo-haptics`). It follows the phone's own touch-feedback setting and needs no permission: `VIBRATE` is blocked in `app.json`. Below Android 11 only the small tick works |

Not used: address autocomplete, because the app asks for no address; the searchable city list is the nearest thing to it. Continuous corners, because React Native draws them on iOS only. Android's wallpaper colours, because the blue belongs to the brand and the contrast is tested.

## 4. API and database changes (written)

### 4.1 Table `refresh_tokens` (migration 0010; the 29th table)

| Column | Type | Constraints | Description |
|---|---|---|---|
| id | BIGINT | PK | |
| user_id | BIGINT | NOT NULL, FK → users, cascade, indexed | Deleted with the account |
| session_id | VARCHAR(36) | NOT NULL, indexed | Shared by all tokens of one login |
| token_hash | VARCHAR(64) | NOT NULL, unique | SHA-256; the token itself is never stored |
| expires_at | TIMESTAMPTZ | NOT NULL | 60 days after it was issued (`REFRESH_TOKEN_DAYS`) |
| used_at | TIMESTAMPTZ | | Set at the first use |
| created_at | TIMESTAMPTZ | NOT NULL, default now() | |

### 4.2 Endpoints

| Endpoint | Access | Change |
|---|---|---|
| `POST /auth/login` | Public | New optional `remember` (default false). With `true`, the answer has a `refresh_token`; otherwise it is null, so the website behaves as before |
| `POST /auth/refresh` | Public, needs a refresh token | `{refresh_token}` → the login answer with new tokens. 401 unknown, expired or reused; 403 deactivated |
| `POST /auth/logout` | Public, needs a refresh token | `{refresh_token}` → 204; ends that session only. 204 for an unknown token too |
| `GET /meta/options` | Public | New field `min_android_build` |

The API now has 60 endpoints. Logic is in `backend/app/services/session_service.py`:

- **Rotation:** each refresh marks the token used and issues a new one in the same session.
- **Reuse:** a used token that comes back after 60 seconds deletes every token of the session, because someone may hold a copy. This is committed before the 401, or the error would undo it.
- **Revocation:** logout ends one session; a password reset ends all; deactivation blocks renewal; account deletion cascades.
- **Cleaning up:** a login deletes that user's expired tokens, because there is no scheduler.

An access token already issued stays valid after logout until it expires, at most 60 minutes later. The app drops it from memory.

### 4.3 Session in the app

`renewSession()` is called at start-up and after a 401. Parallel calls share one request, and the failed request is repeated once. A 401 or 403 on renewal clears the session; a network failure keeps it. `INVALID_CREDENTIALS` (a wrong password when deleting an account) is a 401 that does not touch the session.

### 4.4 Version check

The app compares its Android version code with `min_android_build` (`MIN_ANDROID_BUILD`, default 1). If it is older, only an update message is shown.

## 5. Push notifications (planned, not built)

This needs a Firebase project that the developer creates.

1. After login the app asks for permission and sends its device token to a new endpoint.
2. A new `device_tokens` table links tokens to users, with cascade on delete.
3. After a recruiter's status change is committed, a background task sends "Your application was updated". No company, result or name appears on the lock screen.
4. Logout removes the device token. A token the push service reports as dead is deleted.

The endpoint and table are recorded here before they are built.

## 6. Later on the phone

Deadline reminders are scheduled on the device, so the server needs no scheduler. Offline reading keeps the last answer of each list and erases it at logout.

## 7. Security

| Threat | Measure |
|---|---|
| Stolen phone or backup | Refresh token in encrypted storage; access token in memory only |
| Stolen refresh token | One use, reuse ends the session, password reset ends all |
| Leaked database | Only hashes are stored |
| Listening on the network | HTTPS; plain HTTP is for local development only |
| Changed app | The server checks role, ownership and eligibility on every request |
| Secrets in the APK | None: everything named `EXPO_PUBLIC_…` is readable by anyone |

## 8. Design decisions

| ID | Decision | Alternative | Reason |
|---|---|---|---|
| DM-1 | Refresh tokens | 60-day access tokens | A long access token cannot be ended on its own |
| DM-2 | `remember` at login | Always send a refresh token | The website stores nothing new and does not change |
| DM-3 | 60 s reuse grace | Strict single use | A lost answer on mobile data would log the student out |
| DM-4 | Version number in `/meta/options` | New endpoint | The app loads these options anyway |
| DM-5 | Copied helpers with a comparing test | Shared package | No change to the website's build |
| DM-6 | Password reset finishes on the website | Reset screen in the app | The link and page already exist |
| DM-7 | Blur only on the floating bars | Blur on every card | Same look on a plain background, without slowing down scrolling on cheaper phones |
| DM-8 | Logo and posters as SVG code, compared with the website by a test | Exported images | Sharp at every size, and a changed logo is noticed |
| DM-9 | Recently viewed is kept on the phone, in encrypted storage, and deleted when the session ends | A new endpoint | No API change, and the next person to log in on that phone does not see it |
| DM-10 | Typing mistakes are corrected in the app | Fuzzy search on the server | No migration, and the website's results do not change |

## 9. Viva questions

1. Why is the refresh token hashed with SHA-256 when passwords use argon2id?
2. Why must the end of a reused session be committed before the error is raised?
3. What can an attacker still do with an access token after logout, and for how long?
4. Why is the access token not written to storage?
5. How does the app avoid holding any recommender logic?
