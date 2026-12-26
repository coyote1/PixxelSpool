// The page of a wireless reader or a PixxelScale. It is part of the firmware (web_server: js_include) and loads nothing
// from the internet. Values come from the device's event stream (/events), changes go to /<kind>/<name>/<action>.
const T = {   // en: [de, es, fr, nl]
  "NFC reader": ["NFC-Leser", "Lector NFC", "Lecteur NFC", "NFC-lezer"],
  "Connected to PixxelSpool": ["Mit PixxelSpool verbunden", "Conectado a PixxelSpool", "Connecté à PixxelSpool", "Verbonden met PixxelSpool"],
  "Everything is ready.": ["Alles bereit.", "Todo listo.", "Tout est prêt.", "Alles is klaar."],
  "PixxelSpool does not answer": ["PixxelSpool antwortet nicht", "PixxelSpool no responde", "PixxelSpool ne répond pas", "PixxelSpool antwoordt niet"],
  "Is it running, and is the address still right? The device keeps trying.": ["Läuft es, und stimmt die Adresse noch? Das Gerät versucht es weiter.", "¿Está en marcha y la dirección sigue siendo correcta? El dispositivo lo sigue intentando.", "Est-il allumé, et l'adresse est-elle toujours bonne ? L'appareil continue d'essayer.", "Draait het, en klopt het adres nog? Het apparaat blijft het proberen."],
  "Open PixxelSpool": ["PixxelSpool öffnen", "Abrir PixxelSpool", "Ouvrir PixxelSpool", "PixxelSpool openen"],
  "Pair with PixxelSpool": ["Mit PixxelSpool koppeln", "Emparejar con PixxelSpool", "Appairer avec PixxelSpool", "Met PixxelSpool koppelen"],
  "Pair again": ["Neu koppeln", "Emparejar de nuevo", "Appairer à nouveau", "Opnieuw koppelen"],
  "The easy way: in PixxelSpool, open Options › Devices and connections › NFC reader › Pair a device. It finds this device by itself.": ["Am einfachsten: Öffne in PixxelSpool Optionen › Geräte und Verbindungen › NFC-Leser › Gerät koppeln. Es findet dieses Gerät von selbst.", "Lo más fácil: en PixxelSpool, abre Opciones › Dispositivos y conexiones › Lector NFC › Emparejar un dispositivo. Encuentra este dispositivo solo.", "Le plus simple : dans PixxelSpool, ouvre Options › Appareils et connexions › Lecteur NFC › Appairer un appareil. Il trouve cet appareil tout seul.", "Het makkelijkst: open in PixxelSpool Opties › Apparaten en verbindingen › NFC-lezer › Apparaat koppelen. Het vindt dit apparaat vanzelf."],
  "Or enter both here:": ["Oder gib beides hier ein:", "O introduce ambos aquí:", "Ou saisis les deux ici :", "Of vul beide hier in:"],
  "Address of PixxelSpool": ["Adresse von PixxelSpool", "Dirección de PixxelSpool", "Adresse de PixxelSpool", "Adres van PixxelSpool"],
  "Pairing code": ["Kopplungscode", "Código de emparejamiento", "Code d'appairage", "Koppelcode"],
  "Pair": ["Koppeln", "Emparejar", "Appairer", "Koppelen"],
  "Pairing …": ["Kopple …", "Emparejando …", "Appairage …", "Koppelen …"],
  "Enter the address first.": ["Gib zuerst die Adresse ein.", "Introduce primero la dirección.", "Saisis d'abord l'adresse.", "Vul eerst het adres in."],
  "The code has 6 digits.": ["Der Code hat 6 Ziffern.", "El código tiene 6 cifras.", "Le code a 6 chiffres.", "De code heeft 6 cijfers."],
  "Wrong code, or it has run out. Make a new one in PixxelSpool.": ["Falscher Code, oder er ist abgelaufen. Erzeug in PixxelSpool einen neuen.", "Código incorrecto o caducado. Crea uno nuevo en PixxelSpool.", "Code incorrect ou expiré. Crée-en un nouveau dans PixxelSpool.", "Verkeerde code, of hij is verlopen. Maak een nieuwe in PixxelSpool."],
  "No PixxelSpool answers at this address.": ["Unter dieser Adresse antwortet kein PixxelSpool.", "Ningún PixxelSpool responde en esta dirección.", "Aucun PixxelSpool ne répond à cette adresse.", "Op dit adres antwoordt geen PixxelSpool."],
  "Scale": ["Waage", "Báscula", "Balance", "Weegschaal"],
  "Not calibrated yet, the weight is only a rough value.": ["Noch nicht kalibriert, das Gewicht stimmt nur grob.", "Aún sin calibrar: el peso es solo aproximado.", "Pas encore calibrée : le poids n'est qu'approximatif.", "Nog niet gekalibreerd, het gewicht klopt maar ongeveer."],
  "The load cell sends nothing: check the wires to the HX711.": ["Die Wägezelle sendet nichts: Prüf die Kabel zum HX711.", "La célula de carga no envía nada: revisa los cables del HX711.", "La cellule de pesée n'envoie rien : vérifie les câbles du HX711.", "De loadcell stuurt niets: controleer de kabels naar de HX711."],
  "Zero": ["Tarieren", "Poner a cero", "Remettre à zéro", "Op nul zetten"],
  "Nothing on the axle, nothing touches it.": ["Achse leer, nichts berührt sie.", "Eje vacío, nada lo toca.", "Axe vide, rien ne le touche.", "As leeg, niets raakt hem."],
  "Calibrate": ["Kalibrieren", "Calibrar", "Calibrer", "Kalibreren"],
  "Hang on a weight you know, such as a weighed spool.": ["Häng ein bekanntes Gewicht an, zum Beispiel eine gewogene Rolle.", "Cuelga un peso conocido, por ejemplo una bobina pesada.", "Accroche un poids connu, par exemple une bobine pesée.", "Hang er een bekend gewicht aan, bijvoorbeeld een gewogen spoel."],
  "Weight in grams": ["Gewicht in Gramm", "Peso en gramos", "Poids en grammes", "Gewicht in gram"],
  "Keep it still: a high tone means done.": ["Lass sie ruhig hängen: Ein hoher Ton heißt fertig.", "No la muevas: un tono agudo significa listo.", "Ne la touche pas : un son aigu indique que c'est fait.", "Laat hem stil hangen: een hoge toon betekent klaar."],
  "Enter a weight from 100 to 5000 g.": ["Gib ein Gewicht von 100 bis 5000 g ein.", "Introduce un peso de 100 a 5000 g.", "Saisis un poids de 100 à 5000 g.", "Vul een gewicht van 100 tot 5000 g in."],
  "Device": ["Gerät", "Dispositivo", "Appareil", "Apparaat"],
  "NFC module": ["NFC-Modul", "Módulo NFC", "Module NFC", "NFC-module"],
  "found": ["gefunden", "encontrado", "trouvé", "gevonden"],
  "not found": ["nicht gefunden", "no encontrado", "introuvable", "niet gevonden"],
  "loose contact": ["Wackelkontakt", "mal contacto", "faux contact", "los contact"],
  "Check its four wires and the two small switches.": ["Prüf die vier Kabel und die zwei kleinen Schalter.", "Revisa los cuatro cables y los dos interruptores pequeños.", "Vérifie les quatre câbles et les deux petits interrupteurs.", "Controleer de vier kabels en de twee kleine schakelaars."],
  "Wi-Fi": ["WLAN", "Wi-Fi", "Wi-Fi", "Wifi"],
  "good": ["gut", "buena", "bon", "goed"], "fair": ["mittel", "regular", "moyen", "matig"], "weak": ["schwach", "débil", "faible", "zwak"],
  "Button": ["Knopf", "Botón", "Bouton", "Knop"],
  "pressed": ["gedrückt", "pulsado", "appuyé", "ingedrukt"], "Press it to test it.": ["Zum Testen drücken.", "Púlsalo para probarlo.", "Appuie dessus pour le tester.", "Druk erop om te testen."],
  "Buzzer": ["Summer", "Zumbador", "Buzzer", "Zoemer"], "Plays a short melody.": ["Spielt eine kurze Melodie.", "Toca una melodía corta.", "Joue une courte mélodie.", "Speelt een kort melodietje."],
  "Play": ["Abspielen", "Reproducir", "Jouer", "Afspelen"],
  "Wiring test": ["Kabeltest", "Prueba de cables", "Test des câbles", "Kabeltest"],
  "Beeps for a minute at every dropout while you move the wires.": ["Piept eine Minute lang bei jedem Aussetzer, während du die Kabel bewegst.", "Durante un minuto pita con cada corte mientras mueves los cables.", "Pendant une minute, bipe à chaque coupure quand tu bouges les câbles.", "Piept een minuut lang bij elke onderbreking terwijl je de kabels beweegt."],
  "Start": ["Starten", "Iniciar", "Démarrer", "Starten"],
  "Contact OK": ["Kontakt in Ordnung", "Contacto correcto", "Contact correct", "Contact in orde"], "No contact": ["Kein Kontakt", "Sin contacto", "Pas de contact", "Geen contact"],
  "{0} dropouts": ["Aussetzer: {0}", "cortes: {0}", "coupures : {0}", "onderbrekingen: {0}"],
  "{0} s left": ["noch {0} s", "quedan {0} s", "encore {0} s", "nog {0} s"],
  "Battery": ["Akku", "Batería", "Batterie", "Accu"], "charging": ["lädt", "cargando", "en charge", "laadt op"],
  "Battery fitted": ["Akku eingebaut", "Batería instalada", "Batterie installée", "Accu ingebouwd"],
  "Sleep after": ["Ruhezustand nach", "Reposo tras", "Veille après", "Slaapstand na"], "never": ["nie", "nunca", "jamais", "nooit"],
  "Firmware": ["Firmware", "Firmware", "Firmware", "Firmware"],
  "PixxelSpool offers updates by itself.": ["PixxelSpool bietet Updates von selbst an.", "PixxelSpool ofrece las actualizaciones automáticamente.", "PixxelSpool propose les mises à jour tout seul.", "PixxelSpool biedt updates vanzelf aan."],
  "Install from a file": ["Aus Datei einspielen", "Instalar desde un archivo", "Installer depuis un fichier", "Uit bestand installeren"],
  "Install": ["Einspielen", "Instalar", "Installer", "Installeren"],
  "Installing … do not unplug it.": ["Wird eingespielt … nicht vom Strom trennen.", "Instalando … no lo desconectes.", "Installation … ne le débranche pas.", "Wordt geïnstalleerd … haal hem niet van de stroom."],
  "Installed, the device restarts.": ["Eingespielt, das Gerät startet neu.", "Instalado, el dispositivo se reinicia.", "Installé, l'appareil redémarre.", "Geïnstalleerd, het apparaat start opnieuw op."],
  "That did not work.": ["Das hat nicht geklappt.", "No ha funcionado.", "Cela n'a pas marché.", "Dat is niet gelukt."],
  "Log": ["Protokoll", "Registro", "Journal", "Logboek"],
  "No connection": ["Keine Verbindung", "Sin conexión", "Pas de connexion", "Geen verbinding"],
  "The device is switched off, restarting or asleep. Press its button to wake it.": ["Das Gerät ist aus, startet neu oder schläft. Weck es mit seinem Knopf.", "El dispositivo está apagado, reiniciándose o en reposo. Despiértalo con su botón.", "L'appareil est éteint, redémarre ou dort. Réveille-le avec son bouton.", "Het apparaat is uit, start opnieuw op of slaapt. Maak het wakker met de knop."],
  "The device is switched off or restarting.": ["Das Gerät ist aus oder startet neu.", "El dispositivo está apagado o reiniciándose.", "L'appareil est éteint ou redémarre.", "Het apparaat is uit of start opnieuw op."],
};
const LANGS = { en: "English", de: "Deutsch", es: "Español", fr: "Français", nl: "Nederlands" }, ORDER = ["de", "es", "fr", "nl"];
let store = {}; try { store = localStorage; } catch (e) { /* private mode: not remembered */ }
let lang = [store.lang, ...(navigator.languages || []).map((l) => l.slice(0, 2))].find((l) => LANGS[l]) || "en";
const t = (s, ...a) => (lang === "en" ? s : T[s]?.[ORDER.indexOf(lang)] ?? s).replace(/\{(\d)\}/g, (m, i) => a[i]);
const $ = (s) => document.querySelector(s);
const S = {};                 // "sensor/Weight" -> its last message
let info = {}, online = false, wait = null;
const val = (k) => S[k]?.value, has = (k) => !!S[k];

