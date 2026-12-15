"""pandas ortak ayarı.

pandas 3 metin sütunlarını varsayılan olarak pyarrow tabanlı tutar; metin sütununda gruplama (min / max vb.)
pyarrow'un imzasız "acero / dataset / csv" parçalarını yükler. Windows 11'deki Akıllı Uygulama Denetimi bu
imzasız dosyaları ara sıra engelliyor (17.11.2026: Satış Analizi sayfasında görüldü). Metin sütunlarını
klasik (object) biçimde tutmak bu parçalara hiç ihtiyaç bırakmaz; sonuçlar aynıdır.
Her modül pandas'ı içe aktardıktan hemen sonra bu modülü içe aktarır (ayar bir kez uygulanır).
"""
import warnings

import pandas as pd

try:
    with warnings.catch_warnings():
        warnings.simplefilter("ignore")
        pd.set_option("future.infer_string", False)
except (KeyError, ValueError, AttributeError):   # seçenek olmayan pandas sürümleri (2.x öncesi ya da 4.x)
    pass
