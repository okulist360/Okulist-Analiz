# Tüm hakları Dijital Eğitim'e aittir.
import re
import unicodedata
from datetime import date

import kayit_belge as kb
import kayit_muhasebe as km
import kayit_vt as kv

METIN_AYAR, ODEME_AYAR = "hatirlatma_metni", "hatirlatma_odeme"
METIN_SINIRI, ODEME_SINIRI = 4000, 400
VARSAYILAN_METIN = (
    "Sayın {veli},\n\n"
    "Öğrencimiz {ogrenci} için düzenlenen ödeme planında, vadesi geçmiş ve kayıtlarımızda henüz ödenmemiş görünen taksitlerin dökümü "
    "aşağıda bilginize sunulmuştur.\n\n"
    "Ödemenizi yaptıysanız bu yazıyı dikkate almamanızı rica ederiz. Kayıtlarımızla aranızda bir farklılık olduğunu düşünüyorsanız ya da "
    "ödeme planı hakkında görüşmek isterseniz okulumuzun muhasebe birimiyle görüşebilirsiniz.\n\n"
    "İlginiz ve desteğiniz için teşekkür ederiz.")
VARSAYILAN_ODEME = "Ödemelerinizi okulumuzun muhasebe birimine ya da kurumumuzun banka hesabına yapabilirsiniz."
YER_TUTUCULAR = ("{veli}", "{ogrenci}", "{toplam}", "{okul}", "{tarih}")
_EK = (r"(?:l[ae]r|l[iu][kg]?|s[iu]z|c[iu]|s[ae]l|name|y?k[ae]n|[iu]?m|[iu]?n|[iu]z|[yns]?[aeiu]|[dt][aei]n?|[dt][iu]r|y?l[ae]|k[iu]|c[ae]|m[iu]s|s[ae]|"
       r"l[ae][nst]\w*|y[iu]z|y[iu]m|d[iu][kr]\w*)")
_kok = lambda *k: rf"\b(?:{'|'.join(k)})(?!at){_EK}{{0,7}}\b"
_HARIC = r"(?!ed[ei]|edip|et|icin\b|cizelge|numara|form|liste|sistem|ekran|program|defter|kart)"
_NOKTA = r"\.(?=\d)|(?<=\d)\.(?!\d)"
_AYRAC = rf"(?:[^\w.!?]|{_NOKTA})+"
_ARA = rf"(?:{_AYRAC}{_HARIC}\w+){{0,2}}{_AYRAC}"
_ARA5 = rf"(?:{_AYRAC}{_HARIC}\w+){{0,5}}{_AYRAC}"
_ARA3 = rf"(?:{_AYRAC}\w+){{0,3}}{_AYRAC}"
_ARA5_HEP = rf"(?:{_AYRAC}\w+){{0,5}}{_AYRAC}"
_ARA8 = rf"(?:{_AYRAC}{_HARIC}\w+){{0,8}}{_AYRAC}"
_CUMLE = rf"(?:[^.!?]|{_NOKTA})*?"
_TAKIBE = (r"(?:basl(?!ik|ig)|gec(?!ik)|al(?!t|ay|bum|fabe|erji)|kon(?!us|ser|fer|tr|tenj|ak|um|ya\b)|koy|ver(?!gi|im|iler(?!ek))|gi[dt]|dus(?!un(?!ce\b))|sevk|intikal|ugra|gir(?!is)|maruz|sok(?!ak)|cikar|ilet(?!isim)|hazirla|devr(?!ede(?:\b|ki|dir))(?:ed[ie]|et|ol|al))\w*")
_HAK = r"\bhak(?:k(?!inda)\w*|lar\w*|\b)"
_YASA = r"\b(?!(?:kanuni|yasal) (?:temsilci|vasi)(?!\w*miz))(?:yasa(?![km])|kanun|hukuk)\w*"
_YASA_ILE = (rf"(?:{_HAK}|\bislem|\byetki|\bhareket|\bgereken|\btakibat|\bsurec|\byol(?!cu)|\byaptirim|\btahsil|\bhesa[bp]\w* (?:sor|ver)|\btedbir|\bsorumlu"
             rf"|\bbasvur|\bgereg(?:i|ini|inin)(?!{_AYRAC}odeme\w* yap\w*{_ARA3}(?:makbuz|fatura|dekont|belge)){_ARA}yap|\bcevap ver|\bceza|\bsonuc|\bonlem)")
