# Android release signing

Package: com.obitrend.videostudio

Use a dedicated upload key, never the Fashion Creator key. Keep the keystore and passwords outside this public repository. Back up the key securely before publishing.

For a future GitHub release workflow configure protected environment secrets:
- ANDROID_KEYSTORE_BASE64
- ANDROID_KEYSTORE_PASSWORD
- ANDROID_KEY_ALIAS
- ANDROID_KEY_PASSWORD

Use Android SDK apksigner for APK signing and verification; use jarsigner for AAB signing and verification. Do not publish unsigned artifacts as production releases. Verify package identity, version code and certificate fingerprint before upload. For Play App Signing, use the Play app signing certificate fingerprint (not merely the upload certificate) in the deployed HTTPS site's /.well-known/assetlinks.json.

Release gates: successful web/API CI, verified deployed domain, generated Gradle project, signed package verification, Android device smoke test, and real generation test. No production credentials are required for ordinary CI.
