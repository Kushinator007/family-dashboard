# iPhone setup (one time per phone)

**With Tailscale (recommended, works at home and away):** install the Tailscale app, accept the invite, turn on
**VPN On Demand** in its settings, then open `https://famdash.<tailnet>.ts.net` in Safari (Anton or Zach gives you
the exact address). You're signed in automatically.
Tailscale may stay on at home too; the home-Wi-Fi address below keeps working either way. Add it to the Home Screen (step 5). No certificate steps.

**Without Tailscale (home Wi-Fi only):** the steps below.

The phone must be on the **home Wi-Fi**. This makes the phone trust the dashboard's own
security certificate, so the connection is encrypted and Safari shows no warnings.

1. In **Safari**, open `http://famdash.local/ca.crt`
   Tap **Allow** when it says the website is trying to download a configuration profile, then **Close**.
   If Safari opens it as `https://` and warns that the connection isn't private, that's expected before step 3:
   tap **Show Details** → **visit this website**. The fingerprint check below proves it is the right certificate.
   **Check it is the Pi's certificate** (the download is plain HTTP, so someone on the Wi-Fi could swap it): before
   installing, Settings → Profile Downloaded → **More Details** → the certificate → **SHA-256** must equal what an
   admin reads on the Pi over SSH: `sudo openssl x509 -in /var/lib/caddy/.local/share/caddy/pki/authorities/local/root.crt -noout -fingerprint -sha256`
   (the Caddy service's own CA; any other `root.crt` on the Pi is not the one in use).
2. Open **Settings**. Tap **Profile Downloaded** near the top (or Settings → General → VPN & Device Management),
   then **Install**, enter the phone passcode, and **Install** again.
3. Settings → General → About → **Certificate Trust Settings** (at the bottom).
   Turn on **Caddy Local Authority** and tap **Continue**.
4. In Safari, open `https://famdash.local` and sign in: with the **household password** if one is set
   (ask Anton or Zach), otherwise choose your name and enter your own password.
5. Add it to the Home Screen. In Safari, tap the **⋯** button at the bottom (older iOS: the **Share** square with an arrow), then **Add to Home Screen** (you may need to tap **Share** or scroll down first), then **Add**. From now on, open the "Family" icon.

**Photos:** in the app, tap **Photos** → **Choose photos** → pick a few → **Upload**. They take turns as the screen's background, changing every 5 minutes. Each preview shows how it will look on the screen. Under a photo, tap **Fill screen** to fill the screen (trims the edges) or **Show whole photo** to see all of it (dark edges), and **Delete** to remove it.

**Timed reminders:** add a time to a reminder and the screen pops up (with a chime) at that time until someone taps **Done** or **In 10 minutes**.

**More options** (under the Add box, or when editing): *Show on the screen* (always, from its day, or a few days before), *Important* (highlighted and first), and notes (tap the reminder on the screen to read them). Reminders not on the screen yet are under *Coming up*.

**Settings:** set the night hours and how dark (tap the screen once to brighten it for a minute), how often the photo changes, and your town for the weather.

The login lasts a year on that phone. If the Pi's SD card is ever re-flashed, repeat steps 1–3
(a new certificate is created) and delete the old profile in Settings → General → VPN & Device Management.