_HAKKIMIZ = rf"(?:(?!\bhak(?:ki|lari)niz){_HAK}|\b(?:yasal|hukuki|kanuni|dava|talep|her turlu){_ARA}hak(?:k(?!inda)|lar|\b)\w*)"
_TEMSILCI = r"\b(?!yasal (?:temsilci|vasi)(?!ler\b|\w*miz|\w* ara)\w)"
_DERSE_ALINMA = r"\bders(?:ler)?(?:in)?e alinma\w*"
_ENGELLI = r"\b(?:izin ver(?:il)?m(?:e(?!si|k|li)|iy|ez)|engel(?!li)|yasak|mumkun (?:degil|olma)|durdur|son(?:a er| ver))"
_YERE = r"\b(?:ders|sinif|okul|sinav|servis|yemek|etut|etkinli|kurs)\w*(?<![dt])[ea]\b"
_ALINMAZ = r"al(?:in)?(?:a?m(?:iy|az|ay(?![ia]\b)|ad|am)|masin(?:lar)?\b)"
_ARA_OGRENCI = rf"(?:{_AYRAC}(?!odeme|para|nakit|ucret|tutar|cek|senet|taksit|bagis|fark|gise|vezne|kasa)\w+){{0,3}}{_AYRAC}"
_KAYIT = r"\bkay(?:d[iu](?!r)|it(?!li))\w*"
_ISLEM_YAP = rf"islem\w*{_ARA3}(?:yap|basla|uygula|yurut|gec(?!ik|en|mis))"
_OKUL_DEGIL = "".join(rf"(?<!{x} )" for x in ("basari", "devam", "devamsizlik", "gelisim", "etkinlik", "ogrenci", "servis", "kurs", "ders", "odev"))
_BAS = r"(?:^|(?<=[.!?])(?<!\d\.))"
_POLISE = r"\b(?:emniyete|(?:polis|emniyet|jandarma|karakol)\w*(?: (?:mudurlug|amirlig|komutanlig|merke)\w*)?(?<![dt])[ea])\b"
_POLISE_GIDECEK = rf"{_POLISE}{_ARA3}gidecek(?:tir|ler)?\b"
_OKUL_OZNE = r"\b(?:ogrenci(?:ler|miz|lerimiz)|sinif(?:lar|imiz|larimiz)|ogretmen(?:ler|imiz|lerimiz)|kulub(?:u|umuz)|izci(?:ler|lerimiz))\b"
_BORC_SOZU = (r"\b(?:borc|bakiye|alaca[gk]|sene[dt]|taksit|ode(?!v)|gecik|dosya|durum|konu(?!l)|mesele|evrak|tutanak|sikayet|avukat|vekil|yonetic|mudur(?!lug)|muhasebe\w* gid|"
              r"icra|hac[iz]z|bildir(?!in)|maas|kesinti|hatirlat|uyar|ad(?:iniz|inizi|iniza)\b|ism?iniz|hakk?(?:iniz|imiz)|aleyh|siz(?:i[nm]?|inle|e|den|de|ler\w*)?\b|yuzunden|patron|ucretiniz|kalan tutar|bu is\b|isiniz\b)")
