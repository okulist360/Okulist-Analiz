"""Programın simge ailesi (V.1.2): ekranda tek aile çizgi simge (Streamlit'in içindeki Material Symbols; dış servis yok).

Kodda düğme ve iletilerin başındaki renkli simgeler (“💳 Tahsilat gir”) burada karşılıklarına çevrilir; `kur()` Streamlit çağrılarını bir kez
sarar, böylece bütün sayfalar aynı aileyi kullanır. Yeni ekran yazarken doğrudan `icon=":material/…:"` verin.

Çevrilmeyenler: renk anlatan durum işaretleri (🔴 🟠 🟡 🟢 ⚪, 🟥 🟧 🟨 🟦), yazı işaretleri (→ ✓ ★), tablo hücreleri (çizgi simge
çizemez) ve belgeler (sözleşme, makbuz, Excel, Word: bu modül yalnız ekrana yazar).
"""
import functools
import re

KARSILIK = {
    "⬇": "download", "⚠": "warning", "✅": "check_circle", "➕": "add", "🔒": "lock", "🖨": "print", "↩": "undo", "💳": "credit_card",
    "📷": "photo_camera", "💾": "save", "📄": "description", "🔍": "search", "✏": "edit", "🔁": "sync", "👤": "person", "🔄": "refresh",
    "📋": "content_paste", "🧾": "receipt_long", "📒": "menu_book", "⚖": "balance", "📦": "inventory_2", "📥": "upload_file",
    "🏦": "account_balance", "🛍": "shopping_bag", "🥫": "kitchen", "✉": "mail", "📝": "edit_note", "📊": "bar_chart", "📂": "folder_open",
    "🔺": "arrow_upward", "🔻": "arrow_downward", "📱": "smartphone", "⚡": "bolt", "🚚": "local_shipping", "✋": "front_hand",
    "📍": "location_on", "🗑": "delete", "🔗": "link", "⚙": "settings", "⬆": "arrow_upward", "🔐": "lock", "❓": "help", "⭐": "star",
    "↗": "open_in_new", "🧩": "extension", "🚫": "block", "🪑": "chair", "📤": "upload", "🕘": "history", "💽": "hard_drive",
    "⏰": "alarm", "⏳": "hourglass_top", "🧯": "fire_extinguisher", "🔔": "notifications", "📅": "calendar_month", "🍲": "soup_kitchen",
    "🍱": "lunch_dining", "🗒": "sticky_note_2", "🧭": "explore", "⬜": "check_box_outline_blank", "👩‍🏫": "co_present", "💰": "payments",
    "📨": "send", "🔓": "lock_open", "⛔": "do_not_disturb_on", "🧹": "cleaning_services", "✖": "close", "✕": "close", "🎓": "school", "✍": "draw",
    "📚": "menu_book", "📎": "attach_file", "🧮": "calculate", "📑": "difference", "💹": "trending_up", "🆕": "new_releases", "ℹ": "info",
}
_RE = re.compile("(" + "|".join(sorted(map(re.escape, KARSILIK), key=len, reverse=True)) + ")\ufe0f?")
_BAS = re.compile(r"\s*" + _RE.pattern + r"\s*")


def ayir(metin):
    """“💳 Tahsilat gir” → (":material/credit_card:", "Tahsilat gir"); başında simge yoksa (None, metin)."""
    m = _BAS.match(metin) if isinstance(metin, str) else None
    return (f":material/{KARSILIK[m.group(1)]}:", metin[m.end():]) if m and metin[m.end():].strip() else (None, metin)


def yazida(metin):
    """Markdown yazısının içindeki simgeler çizgi simgeye çevrilir."""
    return _RE.sub(lambda m: f":material/{KARSILIK[m.group(1)]}:", metin) if isinstance(metin, str) else metin


def sil(metin):
    """Simge çizemeyen yerde (HTML açıklama, kutu ipucu): simge ve ardındaki boşluk atılır."""
    return re.sub(_RE.pattern + " ?", "", metin) if isinstance(metin, str) else metin


def _simgeli(asil):
    @functools.wraps(asil)
    def f(self, yazi, *a, **k):
        if k.get("icon") is None:
            simge, kalan = ayir(yazi)
            if simge:
                k["icon"], yazi = simge, kalan
        elif isinstance(k["icon"], str) and not k["icon"].startswith(":"):
            k["icon"] = yazida(k["icon"].strip())
        return asil(self, yazida(yazi), *a, **k)
    return f


def _yazi(asil):
    @functools.wraps(asil)
    def f(self, yazi, *a, **k):
        return asil(self, yazi if k.get("unsafe_allow_html") else yazida(yazi), *a, **k)
    return f


def _ipucu(asil):
    @functools.wraps(asil)
    def f(self, *a, **k):
        if k.get("placeholder"):
            k["placeholder"] = sil(k["placeholder"])
        return asil(self, *a, **k)
    return f


SIMGELI = ("button", "download_button", "form_submit_button", "expander", "popover", "info", "warning", "error", "success")
YAZI = ("markdown", "caption", "title", "header", "subheader", "toggle", "checkbox")
_kuruldu = False


def kur():
    """Streamlit çağrılarını sarar (süreçte bir kez). arayuz.kur'dan sonra çağrılır: açıklama bölme kuralı özgün yazıyı görür."""
    global _kuruldu
    if _kuruldu:
        return
    _kuruldu = True
    import streamlit as st
    from streamlit.delta_generator import DeltaGenerator as D
    for adlar, sar in ((SIMGELI, _simgeli), (YAZI, _yazi), (("text_input",), _ipucu)):
        for ad in adlar:
            setattr(D, ad, sar(getattr(D, ad)))
            setattr(st, ad, getattr(st._main, ad))       # st.button … modül yüklenirken bağlanmış yöntemdir; yeniden bağlanır
