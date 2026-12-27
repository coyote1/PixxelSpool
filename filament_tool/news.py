"""Messages that open after the start: what a release brings, notes about a printer model, questions to everyone.

All of them are in NEWS below, each with its conditions. The server picks the one that is due (pick), the window is
drawn by newsWindow in static/js/news.js. At most one opens per start; while the setup assistant, the tour or another window is
open, it waits. Texts are English and translated in locales/*.json like all others.

    python3 tools/news.py           # checks the list: dates, icons, places, translations, and names what has run out

An entry:
    id          unique and never used again: it is how PixxelSpool remembers that the message was seen
                (seen: closed with its button. Who leaves through a tile gets it again at the next start)
    version     the version that brings the message. It also decides who is "new" and who has updated
    release     True: what's new in this version, in place of the plain changelog. Comes once on every device that has
                used an older version; of several releases that were skipped only the newest comes
    support     True: under the tiles the line about a spool of filament or a star, in place of the hint about early versions.
                Only for the bigger releases
    film        the name of a film in static/news: its title picture opens before the message, once on every device, and a tap plays it. Later
                a button in the message plays it again. Four files: <name>-16x9 and <name>-9x16, each .mp4 (up to 8 MB) and .webp
    title, text the headline and one or two sentences
    tiles       [{"icon", "title", "tag", "text", "more", "go", "demo", "site", "size", "needs", "below", "pic", "maker", "need", "idea"}], icon: a name from ICONS in js/icons.js,
                pic: another moving picture than the one named like the icon, maker: the number of a model on MakerWorld (adds a link to it),
                more: two or three cards [headline, sentence] (older ones: only sentences), shown in the window when the
                tile is tapped, with a button to `go` (left out where there is nothing to open; "live3d": the running print
                in 3D, only while there is one); demo: a button "Preview", which opens an example that works without any
                device: the name under which its file adds itself to NEWS_DEMOS (js/demo<name>.js, "tap": js/spooldemo.js);
                need: what it takes, small beside the buttons; idea: whose idea it was, small at the end
                (and a moving picture, NEWS_PICS in js/news.js, by the icon), site: "scale" adds a link to the build page,
                tag: a small label next to the title ("Beta"),
                size: "hero" | "big" | "tall" | "": those with a size get a tile with their moving picture, up to nine of them,
                hero first. The first one goes across the window, two large ones follow, then pairs. All others stand
                in the list below, in the order they have here, with a small picture (NEWS_MINI in js/news.js), below: "1.3.1-alpha.1":
                only for those who come from a version before this one, because the others know it already
    scene       "year": a greeting with this animated picture on top (yearScene in js/news.js): fireworks write the year after
                `year`, and below stand the numbers so far (nobody has used PixxelSpool for a whole year yet) when anything
                was printed. `lines` are its further paragraphs. It comes on its own before everything else, what's new
                follows right after it (if there is nothing new to show, for example on a new installation, its button says
                "Let's go"). Two greetings never follow each other: the second one waits for the next start
    ask         the name of a setting that the message tells about: the first button (its label is `yes`) makes it true, the second one (`no`) false.
                Closed with Esc it comes again at the next start
    adv         True: the window about the advanced control (advPitch in js/advanced.js): what it adds, what stays, and the way to the guide.
                Comes once, whatever closes it
    button      {"label", "go"} or {"label", "mail": subject}; go: the id of a section in Options, or "view:stats"

Conditions, all optional, all have to be met:
    who         "update": only installations that were set up before this version
                "new": only installations set up with this version or a later one
    came_from   ["1.0.0", "1.2.0"]: the version before the last update, from the first one up to below the second one
    start, end  "2027-01-15": first and last day
    hosts       ["haapp", "docker", "pi", "windows", "mac"]: where PixxelSpool runs (host.KIND)
    models      ["H3C"]: one of these printers is set up
    needs       ["orders", "!ha"]: what is in use, with ! what is not (the names are in FACTS)
    once        "device": once on every device. Without it: once for the installation, on whichever device is first

To look at a message without meeting its conditions: open PixxelSpool with ?news=<id>. That does not count as seen.
"""
from __future__ import annotations