_ISYERINE_BELGE = rf"\b(?:isveren|is ?yer)\w*(?<![dt])[ea]\b{_ARA3}gonderil(?:ecek|en) (?:makbuz|fatura|belge|dekont|form)"
_BELGE_OLAGAN = r"\b(?:(?:yaz|iste|al|gonder|doldur|imzala|sor|ara|ulastir|sakla|getir|kontrol ed)\w*(?:iniz|unuz)|bekliyoruz|ekte(?:dir)?|ulasti(?:ysa)?|ulasmadi(?:ysa)?)\b"
_VELIYE = r"\b\w{2,}[iu]n[iu]z\b"
_GIDECEK_SEY = rf"{_POLISE_GIDECEK} (?!(?:ve|veya|ile|ancak|fakat|cunku|icin|bu|ogrenci\w*|sinif\w*|ogretmen\w*|grup\w*|izci\w*)\b)\w"
_GOSTERILEN = {"polise bildirme": rf"{_POLISE_GIDECEK}|{_POLISE}{_ARA3}ver(?:ilen|dig)\w*", "işverene bildirme": rf"{_ISYERINE_BELGE}\w*"}
YASAK_IFADELER = {
    "ihtar": _kok("ihtar", "ihbar") + r"|\bihtarat", "faiz": _kok("faiz", "fayiz"), "gecikme zammı": r"\bgecikme zam", "gecikme cezası": r"\bgecikme ceza", "gecikme tazminatı": r"\bgecikme tazminat", "yasal": _TEMSILCI + _kok("yasal") + r"|\byasal(?:islem|taki|yol)|\byasa yol",
    "hukuki": _kok("hukuk") + r"|\badli (?:makam|merci|yol|islem|takip|surec|kovusturma|sorusturma)", "cezai şart / müeyyide": r"\bcezai", "takibat": r"\btakibat",
    "kanuni yol": rf"\bkanuni(?:{_ARA5})taki[bp]|\bkanuni(?:{_ARA})(?:yol|islem|surec)",
    "yasa / kanun gereği işlem": rf"{_YASA}{_CUMLE}{_YASA_ILE}|{_YASA_ILE}{_CUMLE}{_YASA}", "haklarımız saklıdır": rf"{_HAKKIMIZ}{_CUMLE}\bsakli|\bsakli\w*{_CUMLE}{_HAKKIMIZ}|\bmahfuz|\bfazlaya iliskin(?:{_AYRAC}\w+){{0,4}}{_AYRAC}hak(?:k|lar|\b)",
    "suç duyurusu": r"\bsuc ?duyuru", "tebligat": r"\btebligat", "varlık şirketi": r"\bvarlik (?:yonetim\w* )?sirket",
    "kayıt silme": rf"\bkayd[iu](?!r)\w*{_ARA3}sil(?!g|ah|si|ik)\w*"
                   rf"|\bkayit(?!li)(?! (?:form|belge))\w*(?:{_AYRAC}\w+)?{_AYRAC}sil(?!g|ah|si|ik)\w*",
    "derse almama": r"\bders(?:ler)?(?:in)?e al(?:in)?(?:a?m(?:iy|az|ay(?![ia]\b)|ad|am)|masin(?:lar)?\b)"
                    rf"|{_DERSE_ALINMA}{_CUMLE}{_ENGELLI}|{_ENGELLI}{_CUMLE}{_DERSE_ALINMA}", "protesto": r"\bprotesto", "kanun yolu": r"\bkanun yol", "icra": _kok("icra") + r"|\bicrataki", "avukat": _kok("avukat"),
    "dava": _kok("dava"), "mahkeme": _kok("mahkeme"), "haciz": _kok("haciz") + r"|\bhacz", "gecikme bedeli / farkı": r"\bgecikme (?:bedel|fark)", "ödeme emri": r"\bodeme em(?:ri|irl)",
    "takip başlatma": rf"\btakibe{_ARA5_HEP}{_TAKIBE}|\btakib(?:ata|imiz\w*){_ARA}{_TAKIBE}"
                      rf"|\btaki[bp]\w*{_ARA8}basl(?!ik|ig)\w*|\b(?:hakkinizda|aleyhin\w*){_ARA5_HEP}taki[bp]\w*|\bhakkinda{_ARA5_HEP}taki[bp]\w*\b(?! (?:form|cizelge|kart)\w*{_ARA3}(?:doldur|imzala|teslim|ekte))|\btaki[bp]\w* (?:dosya|masraf|yol(?!cu|da[sn]))\w*|\btaki[bp]\w*{_ARA}(?:islem|talep|taleb|aci(?!s)|aca|acm|ugra|bulun)\w*|(?<!basari )(?<!devam )(?<!devamsizlik )(?<!gelisim )(?<!etkinlik )(?<!ogrenci )(?<!servis )(?<!kurs )\b(?:taki(?:p|pler|bi|bine|be){_ARA}yap(?!abil|in\b|iniz)|taki[bp]\w*{_ARA}(?:gec(?!ik|en|mis)|ver[ie](?!le?r[ie])|al[iu]n|kon[ud]))\w*|\bilamsiz",
    "takip altında": rf"\btakipte(?:dir|yiz|siniz)?\b(?! kal(?:in|iniz|mak|abil\w*)?\b)|\btakip alt|{_OKUL_DEGIL}\btaki[bp]\w*(?:{_AYRAC}\w+)?{_AYRAC}sur(?:er|uyor|ecek|mek|du)|{_OKUL_DEGIL}\btakip (?:karar|al(?:iyor|iri[zm]|aca|di))|{_OKUL_DEGIL}\btaki[bp]\w*{_ARA}devr(?:ed|et|ol)"
                     rf"|{_OKUL_DEGIL}\btaki[bp]\w* icin{_ARA3}{_ISLEM_YAP}",
    "yasal temsilci sıfatı": rf"\b(?:kanuni|yasal) (?:temsilci|vasi)\w* sifat\w*{_ARA5_HEP}(?:tahsil|basvur|islem|talep|iste|hareket)",
    "mevzuat gereği işlem": rf"\bmevzuat\w*{_CUMLE}\b(?:{_ISLEM_YAP}|yaptirim|ceza|tedbir|tahsil(?!at)|gereken{_ARA}yap)|\bislem(?! (?:makbuz|belge|dekont|numara|saat|fis))\w*{_ARA3}mevzuat\w* (?:geregi|uyarinca|cercevesinde|kapsaminda|dogrultusunda)",
    "resmî işlem": rf"\bresmi (?:{_ISLEM_YAP}|surec|yol|taki[bp]|(?:makam|merci)\w*{_ARA3}(?:basvur|bildir|ilet|gid|git))",
    "kayıt iptali": rf"{_KAYIT}{_ARA3}iptal (?:ed(?!ebilirsin|in)|et(?!mek|tirebil)|ol|say)|{_KAYIT}{_ARA3}(?:dondurul|dondurur|donduraca|feshed)|{_KAYIT}{_ARA3}yenile(?:n)?(?:me(?:z|yiz|yec(?!ekse))|mi[yi])",
    "öğrenciyi almama": rf"{_YERE}{_ARA_OGRENCI}{_ALINMAZ}", "ilişik kesme": rf"\bilis(?:ik|ig)\w*{_ARA3}kes",
    "karne / belge vermeme": rf"\b(?:karne|diploma|transkript|ogrenci belge)\w*{_ARA3}ver(?:il)?(?:me(?:z|yec|yiz)|mi[yi])", "tazminat": r"\btazminat",
    "ceza / yaptırım": rf"\byaptirim|\bceza\w*{_ARA}(?:uygula|kes(?!in)|al[iu]n|ode|yansi|ekle)", "kefil": rf"\bkefil\w*{_ARA5_HEP}(?:basvur|bildir|yonel|gid|git|ilet|talep|iste|tahsil|ara(?:r|n|y))",
    "senedi işleme koyma": rf"\bsene[dt]\w*{_ARA3}isleme{_ARA}(?:kon|koy|al)", "bloke": rf"\bbloke|\bel kon(?:ul|ur|aca)|\bmaas\w*{_ARA3}(?:kesinti|kesil)", "kredi sicili": r"\bkredi (?:sicil|not|puan)", "muaccel": r"\bmuaccel",
    "vekil": r"\bvekil(?:imiz|ler)", "arabulucu": r"\barabulucu", "noter": _kok("noter"), "temerrüt": r"\btemerru",
    "adliye / savcılık / yargı": _kok("adliye", "savci") + r"|(?<!\bon )" + _kok("yargi", "yargic", "yargitay"), "vade farkı": r"\bvade ?fark",
    "vekalet ücreti": r"\bvekalet ucret", "hakem heyeti": r"\bhakem heyet", "kara liste": r"\bkara liste",
    "öğrenciyi engelleme": rf"{_YERE}{_ARA_OGRENCI}(?:gire(?:mez|miy|meyec)|kati?la(?:maz|mayac|miy)|gelemez)(?!s)|{_YERE}{_ARA_OGRENCI}gir(?:me|is)\w*{_ARA}{_ENGELLI}|{_YERE} gelmesin(?:ler)?\b"
                          rf"|\bokul\w*{_ARA3}uzaklas(?:tir)?\w*|\b(?:servis|yeme[kg]|etut|kurs|etkinli|kulup|hizmet)\w*{_ARA3}(?:(?:yararlan|faydalan|kullan|katil)ama(?:z|yac)|(?:yararlan|faydalan|kullan)diril?ma(?:z|yac))(?!s)",
    "yemek / servis kesme": rf"\b(?:yeme[kg]|servis|kahvalti|etut)\w*{_ARA3}(?:veril?meyec|kesil(?:ir|ec|mekt)|durdur)|\bogrenci\w*{_CUMLE}\b(?:yemek|servis)\w*{_ARA3}veril?mez",
    "belgeyi teslim etmeme": rf"\b(?:karne|diploma|transkript|ogrenci belge)\w*{_ARA3}(?:teslim (?:edil?me(?:z|yec)|etme(?:z|yec))|alikon|alinama(?:z|yac))",
    "sözleşme feshi": r"\bfes(?:h[ie]|ih)\w*", "gecikme ücreti": r"\bgecikme (?:ucret|masraf)",
    "alacağı devretme": rf"\b(?:tahsilat|alacak|faktoring) (?:\w+ )?(?:sirket|buro|kurulus)|\bfaktoring|\btemlik|\b(?:alaca[gk]|borc|dosya)\w*{_ARA5}(?:sirket|buro|banka|ucuncu)\w*{_ARA}devr(?:ed|et|ol)",
    "işverene bildirme": rf"\b(?:isveren|is ?yer)\w*(?<![dt])[ea]\b{_ARA3}(?:bildir|haber|yazi (?:yaz|gonder)|yaz(?:ar|ac|il)|ilet|gonder(?!il(?:ecek|en) (?:makbuz|fatura|belge|dekont|form))|basvur)|\bisveren\w*{_ARA3}(?:bilgilendiri|haberdar ed)"
                       rf"|{_BAS}(?={_CUMLE}{_ISYERINE_BELGE})(?:(?={_CUMLE}{_BORC_SOZU})|(?!{_CUMLE}{_BELGE_OLAGAN}))",
    "şerh / tapu": r"\bserh(?!at)\w*|\btapu(?:nuz|ya|su|lar|da)\w*|\btapu (?:kayd|sicil|mudur(?!\w* (?:yan|karsi|arka|bitisi[gk])\w*(?:nda|nde|gin))|uzerin|iptal|devr)|\bipotek",
    "senedi bankaya verme": rf"\bsene[dt]\w*{_ARA3}banka(?:ya|miza|lara|sina|larina)\b{_ARA}(?:ver|gonder|devr|ilet|teslim|birak)|\btahsile (?:ver|kon|koy|gonder|birak)",
    "borcun tamamını isteme": rf"\b(?:borc|bakiye|taksit|ucret|alaca[gk])\w*{_ARA3}(?:tamami|tumu|hepsi)\w*{_ARA3}(?:isten(?:ir|ec|mekt)|isteriz|isteyec|istiyor|talep ed)",
    "gerekli işlem": rf"(?<!icin )\bgerek(?:li|en)\b{_ARA}(?:islem|adim|girisim|tedbir)\w*{_ARA}(?:basla(?!ya[bn])|yap(?:il(?:ac|ir|mak)|ac)|uygula|at(?:il|ac)|al(?:in|ac)|yurut)",
    "son uyarı": rf"\bson (?:uyari|ikaz|sans)|\bson (?:kez|defa){_ARA3}(?:uyar|ikaz|hatirlat|bildir|bilgilend|duyur|iste|bekl|rica|talep|soyl|yaz[iı]yor|sure|cagri)(?!\w*(?:d[iu]g[iu]|t[iu]g[iu]))",
    "polise bildirme": rf"{_POLISE}{_ARA3}(?:bildir|ilet|haber|sikayet|basvur|ver(?!ilen |dig)|gid(?!ecek(?:tir|ler)?\b)|git)|\b(?:polis|jandarma)\w* cagir"
                       rf"|{_BAS}(?={_CUMLE}{_POLISE_GIDECEK})(?:(?!{_CUMLE}{_OKUL_OZNE}{_CUMLE}{_POLISE_GIDECEK})|(?={_CUMLE}(?:{_BORC_SOZU}|{_GIDECEK_SEY})))"
                       rf"|{_BAS}(?={_CUMLE}{_POLISE}{_ARA3}ver(?:ilen |dig))(?={_CUMLE}(?:{_BORC_SOZU}|{_VELIYE}))",
    "şikâyet etme": r"\bsikayet (?:ed(?:ece[gk]|er(?:iz|im)|il(?:ir|ec|mek)|iyor)|olun(?:ur|ac))|\bsikayet(?:ci|te) (?:ol(?:ur|ac)|bulun(?:ur|ac))",
    "okuldan çıkarma": r"\bokul\w*dan (?:at(?:il(?:ir|ac|mak)|ar[iı]z|ac)|cikar(?:il(?:ir|ac|mak)|ir[iı]z|ac)|kov)" + rf"|\bservis\w*{_ARA_OGRENCI}bin(?:dir(?:il)?me(?:z|y)|emez(?!s))|\bkayd(?:i|iniz|inizi|ini)\w* (?:dusur(?:ul|ur|ec)|yap(?:il)?ma(?:z|yac))",
    "sözleşmeyi sona erdirme": rf"\b(?:sozlesme|kayd|ilisk)\w*{_ARA3}(?:sona erdir(?!mek|ebil)|sonlandir(?!mak|abil))",
    "ek ücret isteme": rf"\b(?:ek|ilave) (?:ucret|bedel|tutar)\w*{_ARA}(?:talep ed(?:il(?:ir|ec)|er|ec)|eklen(?:ir|ec))|\bgeciken\w*{_ARA5_HEP}(?:ek|ilave|fazla) (?:ucret|bedel|tutar)",
    "sicile işleme / ilan": rf"\bfindeks|\bborclu\w*{_ARA3}ilan ed|\bsicil\w*{_ARA}isle(?:n(?:ir|ec)|r|yec)|\bkarne\w*{_ARA3}goster(?:il)?me(?:z|yec)",
    "sonucuna katlanma": rf"\bsonuc\w*{_ARA}katlan",
}


