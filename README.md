# Glagolitic: Keyboard

A custom keyboard for typing with all 47 letters of the Glagolitic alphabet on iPhone and iPad.

<a href="https://apps.apple.com/us/app/glagolitic-keyboard/id6444811224?itsct=apps_box_badge&amp;itscg=30200" style="display: inline-block; overflow: hidden; border-radius: 13px; width: 250px; height: 83px;"><img src="https://tools.applemediaservices.com/api/badges/download-on-the-app-store/white/en-us?size=250x83&amp;releaseDate=1670025600&h=86a68b33c9f3107e778b46968043eb2e" alt="Download on the App Store" style="border-radius: 13px; width: 250px; height: 83px;"></a>

![Screenshot 1](/screenshot.png?raw=true)

## Features

- Glagolitic layouts based on Belarusian, Bulgarian, Croatian, Czech, English, Macedonian, Russian, Slovak, Slovenian, and Ukrainian keyboards.
- Uppercase and lowercase input with optional automatic capitalization.
- Additional Glagolitic letters and typographic symbols available by holding the corresponding key.
- Angular system lettering or the bundled rounded Glagolitic font.
- Optional key sounds and a dedicated emoji keyboard.
- Layouts adapted for compact iPhone keyboards and full-size iPad keyboards.

## Enable the keyboard

1. Install and open the application.
2. Open **Settings → General → Keyboard → Keyboards → Add New Keyboard**.
3. Select **Glagolitic**.
4. In a text field, hold the keyboard switch key and choose **Glagolitic**.

iOS uses the system keyboard in password and phone-number fields. Individual applications can also disable third-party keyboards.

## Development

The project contains the main SwiftUI application and the KeyboardKit-based keyboard extension. Its deployment target is iOS and iPadOS 16.0.

1. Open `GlagolitsaKeyboard.xcodeproj` in Xcode.
2. Let Xcode resolve the Swift Package Manager dependencies.
3. Select the `GlagolitsaKeyboard` scheme and a development team.
4. Build and run the application, then enable the keyboard extension in Settings.

## License

Glagolitic: Keyboard is available under the [MIT License](LICENSE).
