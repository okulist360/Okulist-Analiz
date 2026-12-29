# Tüm hakları Dijital Eğitim'e aittir.
import bolumler
import modul

MENU_SIRASI = [None, "Kayıt", "Ön muhasebe", "Muhasebe", "Eğitim", "Bütçe", "Analiz", "Veri", "Ürün satışı", "Yemekhane", "Ayarlar", ""]
YENI_BOLUM = {"Ön muhasebe": "Muhasebe"}
YENI_MENU_SIRASI = [None, "Kayıt", "Muhasebe", "Eğitim", "Bütçe ve analiz", "Ürün satışı", "Yemekhane", "Veri ve ayarlar", "Ayarlar"]
AYAR_SAYFALARI = ("kayit_ayar",)
ROL_BOLUMU = {"on_kayit": "Kayıt", "kayit": "Kayıt", "muhasebe": "Muhasebe", "yonetici": "Muhasebe", "izleyici": "Bütçe ve analiz",
              "mudur_yardimcisi": "Eğitim", "destek": "Ürün satışı", "asci": "Yemekhane"}


def varsayilan_sayfa(kullanici, menu):
    sayfa = "urunsatis" if (kullanici or {}).get("rol") == "destek" and any(a == "urunsatis" for _, og in menu for a, *_ in og) else "ana"
    if (kullanici or {}).get("rol") == "asci" and any(a == "ymbugun" for _, og in menu for a, *_ in og):
        sayfa = "ymbugun"
    return sayfa