def denetlenen(metin_, odeme_):
    return (metin_ or "") + " . " + (odeme_ or "")


def yabanci_harf(m):
    return any(c.isalpha() and not c.isascii() and c != "ı" for c in unicodedata.normalize("NFKD", m or ""))


YABANCI_HARF = "Yazıda Türkçe klavyede olmayan bir harf var; lütfen Türkçe klavyeyle yeniden yazın."


def cok_uzun(metin_, odeme_):
    for ad, m, sinir in (("Yazı metni", metin_, METIN_SINIRI), ("Ödeme bilgisi satırı", odeme_, ODEME_SINIRI)):
        if len(m or "") > sinir:
            return f"{ad} çok uzun: en çok {sinir:,} karakter yazılabilir.".replace(",", ".")
    return None


def engel(metin_, odeme_):
    if ileti := cok_uzun(metin_, odeme_):
        return ileti
    cumle = [YABANCI_HARF] if yabanci_harf(denetlenen(metin_, odeme_)) else []
    if sozler := yasak_sozler(metin_):
        cumle.append(f"Hatırlatma yazısında şu sözler kullanılamaz: {sozler}. Bu sözlerin geçmediği nazik bir cümle yazın.")
    if sozler := yasak_sozler(odeme_):
        cumle.append(f"Ödeme satırında kullanılamayan söz geçiyor: {sozler}. Şube adında bu söz varsa şube adını yazmayın; banka adı, şube kodu ve IBAN yeterlidir.")
    return " ".join(cumle) or None