const CSS = `
:root{--bg:#f6f5f2;--ink:#1d1d1b;--quiet:#6b6a65;--line:rgba(0,0,0,.09);--accent:#1f6feb;--pink:#d81b78;--good:#1a7f37;--warn:#9a5b00;--bad:#c62828;--card:rgba(255,255,255,.72);--edge:rgba(255,255,255,.75);--track:rgba(0,0,0,.055);--w1:rgba(255,95,126,.16);--w2:rgba(31,111,235,.13);color-scheme:light}
@media(prefers-color-scheme:dark){:root{--bg:#161615;--ink:#ecebe7;--quiet:#a3a29c;--line:rgba(255,255,255,.1);--accent:#4c8dff;--pink:#ff4d9d;--good:#3fb950;--warn:#e3a32b;--bad:#ff6b61;--card:rgba(42,42,38,.66);--edge:rgba(255,255,255,.09);--track:rgba(255,255,255,.08);--w1:rgba(255,95,126,.10);--w2:rgba(76,141,255,.10);color-scheme:dark}}
*{box-sizing:border-box}html{-webkit-text-size-adjust:100%}
body{margin:0;min-height:100vh;background:radial-gradient(800px 600px at 0 -10%,var(--w1),transparent 65%),radial-gradient(900px 700px at 105% 105%,var(--w2),transparent 65%),var(--bg);background-attachment:fixed;color:var(--ink);font:16px/1.45 -apple-system,BlinkMacSystemFont,"SF Pro Text","Segoe UI",Roboto,sans-serif;-webkit-font-smoothing:antialiased}
esp-app{display:flex;flex-direction:column;max-width:620px;margin:0 auto;padding:18px 16px calc(40px + env(safe-area-inset-bottom))}
header{display:flex;align-items:center;gap:10px;padding:4px 4px 16px}header b{font-size:1.3rem;letter-spacing:-.02em;flex:1;min-width:0;line-height:1.2}header small{display:block;font-size:.8rem;font-weight:400;letter-spacing:0;color:var(--quiet)}
.xx{color:var(--pink);display:inline-flex}.xx i{font-style:normal;animation:hop 3.2s infinite}.xx i+i{animation-delay:.14s}@keyframes hop{0%,14%,100%{transform:none}7%{transform:translateY(-22%)}}
section{background:var(--card);border:1px solid var(--edge);border-radius:22px;padding:20px;margin-bottom:14px;box-shadow:0 8px 28px rgba(0,0,0,.06)}
h2{font-size:1.08rem;letter-spacing:-.01em;margin:0 0 10px}p{margin:0 0 12px}.sub{color:var(--quiet);font-size:.9rem}
.state{display:flex;align-items:center;gap:14px}.state>svg{width:42px;height:42px;flex:none;padding:9px;border-radius:50%;background:color-mix(in srgb,var(--c) 16%,transparent);stroke:var(--c);fill:none;stroke-width:2.6;stroke-linecap:round;stroke-linejoin:round}
.state h2{margin:0}.state .sub{display:block}.state>div{flex:1;min-width:0}
button,.btn,input,select{font:inherit;color:inherit}button,.btn{border:0;border-radius:99px;background:var(--track);padding:9px 18px;min-height:40px;cursor:pointer;text-decoration:none;font-weight:600;font-size:.94rem;white-space:nowrap}button.go{background:var(--accent);color:#fff}button:active{transform:scale(.97)}button:disabled{opacity:.5}
input,select{border:1px solid var(--line);border-radius:12px;background:var(--bg);padding:9px 12px;min-height:42px;width:100%;font-size:16px}
:focus-visible{outline:3px solid color-mix(in srgb,var(--accent) 55%,transparent);outline-offset:2px}
label.f{display:block;font-size:.88rem;color:var(--quiet);margin-bottom:12px}label.f input{display:block;margin-top:4px;color:var(--ink)}#code{letter-spacing:.3em;font-variant-numeric:tabular-nums}
.msg:empty{display:none}.msg{margin:0;font-size:.92rem;color:var(--bad)}.msg.ok{color:var(--good)}form .msg{margin-top:10px}
.row{display:flex;align-items:center;gap:6px 14px;padding:12px 0;border-top:1px solid var(--line)}.row:first-of-type{border-top:0}.row>div{flex:1;min-width:0}.row .sub{display:block;line-height:1.35}.row b{font-weight:600}
.row select{width:auto}.tag{font-size:.88rem;font-weight:600;color:var(--c,var(--quiet));text-align:right}
.big{font-size:clamp(2.8rem,15vw,4.2rem);font-weight:700;letter-spacing:-.045em;line-height:1;font-variant-numeric:tabular-nums;margin:6px 0 4px}.big small{font-size:.42em;font-weight:600;letter-spacing:0;color:var(--quiet);margin-left:.2em}
.cal{display:flex;gap:8px;align-items:center}.cal input{width:6em;text-align:right}
details{margin-top:4px}section>details:first-child{margin:0}summary{cursor:pointer;font-weight:600;padding:6px 0;list-style:none;display:flex;align-items:center;gap:8px}summary::-webkit-details-marker{display:none}summary::after{content:"";width:8px;height:8px;margin-left:auto;border:solid var(--quiet);border-width:0 2px 2px 0;transform:rotate(45deg) translate(-2px,-2px);transition:transform .2s}[open]>summary::after{transform:rotate(225deg) translate(-2px,-2px)}details+details{border-top:1px solid var(--line);margin-top:8px;padding-top:8px}.paired #pair{order:1}.paired #more{order:2}.paired footer{order:3}#pair:has(details:not([open])),#more{padding:12px 20px}pre{margin:6px 0 0;max-height:240px;overflow:auto;font:12px/1.5 ui-monospace,Menlo,Consolas,monospace;white-space:pre-wrap;overflow-wrap:anywhere;color:var(--quiet)}
.upd{display:flex;gap:8px;flex-wrap:wrap}.upd input{flex:1 1 200px;width:auto;min-width:0}footer{display:flex;justify-content:center}footer select{width:auto;border-radius:99px;font-size:.9rem;min-height:38px}
[hidden]{display:none!important}.off section:not(#state){opacity:.45;pointer-events:none}
@media(max-width:480px){.state{flex-wrap:wrap}.state>div{flex:1 1 200px}#open{flex:1 1 100%;text-align:center}}
@media(max-width:430px){.row.act{flex-wrap:wrap}.row.act>div{flex:1 1 100%}}
@media(prefers-reduced-motion:reduce){.xx i{animation:none}}`;
const ICONS = { ok: '<path d="m5 12.5 4.5 4.5L19 7.5"/>', link: '<path d="M10 14a4 4 0 0 0 6 .4l2.600-2.600a4 4 0 0 0-5.700-5.700L11.500 7.500M14 10a4 4 0 0 0-6-.4l-2.600 2.600a4 4 0 0 0 5.700 5.700l1.400-1.400"/>', bad: '<path d="M12 7v6M12 17h.01"/>' };