from datetime import date
from typing import Optional

FACTS = ("printer", "ha", "orders", "reader", "control", "counting")     # api/system.py fills them in

NEWS = [
    {"id": "year-2026", "version": "1.4.0-beta.1", "start": "2026-12-31", "end": "2027-01-04", "scene": "year", "year": 2026,
     "title": "Here's to a great 2027!",
     "text": "2026 is printed. Thank you for being part of PixxelSpool!",
     "lines": ["Have fun printing in the new year!"],
     "button": {"label": "Let's go"}},
    # everybody who has a printer and never turned on the advanced control. Who sets up PixxelSpool now reads it in the assistant
    {"id": "advanced-control", "version": "1.5.0-beta.1", "who": "update", "needs": ["printer", "!control"], "adv": True,
     "title": "Your printer, without detours",
     "text": "With advanced control PixxelSpool can do almost everything you know from Bambu Handy. And quite a bit more."},
    # everybody who set up PixxelSpool before this version: until then the assistant said that there are no statistics at all
    {"id": "count-installs", "version": "1.5.0-beta.1", "who": "update", "needs": ["!counting"], "ask": "count_installs", "yes": "Yes, count me in", "no": "No, thanks",
     "title": "May I count you in?",
     "text": "I'd like to know how many people use PixxelSpool. For that it downloads a tiny file from GitHub once per version. Nothing from your storage is sent.",
     "lines": ["You can change this at any time under Options › About › Privacy."]},
    {"id": "1.5.0-beta.1", "version": "1.5.0-beta.1", "release": True,
     "text": "Watch, plan, save.", "support": True, "film": "a-simple-thing",
     "tiles": [
         {"icon": "layout", "title": "A new design", "size": "hero",
          "text": "Easier to use, and the same on every device.",
          "more": [["On the computer", "All printers are in a narrow strip on the left. One click unfolds it."],
                   ["On the phone", "Printers and reader are in one bar above the menu. A tap opens the card. Swipe down to close it, sideways for the next one."],
                   ["Weighing without a window", "Hang a spool on the PixxelScale, and its card opens and shows the weight live."],
                   ["Faster on the go", "When you open PixxelSpool for the first time, it only loads about a third as much data."]]},
         {"icon": "layers", "pic": "live3d", "title": "Live in 3D", "size": "big", "demo": "live3d", "go": "live3d", "needs": ["printer"],
          "text": "See exactly where your print is right now.",
          "more": [["When the camera is no help", "It looks from the wrong side, or it is dark in the printer? In 3D you still see exactly what is being printed."],
                   ["From every side", "Turn the model and zoom in as close as you like."],
                   ["In your colors", "The model has the colors the printer is printing with right now."],
                   ["While a print is running", "Then you find “Live in 3D” in the card of the printer. For this PixxelSpool needs the file of the print."]]},
         {"icon": "calendar", "pic": "plan", "title": "Prints at a set time", "size": "big", "demo": "plan", "go": "view:print", "needs": ["control"],
          "text": "Plan it in the evening, done in the morning.",
          "more": [["Choose a time", "In the queue you set when the print starts."],
                   ["Dry it first, if you like", "You choose for how many hours. The AMS dries beforehand, and after that the print starts at the time you set."],
                   ["Is everything there?", "PixxelSpool asks whether the plate is empty and checks ahead whether filament, color and nozzle are right. If something is missing, you hear about it before the print starts."],
                   ["Drying in general", "“Gentle” is less hot, but longer. And if it was long and warm enough, it counts for every spool in the AMS."]],
          "need": "Drying needs an AMS that can dry."},
         {"icon": "play", "pic": "quick", "title": "Printing sooner", "size": "big", "demo": "quick", "go": "view:print", "needs": ["control"],
          "text": "Fewer steps to the start.",
          "more": [["Spools without a Bambu tag", "In the start window you say right away which spool is in the slot."],
                   ["Several plates", "When you add a file, you choose the plates by their picture. Each one becomes its own entry in the queue."],
                   ["The upload in view", "The file is in the queue at once and shows how far it is."]]},
         {"icon": "bell", "pic": "reply", "title": "Answer right in the message", "size": "big", "demo": "push", "go": "pushtool", "needs": ["printer"],
          "text": "Hold the message, tap an answer, done.",
          "more": [["Is the build plate empty?", "PixxelSpool asks before a planned print. You see the camera picture and tap “It is empty”."],
                   ["Back in its slot", "You took a spool out of the AMS and put it back? One tap is enough, also for several at once."],
                   ["Confirm it on your wrist", "On the Apple Watch the same buttons are below the message."]],
          "need": "You need Home Assistant with its app on your phone. The message about the spool is switched off at first."},
         {"icon": "printer", "pic": "answer", "title": "Does your printer need you?", "size": "big", "needs": ["control"],
          "text": "It stops and asks, and you answer with a tap in PixxelSpool.",
          "more": [["Why it is waiting", "The filament has run out, for example, or something is wrong with the build plate. Until now you had to walk to the printer or open Bambu Handy."],
                   ["How you answer", "The buttons that fit are right there with the message, for example continue, try again or cancel. You find it in the printer card and in the bell."],
                   ["Also new in the printer card", "You load and unload the external spool here and switch the automatic spool change of the AMS on and off. On printers with one nozzle you also create your own K values."]]},
         {"icon": "nfc", "pic": "pair", "title": "Pairing like magic", "size": "big", "demo": "pair", "go": "findopts",
          "text": "Switch on a new device, tap once, done.",
          "more": [["PixxelSpool finds it", "As soon as a new reader, a PixxelScale neo or a pixel clock is in your Wi-Fi, a card appears."],
                   ["One tap is enough", "Tap “Connect”. PixxelSpool does the rest."],
                   ["No time right now?", "Close the card. You find the device under Options › Devices and connections."]]},
         {"icon": "nfc", "pic": "tap", "title": "Tap your phone, open the spool", "size": "big", "demo": "tap", "needs": ["reader"],
          "text": "Your NFC stickers now work with your phone too.",
          "more": [["Hold your phone to it", "The page of this spool opens. You see what is left and say right away where you put it: a slot of the AMS or the external spool. That also helps when the printer does not recognize the spool itself."],
                   ["Already have stickers?", "Place the spool on the reader once. It writes the link for your phone onto the sticker."],
                   ["And Bambu spools?", "Their own tag is write-protected. Just stick an NFC sticker on as well: open the spool and tap “NFC sticker”."],
                   ["Spool empty? The sticker stays on", "Mark the spool as empty, put a refill on it and scan the sticker. PixxelSpool asks briefly and adds the refill as a new spool, with the color already chosen."]],
          "need": "You need NTAG stickers and a reader from 0.5.7 or a PixxelScale neo from 0.9.4."},
         {"icon": "sound", "pic": "sounds", "title": "New sounds", "size": "big",
          "text": "Clear, warm and made for PixxelSpool.",
          "more": [["Known without looking", "Reading, weighing, storing, print finished: each one has its own little melody."],
                   ["One consistent sound", "The same instrument, the same key, the same room."]]},
         {"icon": "pixelclock", "pic": "clockback", "title": "The clock helps you tidy up",
          "text": "It shows which spool goes where.",
          "more": [["Color first", "The whole clock lights up in the color of the spool, with its name."],
                   ["Then the slot", "You see its slot and where that is in your storage."],
                   ["Several spools out?", "They take turns. Once one is back, it disappears from the clock."]],
          "need": "For the pixel clock with AWTRIX NG."},
         {"icon": "bolt", "pic": "power", "title": "Electricity costs", "go": "view:statsview",
          "text": "For every print and every drying.",
          "more": [["Month by month", "The statistics show you kWh and costs."],
                   ["An AMS with its own power supply", "If it has a measuring plug of its own, you also see what drying costs."]],
          "need": "For this you need a plug with a meter in Home Assistant."},
         {"icon": "spool", "pic": "rest", "title": "Use up leftovers", "go": "parts",
          "text": "Even the last meters become something.",
          "more": [["Prints that still fit", "PixxelSpool looks in your archive for what the rest is enough for."],
                   ["Designed by PixxelSpool", "Seven small helpers of our own: color swatch with holder, clips and more. And more designs will follow."],
                   ["And one day?", "Maybe PixxelSpool will slice small parts by itself. For now that is only an idea."]]},
         {"icon": "pixxelscale", "pic": "learn", "title": "The scale learns",
          "text": "What is left on the spool gets more and more exact.",
          "more": [["Real consumption", "PixxelSpool compares what the print file says with the weight on the scale."],
                   ["Time to calibrate?", "If the scale is off, PixxelSpool suggests a correction. You decide."]],
          "need": "For the PixxelScale."},
         {"icon": "bell", "pic": "cool", "title": "When the bed is cool", "go": "pushkinds", "needs": ["printer"], "idea": "mohoel",
          "text": "A push tells you when you can take off the print.",
          "more": [["Not too early", "It only comes when the part lets go easily."],
                   ["With a forecast", "After a few prints, “Print finished” already says how long it will take."]],
          "need": "Switch it on under “What you get as a push notification”."},
         {"icon": "home", "pic": "hacam", "title": "Camera in Home Assistant", "go": "haouttool", "needs": ["printer"], "idea": "mohoel",
          "text": "Live on your dashboard, next to the running print.",
          "more": [["Camera and print picture", "Both are entities now, for your cards, icons and messages."],
                   ["Right on the card", "The button with the camera on the PixxelSpool card opens the live picture. A tap makes it large."]],
          "need": "You need version 0.6.0 of the integration."},
         {"icon": "tag", "pic": "stars", "title": "Stars and tags", "go": "view:prints",
          "text": "Your best prints, found again at once.",
          "more": [["Mark them", "Give a print a star or tags of your own."],
                   ["Find them", "Filter and search all your prints by them."],
                   ["Designer and license", "You see who made the model and what you may do with it."]]},
         {"icon": "download", "pic": "firmware", "title": "Printer firmware", "go": "bambutool", "needs": ["printer"],
          "text": "You will not miss an update any more.",
          "more": [["What is installed", "Options › Devices and connections shows the version of each printer."],
                   ["What is new", "When there is a newer one, PixxelSpool tells you."]],
          "need": "You install it on the printer or in Bambu Studio."},
     ]},
    {"id": "1.4.1-beta.1", "version": "1.4.1-beta.1", "release": True,
     "text": "More control over your printer, and a clock that joins in:", "support": True,
     "tiles": [
         {"icon": "pixelclock", "title": "Pixel clock", "size": "hero", "go": "readertool",
          "text": "Your clock with AWTRIX NG shows spools, weights and prints.",
          "more": ["Scan a spool, and the clock shows its slot. On the PixxelScale it shows the weight.",
                   "Print progress and the climate of the room run between its own apps.",
                   "For the TC001 and the TC002. AWTRIX NG is a project of its own by Blueforcer."]},
         {"icon": "layers", "title": "Skip objects", "size": "big", "go": "view:printerview", "needs": ["control"],
          "text": "One part failed? The rest goes on printing.",
          "more": ["Tap the objects on the picture of the build plate or choose them in the list.",
                   "The print needs at least two objects."]},
         {"icon": "sliders", "pic": "options", "title": "Print options", "go": "view:control", "needs": ["control"],
          "text": "AI detections, sounds and calibration.",
          "more": ["You find them in the window “Control” on the printer card.",
                   "You choose how sensitive the detections are.",
                   "PixxelSpool shows what your printer offers."]},
         {"icon": "drop", "pic": "flow", "title": "Flow dynamics", "go": "view:printerview", "needs": ["control"],
          "text": "Choose the K value for each AMS slot.",
          "more": ["Tap an AMS slot and choose one of the printer's profiles.",
                   "The spool remembers its profile and gets it back in the AMS.",
                   "For printers with one nozzle."]},
         {"icon": "pixxelscale", "title": "The scale asks", "size": "big", "go": "readertool", "maker": 3860877,
          "text": "A window after weighing, with “Undo”.",
          "more": ["You see at once what is left and how much was used.",
                   "If a spool is clearly heavier than in your stock, PixxelSpool asks first.",
                   "The final version of the PixxelScale neo is on MakerWorld."]},
         {"icon": "film", "title": "Print recordings", "go": "view:recordings", "needs": ["printer"],
          "text": "The whole print on video, not only a short timelapse.",
          "more": ["The camera of the X1 and H2 series films along, onto the SD card or USB stick in the printer.",
                   "Did a print fail? Open it under Jobs › Prints and watch what went wrong.",
                   "Switch it on in the window “Control”: “Print recording”."]},
         {"icon": "bell", "pic": "push", "title": "Push with a picture", "go": "pushtool", "needs": ["ha"],
          "text": "See at once why the print is paused.",
          "more": ["Messages about a print through Home Assistant show the camera picture.",
                   "A tap opens what the message is about."]},
         {"icon": "home", "pic": "sensor", "title": "One sensor for each spool", "go": "haouttool",
          "text": "What is left, right in Home Assistant.",
          "more": ["Switch it on under Options › Devices and connections › Home Assistant › In Home Assistant › Entities.",
                   "It needs version 0.6.0 of the integration."]},
         {"icon": "search", "pic": "models", "title": "Find models", "go": "view:print",
          "text": "MakerWorld and Printables, one tap away.",
          "more": ["The menu on the page Jobs opens the sites in a new window.",
                   "It also explains how a model gets to PixxelSpool."]},
         {"icon": "video", "pic": "films", "title": "New films", "go": "layouttool",
          "text": "Shorter, and with the real PixxelSpool.",
          "more": ["The film about the storage opens with the question mark.",
                   "The other one is in the setup assistant.",
                   "Switch to the dark look and watch the window."]},
     ]},
    {"id": "1.4.0-beta.1", "version": "1.4.0-beta.1", "release": True,
     "text": "Our biggest update so far. The highlights at a glance:",
     "tiles": [
         {"icon": "pixxelscale", "title": "PixxelScale neo", "size": "hero", "go": "readertool", "site": "scale",
          "text": "Hang your spool on it, and PixxelSpool knows how much is left.",
          "more": ["Our own scale to build yourself: it recognizes your spool and weighs it.",
                   "No more guessing: you see what is left live on the printer card.",
                   "As a table stand or for the wall. The holder for the H2 series is still to come, more Bambu Lab printers follow bit by bit."]},
         {"icon": "film", "title": "Watch timelapses", "size": "big", "go": "view:timelapses", "needs": ["printer"],
          "text": "The videos of your printers play right in PixxelSpool.",
          "more": ["All videos from the SD cards and USB sticks, with the name and date of the print.",
                   "With speed, full screen and zoom. In the card of a print, its video is one click away.",
                   "Download or delete videos. Deleting removes them from the printer, too."]},
         {"icon": "lock", "title": "More secure",
          "text": "Gaps in sign-in, files and backups are closed.",
          "more": ["Crafted print files, invoices and backups can no longer bring the app down.",
                   "The brute-force protection of the sign-in can no longer be bypassed.",
                   "Signing out also ends connections that are still open."]},
         {"icon": "eye", "title": "Picture-in-picture", "go": "view:printerview", "needs": ["printer"],
          "text": "The camera stays in front on every page.",
          "more": ["Start it with the PiP button in the camera picture (computer and tablet).",
                   "Position and size are up to you, saved per device.",
                   "The large view zooms with the mouse wheel or a pinch."]},
         {"icon": "file", "title": "PixxelSpool reads your invoices", "size": "tall", "go": "ordertool",
          "text": "Add the PDF from Bambu Lab: shipping, credits and the real price end up on every spool.",
          "more": ["All on the new page Shopping: orders, parcels, shopping list, suppliers and spare parts.",
                   "Shipping, credits and gifts are shared out over the spools.",
                   "Export all receipts of a year as a ZIP with a table."]},
         {"icon": "home", "title": "PixxelSpool in Home Assistant", "size": "big", "go": "haouttool",
          "text": "New cards for your dashboard: printers, AMS, your storage as a shelf of colors and more.",
          "more": ["Install the integration from the Marketplace and pair it once with a code.",
                   "Small cards such as Next print, Find a spool and Nearly empty fit anywhere.",
                   "Printers, spools and the print queue are entities too, for your automations."]},
         {"icon": "bolt", "pic": "power", "title": "Electricity per print", "go": "hatool",
          "text": "With a measuring plug in Home Assistant.",
          "more": ["Choose the energy entity of your printer and enter your price per kWh.",
                   "Every print then shows what it used and what that cost.",
                   "The statistics add it up per month and project."]},
         {"icon": "list", "title": "Jobs", "go": "view:print",
          "text": "Queue, history and files in one place.",
          "more": ["Collect print files and start them one after the other.",
                   "Every print shows its picture in the color it was really printed in.",
                   "The start window tells you when the filament is getting short, and where a spare spool is."]},
         {"icon": "drop", "title": "Colors and storage", "go": "view:catalog",
          "text": "Tidied up, easier to read on the phone.",
          "more": ["Colors by line or by hue, with what you still have and a + for the shopping list.",
                   "The storage as a list: sort by tapping the column, search right in the list.",
                   "Create your own color gradients with up to 8 colors, or take the ready-made “Rainbow”."]},
         {"icon": "spool", "title": "Spool empty?", "go": "warntool",
          "text": "Noticed and checked out with one tap.",
          "more": ["When a spool runs out during a print, PixxelSpool splits the print between the old and the new one.",
                   "After a cancelled print it asks whether you want to weigh what is left.",
                   "Messages of your printers that you do not need can be switched off one by one."]},
     ]},
    # printer models just out and not tried with PixxelSpool yet (by the last day they should work)
    *({"id": f"model-{m}", "version": "1.3.0-beta.1", "models": [m], "end": "2027-06-12", "title": f"New printer: {m}",
       "text": "This is a new model with new functions and has not been tested with PixxelSpool yet. Most things should work, but something may not yet. If you notice anything, write us an email: we will get back to you and improve it together.",
       "button": {"label": "Write an email", "mail": f"PixxelSpool – {m}"}} for m in ("H3C", "P3C")),
]
# 1.4.0-beta.1 was only offered to those who take pre-releases: the others get its highlights with 1.4.1-beta.1
_beta = {t["icon"]: t for t in next(n for n in NEWS if n["id"] == "1.4.0-beta.1")["tiles"]}
next(n for n in NEWS if n["id"] == "1.4.1-beta.1")["tiles"] += [{**_beta[i], "size": size, "below": "1.4.0-beta.1"}
                                                         for i, size in (("pixxelscale", "big"), ("file", "big"), ("home", "big"), ("bolt", ""), ("list", ""))]