def metin(con):
    return (kv.ayar(con, METIN_AYAR) or "").strip() or VARSAYILAN_METIN


def odeme_satiri(con):
    v = kv.ayar(con, ODEME_AYAR)
    return VARSAYILAN_ODEME if v is None else v.strip()


def kaydet(con, k, metin_, odeme_):
    kv.izin_iste(k, "yonetim")
    metin_ = (metin_ or "").replace("\r\n", "\n").strip()
    if ileti := engel(metin_, odeme_):
        raise ValueError(ileti)
    kv.ayar_yaz(con, METIN_AYAR, None if metin_ == VARSAYILAN_METIN else metin_, (k or {}).get("ad"))
    kv.ayar_yaz(con, ODEME_AYAR, (odeme_ or "").strip(), (k or {}).get("ad"))


_GORUNMEZ = "[\u00a0\u202f\u2007\u00ad\u034f\u061c\u180e\u200b-\u200f\u202a-\u202e\u2060-\u2069\ufe00-\ufe0f\ufeff]"
_BENZER = str.maketrans("авеёкмнопрстухгіїјѕһԁԛԝүӏ" "αβεζηικμνορτυχωγϲσς", "abeekmhonpctyxriijshdqwyl" "abezhikmvoptuxwyccc")


def _sade(m):
    s = unicodedata.normalize("NFKD", re.sub(_GORUNMEZ, "", m or ""))
    s = "".join(c for c in s if not unicodedata.combining(c)).lower().replace("ı", "i").translate(_BENZER)
    s = re.sub(r"(?<=\w)[-‐–'’_](?=\w)", "", s)
    return " ".join(s.split())