const row = (id, name, sub = "", right = "") => `<div class="row${right.includes("<form") ? " act" : ""}" id="${id}"><div><b>${t(name)}</b><span class="sub">${sub && t(sub)}</span></div>${right || '<span class="tag"></span>'}</div>`;
function build() {
  const scale = has("sensor/Weight"), bat = has("switch/Battery fitted"), keep = { t: $("#addr")?.dataset.typed, a: $("#addr")?.value, c: $("#code")?.value, g: $("#grams")?.value };
  document.documentElement.lang = lang;
  document.title = scale ? "PixxelScale neo" : `PixxelSpool ${t("NFC reader")}`;
  $("esp-app").innerHTML = `<header><b translate="no">Pi<span class="xx"><i>x</i><i>x</i></span>el${scale ? "Scale neo" : "Spool"}<small id="name"></small></b></header>
  <section id="state"><div class="state"><svg viewBox="0 0 24 24" aria-hidden="true"></svg><div role="status"><h2></h2><span class="sub"></span></div><a class="btn" id="open" target="_blank" rel="noopener">${t("Open PixxelSpool")}</a></div></section>
  <section id="pair"><details><summary></summary><p class="sub">${t("The easy way: in PixxelSpool, open Options › Devices and connections › NFC reader › Pair a device. It finds this device by itself.")}</p>
    <p class="sub">${t("Or enter both here:")}</p><form novalidate><label class="f">1. ${t("Address of PixxelSpool")}<input id="addr" inputmode="url" autocapitalize="off" autocorrect="off" spellcheck="false" maxlength="80" placeholder="http://192.168.1.20:8000"></label>
    <label class="f">2. ${t("Pairing code")}<input id="code" inputmode="numeric" autocomplete="off" maxlength="7" placeholder="000000"></label><button class="go">${t("Pair")}</button><p class="msg" role="status"></p></form></details></section>
  ${scale ? `<section id="scale"><h2>${t("Scale")}</h2><div class="big"><span id="g">–</span><small>g</small></div><p class="sub" id="gs"></p>
    ${row("zero", "Zero", "Nothing on the axle, nothing touches it.", `<button>${t("Zero")}</button>`)}
    ${row("cal", "Calibrate", "Hang on a weight you know, such as a weighed spool.", `<form class="cal" novalidate><input id="grams" inputmode="numeric" maxlength="4" aria-label="${t("Weight in grams")}"> g <button>${t("Calibrate")}</button></form>`)}
    <p class="msg ok" id="smsg" role="status"></p></section>` : ""}
  <section id="device"><h2>${t("Device")}</h2>${row("nfc", "NFC module")}${row("wifi", "Wi-Fi")}
    ${bat ? row("bat", "Battery") + row("fitted", "Battery fitted", "", `<input type="checkbox" style="width:22px;min-height:22px" aria-label="${t("Battery fitted")}">`) : ""}
    ${has("select/Sleep after") ? row("sleep", "Sleep after", "", `<select aria-label="${t("Sleep after")}">${["Never", "5 min", "10 min", "30 min", "60 min"].map((o) => `<option value="${o}">${o === "Never" ? t("never") : o}</option>`).join("")}</select>`) : ""}
    ${row("btn", "Button", "Press it to test it.")}${has("button/Sound test") ? row("snd", "Buzzer", "Plays a short melody.", `<button>${t("Play")}</button>`) : ""}
    ${row("wire", "Wiring test", "Beeps for a minute at every dropout while you move the wires.", `<button>${t("Start")}</button>`)}</section>
  <section id="more"><details><summary>${t("Firmware")} <span class="sub" id="fw" translate="no"></span></summary><p class="sub">${t("PixxelSpool offers updates by itself.")} ${t("Install from a file")}:</p><form class="upd"><input type="file" accept=".bin" aria-label="${t("Install from a file")}"><button>${t("Install")}</button><p class="msg" role="status"></p></form></details>
    <details><summary>${t("Log")}</summary><pre translate="no"></pre></details></section>
  <footer><select aria-label="Language">${Object.entries(LANGS).map(([k, n]) => `<option value="${k}"${k === lang ? " selected" : ""}>${n}</option>`).join("")}</select></footer>`;
  $("pre").textContent = log.join("\n");
  wire();
  $("#addr").value = keep.a || val("text/PixxelSpool address") || ""; if (keep.t) $("#addr").dataset.typed = "1"; $("#code").value = keep.c || "";
  if (scale) $("#grams").value = keep.g || val("text/Known weight in grams") || "1000";
  $("#pair details").open = !paired() || !!keep.c;
  draw();
}
const log = [];
const status = () => String(val("text_sensor/Status") ?? "");
const paired = () => status().startsWith("Paired");
const send = (what, value) => fetch(`/${what.split("/").map(encodeURIComponent).join("/")}${value == null ? "" : `?${value}`}`, { method: "POST", headers: { "Content-Type": "application/x-www-form-urlencoded" } }).then((r) => { if (!r.ok) throw new Error(r.status); });
const setText = (name, v) => send(`text/${name}/set`, `value=${encodeURIComponent(v)}`);