# ... and who has not seen those gets the biggest ones of both with 1.5.0-beta.1.
_old = {t["title"]: t for t in next(n for n in NEWS if n["id"] == "1.4.1-beta.1")["tiles"]}
_new = next(n for n in NEWS if n["id"] == "1.5.0-beta.1")["tiles"]
_new += [{"below": "1.4.1-beta.1", **_old[title], **change}
         for title, change in (("Skip objects", {"size": "big", "go": None}), ("Print options", {}), ("Print recordings", {}),
                               ("PixxelScale neo", {"size": "big"}), ("PixxelSpool in Home Assistant", {"size": "big"}), ("PixxelSpool reads your invoices", {"size": "big"}))]
# the pixel clock right before what is new about it, so always in the list
_new.insert([t["title"] for t in _new].index("The clock helps you tidy up"), {"below": "1.4.1-beta.1", **_old["Pixel clock"], "size": "", "demo": "clock"})


# versions that open no window after the update, for those who had at least the version behind them (small fixes)
QUIET = {"1.4.1-beta.2": "1.4.1-beta.1", "1.4.1-beta.3": "1.4.1-beta.1"}


def quiet(version: str, since: str, ver) -> bool:
    low, had = ver(QUIET.get(version, "")), ver(since)
    return bool(low and had and had >= low)


