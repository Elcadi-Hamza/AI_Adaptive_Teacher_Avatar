# Frontend

This project was generated using [Angular CLI](https://github.com/angular/angular-cli) version 22.3.0.

## Development server

To start a local development server, run:

```bash
ng serve
```

Once the server is running, open your browser and navigate to `http://localhost:4200/`. The application will automatically reload whenever you modify any of the source files.

## Code scaffolding

Angular CLI includes powerful code scaffolding tools. To generate a new component, run:

```bash
ng generate component component-name
```

For a complete list of available schematics (such as `components`, `directives`, or `pipes`), run:

```bash
ng generate --help
```

## Building

To build the project run:

```bash
ng build
```

This will compile your project and store the build artifacts in the `dist/` directory. By default, the production build optimizes your application for performance and speed.

## Running unit tests

To execute unit tests with the [Vitest](https://vitest.dev/) test runner, use the following command:

```bash
ng test
```

## Running end-to-end tests

For end-to-end (e2e) testing, run:

```bash
ng e2e
```

Angular CLI does not come with an end-to-end testing framework by default. You can choose one that suits your needs.

## Additional Resources

For more information on using the Angular CLI, including detailed command references, visit the [Angular CLI Overview and Command Reference](https://angular.dev/tools/cli) page.

## 3D teacher avatar (P4)

The interface loads TalkingHead and Three.js lazily through `app-avatar-host`.
The primary model is the Avaturn T2 GLB export at
`public/avatars/avaturn.glb`, configured for body `F` with its Avaturn retarget
and baseline settings. The file is not committed; `.gitignore` excludes it.
Download/export the model from the official [Avaturn](https://avaturn.me/)
service for non-commercial use only. From the repository root, after saving
the export as `avaturn.glb` in your Downloads folder, copy it into place with:

```powershell
Copy-Item "$HOME\Downloads\avaturn.glb" ".\frontend\public\avatars\avaturn.glb"
```

If the Avaturn file is missing, is not a binary GLB, or fails to load, the app
uses `public/avatars/prof.glb` with its original MPFB settings.

All avatar, voice and mapping settings are in
`src/app/avatar/avatar.config.ts`. Avatar speech uses the authenticated
`POST /api/tts` proxy and requires a signed-in Firebase user.
In development mode, the lesson page also shows buttons to preview each
configured gesture and mood; these controls are hidden in production builds.

The existing `POST /api/speech/tts` route returns WAV audio. The avatar's
separate `POST /api/tts` proxy verifies the Firebase ID token and uses the
`edge-tts` Python package to call Microsoft Edge's online TTS service. It
returns MP3 audio and word-boundary timepoints for TalkingHead. This service
does not require a Google Cloud billing account or API key, but it does require
Internet access, may be rate-limited or unavailable, and receives the text
being spoken. The avatar preloads at most two short speech segments in parallel
and plays them in order using the returned word timings. When Edge TTS omits
word boundaries, the backend aligns available timings and estimates missing
ones rather than failing the audio response. `edge-tts` is LGPL-3.0 for most of
its code; review its license terms before distributing the application.

## Firebase email/password authentication

Enable **Authentication → Sign-in method → Email/Password** in Firebase
Console. Copy `public/firebase-config.example.json` to
`public/firebase-config.json` and fill in `apiKey`, `authDomain`, `projectId`,
and `appId` from the Firebase Web app configuration. The actual config file is
ignored by Git. Firebase Web configuration is public client configuration; do
not put service-account credentials or Google TTS secrets in it.

The Angular client can create accounts, sign in/out, and retrieve a Firebase ID
token. The backend verification endpoint is `GET /api/auth/me`; set
`FIREBASE_PROJECT_ID` to the same Firebase project ID and provide Google
Application Default Credentials to the backend (for local development,
`GOOGLE_APPLICATION_CREDENTIALS` may point to a service-account JSON file).
Never commit that private file or share its contents.

Only `/api/auth/me` and the avatar's `/api/tts` require a verified token.
Existing backend endpoints, including `/api/chat`, remain unchanged and are
not protected by Firebase in this increment.

Board `write` actions are kept as successive lines so equation walkthroughs
remain visible. Plain-text writes reveal word by word over the speech audio
duration, while LaTeX formulas appear as a single block. Stopping or a speech
failure completes any in-progress write; `highlight` and `clear` remain
immediate.

TalkingHead and Avaturn model licensing is separate from the application
license. TalkingHead and Three.js are MIT licensed. Avaturn avatars are free for non-commercial use under the author's stated
conditions. For commercial use, notify Avaturn and obtain the applicable
terms before distribution. The current MPFB placeholder has its own asset
license, which must be checked before redistribution.