def kayit_menusu(kys, kgs, kds, egs, sts, yms, kv, KULLANICI, KAYIT_ACIK):
    if kys:
        KAYIT_MENU = [
            ("Kayıt", [("kayit", "Öğrenci ve sözleşme", ":material/school:", kys.sayfa_kayit, "kayit"),
                       ("tahsilat", "Tahsilat", ":material/payments:", kys.sayfa_tahsilat, "tahsilat")]),
            ("Ön muhasebe", [
                             ("kayit_ayar", "Kayıt ayarları", ":material/manage_accounts:", kys.sayfa_kayit_ayar, "kayit-ayarlari")]),
        ]
        EGITIM_MENU = egs and ("Eğitim", [("egprog", "Ders programı", ":material/calendar_view_week:", egs.sayfa_program, "ders-programi"),
                                  ("eggun", "Günlük takip ve ikame", ":material/swap_horiz:", egs.sayfa_gunluk, "gunluk-takip"),
                                  ("egpt", "Puantaj ve ders saatleri", ":material/fact_check:", egs.sayfa_puantaj, "puantaj")])
        URUN_MENU = sts and ("Ürün satışı", [("urunsatis", "Ürün satışı", ":material/shopping_bag:", sts.sayfa_satis, "urun-satisi"),
                                     ("stok", "Stok", ":material/inventory:", sts.sayfa_stok, "stok")])
        YEMEKHANE_MENU = yms and ("Yemekhane", [("ymbugun", "Bugün", ":material/soup_kitchen:", yms.sayfa_bugun, "yemekhane-bugun"),
                                        ("ymkabul", "Mal kabul", ":material/local_shipping:", yms.sayfa_kabul, "mal-kabul"),
                                        ("ymdepo", "Depo", ":material/warehouse:", yms.sayfa_depo, "yemekhane-depo"),
                                        ("ymfatura", "Fatura karşılaştırma", ":material/fact_check:", yms.sayfa_fatura, "yemekhane-fatura"),
                                        ("ymfiyat", "Fiyatlar", ":material/price_change:", yms.sayfa_fiyat, "yemekhane-fiyat"),
                                        ("ymmenu", "Menü ve reçeteler", ":material/restaurant_menu:", yms.sayfa_menu, "yemekhane-menu"),
                                        ("ymmaliyet", "Maliyet ve tüketim", ":material/calculate:", yms.sayfa_maliyet, "yemekhane-maliyet"),
                                        ("ymporsiyon", "Hazır yemek", ":material/takeout_dining:", yms.sayfa_porsiyon, "yemekhane-porsiyon"),
                                        ("ymayar", "Malzeme ve ayarlar", ":material/kitchen:", yms.sayfa_ayar, "yemekhane-ayarlari")])
        KAYIT_MENU = KAYIT_MENU[:1] + [m_ for m_ in (EGITIM_MENU, URUN_MENU, YEMEKHANE_MENU) if m_] + KAYIT_MENU[1:]
        _yks = bolumler.yukle("yoklama_sayfa")
        if _yks and EGITIM_MENU:
            EGITIM_MENU[1].append(("yoklama", "Öğrenci yoklaması", ":material/how_to_reg:", _yks.sayfa_yoklama, "ogrenci-yoklamasi"))
        _srs = bolumler.yukle("servis_sayfa")
        if _srs and EGITIM_MENU:
            EGITIM_MENU[1].append(("servis", "Servis listesi", ":material/directions_bus:", _srs.sayfa_servis, "servis-listesi"))
    else:
        KAYIT_MENU = []
    SAYFA_IZNI = {"tahsilat": ("tahsilat_yaz", "tutar_gor"), "kasa": ("on_muhasebe_gor",), "cari": ("on_muhasebe_gor",), "gider": ("gider_gor",),
                  "cek": ("on_muhasebe_gor",), "aktarim": ("on_muhasebe_gor",), "rapor": ("on_muhasebe_gor",),
                  "egprog": ("egitim_gor",), "eggun": ("egitim_gor",), "egpt": ("egitim_gor",),
                  "urunsatis": ("satis_teslim", "tahsilat_yaz", "stok_gor"), "stok": ("stok_gor",), "defter": ("on_muhasebe_gor",),
                  "ymbugun": ("yemekhane_gor",), "ymkabul": ("yemekhane_gor",), "ymdepo": ("yemekhane_gor",), "ymayar": ("yemekhane_gor",), "ymfatura": ("yemekhane_muhasebe",), "ymfiyat": ("yemekhane_gor",), "ymmenu": ("yemekhane_gor",), "ymmaliyet": ("yemekhane_gor",), "ymporsiyon": ("yemekhane_gor",),
                  "kayit_ayar": ("gor", "egitim_gor", "satis_teslim", "yemekhane_gor")}
    SAYFA_IZNI["satinalma"] = ("on_muhasebe_gor", "satinalma_talep")
    SAYFA_IZNI["yoklama"] = ("egitim_gor",)
    SAYFA_IZNI["servis"] = ("egitim_gor",)
    SAYFA_DUZEYI = {"urunsatis": 2}
    if KAYIT_ACIK:
        _md_duzey = modul.etkin_durum()["duzey"]
        KAYIT_MENU = [(b_, [o for o in og if any(kv.izin(KULLANICI, i) for i in SAYFA_IZNI.get(o[0], ("gor",)))
                            and _md_duzey >= SAYFA_DUZEYI.get(o[0], 0)]) for b_, og in KAYIT_MENU]
        if kv.izin(KULLANICI, "yemekhane_gor"):
            try:
                _kc = kv.baglan()
                try:
                    _kip = yms.ym.kip_durumu(_kc, KULLANICI)
                finally:
                    _kc.close()
            except Exception:
                _kip = {"stok": 1, "hazir": 0}
            _gizli = (set() if _kip["hazir"] else {"ymporsiyon"}) | ({"ymbugun", "ymkabul", "ymdepo", "ymfatura", "ymfiyat", "ymmaliyet"}
                                                                     if _kip["hazir"] and not _kip["stok"] else set())
            KAYIT_MENU = [(b_, [o for o in og if o[0] not in _gizli]) for b_, og in KAYIT_MENU]
        KAYIT_MENU = [("Ayarlar" if [o[0] for o in og] == ["kayit_ayar"] else b_, og) for b_, og in KAYIT_MENU if og]
        if not kv.izin(KULLANICI, "yonetim") and not kv.izin(KULLANICI, "muhasebe_yaz"):
            KAYIT_MENU = [(b_, [(o[0], "Şifremi değiştir", ":material/key:", *o[3:]) if o[0] == "kayit_ayar" else o for o in og])
                          for b_, og in KAYIT_MENU]
        if kv.izin(KULLANICI, "onay"):
            try:
                import kayit_sozlesme as _ks
                _kc = kv.baglan()
                try:
                    _bekleyen = _ks.yetkili_onayi_sayisi(_kc, kv.sube_kisiti(_kc, KULLANICI))
                finally:
                    _kc.close()
            except Exception:
                _bekleyen = 0
            if _bekleyen:
                KAYIT_MENU = [(b_, [(o[0], f"{o[1]} :orange-background[{_bekleyen} yetkili onayı]" if o[0] == "kayit" else o[1], *o[2:]) for o in og])
                              for b_, og in KAYIT_MENU]
    return KAYIT_MENU


