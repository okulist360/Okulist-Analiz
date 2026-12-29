# Tüm hakları Dijital Eğitim'e aittir.
import pandas as pd

from dosya_aktar import Hata, bos, oku, sutun_esle


def sablon(sutunlar, ornekler=()):
    import kayit_aktarim as ka
    return ka.xlsx({"İçe aktarma": pd.DataFrame(list(ornekler), columns=list(sutunlar))})


def bolum(anahtar_, sutunlar, zorunlu, ornekler, isle, baslik="Excel / CSV dosyasından içe aktar", aciklama=None, con=None):
    import streamlit as st

    import kayit_sayfalar as kys
    with st.expander("📥 " + baslik):
        st.caption((aciklama + " " if aciklama else "") + "Şablonu indirip doldurun; sütun başlıklarını değiştirmeyin. İçe aktarma yeni kayıtları ekler, "
                   "aynı adlı kaydı günceller; dosyada olmayan kaydı silmez. Boş bırakılan hücre mevcut değeri değiştirmez.")
        st.download_button("⬇️ Şablonu indir (Excel)", sablon(sutunlar, ornekler), file_name=f"sablon_{anahtar_}.xlsx", mime=kys.XLSX, key=f"da_sablon|{anahtar_}")
        dosya = st.file_uploader("Doldurulmuş dosya (.xlsx ya da .csv)", type=["xlsx", "csv"], key=f"da_dosya|{anahtar_}" + kys.G())
        if dosya is None:
            return
        try:
            df, yoksayilan = sutun_esle(oku(dosya.getvalue(), dosya.name), sutunlar, zorunlu)
        except Hata as e:
            st.error(str(e))
            return
        if df.empty:
            st.warning("Dosyada dolu satır yok.")
            return
        if yoksayilan:
            st.caption(":orange[Tanınmayan sütunlar yok sayıldı: " + ", ".join(yoksayilan[:8]) + "]")
        st.caption(f"{len(df)} satır okundu. İlk satırlar:")
        st.dataframe(df.head(15).map(lambda v: "" if bos(v) else str(v)), hide_index=True, width="stretch")
        st.warning(f"Dosya henüz kaydedilmedi. Kaydetmek için aşağıdaki **{len(df)} satırı içe aktar ve kaydet** düğmesine basın "
                   "(sayfanın altındaki tablonun “Kaydet” düğmesi dosyayı kaydetmez).")
        if st.button(f"📥 {len(df)} satırı içe aktar ve kaydet", type="primary", key=f"da_aktar|{anahtar_}" + kys.G()):
            tamam, sonuc = kys.dene(isle, df, baglanti=con)
            if tamam:
                st.session_state["kayit_ileti"] = sonuc or "İçe aktarıldı."
                kys.yenile()
        return True