def _day(s) -> Optional[date]:
    try:
        return date.fromisoformat(str(s))
    except ValueError:
        return None


def applies(n: dict, c: dict, ver) -> bool:
    """Is this message due? c: the facts of this installation and of the device that asks (see pick)."""
    v = ver(n["version"])
    if not c["setup_done"] or v > ver(c["version"]):
        return False
    if (n.get("start") and c["today"] < _day(n["start"])) or (n.get("end") and c["today"] > _day(n["end"])):
        return False
    if n.get("release"):
        since = ver(c["since"])
        if not since or since >= v:         # a device that is new here has nothing to catch up on
            return False
    elif n["id"] in (c["device_seen"] if n.get("once") == "device" else c["seen"]):
        return False
    first = ver(c["first_version"])         # empty for installations from before this was remembered: those have updated
    is_new = bool(first and first >= v)
    if (n.get("who") == "update" and is_new) or (n.get("who") == "new" and not is_new):
        return False
    if n.get("came_from"):
        low, below = n["came_from"]
        prev = ver(c["prev_version"])
        if not prev or not ver(low) <= prev < ver(below):
            return False
    if n.get("hosts") and c["host"] not in n["hosts"]:
        return False
    if n.get("models") and not set(n["models"]) & set(c["models"]):
        return False
    return _needs(n, c)


