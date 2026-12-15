# Hall Hub for Windows 10

Turn an old Windows laptop into a hub that sits in the hall and runs by itself. **It doesn't need home internet.**

- **Voice assistant**: say "Hey Magic", then ask in Hindi or English. Speech is understood on the laptop itself, so it works with no internet and costs nothing to use. It knows over 60 commands: music, volume, to-do list, timers, alarms, reminders, weather, sums and more.
- **Music**: finds and plays songs stored on the laptop, through a Bluetooth soundbar.
- **Security camera**: the webcam records motion clips and keeps them for 30 days.
- **Its own Wi‑Fi hotspot**: your MacBook or iPhone joins it to open the files, live camera, dashboard and terminal.
- **Dashboard**: a photo gallery of stacked cards from any folder you pick, with clock, weather and a to-do list that the assistant manages.

This is the Windows version of [hall-hub](https://github.com/ShubhamPathania644/hall-hub), which runs on Debian. Nothing is wiped: Windows stays as it is.

---

## What you need

- A laptop with **Windows 10, 64-bit, version 1809 or newer**, with a webcam, mic, Wi‑Fi and Bluetooth. Built for an Intel Pentium with 8 GB RAM.
- To check: press **Windows + R**, type `winver`, press Enter.
- About 4 GB of free disk space.
- **Internet once, for setup**: about 1 GB. Home Wi‑Fi or your phone's hotspot both work.
- An **administrator** account on the laptop.
- A Bluetooth soundbar (optional). Without one, the laptop speakers are used.

After setup, only weather updates need internet. The last forecast stays on screen, marked with its date.

---

## Setup

### 1. Run the installer

Right-click the **Start** button, choose **Windows PowerShell**, paste this and press Enter:

```powershell
cd $env:TEMP
curl.exe -L -o hall-hub.zip https://github.com/ShubhamPathania644/hall-hub-windows/archive/refs/heads/main.zip
Expand-Archive hall-hub.zip . -Force
powershell -ExecutionPolicy Bypass -File .\hall-hub-windows-main\setup.ps1
```

Click **Yes** when Windows asks for permission. A second window opens and does the work, which takes about 10 to 20 minutes on a normal connection. It:

- puts everything in `C:\hall-hub`, with its own Python, so it doesn't touch other programs
- downloads the English and Hindi speech models and voices
- sets up the camera, the **HallHub** hotspot, file sharing and SSH, and opens them in the firewall for your own network only
- stops the laptop from sleeping, also with the lid closed
- names the laptop `hallhub`
- starts the hub by itself every time you sign in to Windows

At the end it prints the **hotspot, camera and file sharing passwords**. They're also saved in `C:\hall-hub\data\passwords.txt`. If a part didn't work, it's listed there in yellow. It's safe to run setup again.

### 2. Set your city (optional)

The weather is set to Mohali. To change it, open `C:\hall-hub\config.py` with Notepad (right-click → **Open with** → **Notepad**) and set `CITY`, `CITY_HINDI`, `LATITUDE` and `LONGITUDE`. On Google Maps, right-click your city: the first line shows the latitude and longitude.

### 3. Pair the soundbar (optional)

1. Put the soundbar in pairing mode. On the laptop: **Settings → Devices → Bluetooth & other devices → Add Bluetooth or other device → Bluetooth**, then pick it.
2. Put its name in `config.py`, as Windows shows it: `SOUNDBAR_NAME = "JBL Bar 2.1"`.

If the soundbar drops, the hub reconnects to it every minute.

### 4. Make Windows sign in by itself

The hub starts after sign-in, so without this it would wait at the password screen after a power cut.

1. Press **Windows + R**, type `netplwiz`, press Enter.
2. Click your user name, untick **Users must enter a user name and password to use this computer**, then click **OK**.
3. Type your Windows password twice. For a Microsoft account, that's the account's password, not the PIN.

Anyone who opens the laptop can then use it without a password.

### 5. Restart the laptop

The hub, the camera, the HallHub Wi‑Fi and the dashboard appear by themselves within a minute or two. **Alt + F4** closes the dashboard if you need the Windows desktop.

### 6. Add songs and photos

Copy songs into the laptop's **Music** folder and photos into **Pictures**. From a Mac: join the **HallHub** Wi‑Fi, then in Finder **Go → Connect to Server** (⌘K) → `smb://hallhub.local`. Sign in as `hallfiles` with the file sharing password.

Songs are found by their file names, so names like `Tum Hi Ho - Arijit Singh.mp3` work best. Folders inside `Music` are fine.

---

## Using it

### From your MacBook or iPhone (join the HallHub Wi‑Fi first)

| What | Address | Sign in |
|---|---|---|
| Songs and photos | `smb://hallhub.local` → **Music** or **Pictures** | `hallfiles` + file sharing password |
| Camera recordings | `smb://hallhub.local` → **Camera recordings** (read-only) | same |
| Live camera | http://hallhub.local:8081 | `hall` + camera password |
| Dashboard | http://hallhub.local:8000 | none |
| Terminal | `ssh yourname@hallhub.local` | your Windows user name + password (not the PIN) |

- **If `hallhub.local` doesn't open**, use `192.168.137.1` instead, for example `http://192.168.137.1:8081`.
- **iPhone files**: **Files** app → **⋯** → **Connect to Server** → `smb://hallhub.local`.
- If the laptop is also on your home Wi‑Fi, the same addresses work from there.
- An iPhone shows "No Internet Connection" under HallHub when the laptop has none. That's normal.

### Internet from your phone (optional)

Any internet the laptop gets refreshes the weather and is shared with devices on HallHub.

- **Android**: connect the USB cable and turn on **USB tethering**.
- **iPhone by USB**: install **iTunes** from the Microsoft Store once (it has the driver Windows needs), connect the cable, tap **Trust**, then turn on **Personal Hotspot**.
- **By Wi‑Fi**: connect the laptop to the phone's hotspot or your home Wi‑Fi as usual. Most Wi‑Fi cards can do this and run HallHub at the same time.

HallHub drops for a few seconds when the laptop switches to a new internet connection.

### Voice commands (say "Hey Magic", wait for the beep, then speak)

Everything is understood on the laptop: no internet, no account, no cost per question. Hindi and English are recognised side by side, so either works at any time. `REPLY_LANGUAGE` picks the language of the spoken replies. Each line below lists a few ways to say the same thing.

#### Hindi

| | |
|---|---|
| Play | गाना चलाओ · अरिजीत सिंह के गाने चलाओ · तुम ही हो चलाओ · सारे गाने मिलाकर चलाओ |
| Control | अगला गाना · गाना बदलो · पिछला गाना · रोको · फिर से चलाओ · बंद करो · गाना शुरू से चलाओ |
| Seek, repeat, shuffle | गाना तीस सेकंड आगे करो · गाना पीछे करो · ये गाना रिपीट करो · रिपीट बंद करो · शफल करो · शफल बंद करो |
| About the song | कौन सा गाना है · ये गाना किसने गाया है · कितने गाने हैं |
| Volume | आवाज़ बढ़ाओ · आवाज़ कम करो · आवाज़ पचास पर करो · पूरी आवाज़ करो · आवाज़ बंद करो · आवाज़ चालू करो · आवाज़ कितनी है |
| To-do | दूध लिस्ट में जोड़ो · दूध लिस्ट से हटाओ · लिस्ट में क्या है · लिस्ट में कितनी चीज़ें हैं · लिस्ट साफ़ करो |
| Timer | पांच मिनट का टाइमर लगाओ · डेढ़ घंटे का टाइमर लगाओ · टाइमर में कितना समय बचा है · टाइमर बंद करो |
| Alarm | सुबह छह बजे का अलार्म लगाओ · सुबह साढ़े छह बजे जगा देना · सवा सात बजे का अलार्म · कौन से अलार्म लगे हैं · अलार्म हटाओ |
| Reminder | दस मिनट बाद याद दिलाना कि दूध उबल रहा है |
| Stopwatch | स्टॉपवॉच शुरू करो · स्टॉपवॉच कितनी हुई · स्टॉपवॉच बंद करो |
| Weather | मौसम कैसा है · कल का मौसम · कल बारिश होगी क्या · सूरज कब डूबेगा · हवा में नमी कितनी है |
| Time and date | कितने बजे हैं · आज कौन सा दिन है · कल कौन सा दिन है |
| Laptop | स्क्रीन बंद करो · स्क्रीन चालू करो · बैटरी कितनी है · वाईफ़ाई का पासवर्ड क्या है · इंटरनेट चल रहा है क्या · साउंडबार जोड़ो · साउंडबार हटाओ |
| Sums and fun | पच्चीस गुणा चार कितना होता है · सौ भाग पांच · दो सौ पचास जमा पचास · सिक्का उछालो · पासा फेंको · कोई नंबर बताओ · चुटकुला सुनाओ |
| Other | नमस्ते · धन्यवाद · फिर से बोलो · तुम क्या कर सकते हो |

Song files keep their English names. Hindi song names are converted to Latin letters to find them.

#### English

| | |
|---|---|
| Play | play music · play songs by Arijit Singh · play Tum Hi Ho · shuffle all songs · play something else |
| Control | next · skip · change the track · previous song · go back · pause · resume · stop · restart the song · play it again |
| Seek, repeat, shuffle | skip ahead thirty seconds · go back ten seconds · fast forward · rewind · repeat this song · turn off repeat · shuffle on · shuffle off |
| About the song | what song is this · who sings this · how many songs do I have |
| Volume | volume up · raise the volume · turn it up · volume down · lower the volume · set the volume to fifty · volume five (50%) · max volume · mute · unmute · what's the volume |
| To-do | add milk to my list · remind me to call the plumber · remove milk from my list · what's on my list · how many things are on my list · clear my list |
| Timer | set a timer for ten minutes · set a five minute timer · set a timer for an hour and a half · how much time is left · cancel the timer |
| Alarm | set an alarm for six thirty am · wake me up at seven in the morning · alarm for quarter to eight · what alarms do I have · cancel my alarms |
| Reminder | remind me in ten minutes to check the rice · remind me to call mom in half an hour |
| Stopwatch | start the stopwatch · how long on the stopwatch · stop the stopwatch |
| Weather | what's the weather · what's the weather tomorrow · will it rain tomorrow · when is sunset · what's the humidity · how windy is it |
| Time and date | what time is it · what's the date · what day is tomorrow |
| Laptop | turn off the screen · turn on the screen · what's the battery · what's the Wi-Fi password · is the internet working · connect the soundbar · disconnect the soundbar |
| Sums and fun | what is twenty five times four · one hundred divided by eight · ten percent of two hundred and fifty · flip a coin · roll a dice · pick a number between one and ten · tell me a joke |
| Other | hello · thank you · say that again · never mind · what can you do |

Good to know:

- An alarm rings once, at its time, then is removed. Without "am"/"pm" (or सुबह/शाम), it is set for the next time that hour comes round. Alarms are kept if the laptop restarts; timers, reminders and the stopwatch are not.
- A muted hub can't speak its replies, but it still hears "Hey Magic, unmute".
- "Disconnect the soundbar" stops the hub reconnecting it every minute, until you say "connect the soundbar".
- The Wi‑Fi password is spoken letter by letter and shown on the screen, for guests.

With no internet, the weather answer is the last forecast the hub got, and it says which day that was from.

### Gallery

The dashboard shows your photos as stacked cards: the front photo stays for a few seconds (the white bar shows how long), then slides away and the next one comes forward. It loops forever.

- **Which folder**: `GALLERY_DIR` in `config.py`, your Windows Pictures folder to start with. Folders inside it are included. It can be any folder inside your user folder, or on a USB hard disk such as `D:\Photos`.
- **How long each photo stays**: `GALLERY_SECONDS` in `config.py`, 10 to start with.
- **Order**: `GALLERY_ORDER = "name"` shows them A to Z, one after another. `"shuffle"` mixes them.

**Change it from your phone or Mac** without touching `config.py`: open the dashboard (http://hallhub.local:8000), tap **Auto-looping · 10s** above the photos, type the folder path (for example `D:\Photos\Goa trip`) and the seconds, then tap **Save**. The laptop screen switches within a few seconds. The **‹ ›** arrows go back and forward on the device you're using.

New photos copied into the folder show up within 5 minutes.

### Screen sleep

If nobody says "Hey Magic" for 10 minutes, the screen turns off and stays black, so anyone walking into the hall sees a laptop that looks switched off. The security camera keeps recording the whole time.

- Say **"Hey Magic"** and the screen comes back on.
- While music is playing, the screen stays on.
- Phones and Macs on the HallHub Wi‑Fi still see the dashboard normally.
- The laptop's power light stays on, and some webcams have a light that shows while recording.

Change the minutes with `SCREEN_OFF_MINUTES` in `config.py` (`0` keeps the screen on all the time).

### Security camera

- Clips are saved when motion is detected, in `C:\hall-hub\recordings`, and deleted after 30 days.
- Watch live at http://hallhub.local:8081, or open old clips from the **Camera recordings** share.
- Other programs, such as Zoom, can't use the webcam while the hub is running.

---

## Settings

Everything is in `C:\hall-hub\config.py`. After a change, save it and double-click **`C:\hall-hub\restart.bat`**. It tells you if there's a mistake in the file. **`stop.bat`** stops everything until the next sign-in.

| Setting | What it does |
|---|---|
| `REPLY_LANGUAGE = "english"` | Replies in English instead of Hindi |
| `HINDI_VOICE` | `hi_IN-priyamvada-medium.onnx` (default), `hi_IN-pratham-medium.onnx` or `hi_IN-rohan-medium.onnx` (male). Run setup again after changing it (needs internet) |
| `HOTSPOT_NAME` | The Wi‑Fi name. `""` turns the hotspot off |
| `MUSIC_DIR`, `GALLERY_DIR` | Other folders, e.g. `r"D:\Songs"`. Run setup again to share the new folder |
| `GALLERY_SECONDS`, `GALLERY_ORDER` | Seconds per photo and order (see [Gallery](#gallery)) |
| `SOUNDBAR_NAME` | The Bluetooth soundbar |
| `DASHBOARD_ON_NETWORK = False` | Dashboard only on the laptop, not on phones |
| `DASHBOARD_ON_SCREEN = False` | Doesn't open the dashboard on the laptop's screen |
| `WAKE_CONFIDENCE = 0.8` | Use this if it wakes up by mistake (0.65 to start with) |
| `SCREEN_OFF_MINUTES = 10` | Minutes with nobody using it before the screen turns off. `0` keeps it on |
| `SCREEN_ON_WHILE_MUSIC = False` | Lets the screen turn off even while music plays |
| `CAMERA_NUMBER`, `MOTION_PIXELS`, `KEEP_RECORDINGS_DAYS` | Which webcam, how much movement starts a clip, days kept |

To change the hotspot password, put a new one (8 characters or more) in `C:\hall-hub\data\hotspot-password.txt`, then run `restart.bat`.

## Updating

Run the four lines from [step 1](#1-run-the-installer) again, then restart. Your settings, passwords, to-do list, alarms, songs and recordings are kept. New settings, if there are any, are in `config-new.py`.

## Troubleshooting

To see what's happening, open PowerShell and run:

```powershell
Get-Content C:\hall-hub\data\hub.log -Encoding UTF8 -Tail 40 -Wait
```

There's also `camera.log`, `hotspot.log` and `run.log` in the same folder.

| Problem | Try |
|---|---|
| Setup stops with an error | Check the internet, then run it again. It carries on from where it was |
| "running scripts is disabled" | Use the full `powershell -ExecutionPolicy Bypass -File …` line from step 1 |
| Nothing starts after sign-in | Double-click `restart.bat`, then look at `run.log` |
| HallHub Wi‑Fi doesn't appear | See [the hotspot section](#if-the-hotspot-doesnt-start) |
| `hallhub.local` not found | Use `192.168.137.1` |
| Can't sign in to file sharing | User `hallfiles`, with the password from `data\passwords.txt` |
| "No microphone found" on the dashboard | **Settings → Privacy → Microphone**: turn on access, also for desktop apps. Check the mic in **Settings → System → Sound → Input** |
| Doesn't wake up | Say "Hey Magic" clearly as two words, closer to the laptop. The log shows `Wake check:` when it hears something close |
| It didn't understand a command | The log shows what it heard (`Heard:`) and what it did (`Command:`). Speak after the beep |
| Camera not working | Close other programs that use the webcam. **Settings → Privacy → Camera**: turn on access for desktop apps. Try `CAMERA_NUMBER = 1` |
| Soundbar doesn't connect | Check that `SOUNDBAR_NAME` matches the name in Bluetooth settings. Remove it there and pair it again |
| Screen turns black but still glows | Some laptops would go to sleep if the screen were switched off, so the hub dims it to 0 instead |

### If the hotspot doesn't start

Look at `C:\hall-hub\data\hotspot.log`. The hotspot is Windows' own **Mobile hotspot**, so check that it works by hand: **Settings → Network & Internet → Mobile hotspot**.

- Update the Wi‑Fi driver from the laptop maker's website, then restart.
- Some older Wi‑Fi cards can't make a hotspot. A USB Wi‑Fi adapter that supports "AP mode" or "Mobile hotspot" fixes it.
- Windows needs a network to share, even with no internet. Setup adds a pretend one, **Hall Hub loopback**. If it's missing from **Settings → Network & Internet → Change adapter options**, run setup again.
- Or skip the hotspot: set `HOTSPOT_NAME = ""` and connect the laptop and your phone to the same router. The router doesn't need internet.

## Removing it

Run `stop.bat`, then delete the **Hall Hub** shortcut (press **Windows + R**, type `shell:startup`) and the `C:\hall-hub` folder, which also holds the recordings. To stop the file sharing, run `Remove-LocalUser hallfiles` in PowerShell as administrator. Turn the password question back on in `netplwiz`.
