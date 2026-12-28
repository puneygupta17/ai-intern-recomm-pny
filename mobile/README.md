# intern&INTERN for Android

The student app: React Native with Expo SDK 58, using the same API as the website. Documents are in [docs/mobile/](../docs/mobile/).

## Run it on the emulator

You need Node 22.13 or later, Android Studio with an emulator (the project uses `Pixel_8`), and Java 17. Set these once per terminal:

```bash
export ANDROID_HOME="$HOME/Library/Android/sdk"
export PATH="$ANDROID_HOME/emulator:$ANDROID_HOME/platform-tools:$PATH"
```

1. Install the packages: `cd mobile && npm ci`
2. Start the emulator: `emulator -avd Pixel_8`
3. In a second terminal, start the app against the **live** API: `npx expo start --android --port 8099`

### Use a local backend instead

`adb reverse` makes the computer's port 8000 available inside the emulator as `localhost`. Do not use `10.0.2.2`: Android 17 silently blocks apps from local-network addresses without a permission, so every request hangs. The backend needs the latest migration.

```bash
# terminal 1, from backend/ with the virtual environment active
python -m alembic upgrade head
HF_HUB_OFFLINE=1 uvicorn app.main:app --port 8000

# terminal 2, from mobile/ (repeat adb reverse after restarting the emulator)
adb reverse tcp:8000 tcp:8000
EXPO_PUBLIC_API_BASE_URL=http://localhost:8000/api/v1 npx expo start --android --port 8099 --clear
```

`--clear` matters: the address is written into the bundle, so an old bundle keeps the old address. A real phone connected by USB works the same way.

The live site must have the refresh-token change deployed before the app can stay logged in there.

## Test and lint

```bash
npm test
npm run lint
```

## Build an APK

```bash
cd mobile
npx expo prebuild --platform android      # creates android/ (generated, not committed)
cd android
export GRADLE_USER_HOME="$(cd ../.. && pwd)/.gradle-home"   # keeps downloads off the small internal disk
./gradlew assembleRelease
adb install -r app/build/outputs/apk/release/app-release.apk
```

- A release build must use an HTTPS API address. Without `EXPO_PUBLIC_API_BASE_URL` it uses the live site.
- The generated project signs release builds with a **debug key**. That is fine for your own phone, not for Google Play. Create an upload key before the closed test, and never commit it.
- For every published build, raise `expo.android.versionCode` in `app.json`. Raising `MIN_ANDROID_BUILD` on the server makes older builds ask for an update.

## Folders

```
src/app/          screens; the file path is the route: (auth)/, (tabs)/, internship/, profile/
src/api/          Axios client, login session and its renewal
src/context/      who is logged in
src/components/   shared interface parts
src/hooks/        data loading
src/utils/        helpers copied from ../frontend/src; keep both sides equal
src/__tests__/    Jest tests
src/config.js     API address
src/theme.js      light and dark colours
```