def _needs(n: dict, c: dict) -> bool:
    return all((f[1:] not in c["facts"]) if f.startswith("!") else (f in c["facts"]) for f in n.get("needs") or [])


def pick(c: dict, ver, notes: str = "", items: Optional[list] = None) -> Optional[dict]:
    """The one message that is due now, or None. After an update what's new comes first (as tiles, or the plain
    changelog `notes` when the version has no entry here), only a greeting (scene) is shown before it; everything else waits for the next start, in the order of
    the list. c: version, since (what the device saw last), first_version, prev_version, setup_done, today, seen,
    device_seen, host, models, facts."""
    due = [n for n in (NEWS if items is None else items) if applies(n, c, ver)]
    hello = None if c.get("greeted") else next((n for n in due if n.get("scene")), None)
    if hello:
        return hello
    due = [n for n in due if not n.get("scene")]
    rel = [n for n in due if n.get("release")]
    if rel:
        return max(rel, key=lambda n: ver(n["version"]))
    return None if notes else next(iter(due), None)


def find(nid: str, version: str, ver) -> Optional[dict]:
    """A message by its id, whatever its conditions say; "latest": the newest release note up to the running version."""
    if nid == "latest":
        rel = [n for n in NEWS if n.get("release") and ver(n["version"]) <= ver(version)]
        return max(rel, key=lambda n: ver(n["version"])) if rel else None
    return next((n for n in NEWS if n["id"] == nid), None)


def shown(n: dict, c: dict, ver) -> dict:
    """What the browser needs of it: without the conditions, and without tiles that do not fit this installation."""
    out = {k: n[k] for k in ("id", "version", "release", "support", "film", "title", "text", "lines", "scene", "button", "once", "ask", "yes", "no", "adv") if n.get(k)}
    since = ver(c["since"])         # none when the message is opened by hand: then with all tiles
    out["tiles"] = [{k: t[k] for k in ("icon", "pic", "title", "tag", "text", "more", "need", "idea", "go", "demo", "site", "maker", "size") if t.get(k)} for t in n.get("tiles") or []
                    if _needs(t, c) and not (t.get("below") and since and since >= ver(t["below"]))]
    return out
