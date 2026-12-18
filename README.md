# Daily Trading Wallpaper

Draws a brand-new trading wallpaper every day and sets it as your desktop background.
It works on Windows, macOS and Linux and needs no internet connection or API keys.

**What changes each day:**
- **Style** (7, in rotation):
  - neon candlestick chart with EMAs, volume and buy/sell signals
  - Fibonacci retracement with the golden pocket
  - order-book depth chart with bid and ask ladders
  - multi-timeframe heatmap (M5 to W1) for gold, NQ and BTC
  - "live tape" digital rain with ticker-tape bands
  - oversized candlestick art
  - session clock for Asia, London, New York and NQ cash hours (BTC trades 24/7)
- **Mood:** dark, vivid or light.
- **Colours:** a new palette every day.
- **Instrument and timeframe:** XAUUSD (gold), NQ or BTCUSD only, on a different timeframe each day.
- **Quote:** 46 trading quotes in rotation, from Seykota, Paul Tudor Jones, Livermore, Buffett,
  Mark Douglas, Elder, Soros, Templeton and well-known trader rules.

Charts and prices are drawn for decoration. They are not live market data.

## Setup (one time)

```bash
pip install pillow
python daily_wallpaper.py --install
```

This sets today's wallpaper and schedules a new one every day just after midnight. If your
computer was off at midnight, it catches up when you next start it or log in.
- **Windows:** Task Scheduler, plus the Startup folder.
- **macOS:** a launchd agent. The first time, allow "System Events" when macOS asks.
- **Linux:** a systemd user timer, or cron if systemd isn't available. Supported desktops: GNOME,
  KDE, XFCE, Cinnamon, MATE and Sway, with feh, nitrogen or swww as fallbacks.

## Other commands

| Command | What it does |
|---|---|
| `python daily_wallpaper.py` | Makes and sets today's wallpaper |
| `--random` | Makes a new random wallpaper right now |
| `--style candles` | Uses one style: candles, fibonacci, depth, heatmap, tape, bigcandles or sessions |
| `--mood dark` | Uses one mood: dark, light or vivid |
| `--preview 7` | Renders the next 7 days into a `preview` folder without setting them |
| `--size 3840x2160` | Sets the size (by default it uses your screen size) |
| `--uninstall` | Removes the daily schedule |

To add your own quotes, edit the `QUOTES` list at the top of `daily_wallpaper.py`.

## iPhone (lock and home screen)

A GitHub job in this repository draws a new phone wallpaper each day, at midnight New York time.
It publishes the image here:

**https://raw.githubusercontent.com/porusbesania86-hash/trading-wallpaper/wallpapers/today.jpg**

The phone version uses tall layouts (1290×2796) with the lock-screen clock area kept clear. It uses
only the dark and vivid moods, because the white iOS clock is hard to read on light backgrounds.

To change the timezone, edit `WALLPAPER_TZ` in `.github/workflows/phone-wallpaper.yml`.

### Make the iPhone change it every morning (one time)
1. Open the **Shortcuts** app and tap **Automation** at the bottom.
2. Tap **+** (or **New Automation**), then **Time of Day**. Choose **5:00 AM**, **Daily** and **Run Immediately**, then tap **Next**.
3. Tap **New Blank Automation**, then **Add Action**. Search for **Get Contents of URL**, tap it, then tap
   the blue URL and paste the link above.
4. Tap the search bar at the bottom, search for **Set Wallpaper Photo** (called **Set Wallpaper** on older iOS) and tap it.
   Make sure it says **Lock Screen and Home Screen**, tap the small arrow, and turn off **Show Preview** and **Crop to Subject**.
5. Tap **Done**.

To test it now, open the automation and tap ▶︎ to run it. Your current wallpaper needs to be a normal
photo wallpaper, not Astronomy, Weather or Emoji.

You can also run it locally: `python daily_wallpaper.py --phone --preview 7` renders a week of phone wallpapers.
