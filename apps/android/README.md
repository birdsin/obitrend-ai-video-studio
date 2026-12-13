# Android packaging

Use a Trusted Web Activity for the deployed HTTPS studio. Proposed package: `com.obitrend.videostudio` (confirm availability before publishing). Do not reuse Fashion Creator signing credentials or package ID.

The example manifest contains placeholder host URLs and is not a build-ready Bubblewrap manifest. After deploying the studio, generate the actual configuration with `bubblewrap init --manifest=https://YOUR_STUDIO_HOST/manifest.webmanifest`. Supply a compatible PNG launcher icon and confirm package ID. Build using `bubblewrap build` with a dedicated signing key stored outside Git. Publish Digital Asset Links at `/.well-known/assetlinks.json` using the actual package and SHA-256 signing certificate fingerprint (including Play app signing certificate for Play installs). Verify domain association, authentication redirects, video playback and downloads on Android before release.

Never commit keystore files, signing passwords or production secrets. CI packaging requires the real deployed host and signing configuration. No APK or AAB is produced by this example.