SEKME_ANAHTARI = {"kayit": "sk_kayit", "tahsilat": "sk_tahsilat", "kasa": "sk_kasa", "cari": "sk_cari", "cek": "sk_cek",
                  "rapor": "sk_rapor", "aktarim": "sk_aktarim", "kayit_ayar": "sk_ayar", "gider": "sk_gider",
                  "egprog": "sk_egprog", "eggun": "sk_eggun", "egpt": "sk_egpt", "urunsatis": "sk_urunsatis", "stok": "sk_stok", "defter": "sk_defter",
                  "ymbugun": "sk_ymbugun", "ymkabul": "sk_ymkabul", "ymdepo": "sk_ymdepo", "ymayar": "sk_ymayar", "ymfatura": "sk_ymfatura", "ymfiyat": "sk_ymfiyat", "ymmenu": "sk_ymmenu", "ymmaliyet": "sk_ymmaliyet", "ymporsiyon": "sk_ymporsiyon"}
SEKME_ANAHTARI["satinalma"] = "sk_satinalma"
SEKME_ANAHTARI["yoklama"] = "sk_yoklama"
SEKME_ANAHTARI["servis"] = "sk_servis"
SEKME_ANAHTARI["ayarlar"] = "ayar_sekme"
AYAR_BAGLANTILARI_ON = (("kayit_ayar", "Kayıt ayarları", None, "yonetim"),)
AYAR_BAGLANTILARI_SON = (("stok", "Stok › Ayarlar", "Ayarlar", "yonetim"), ("ymayar", "Yemekhane › Malzeme ve ayarlar", None, None))

YARDIM_KONULARI = [("Kayıt ve tahsilat", {"kayit", "tahsilat"}),
                   ("Muhasebe", {"kasa", "gider", "cari", "cek", "rapor", "defter", "aktarim", "muhasebe", "aykapanis"}),
                   ("Eğitim", {"egprog", "eggun", "egpt"}),
                   ("Bütçe ve analiz", {"takip", "personel", "butce", "kayitucreti", "sozlesmetakvimi", "harcama", "firma", "satis", "sabit", "ikazlar"}),
                   ("Ürün satışı ve stok", {"urunsatis", "stok"}),
                   ("Yemekhane", {"ymbugun", "ymkabul", "ymdepo", "ymfatura", "ymfiyat", "ymmenu", "ymmaliyet", "ymporsiyon", "ymayar"}),
                   ("Veri ve ayarlar", {"yukle", "kurum", "merkez", "gruplar", "faturalar", "kalemler", "kayit_ayar", "ayarlar"})]
YARDIM_KONULARI[1][1].add("satinalma")
YARDIM_KONULARI[2][1].add("yoklama")
YARDIM_KONULARI[2][1].add("servis")
YARDIM_ORNEK_SORULARI = (("yanlış girilen tahsilatı nasıl düzeltirim?", "tahsilat"), ("puantaj nasıl kesinleştirilir?", "egpt"),
                         ("bir faturanın grubunu nasıl değiştiririm?", "gruplar"), ("fatura nasıl yüklenir?", "yukle"),
                         ("ders programı nasıl hazırlanır?", "egprog"), ("ürün nasıl teslim edilir?", "urunsatis"), ("depoda ne kadar mal var?", "ymdepo"))