_OLAGAN = {"not er", "hac iz"}
_KOKLER = ("icra", "faiz", "haciz", "hacz", "dava", "avukat", "mahkeme", "ihtar", "ihbar", "noter", "protesto", "yasal", "hukuk", "takip", "takib", "adliye", "savci", "tebligat", "temerrut",
           "muaccel", "arabulucu", "tazminat", "yaptirim")
_BOLUNMUS = re.compile(r"\b(?:" + "|".join(" ?".join(p) for p in _KOKLER) + ")")
_BOLUNMUS_EK = {"da va": re.compile(r"\b|ci|ya|yi|lar|niz|miz"), "haci z": re.compile(r"(?![aeiu])")}


def _birlestir(x):
    ek = _BOLUNMUS_EK.get(x[0])
    return x[0] if x[0] in _OLAGAN or (ek and not ek.match(x.string, x.end())) else x[0].replace(" ", "")


_RAKAM_HARF = str.maketrans("013457@$¢€", "oieastasce")
_HARFLI = re.compile(r"(?<![\w@$¢€])(?=[\w@$¢€]*[^\W\d_])(?=[\w@$¢€]*[\d@$¢€])[\w@$¢€]+")
_ICTEKI = re.compile(r"(?<=[^\W\d_])[^\w\s]{1,9}(?=[^\W\d_])|(?<=[^\W\d_])[)\]}\"”»>]+(?!\w)|(?<!\w)[(\[{\"“«<]+(?=[^\W\d_])")
_BICIM = re.compile(r"</?[a-zA-Z][^<>\n]{0,40}>")
_ARADAKI = re.compile(r"(?<=[^\W\d_]) [-–—*/|+~_=•·#&.,:;]{1,3} (?=[^\W\d_])")
_BITMIS = re.compile(r"((?:[rz]s[ıiuü]n[ıiuü]z|yors?un?u[zm]|[ae]r[ıi]z|[ıiuü]r[ıiuü]z|[ıiuü][lnr][ıiuü]r|[ae]c[ae][kğ](?:t[ıi]r|[ıi]z)|m[ae]kt[ae](?:d[ıi]r|y[ıi]z)|[mt][ıiuü]?[şs]?t[ıiuü]r|[td]edir))[ \t]*\n(?=\s*[A-ZÇĞİÖŞÜ][a-zçğıöşü])")