function wire() {
  const press = (box, name, then) => { const b = $(`${box} button`); if (b) b.onclick = () => send(`button/${name}/press`).then(then, () => { b.disabled = false; }); };
  const still = () => { $("#smsg").textContent = t("Keep it still: a high tone means done."); clearTimeout(still.t); still.t = setTimeout(() => { if ($("#smsg")) $("#smsg").textContent = ""; }, 8000); };
  press("#zero", "Zero", still); press("#snd", "Sound test"); press("#wire", "Wiring test");
  for (const x of [$("#addr"), $("#grams")]) if (x) x.oninput = () => { x.dataset.typed = "1"; };
  if ($("#cal")) $("#cal form").onsubmit = async (e) => {
    e.preventDefault(); const g = parseInt($("#grams").value, 10), m = $("#smsg"); m.className = "msg";
    if (!(g >= 100 && g <= 5000)) { m.textContent = t("Enter a weight from 100 to 5000 g."); return; }
    try { await setText("Known weight in grams", g); await send("button/Calibrate/press"); m.className = "msg ok"; still(); } catch (x) { m.textContent = t("That did not work."); }
  };
  if ($("#fitted")) $("#fitted input").onchange = (e) => send(`switch/Battery fitted/turn_${e.target.checked ? "on" : "off"}`);
  if ($("#sleep")) $("#sleep select").onchange = (e) => send("select/Sleep after/set", `option=${encodeURIComponent(e.target.value)}`);
  $("footer select").onchange = (e) => { lang = e.target.value; try { store.lang = lang; } catch (x) { /* not remembered */ } build(); };
  $("#pair form").onsubmit = async (e) => {
    e.preventDefault(); const a = $("#addr").value.trim(), c = $("#code").value.replace(/\D/g, ""), m = $("#pair .msg"); m.className = "msg";
    if (!a) { m.textContent = t("Enter the address first."); $("#addr").focus(); return; }
    if (c.length !== 6) { m.textContent = t("The code has 6 digits."); $("#code").focus(); return; }
    m.className = "msg ok"; m.textContent = t("Pairing …"); $("#pair button").disabled = true; wait = setTimeout(() => answer("No answer"), 12000);
    try { await setText("PixxelSpool address", a); await setText("Pairing code", c); } catch (x) { answer("failed"); }
  };
  $(".upd").onsubmit = async (e) => {
    e.preventDefault(); const f = $(".upd input").files[0], m = $(".upd .msg"), b = $(".upd button"); if (!f) return;
    const d = new FormData(); d.append("update", f); b.disabled = true; m.className = "msg ok"; m.textContent = t("Installing … do not unplug it.");
    let ok = false; try { ok = /success/i.test(await (await fetch("/update", { method: "POST", body: d })).text()); } catch (x) { /* shown below */ }
    b.disabled = false; m.className = ok ? "msg ok" : "msg"; m.textContent = t(ok ? "Installed, the device restarts." : "That did not work.");
  };
}
// what came of a pairing started on this page
function answer(s) {
  if (!wait) return;
  const bad = /wrong code/i.test(s) ? "Wrong code, or it has run out. Make a new one in PixxelSpool." : /no answer/i.test(s) ? "No PixxelSpool answers at this address." : s === "failed" ? "That did not work." : "";
  if (!bad && !s.startsWith("Paired with")) return;
  clearTimeout(wait); wait = null; $("#pair button").disabled = false;
  const m = $("#pair .msg"); m.className = bad ? "msg" : "msg ok"; m.textContent = bad ? t(bad) : "";
  if (!bad) { $("#code").value = ""; delete $("#addr").dataset.typed; $("#pair details").open = false; scrollTo({ top: 0, behavior: "smooth" }); }
}
const tag = (id, text, color, sub) => { const r = $(id); if (!r) return; const x = r.querySelector(".tag"); x.textContent = text; x.style.setProperty("--c", color ? `var(--${color})` : "var(--quiet)"); if (sub != null) r.querySelector(".sub").textContent = sub; };
function draw() {
  if (!$("#state")) return;
  const s = status(), p = paired(), lost = p && /not answer/.test(s);
  const fine = val("binary_sensor/NFC module") && !val("binary_sensor/Loose contact") && (!has("sensor/Weight") || typeof val("sensor/Weight") === "number" && val("binary_sensor/Calibrated") !== false);
  const [ico, col, head, sub] = !online ? ["bad", "warn", "No connection", has("sensor/Weight") ? "The device is switched off or restarting." : "The device is switched off, restarting or asleep. Press its button to wake it."]
    : lost ? ["bad", "warn", "PixxelSpool does not answer", "Is it running, and is the address still right? The device keeps trying."]
    : p ? ["ok", "good", "Connected to PixxelSpool", fine ? "Everything is ready." : ""] : ["link", "accent", "Pair with PixxelSpool", ""];
  const addr = val("text/PixxelSpool address") || "", url = /^https?:\/\//.test(addr) ? addr : "";
  document.body.classList.toggle("off", !online);
  $("#state").hidden = online && !p; $("esp-app").classList.toggle("paired", p);
  $(".state").style.setProperty("--c", `var(--${col})`); $(".state svg").innerHTML = ICONS[ico];
  $(".state h2").textContent = t(head); $(".state .sub").textContent = sub && t(sub);
  // set from PixxelSpool meanwhile: shown, unless somebody is typing there
  for (const [id, v] of [["#addr", addr], ["#grams", val("text/Known weight in grams")]]) { const x = $(id); if (x && v && !x.dataset.typed && x !== document.activeElement) x.value = v; }
  $("#open").hidden = !online || !p || !url; if (url) $("#open").href = url;
  $("#pair summary").textContent = t(p ? "Pair again" : "Pair with PixxelSpool");
  $("#name").textContent = [String(info.title || "").replace(/^.* /, ""), val("text_sensor/IP address")].filter(Boolean).join(" · ");
  $("#fw").textContent = info.comment || "";
  if ($("#scale")) {
    const g = S["sensor/Weight"].value, none = typeof g !== "number", cal = val("binary_sensor/Calibrated");
    $("#g").textContent = none ? "–" : Math.round(g).toLocaleString(lang);
    $("#gs").textContent = none ? t("The load cell sends nothing: check the wires to the HX711.") : cal === false ? t("Not calibrated yet, the weight is only a rough value.") : "";
  }
  const nfc = val("binary_sensor/NFC module"), shaky = val("binary_sensor/Loose contact");
  tag("#nfc", nfc ? t(shaky ? "loose contact" : "found") : t("not found"), nfc ? (shaky ? "warn" : "good") : "bad", nfc && !shaky ? "" : t("Check its four wires and the two small switches."));
  const w = val("sensor/Wi-Fi signal"); if (typeof w === "number") tag("#wifi", t(w >= -67 ? "good" : w >= -78 ? "fair" : "weak"), w >= -67 ? "good" : w >= -78 ? "warn" : "bad", `${w} dBm`.replace("-", "\u2212"));
  const b = val("binary_sensor/Button"); tag("#btn", b ? t("pressed") : "", "good");
  if ($("#bat")) {
    const fit = !!val("switch/Battery fitted"), pc = val("sensor/Battery"), mv = val("sensor/Battery voltage"), ch = val("binary_sensor/Charging");
    $("#bat").hidden = !fit; $("#fitted input").checked = fit;
    tag("#bat", typeof pc === "number" ? `${Math.round(pc)} %${ch ? ` · ${t("charging")}` : ""}` : "–", pc <= 20 && !ch ? "bad" : "good", typeof mv === "number" ? `${(mv / 1000).toLocaleString(lang, { minimumFractionDigits: 2, maximumFractionDigits: 2 })} V` : "");
  }
  if ($("#sleep")) $("#sleep select").value = val("select/Sleep after") ?? "10 min";
  // "Contact OK, 3 dropouts. Move one wire after the other (42 s)"
  const r = String(val("text_sensor/Wiring test result") ?? ""), n = r.match(/(\d+) dropouts?/), left = r.match(/\((\d+) s\)/);
  $("#wire .sub").textContent = !n && !/no dropout/i.test(r) ? t("Beeps for a minute at every dropout while you move the wires.")
    : [left ? t(/^NO/.test(r) ? "No contact" : "Contact OK") : "", t("{0} dropouts", n ? n[1] : 0), left ? t("{0} s left", left[1]) : ""].filter(Boolean).join(", ");
  $("#wire button").disabled = !!left;
}

