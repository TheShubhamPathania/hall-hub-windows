# Hall Hub for Windows 10

Turn an old Windows laptop into a hub that sits in the hall and runs by itself. **It doesn't need home internet.**

- **Voice assistant** (off unless you turn it on in **Hall Hub Settings**): say "Hey Magic", then ask in Hindi or English. Speech is understood on the laptop itself, so it works with no internet and costs nothing to use. It knows over 60 commands: music, volume, to-do list, timers, alarms, reminders, weather, sums and more.
- **Music and videos**: finds and plays songs and videos stored on the laptop, through a Bluetooth soundbar. It sorts them by itself by singer, mood, genre, years, listening time and skips. The song's picture shows on the dashboard, and videos can be watched there.
- **Security camera**: the webcam records motion clips and keeps them for 30 days.
- **Its own Wi‑Fi hotspot**: your MacBook or iPhone joins it to open the files, live camera, dashboard and terminal.
- **Dashboard on your phone or Mac**: open the laptop's address in a browser to pick songs and videos, play, pause, skip and change the volume, with clock and weather. The sound comes from the laptop. The laptop's own screen stays free and turns off by itself.

This is the Windows version of [hall-hub](https://github.com/TheShubhamPathania/hall-hub), which runs on Debian. Nothing is wiped: Windows stays as it is.

---

## What you need

- A laptop with **Windows 10, version 1809 or newer**, with a webcam, mic, Wi‑Fi and Bluetooth. Built for an Intel Pentium with 8 GB RAM.
- To check: press **Windows + R**, type `winver`, press Enter. **Settings → System → About → System type** says whether Windows is 64-bit or 32-bit.
- 32-bit Windows works too, with a few things less. See [32-bit Windows](#32-bit-windows).
- About 5 GB of free disk space. Internet isn't needed, not even for setup.
- An **administrator** account on the laptop.
- A Bluetooth soundbar (optional). Without one, the laptop speakers are used.

Only weather updates need internet. The last forecast stays on screen, marked with its date.

---

## Setup

### 1. Install

1. Download **[HallHubSetup.exe](https://github.com/TheShubhamPathania/hall-hub-windows/releases/latest/download/HallHubSetup.exe)** and double-click it. On 32-bit Windows, download **[HallHubSetup-32bit.exe](https://github.com/TheShubhamPathania/hall-hub-windows/releases/latest/download/HallHubSetup-32bit.exe)** instead. You can also download it on another computer and bring it on a USB stick.
2. Windows may say **"Windows protected your PC"**, because the installer isn't signed with a paid certificate. Click **More info → Run anyway**, then **Yes**.
3. Click **Next** and **Install**. It takes about 5 to 10 minutes.
4. It shows your **Wi‑Fi, camera and file sharing passwords**. Take a photo of them. You can see them again in **Hall Hub Settings**.
5. On the **Start by itself** page, click **Open sign-in settings**, click your name, untick **Users must enter a user name and password**, click **OK**, and type your Windows password twice (not the PIN). Without this, the hub waits at the password screen after a power cut. Anyone who opens the laptop can then use it.
6. Click **Finish** and let the laptop restart.

The hub, the camera and the HallHub Wi‑Fi start by themselves within a minute or two. Then join the **HallHub** Wi‑Fi on your phone or Mac and open **http://hallhub.local:8000** (or http://192.168.137.1:8000) for the dashboard.

The installer puts everything in `C:\hall-hub`. It keeps the laptop awake with the lid closed, names it `hallhub`, opens the hub to your own network in the firewall, and shares the Music, Pictures and recordings folders with a password.

### 2. Choose your settings

Open **Hall Hub Settings** on the laptop's desktop. Pick your city (needs internet) and anything else, then click **Save**. The **Hall Hub** icon on the desktop shows the dashboard on the laptop too, if you ever want it there (**Alt + F4** closes it).

The voice assistant and the dashboard on the laptop's own screen are off, so the laptop's processor is left for the camera and the music. Turn them on under **Voice assistant** and **Show the dashboard on the laptop after sign-in**.

### 3. Pair the soundbar (optional)

1. Put the soundbar in pairing mode. On the laptop: **Settings → Devices → Bluetooth & other devices → Add Bluetooth or other device → Bluetooth**, then pick it.
2. In **Hall Hub Settings**, pick it under **Bluetooth soundbar** and click **Save**.

If the soundbar drops, the hub reconnects to it every minute.

### 4. Add songs, videos and photos

Copy songs into the laptop's **Music** folder, videos into **Videos** and photos into **Pictures**. From a Mac: join the **HallHub** Wi‑Fi, then in Finder **Go → Connect to Server** (⌘K) → `smb://hallhub.local`. Sign in as `hallfiles` with the file sharing password.

Songs are found by their file names, so names like `Tum Hi Ho - Arijit Singh.mp3` work best. Folders inside are fine, and new files are found straight away. The same goes for videos.

The hub sorts new files by itself within a few minutes, see [Songs sort themselves](#songs-sort-themselves).

To keep them somewhere else, such as a USB disk, open **Hall Hub Settings**, click **Browse…** next to **Music folder** or **Videos folder**, pick the folder and click **Save**. Windows then asks for permission to share it with your phone and Mac: click **Yes**.

---

## Using it

### From your MacBook or iPhone (join the HallHub Wi‑Fi first)

| What | Address | Sign in |
|---|---|---|
| Songs, videos and photos | `smb://hallhub.local` → **Music**, **Videos** or **Pictures** | `hallfiles` + file sharing password |
| Camera recordings | `smb://hallhub.local` → **Camera recordings** (read-only) | same |
| Live camera | http://hallhub.local:8081 | `hall` + camera password |
| Dashboard | http://hallhub.local:8000 | none |
| Terminal (only if you ticked SSH in the installer) | `ssh yourname@hallhub.local` | your Windows user name + password (not the PIN) |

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

Only with **Voice assistant** turned on in **Hall Hub Settings**. The to-do list, timers and alarms are set by voice, so the dashboard shows them only then.

Everything is understood on the laptop: no internet, no account, no cost per question. Hindi and English are recognised side by side, so either works at any time. `REPLY_LANGUAGE` picks the language of the spoken replies. Each line below lists a few ways to say the same thing.

#### Hindi

| | |
|---|---|
| Play | गाना चलाओ · अरिजीत सिंह के गाने चलाओ · तुम ही हो चलाओ · सारे गाने मिलाकर चलाओ |
| Videos | वीडियो चलाओ · तुम ही हो का वीडियो चलाओ · अरिजीत सिंह के वीडियो चलाओ · अगला वीडियो |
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
| Videos | play videos · play Tum Hi Ho video · play videos by Arijit Singh · next video |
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

### In your own words (optional, English)

Turn on **Understand my own words (AI)** in **Hall Hub Settings**. When you say something that isn't on the list, such as "I'm bored of this song" or "my ears are hurting", a small AI model on the laptop works out which command you meant.

- It needs no internet. It uses about 1.5 GB of memory.
- Commands on the list are as quick as before. The others can take several seconds on an old laptop. The log shows how long (`AI:`).
- It only picks from a fixed list of safe commands. It can't clear your list, cancel alarms or say the Wi‑Fi password, and it doesn't answer general questions.

### Songs sort themselves

Copy songs and videos from your Mac into the folders as usual. Within a few minutes the hub sorts them, without moving or changing any file. Open **♪ Songs** on the dashboard (http://hallhub.local:8000/songs) to see the groups.

| Sorted by | Say | Where it comes from |
|---|---|---|
| Singer | play Karan Aujla songs | The song's tags, or a file name like `Softly - Karan Aujla.mp3`, or the folder |
| Mood | play romantic songs · sad · party · devotional · relaxing · workout | What you said, else tags and folder names, else words in the title, else the sound of the song |
| Genre, years | play Punjabi songs · play old songs | Tags and folder names |
| Listening time | play my favourite songs · play the song I heard less | What was really played, less for songs you skip |
| Skipped | play the songs I skip a lot | Going to the next song in the first half counts as a skip. "Play music" keeps songs you mostly skip for last |
| Newest | play new songs | When it was copied to the laptop |

- The mood from the sound is a guess. Party and slow songs are told apart well; romantic and sad ones often sound alike, so some are in both. To correct one, say **"mark this song as sad"** while it plays, or put songs in a folder named `Romantic`, `Sad` or `Party`.
- It listens to each new song once, one at a time. A big collection takes a few hours the first time.
- The mood models are from the [Music Technology Group, UPF](https://essentia.upf.edu/models.html), under CC BY-NC-SA 4.0: fine at home, not for something you sell. The language model is Qwen3 1.7B (Apache 2.0).

### Playing music from your phone or Mac

The bar at the bottom of the dashboard has **⏮ ▶ ⏭ ■** (previous, play or pause, next, stop) and the volume (**− 🔊 +**, where 🔊 mutes). **▶** with nothing on starts your music, the songs you've heard least first.

### Gallery

The dashboard shows songs as stacked cards, each with its picture. While music plays, the front card is the song you hear and the ones behind it come next.

- Click the front card to pause, and again to go on. Click a card behind it to jump to that song. **‹ ›** go to the previous and next song.
- With nothing playing, songs from your music folder go round, a new one every 10 seconds. Click one to play it.
- A song's picture comes from the song file, or from `cover.jpg` or `folder.jpg` in the same folder. A song without one gets a coloured card.

**♪ Songs** above the cards lists every song and video. Click one to play it; the rest of that list follows. You can search, or sort by mood, singer and so on. It works from a phone or Mac too, and the sound always comes from the laptop.

Photos aren't shown on the dashboard any more.

### Videos on the dashboard

A playing video shows its picture in the gallery like a song does. Click **▶ Watch video** above it to see the video there, and **✕ Close video** to go back to the cards.

- All the music commands work for videos too: pause, next, skip ahead, volume.
- "Play Tum Hi Ho" looks at songs first, then videos. Say "play Tum Hi Ho **video**" for the video.
- Most kinds play: MP4, MOV, MKV, WebM, AVI, WMV, MPG, 3GP and FLV. Ones that Edge can't show, such as old AVI files, are converted while they play, at fewer pictures per second.
- On a phone or Mac the dashboard shows the video too, without sound. The sound comes from the laptop.
- Videos with no sound at all are skipped.

### Screen sleep

If nobody uses the laptop (or says "Hey Magic") for 10 minutes, the screen turns off and stays black, so anyone walking into the hall sees a laptop that looks switched off. The security camera and the music keep going the whole time.

- Touch the keyboard, mouse or touchpad (or say **"Hey Magic"**) and the screen comes back on within 15 seconds.
- With the dashboard shown on the laptop, the screen stays on while music is playing. While a video is playing, it always does.
- Phones and Macs on the HallHub Wi‑Fi still see the dashboard normally.
- The laptop's power light stays on, and some webcams have a light that shows while recording.

Change the minutes in **Hall Hub Settings** (`0` keeps the screen on all the time).

### Security camera

- Clips are saved when motion is detected, in `C:\hall-hub\recordings`, and deleted after 30 days.
- Watch live at http://hallhub.local:8081, or open old clips from the **Camera recordings** share.
- Other programs, such as Zoom, can't use the webcam while the hub is running.

---

## Settings

Open **Hall Hub Settings** on the laptop's desktop. It has the music and videos folders, city, reply language and voice, "Hey Magic" sensitivity, soundbar, screen, hotspot name and password, and camera settings. It also shows the addresses and passwords for your phone and Mac. It only opens on the laptop itself.

To stop everything until the next sign-in: **Start → Hall Hub → Stop Hall Hub**.

A few rarer settings, such as a second webcam, are in `C:\hall-hub\config.py`. Open it with Notepad, change it, save it, then double-click `restart.bat` in the same folder.

## Updating

On the laptop, press **Alt + F4** to close the dashboard, then **Windows + R**. Paste this and press Enter:

```
powershell -NoExit -ExecutionPolicy Bypass -Command "[Net.ServicePointManager]::SecurityProtocol='Tls12'; irm https://raw.githubusercontent.com/TheShubhamPathania/hall-hub-windows/main/installer/update.ps1 | iex"
```

Click **Yes** when Windows asks. It picks the 64-bit or 32-bit version by itself. It downloads the newest version (about 1.6 GB, less for 32-bit, so it needs internet), checks it, installs it over the old one and opens the dashboard again. There's nothing else to do or change, and the same command works for every later update. If you already have the newest version, it says so and stops.

Your settings, passwords, to-do list, alarms, songs and recordings are kept.

No internet on the laptop? Download the new [HallHubSetup.exe](https://github.com/TheShubhamPathania/hall-hub-windows/releases/latest/download/HallHubSetup.exe) (or [HallHubSetup-32bit.exe](https://github.com/TheShubhamPathania/hall-hub-windows/releases/latest/download/HallHubSetup-32bit.exe)) on another computer, bring it on a USB stick and double-click it.

## 32-bit Windows

**[Step-by-step setup guide with screenshots (PDF)](docs/hall-hub-32bit-setup-guide.pdf)**: installing, first settings, using it from your phone or Mac, updating and troubleshooting.

Some of the programs Hall Hub is built on aren't made for 32-bit Windows, so **HallHubSetup-32bit.exe** works without them:

- **Voice**: it speaks with Windows' own voice instead of Piper's. The installer adds Windows' Hindi voice when the laptop has internet. Without it, replies are in English (it still understands Hindi). To add it later: **Settings → Time & Language → Speech → Add voices → Hindi**, then restart the laptop.
- **No "Understand my own words" (AI)**: the fixed voice commands all work.
- **Camera clips** are MPEG-4 video, up to 2 minutes each. QuickTime on a Mac and VLC play them; Safari may not. A clip cut off by a power cut doesn't play.
- **Videos on the dashboard** still play, with OpenCV instead of PyAV.
- A custom wake phrase model (`WAKE_MODEL`) isn't used. "Hey Magic" works as usual.

If your laptop's **System type** says *x64-based processor*, it can run 64-bit Windows, which has everything. Your Windows licence works for both.

## Troubleshooting

What the hub hears and does is written to `C:\hall-hub\data\hub.log`, which opens in Notepad. The same folder has `camera.log`, `hotspot.log`, `run.log` and `setup.log` (from the installer).

| Problem | Try |
|---|---|
| The installer reports a problem | Run it again. The details are in `setup.log` |
| Nothing starts after sign-in | Double-click **Hall Hub** on the desktop, then look at `run.log` |
| Settings page doesn't open | Double-click **Hall Hub** first and wait a minute |
| HallHub Wi‑Fi doesn't appear | See [the hotspot section](#if-the-hotspot-doesnt-start) |
| `hallhub.local` not found | Use `192.168.137.1` |
| Can't sign in to file sharing | User `hallfiles`, with the password shown in **Hall Hub Settings** |
| "Windows is blocking the microphone" on the dashboard | Open **Hall Hub Settings** on the desktop, click **Microphone permission…** and turn on every switch, also for desktop apps. The hub notices by itself |
| "No microphone found" or "The microphone is silent" | Check that it's plugged in, not muted, and chosen in **Settings → System → Sound → Input**. The bar next to **Microphone** in **Hall Hub Settings** moves when it hears you |
| Doesn't wake up | Say "Hey Magic" clearly as two words, closer to the laptop. The log shows `Wake check:` when it hears something close |
| It didn't understand a command | The log shows what it heard (`Heard:`) and what it did (`Command:`). Speak after the beep |
| Camera not working | Close other programs that use the webcam. **Settings → Privacy → Camera**: turn on access for desktop apps. Try `CAMERA_NUMBER = 1` |
| Soundbar doesn't connect | Pick it again in **Hall Hub Settings**. If that doesn't help, remove it in Bluetooth settings and pair it again |
| Screen turns black but still glows | Some laptops would go to sleep if the screen were switched off, so the hub dims it to 0 instead |

### If the hotspot doesn't start

Look at `C:\hall-hub\data\hotspot.log`. The hotspot is Windows' own **Mobile hotspot**, so check that it works by hand: **Settings → Network & Internet → Mobile hotspot**.

- Update the Wi‑Fi driver from the laptop maker's website, then restart.
- Some older Wi‑Fi cards can't make a hotspot. A USB Wi‑Fi adapter that supports "AP mode" or "Mobile hotspot" fixes it.
- Windows needs a network to share, even with no internet. The installer adds a pretend one, **Hall Hub loopback**. If it's missing from **Settings → Network & Internet → Change adapter options**, run the installer again.
- Or skip the hotspot: empty its name in **Hall Hub Settings** and connect the laptop and your phone to the same router. The router doesn't need internet.

## Removing it

**Settings → Apps → Hall Hub → Uninstall**. It undoes the sharing, hotspot and sleep changes, and asks whether to delete the recordings too. Your songs and photos stay. Turn the password question back on with **Windows + R**, `netplwiz`. The laptop keeps the name `hallhub`.

## Building the installer

GitHub builds and tests both installers on every push; the 32-bit one is tested on 64-bit Windows, as GitHub has no 32-bit machines. Pushing a tag such as `v1.0.1` publishes them as a release. By hand, on Windows with Inno Setup 6: run `installer\build.ps1`, then compile `installer\hallhub.iss`. For 32-bit: `installer\build.ps1 -Bits 32`, then `iscc /DBits32 installer\hallhub.iss`.