def _bulunanlar(m):
    m = _BITMIS.sub(r"\1.\n", (m or "").replace("\r\n", "\n"))
    ayri = re.sub(rf"(?<=\w)(?:[-‐–'’_]|{_GORUNMEZ})+(?=\w)", " ", m or "")
    bitisik = re.sub(r"(?<=[^\W\d_])[.,;:+|~^=·•—\-_*/]{1,3}(?=[^\W\d_])", "", m or "")
    sonuc = _ara(m)
    for diger in (ayri, bitisik):
        if diger != (m or ""):
            sonuc += [x for x in _ara(diger) if x[0] not in {a for a, _ in sonuc}]
    sade = _sade(m)
    kok = lambda s: _BOLUNMUS.sub(_birlestir, s)
    bilinen = {sade, ""}
    for diger in (kok(sade), *(kok(_sade(x)) for x in (_ICTEKI.sub("", m), _BICIM.sub("", m), _ARADAKI.sub(" ", m), _HARFLI.sub(lambda x: x[0].translate(_RAKAM_HARF), m)))):
        if diger not in bilinen:
            bilinen.add(diger)
            sonuc += [x for x in _ara(diger) if x[0] not in {a for a, _ in sonuc}]
    tekli = re.sub(r"(?!(?<=\bicr)aat)([^\W\d_])\1+", r"\1", sade)
    if tekli != sade:
        sonuc += [(ad, x[0]) for ad in _KOK_ADLARI if ad not in {a for a, _ in sonuc} and (x := re.search(YASAK_IFADELER[ad], tekli))]
    return sonuc


_KOK_ADLARI = ("ihtar", "faiz", "icra", "avukat", "dava", "mahkeme", "haciz", "noter", "takibat", "tebligat", "adliye / savcılık / yargı")


def _ara(m):
    ham = [w for w in re.split(r"\s+", re.sub(_GORUNMEZ, "", m or "")) if _sade(w)]
    sade = [_sade(w) for w in ham]
    s, bitis = " ".join(sade), []
    for w in sade:
        bitis.append((bitis[-1] + 1 if bitis else 0) + len(w))
    aralikli = re.sub(r"\b(?:\w[ .]){3,}\w\b", lambda x: re.sub("[ .]", "", x[0]), s)
    sonuc = []
    for ad, desen in YASAK_IFADELER.items():
        if x := re.search(desen, s):
            if x.start() == x.end():
                x = re.compile(_GOSTERILEN[ad]).search(s, x.start())
            ilk, son = (next(i for i, b in enumerate(bitis) if b >= n) for n in (x.start() + 1, x.end()))
            sonuc.append((ad, " ".join(ham[ilk:son + 1]).strip(".,;:!?()“”\"'")))
        elif aralikli != s and re.search(desen, aralikli):
            sonuc.append((ad, ad))
    return sonuc


def yasak_ifadeler(m):
    return [ad for ad, _ in _bulunanlar(m)]


def yasak_sozler(m):
    return ", ".join(dict.fromkeys(f"“{soz}”" for _, soz in _bulunanlar(m)))


def uygunsuz(con):
    if ileti := cok_uzun(metin(con), odeme_satiri(con)):
        return f"{ileti} Yazı basılmadı; Kayıt ayarları › Sözleşme ve senet metni › “Veli borç hatırlatma yazısı”nı kısaltın."
    if yabanci_harf(denetlenen(metin(con), odeme_satiri(con))):
        return f"{YABANCI_HARF} Yazı basılmadı; Kayıt ayarları › Sözleşme ve senet metni › “Veli borç hatırlatma yazısı”nı düzeltin."
    sozler = yasak_sozler(denetlenen(metin(con), odeme_satiri(con)))
    return ("Hatırlatma yazısında kullanılamayan sözler var: " + sozler + ". Yazı basılmadı; Kayıt ayarları › Sözleşme ve senet metni › “Veli borç "
            "hatırlatma yazısı”nda metni gözden geçirin."
            + (" Söz ödeme satırındaki şube adındaysa şube adını yazmayın; banka adı, şube kodu ve IBAN yeterlidir." if yasak_sozler(odeme_satiri(con)) else "")) if sozler else None