let built = 0, again = 0;
function listen() {
  const es = new EventSource("/events");
  const alive = () => { clearTimeout(again); again = setTimeout(() => { online = false; es.close(); draw(); setTimeout(listen, 2000); }, 25000); if (!online) { online = true; draw(); } };
  es.addEventListener("ping", (e) => { if (e.data) { try { info = { ...info, ...JSON.parse(e.data) }; } catch (x) { /* only a sign of life */ } } alive(); draw(); });
  es.addEventListener("state", (e) => {
    const d = JSON.parse(e.data), k = d.name_id || d.id, fresh = !S[k];
    S[k] = { ...S[k], ...d }; alive();
    if (k === "text_sensor/Status") answer(status());
    if (fresh) { clearTimeout(built); built = setTimeout(() => { if (need() || !$("#state")) build(); else draw(); }, 120); } else draw();
  });
  es.addEventListener("log", (e) => { alive(); log.push(String(e.data).replace(/\x1b\[[\d;]*m/g, "")); if (log.length > 200) log.shift(); const p = $("pre"); if (p?.offsetParent) { p.textContent = log.join("\n"); p.scrollTop = p.scrollHeight; } });
  es.onerror = () => { online = false; draw(); if (es.readyState === 2) { es.close(); clearTimeout(again); again = setTimeout(listen, 3000); } };     // 2: the browser has given up
}
let shown = "";
const need = () => { const k = ["sensor/Weight", "switch/Battery fitted", "select/Sleep after", "button/Sound test"].filter(has).join(); const n = k !== shown; shown = k; return n; };
const meta = document.createElement("meta"); meta.name = "viewport"; meta.content = "width=device-width, initial-scale=1, viewport-fit=cover";
const css = document.createElement("style"); css.textContent = CSS; document.head.append(meta, css);
listen();
