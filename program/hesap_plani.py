# Tüm hakları Dijital Eğitim'e aittir.
import re

import butce

THP = {
    "100": "Kasa", "101": "Alınan çekler", "102": "Bankalar", "103": "Verilen çekler ve ödeme emirleri (-)",
    "108": "Diğer hazır değerler", "110": "Hisse senetleri", "118": "Diğer menkul kıymetler",
    "120": "Alıcılar", "121": "Alacak senetleri", "126": "Verilen depozito ve teminatlar", "127": "Diğer ticari alacaklar",
    "128": "Şüpheli ticari alacaklar", "129": "Şüpheli ticari alacaklar karşılığı (-)",
    "131": "Ortaklardan alacaklar", "135": "Personelden alacaklar", "136": "Diğer çeşitli alacaklar",
    "150": "İlk madde ve malzeme", "153": "Ticari mallar", "157": "Diğer stoklar", "159": "Verilen sipariş avansları",
    "180": "Gelecek aylara ait giderler", "181": "Gelir tahakkukları",
    "190": "Devreden KDV", "191": "İndirilecek KDV", "192": "Diğer KDV", "193": "Peşin ödenen vergiler ve fonlar",
    "195": "İş avansları", "196": "Personel avansları", "197": "Sayım ve tesellüm noksanları",
    "226": "Verilen depozito ve teminatlar (uzun vadeli)",
    "250": "Arazi ve arsalar", "251": "Yeraltı ve yerüstü düzenleri", "252": "Binalar", "253": "Tesis, makine ve cihazlar",
    "254": "Taşıtlar", "255": "Demirbaşlar", "256": "Diğer maddi duran varlıklar", "257": "Birikmiş amortismanlar (-)",
    "258": "Yapılmakta olan yatırımlar", "259": "Verilen avanslar",
    "260": "Haklar", "263": "Araştırma ve geliştirme giderleri", "264": "Özel maliyetler", "267": "Diğer maddi olmayan duran varlıklar",
    "268": "Birikmiş amortismanlar (-)", "280": "Gelecek yıllara ait giderler",
    "300": "Banka kredileri", "301": "Finansal kiralama işlemlerinden borçlar", "302": "Ertelenmiş finansal kiralama borçlanma maliyetleri (-)",
    "303": "Uzun vadeli kredilerin anapara taksitleri ve faizleri", "400": "Banka kredileri (uzun vadeli)",
    "401": "Finansal kiralama işlemlerinden borçlar (uzun vadeli)", "402": "Ertelenmiş finansal kiralama borçlanma maliyetleri (uzun vadeli) (-)",
    "309": "Diğer mali borçlar", "320": "Satıcılar", "321": "Borç senetleri", "326": "Alınan depozito ve teminatlar",
    "329": "Diğer ticari borçlar", "331": "Ortaklara borçlar", "335": "Personele borçlar", "336": "Diğer çeşitli borçlar",
    "340": "Alınan sipariş avansları", "360": "Ödenecek vergi ve fonlar", "361": "Ödenecek sosyal güvenlik kesintileri",
    "368": "Vadesi geçmiş, ertelenmiş veya taksitlendirilmiş vergi ve diğer yükümlülükler", "369": "Ödenecek diğer yükümlülükler",
    "370": "Dönem kârı vergi ve diğer yasal yükümlülük karşılıkları", "380": "Gelecek aylara ait gelirler", "381": "Gider tahakkukları",
    "391": "Hesaplanan KDV", "392": "Diğer KDV", "397": "Sayım ve tesellüm fazlaları",
    "500": "Sermaye", "570": "Geçmiş yıllar kârları", "580": "Geçmiş yıllar zararları (-)", "590": "Dönem net kârı", "591": "Dönem net zararı (-)",
    "600": "Yurtiçi satışlar", "601": "Yurtdışı satışlar", "602": "Diğer gelirler", "610": "Satıştan iadeler (-)", "611": "Satış iskontoları (-)",
    "612": "Diğer indirimler (-)", "620": "Satılan mamuller maliyeti (-)", "621": "Satılan ticari mallar maliyeti (-)",
    "622": "Satılan hizmet maliyeti (-)", "623": "Diğer satışların maliyeti (-)",
    "630": "Araştırma ve geliştirme giderleri (-)", "631": "Pazarlama satış ve dağıtım giderleri (-)", "632": "Genel yönetim giderleri (-)",
    "640": "İştiraklerden temettü gelirleri", "642": "Vade gelirleri", "644": "Konusu kalmayan karşılıklar", "646": "Kambiyo kârları",
    "649": "Diğer olağan gelir ve kârlar", "653": "Komisyon giderleri (-)", "654": "Karşılık giderleri (-)", "656": "Kambiyo zararları (-)",
    "659": "Diğer olağan gider ve zararlar (-)", "660": "Kısa vadeli borçlanma giderleri (-)", "671": "Önceki dönem gelir ve kârları",
    "679": "Diğer olağandışı gelir ve kârlar", "680": "Çalışmayan kısım gider ve zararları (-)", "681": "Önceki dönem gider ve zararları (-)",
    "689": "Diğer olağandışı gider ve zararlar (-)", "690": "Dönem kârı veya zararı", "691": "Dönem kârı vergi ve diğer yasal yükümlülük karşılıkları (-)",
    "692": "Dönem net kârı veya zararı",
    "710": "Direkt ilk madde ve malzeme giderleri", "720": "Direkt işçilik giderleri", "730": "Genel üretim giderleri",
    "740": "Hizmet üretim maliyeti", "741": "Hizmet üretim maliyeti yansıtma hesabı", "750": "Araştırma ve geliştirme giderleri",
    "760": "Pazarlama satış ve dağıtım giderleri", "770": "Genel yönetim giderleri", "771": "Genel yönetim giderleri yansıtma hesabı",
    "780": "Finansman giderleri", "781": "Finansman giderleri yansıtma hesabı",
}


def liste(ekler=()):
    d = dict(THP)
    d.update(butce.KOD_ADI)
    for kod, ad in ekler:
        d[kod] = ad
    return sorted(d.items(), key=lambda x: [int(p) for p in x[0].split(".")])


def ad(kod, ekler=()):
    d = dict(liste(ekler))
    if kod in d:
        return d[kod]
    k = str(kod or "")
    while "." in k:
        k = k.rsplit(".", 1)[0]
        if k in d:
            return d[k]
    return d.get(k[:3], "")