def gecikmis_veliler(con, sirket_id, sube_idler=None, bugun=None):
    acik = km.taksit_durumu(con, sirket_id=sirket_id, yalniz_acik=True, sube_idler=sube_idler, bugun=bugun)
    g = acik[acik["gecikme"] > 0]
    veli = {}
    for vid, ad, ogr, kalan in zip(g["veli_id"].tolist(), g["veli"].tolist(), g["ogrenci"].tolist(), g["kalan"].tolist()):
        x = veli.setdefault(int(vid), [ad, {}, 0])
        x[1][ogr] = None
        x[2] += int(kalan)
    return sorted(((vid, f"{ad} · {', '.join(ogr)} · {kv.tl(t)} TL") for vid, (ad, ogr, t) in veli.items()), key=lambda t: t[1])


def _doldur(m, yer):
    for a, v in yer.items():
        m = m.replace("{" + a + "}", v)
    return m


def bloklar(con, sirket_id, veli_id, sube_idler=None, bugun=None):
    if engel := uygunsuz(con):
        raise ValueError(engel)
    bugun = bugun or date.today()
    acik = km.taksit_durumu(con, sirket_id=sirket_id, veli_id=veli_id, yalniz_acik=True, sube_idler=sube_idler, bugun=bugun.isoformat())
    g = acik[acik["gecikme"] > 0].sort_values(["vade", "ogrenci"])
    if g.empty:
        raise ValueError("Bu velinin geciken taksiti yok.")
    s = con.execute("SELECT su.id, su.sirket_id, COALESCE(NULLIF(su.okul_adi, ''), su.ad) AS okul, si.ad AS sirket FROM sozlesmeler so "
                    "JOIN subeler su ON su.id = so.sube_id JOIN sirketler si ON si.id = su.sirket_id WHERE so.id = ?",
                    [int(g["sozlesme_id"].iloc[0])]).fetchone()
    okul = s["okul"] or s["sirket"]
    toplam = int(g["kalan"].sum())
    ogrenciler = ", ".join(dict.fromkeys(g["ogrenci"]))
    yer = {"veli": g["veli"].iloc[0], "ogrenci": ogrenciler, "toplam": kv.tl(toplam) + " TL", "okul": okul, "tarih": kb.tr_tarih(bugun.isoformat())}
    B = lambda m: {"m": m, "b": True, "c": True, "gri": True}
    satir = [[B("Öğrenci"), B("Sözleşme No"), B("Taksit"), B("Vade"), B("Gecikme (gün)"), B("Ödenmemiş (TL)")]]
    for r in g.itertuples():
        satir.append([r.ogrenci, {"m": r.no or "", "c": True}, {"m": kb.sira_adi(int(r.sira)), "c": True}, {"m": kb.tr_tarih(r.vade), "c": True},
                      {"m": str(int(r.gecikme)), "c": True}, {"m": kv.tl(int(r.kalan)), "sag": True}])
    satir.append([{"m": "TOPLAM", "span": 5, "b": True}, {"m": kv.tl(toplam), "sag": True, "b": True}])
    bl = kb._belge_basligi("ÖDEME HATIRLATMASI", {"id": s["id"], "sirket_id": s["sirket_id"]}, s["sirket_id"], okul)
    bl.append(("p", f"Tarih: {yer['tarih']}", {}))
    for p in _doldur(metin(con), yer).split("\n\n"):
        if p.strip():
            bl.append(("p", p.strip(), {}))
    bl.append(("t", satir, [24, 16, 12, 14, 14, 20]))
    od = _doldur(odeme_satiri(con), yer)
    if od:
        bl.append(("p", od, {}))
    bl.append(("imza", "", f"Saygılarımızla,\n{okul}"))
    return bl


def toplu_bloklar(con, sirket_id, veli_idler, sube_idler=None, bugun=None, ilerleme=None):
    bl = []
    for i, vid in enumerate(veli_idler):
        if bl:
            bl.append(("pb",))
        bl += bloklar(con, sirket_id, vid, sube_idler, bugun)
        if ilerleme:
            ilerleme(i + 1, len(veli_idler))
    return bl
