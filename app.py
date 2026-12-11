import os
import threading
import time

from flask import Flask, render_template, jsonify, redirect, url_for, request, send_file

from match_analyzer import (
    get_analysis, record_snapshot, get_stats, get_recent_picks, get_playable_picks,
    record_odds_tracking, get_dropping_odds, record_dropping_snapshot, get_dropping_performance,
    get_consensus_drops, record_consensus_snapshot,
    get_gunun_ozeti, record_ozet_snapshot, get_ozet_performance,
    record_kupon_fill, get_kupon_active, get_kupon_performance,
    get_vip_kupon_candidates, record_vip_kupon, get_vip_kupon_active, get_vip_kupon_performance,
    to_local_full_str,
    to_local_str,
    get_reverse_flip_performance, record_source_accuracy_cache,
    get_surprise_candidates, record_surprise_snapshot, get_surprise_performance,
    get_oracle_comparison_cached, record_oracle_comparison_cache, get_oracle_vs_volkano_performance,
    get_oracle_vs_volkano_performance_by_tier, get_oracle_vs_volkano_performance_by_edge,
    get_favorite_comparison_performance,
    get_oracle_confident_performance, get_oracle_confident_performance_by_edge,
    get_oracle_log_stats, ORACLE_LOG_FILE, record_oracle_log_results, get_oracle_log_success_summary,
    get_oracle_cift_tavan_comparison, record_oracle_cift_tavan_snapshot,
    get_oracle_cift_tavan_performance, get_oracle_cift_tavan_by_volkano_odd, get_oracle_cift_tavan_dnb, filter_analysis_leagues,
    get_oracle_cift_tavan_by_guc_seviyesi,
    get_oracle3_comparison_cached, get_oracle3_favorite_performance, record_oracle3_comparison_cache,
    get_oracle3_cift_tavan_performance, get_oracle6_vs_oracle3_karsilastirma,
    get_oracle9_comparison_cached, get_oracle9_favorite_performance, record_oracle9_comparison_cache,
    get_oracle9_cift_tavan_performance, get_oracle_uclu_karsilastirma,
    record_late_snapshot, get_late_drops, record_late_drop_snapshot, get_late_drop_performance_by_tier,
    LATE_DROP_WINDOWS_MIN,
)
from results_checker import check_pending_results
import nowgoal
import oranlar
import sdoran
import strateji
import altust
import htft_tab
import iyv_tab
import toto_tab
import kelly_tab
import gunluk_kupon
import m7
import kalkan
import gecpara
import desen_tab
import oto_tahmin
import canli_ajan
import iyms_kars
import iddaa_skor
import iyms_vk
import skor_tab
import skor_x
import skor_ortak
import joe
import saglik
import deger_tab
import iyms_av
import xbet
import iyms_xv
import iyms_ortak
import kupon_ajan
import kupon_temizle
import avci
import bingo
import vk_canli_skor
import iddaa_soket
import monsure_bakim
import patron
import durum_rapor
import toto_iddaa

app = Flask(__name__)
app.jinja_env.filters["localtime"] = to_local_str
app.jinja_env.filters["localdatetime"] = to_local_full_str


@app.before_request
def _kalkan():
    if kalkan.kontrol(request):
        return "", 403


@app.route("/kalkan")
def kalkan_liste():
    return jsonify(kalkan.liste())

RECORD_INTERVAL_SEC = 300      # her 5 dakikada bir yeni pick'leri kaydet
RESULT_CHECK_INTERVAL_SEC = 900  # her 15 dakikada bir sonuçları kontrol et
ORACLE_CACHE_INTERVAL_SEC = 1800  # Oracle hesaplamasi agir (lig fikstur cekimi) -- 30 dakikada bir


@app.route("/")
def index():
    data = filter_analysis_leagues(get_analysis())
    return render_template("index.html", data=data, active_page="canli")


@app.route("/oynanabilir")
def oynanabilir():
    data = filter_analysis_leagues(get_analysis())
    playable_data = get_playable_picks(data)
    return render_template("oynanabilir.html", data=playable_data, generated_at=data["generated_at"], active_page="oynanabilir")



@app.route("/gunun-ozeti")
def gunun_ozeti():
    items = get_gunun_ozeti()
    overall = get_ozet_performance()
    overall_7d = get_ozet_performance(days=7)
    reverse_flip = get_reverse_flip_performance()
    admiral_dc = get_dropping_performance("admiral_dc")
    admiral_dc_7d = get_dropping_performance("admiral_dc", days=7)
    surprises = get_surprise_candidates()
    surprise_perf = get_surprise_performance()
    surprise_perf_7d = get_surprise_performance(days=7)
    return render_template("gunun_ozeti.html", items=items, overall=overall,
                            overall_7d=overall_7d, reverse_flip=reverse_flip,
                            admiral_dc=admiral_dc, admiral_dc_7d=admiral_dc_7d,
                            surprises=surprises, surprise_perf=surprise_perf,
                            surprise_perf_7d=surprise_perf_7d, active_page="ozet")


@app.route("/kupon")
def kupon():
    active = get_kupon_active()
    overall = get_kupon_performance()
    overall_7d = get_kupon_performance(days=7)
    return render_template("kupon.html", active=active, overall=overall,
                            overall_7d=overall_7d, active_page="kupon")


@app.route("/oracle")
def oracle_kiyas():
    sort_by = request.args.get("sort", "diff")
    rows = list(get_oracle_comparison_cached())
    if sort_by == "time":
        rows.sort(key=lambda r: r["time"])
    else:
        rows.sort(key=lambda r: -(r["max_abs_diff"] or 0))
    overall = get_oracle_vs_volkano_performance()
    overall_7d = get_oracle_vs_volkano_performance(days=7)
    tier_perf = get_oracle_vs_volkano_performance_by_tier()
    edge_perf = get_oracle_vs_volkano_performance_by_edge()
    favorite_perf = get_favorite_comparison_performance()
    confident_overall = get_oracle_confident_performance()
    confident_edge_perf = get_oracle_confident_performance_by_edge()
    log_stats = get_oracle_log_stats()
    log_ozet = get_oracle_log_success_summary()
    return render_template("oracle.html", rows=rows, sort_by=sort_by, overall=overall,
                            overall_7d=overall_7d, tier_perf=tier_perf, edge_perf=edge_perf,
                            favorite_perf=favorite_perf, confident_overall=confident_overall,
                            confident_edge_perf=confident_edge_perf, log_stats=log_stats,
                            log_ozet=log_ozet, active_page="oracle")


@app.route("/oracle/indir")
def oracle_indir():
    if not os.path.exists(ORACLE_LOG_FILE):
        return "Henüz veri birikmedi.", 404
    return send_file(ORACLE_LOG_FILE, as_attachment=True, download_name="oracle_veri.json", mimetype="application/json")


@app.route("/oracle-tahminler/indir")
def oracle_tahminler_indir():
    """Oracle (6), Oracle-3, Oracle-9 ve cift tavan kayitlari (picks tablosu) + sonuclari."""
    import json as _json
    import sqlite3 as _sq
    from match_analyzer import DB_FILE as _PICKS_DB
    c = _sq.connect(_PICKS_DB)
    c.row_factory = _sq.Row
    rows = [dict(r) for r in c.execute("""
        SELECT p.*, o.opening_1 AS vk_ac_1, o.opening_x AS vk_ac_x, o.opening_2 AS vk_ac_2,
               o.current_1 AS vk_1, o.current_x AS vk_x, o.current_2 AS vk_2
        FROM picks p LEFT JOIN odds_tracking o
          ON o.source='volcano' AND o.home=p.home AND o.away=p.away AND o.match_time=p.match_time
        WHERE p.category LIKE 'oracle%' OR p.category LIKE '%cift%' ORDER BY p.match_time""")]
    c.close()
    body = _json.dumps({"n": len(rows), "picks": rows}, ensure_ascii=False)
    return app.response_class(body, mimetype="application/json",
                              headers={"Content-Disposition": "attachment; filename=oracle_tahminler.json"})


@app.route("/oracle3")
def oracle3():
    if not get_oracle3_comparison_cached():
        record_oracle3_comparison_cache()
    sort_by = request.args.get("sort", "diff")
    rows = list(get_oracle3_comparison_cached())
    if sort_by == "time":
        rows.sort(key=lambda r: r["time"])
    else:
        rows.sort(key=lambda r: -(r["max_abs_diff"] or 0))
    karsilastirma = get_oracle_uclu_karsilastirma()
    return render_template("oracle3.html", rows=rows, sort_by=sort_by, karsilastirma=karsilastirma,
                            model_adi="Oracle-3", mac_sayisi=3, active_page="oracle3")


@app.route("/oracle9")
def oracle9():
    if not get_oracle9_comparison_cached():
        record_oracle9_comparison_cache()
    sort_by = request.args.get("sort", "diff")
    rows = list(get_oracle9_comparison_cached())
    if sort_by == "time":
        rows.sort(key=lambda r: r["time"])
    else:
        rows.sort(key=lambda r: -(r["max_abs_diff"] or 0))
    karsilastirma = get_oracle_uclu_karsilastirma()
    return render_template("oracle3.html", rows=rows, sort_by=sort_by, karsilastirma=karsilastirma,
                            model_adi="Oracle-9", mac_sayisi=9, active_page="oracle9")


@app.route("/oracle-cift-tavan")
def oracle_cift_tavan():
    sort_by = request.args.get("sort", "guc")
    rows = get_oracle_cift_tavan_comparison()
    if sort_by == "time":
        rows.sort(key=lambda r: r["time"])
    elif sort_by == "guc":
        seviye_sira = {"cok_guclu": 0, "guclu": 1, "zayif": 2}
        rows.sort(key=lambda r: (seviye_sira.get(r["seviye"], 9), r["kalan_volkano_odd"]))
    else:
        rows.sort(key=lambda r: -(r["oracle_confidence"] or 0))
    overall = get_oracle_cift_tavan_performance()
    overall_7d = get_oracle_cift_tavan_performance(days=7)
    volkano_odd_perf = get_oracle_cift_tavan_by_volkano_odd()
    guc_perf = get_oracle_cift_tavan_by_guc_seviyesi()
    dnb = get_oracle_cift_tavan_dnb()
    return render_template("oracle_cift_tavan.html", dnb=dnb, rows=rows, sort_by=sort_by, overall=overall,
                            overall_7d=overall_7d, volkano_odd_perf=volkano_odd_perf,
                            guc_perf=guc_perf, active_page="ciftavan")


@app.route("/son-dakika")
def son_dakika():
    active_by_window = {w: get_late_drops(w) for w in LATE_DROP_WINDOWS_MIN}
    perf_by_window = {w: get_late_drop_performance_by_tier(w) for w in LATE_DROP_WINDOWS_MIN}
    return render_template("son_dakika.html", active_by_window=active_by_window,
                            perf_by_window=perf_by_window, windows=LATE_DROP_WINDOWS_MIN, active_page="sondakika")


@app.route("/vip-kupon")
def vip_kupon():
    active = get_vip_kupon_active()
    overall = get_vip_kupon_performance()
    overall_7d = get_vip_kupon_performance(days=7)
    added = request.args.get("added")
    return render_template("vip_kupon.html", active=active, overall=overall,
                            overall_7d=overall_7d, added=added, active_page="vip")


@app.route("/vip-kupon/calistir", methods=["POST"])
def vip_kupon_calistir():
    candidates = get_vip_kupon_candidates()
    added = record_vip_kupon(candidates)
    return redirect(url_for("vip_kupon", added=added))


@app.route("/istatistik")
def istatistik():
    stats = get_stats()
    recent = get_recent_picks(60)
    return render_template("stats.html", stats=stats, recent=recent, active_page="karne")


@app.route("/nowgoal")
def nowgoal_page():
    data = nowgoal.get_page_data()
    perf = nowgoal.get_performance()
    perf_7d = nowgoal.get_performance(days=7)
    calib = nowgoal.get_calibration()
    signals = nowgoal.get_signal_tests()
    tip = nowgoal.get_tip_performance()
    tip_7d = nowgoal.get_tip_performance(days=7)
    return render_template("nowgoal.html", d=data, perf=perf, perf_7d=perf_7d, calib=calib,
                            signals=signals, tip=tip, tip_7d=tip_7d, active_page="nowgoal")


@app.route("/nowgoal/indir")
def nowgoal_indir():
    import json as _json
    from flask import Response
    full = request.args.get("tam") == "1"
    body = _json.dumps(nowgoal.export_json(full=full), ensure_ascii=False)
    name = "nowgoal_veri_tam.json" if full else "nowgoal_veri.json"
    return Response(body, mimetype="application/json",
                    headers={"Content-Disposition": f"attachment; filename={name}"})

@app.route("/oranlar")
def oranlar_page():
    return render_template("oranlar.html", d=oranlar.get_page_data(), perf=oranlar.get_signal_perf(),
                           perf_7d=oranlar.get_signal_perf(days=7), clv=oranlar.get_clv(),
                           books=nowgoal.get_book_report(), book_min_n=nowgoal.BOOK_MIN_N,
                           active_page="oranlar")


@app.route("/oranlar/indir")
def oranlar_indir():
    import json as _json
    from flask import Response
    body = _json.dumps(oranlar.export_json(), ensure_ascii=False)
    return Response(body, mimetype="application/json",
                    headers={"Content-Disposition": "attachment; filename=oranlar_veri.json"})

@app.route("/sd-oran")
def sdoran_page():
    return render_template("sdoran.html", d=sdoran.get_page_data(), perf=sdoran.get_signal_perf(),
                           card=sdoran.get_book_card(), active_page="sdoran")


@app.route("/sd-oran/indir")
def sdoran_indir():
    import json as _json
    from flask import Response
    body = _json.dumps(sdoran.export_json(), ensure_ascii=False)
    return Response(body, mimetype="application/json",
                    headers={"Content-Disposition": "attachment; filename=sd_oran_veri.json"})

@app.route("/strateji")
def strateji_page():
    sort = request.args.get("sirala", "saat")
    only = request.args.get("sadece") == "1"
    ana = request.args.get("sadece") == "ana"
    return render_template("strateji.html", perf=strateji.get_performance(),
                           up=strateji.get_upcoming(sort=sort, only=only, ana=ana), sort=sort, only=only, ana=ana,
                           baslangic=strateji.BASLANGIC, bahis=strateji.BAHIS, active_page="strateji")


@app.route("/alt-ust")
def altust_page():
    return render_template("altust.html", d=altust.get_page_data(), perf=altust.get_performance(),
                           perf_7d=altust.get_performance(days=7), bahis=altust.BAHIS, active_page="altust")


@app.route("/ht-ft")
def htft_page():
    filtre = request.args.get("filtre") == "1"
    legs = htft_tab.kur_kupon(0.0, -0.05) if filtre else htft_tab.kur_kupon()
    return render_template("htft.html", filtre=filtre, d=htft_tab.get_page_data(), perf=htft_tab.get_performance(),
                           perf_7d=htft_tab.get_performance(days=7), bahis=htft_tab.BAHIS, active_page="htft",
                           sk=legs, sh=htft_tab.sistem_hesap(legs), kayit=(_kk := htft_tab.kayitli_kuponlar())[:15], kayit_oz=htft_tab.kayit_ozet(_kk),
                           kaydedildi=request.args.get("k"))


@app.route("/iy-ms-v")
def iyv_page():
    return render_template("iyv.html", d=iyv_tab.get_page_data(), perf=iyv_tab.get_performance(),
                           perf7=iyv_tab.get_performance(days=7), tp=iyv_tab.ters_perf(), active_page="iyv")


@app.route("/ht-ft/kupon-sil", methods=["POST"])
def htft_kupon_sil():
    try:
        htft_tab.kupon_sil(int(request.form.get("idx", "-1")))
    except ValueError:
        pass
    return redirect(url_for("htft_page"))


@app.route("/ht-ft/kupon-kaydet", methods=["POST"])
def htft_kupon_kaydet():
    filtre = request.form.get("filtre") == "1"
    ok = htft_tab.kupon_kaydet(filtre)
    return redirect(url_for("htft_page", k="1" if ok else "0", filtre="1" if filtre else None))


@app.route("/alt-ust/indir")
def altust_indir():
    import json as _json
    from flask import Response
    body = _json.dumps(altust.export_json(), ensure_ascii=False, default=str)
    return Response(body, mimetype="application/json",
                    headers={"Content-Disposition": "attachment; filename=alt_ust_veri.json"})


@app.route("/toto")
def toto_page():
    return render_template("toto.html", d=toto_tab.get_page_data(), yad=toto_tab.YON_AD, active_page="toto")


@app.route("/toto-bulten")
def toto_bulten_page():
    return render_template("toto_bulten.html", d=toto_tab.get_bulten_data(request.args.get("hafta"), request.args.get("kolon")), yad=toto_tab.YON_AD,
                           msg=request.args.get("m"), active_page="totobulten")


@app.route("/toto-bulten/kaydet", methods=["POST"])
def toto_kupon_kaydet():
    ok, msg = toto_tab.kupon_kaydet(request.form.get("hafta", ""), request.form.get("tur", "fark"), request.form.get("kolon"))
    return redirect(url_for("toto_bulten_page", m=msg, hafta=request.form.get("hafta") or None, kolon=request.form.get("kolon") or None))


@app.route("/toto-bulten/sil", methods=["POST"])
def toto_kupon_sil():
    ok, msg = toto_tab.kupon_sil(request.form.get("id", ""))
    return redirect(url_for("toto_bulten_page", m=msg))


@app.route("/toto-bulten/liste", methods=["POST"])
@app.route("/toto/liste", methods=["POST"])
def toto_liste():
    ok, msg = toto_tab.liste_kaydet(request.form.get("metin", ""), request.form.get("kapanis", ""), request.form.get("hafta", ""))
    return redirect(url_for("toto_bulten_page", m=msg, hafta=request.form.get("hafta") or None))


@app.route("/toto-bulten/gecmis-indir")
def toto_gecmis_indir():
    from flask import Response
    p = toto_tab.GECMIS_ORAN_FILE
    body = open(p, encoding="utf-8").read() if __import__("os").path.exists(p) else "{}"
    return Response(body, mimetype="application/json",
                    headers={"Content-Disposition": "attachment; filename=toto_gecmis_oran.json"})


@app.route("/toto-bulten/param-indir")
def toto_param_indir():
    from flask import Response
    import os as _os
    p = _os.path.join(_os.path.dirname(_os.path.abspath(__file__)), "data", "toto_param.json")
    body = open(p, encoding="utf-8").read() if _os.path.exists(p) else "{}"
    return Response(body, mimetype="application/json",
                    headers={"Content-Disposition": "attachment; filename=toto_param.json"})


@app.route("/toto-bulten/kitap-indir")
def toto_kitap_indir():
    from flask import send_file, abort
    import os as _os
    p = _os.path.join(_os.path.dirname(_os.path.abspath(__file__)), "data", "toto_kitap.json.gz")
    if not _os.path.exists(p):
        abort(404)
    return send_file(p, mimetype="application/gzip", as_attachment=True, download_name="toto_kitap.json.gz")


@app.route("/toto-bulten/kelly-indir")
def toto_kelly_indir():
    from flask import send_file, abort
    import os as _os
    p = _os.path.join(_os.path.dirname(_os.path.abspath(__file__)), "data", "toto_kelly.json.gz")
    if not _os.path.exists(p):
        abort(404)
    return send_file(p, mimetype="application/gzip", as_attachment=True, download_name="toto_kelly.json.gz")


@app.route("/oto-tahmin")
def oto_tahmin_page():
    return render_template("oto_tahmin.html", d=oto_tahmin.get_page_data(request.args.get("gun"), request.args.get("yenile") == "1"), active_page="oto", mod="tahmin")


@app.route("/oto-tahmin/json")
def oto_tahmin_json():
    import json as _json
    from flask import Response
    from datetime import datetime as _dt, timedelta as _td, timezone as _tz
    d = oto_tahmin.json_disari(request.args.get("gun"))
    ad = f"oto_{d.get('gun')}_{(_dt.now(_tz.utc) + _td(hours=3)):%H%M}.json"
    return Response(_json.dumps(d, ensure_ascii=False, default=str), mimetype="application/json",
                    headers={"Content-Disposition": f"attachment; filename={ad}", "Cache-Control": "no-store"})


@app.route("/canli-ajan")
def canli_ajan_page():
    return render_template("canli_ajan.html", d=canli_ajan.get_page_data(request.args.get("gun")), active_page="ajan")


@app.route("/tum-veri")
def tum_veri_page():
    """17.11.2026: SAHA'da biriken bütün veri tek dosyada (tum_veri.py)"""
    import tum_veri
    from flask import render_template_string
    if request.args.get("olustur"):
        tum_veri.baslat_simdi()
        from flask import redirect
        return redirect("/tum-veri")         # yenilemede tekrar tetiklenmesin
    r = tum_veri.rapor()
    return render_template_string("""<!doctype html><html lang="tr"><head><meta charset="utf-8"><meta name="viewport" content="width=device-width,initial-scale=1">
<title>SAHA · Tüm Veri</title>{% if r.durum == 'oluşturuluyor' %}<meta http-equiv="refresh" content="15">{% endif %}
<style>body{background:#0b1220;color:#e8edf5;font:15px/1.5 system-ui,sans-serif;margin:0;padding:18px;max-width:720px}
a.b{display:inline-block;padding:10px 16px;border-radius:10px;background:#e0a030;color:#111;font-weight:800;text-decoration:none;margin:6px 8px 6px 0}
a.k{background:#1f2a40;color:#e8edf5}.m{color:#93a0b8;font-size:13px}code{background:#1f2a40;padding:1px 5px;border-radius:5px}</style></head><body>
<h2>🗄️ SAHA · Tüm Biriken Veri</h2>
<p>Bütün sekmelerin veritabanları — sinyaller, kuponlar, oranlar, tahminler, sonuçlar — en fazla ~45 MB'lık <b>JSON parçalarında</b> (gzip ile sıkıştırılmış). Her parça tek başına açılabilir; büyük bir tablo birden fazla parçaya bölünebilir (aynı tablo adı, satırlar devam eder).
Dosyanın içinde her tablonun sütun adları ve hangi sekmeye ait olduğu (<code>rehber</code>) yazar; üçüncü kişiler de doğrudan analiz edebilir.</p>
{% for x in r.parcalar %}<div style="margin:10px 0;padding:10px 12px;border:1px solid #1f2a40;border-radius:10px">
<a class="b" href="/tum-veri/indir?n={{ x.n }}">⬇ Parça {{ x.n }} / {{ r.parcalar|length }} ({{ x.mb }} MB)</a><div class="m">{{ x.icerik }}</div></div>{% endfor %}
<a class="b k" href="/tum-veri?olustur=1">🔄 Şimdi yeniden oluştur</a>
<p class="m">Durum: <b>{{ r.durum }}</b>{% if r.su_an %} · şu an: {{ r.su_an }} · {{ r.satir }} satır{% endif %}
{% if r.dosya_at %} · son dosya: {{ r.dosya_at[:16].replace('T', ' ') }} UTC{% endif %}{% if r.toplam_mb %} · toplam {{ r.toplam_mb }} MB, {{ r.parcalar|length }} parça{% endif %}{% if r.tablo %} · {{ r.tablo }} tablo, {{ r.satir }} satır, {{ r.sure }} sn{% endif %}
{% if r.hata %}<br>⚠ {{ r.hata }}{% endif %}</p>
<p class="m">Her gece 05:30'da kendiliğinden yenilenir. Açmak için: <code>gunzip tum_veri.json.gz</code> ya da Python'da <code>json.load(gzip.open('tum_veri.json.gz','rt'))</code>.
Dışarıda bırakılanlar: türetilmiş önbellekler, ziyaretçi IP listesi, anahtar dosyaları.</p>
<p><a href="/">← SAHA</a></p></body></html>""", r=r)


@app.route("/tum-veri/indir")
def tum_veri_indir():
    import tum_veri
    from flask import send_file
    from flask import redirect
    try:
        n = int(request.args.get("n") or 0)
    except ValueError:
        n = 0
    yol = tum_veri._parca_yolu(n) if n else None
    if not yol or not os.path.exists(yol):
        if not tum_veri.parcalar():
            tum_veri.baslat_simdi()          # hiç parça yoksa oluşturmayı başlat
        return redirect("/tum-veri")
    return send_file(yol, as_attachment=True, download_name=f"saha_tum_veri_{n}.json.gz", mimetype="application/gzip")


@app.route("/indir")
def sayfa_json_indir():
    """Her sekmenin verisini JSON olarak indirir: sayfanin sablona verdigi veri aynen (yol = sekmenin adresi, ?gun= vb. dahil)."""
    import json as _json
    from datetime import datetime
    from flask import Response, template_rendered
    yol = request.args.get("yol") or "/"
    if not yol.startswith("/") or yol.startswith("/indir"):
        return "gecersiz yol", 400
    yakala = {}

    def _al(sender, template, context, **kw):
        if not yakala:
            yakala.update({k: v for k, v in context.items() if k not in ("request", "session", "g", "config", "url_for", "get_flashed_messages", "self")})

    template_rendered.connect(_al, app)
    try:
        with app.test_request_context(yol):
            app.dispatch_request()
    finally:
        template_rendered.disconnect(_al, app)
    ad = (yol.strip("/").split("?")[0].replace("/", "_") or "ozet") + "_" + datetime.now().strftime("%Y%m%d_%H%M") + ".json"
    govde = _json.dumps({"sekme": yol, "indirildi": datetime.now().isoformat(timespec="seconds"), "veri": yakala},
                        ensure_ascii=False, indent=1, default=str)
    return Response(govde, mimetype="application/json", headers={"Content-Disposition": f"attachment; filename={ad}"})


@app.route("/patron")
def patron_page():
    return render_template("patron.html", d=patron.get_page_data(request.args.get("sekme") or "baslamak"), active_page="patron")


@app.route("/iyms-vk")
def iyms_vk_page():
    return render_template("iyms_vk.html", d=iyms_vk.get_page_data(request.args.get("gun")), active_page="iymsvk")


@app.route("/iyms-av")
def iyms_av_page():
    return render_template("iyms_av.html", d=iyms_av.get_page_data(request.args.get("gun")), active_page="iymsav")


@app.route("/pinn")
def pinn_page():
    """01.12 kullanıcı: PİNN bölümü — Pinnacle keskin düşüşleri: '75' (75. dk+, eski Bingo 75+ Pinnacle verisiyle) ve 'tum' (maçın her dakikası)"""
    T = {"75": "psinyal", "tum": "psinyal_t", "s75": "ssinyal", "stum": "ssinyal_t", "karar": "karsinyal", "filtre": "fsinyal", "kelly": "k4sinyal"}   # 01.12: SBOBET + Karar sekmeleri
    pt = request.args.get("sekme") if request.args.get("sekme") in T else "75"
    return render_template("bingo_gec.html", d=bingo.gec_page_data(request.args.get("gun"), T[pt]),
                           sekme="pgec", pinn=pt, active_page="pinn")


@app.route("/bingo")
def bingo_page():
    if request.args.get("sekme") in ("gec", "pgec"):
        s = request.args.get("sekme")
        return render_template("bingo_gec.html", d=bingo.gec_page_data(request.args.get("gun"), "psinyal" if s == "pgec" else "gsinyal"),
                               sekme=s, active_page="bingo")
    return render_template("bingo.html", d=bingo.get_page_data(request.args.get("gun"), {"volkano": "volkano", "vkupon": "volkano", "admiral": "admiral", "akupon": "admiral"}.get(request.args.get("sekme"), "iddaa")),
                           sekme=request.args.get("sekme"), active_page="bingo")


@app.route("/iyms-ortak")
def iyms_ortak_page():
    return render_template("iyms_ortak.html", d=iyms_ortak.get_page_data(request.args.get("gun")), active_page="iymsortak")


@app.route("/iyms-xv")
def iyms_xv_page():
    return render_template("iyms_xv.html", d=iyms_xv.get_page_data(request.args.get("gun")), active_page="iymsxv")


@app.route("/deger")
def deger_page():
    return render_template("deger.html", d=deger_tab.get_page_data(request.args.get("gun")), active_page="deger")


@app.route("/saglik")
def saglik_page():
    return render_template("saglik.html", d=saglik.get_page_data(), active_page="saglik")


@app.route("/ucuz")
def ucuz_page():
    """28.11 ucuz oran botu canlı listesi (data/ucuz_liste.json, ucuz_bot.py yazar)"""
    import json as _j
    try:
        d = _j.load(open(os.path.join(os.path.dirname(os.path.abspath(__file__)), "data", "ucuz_liste.json")))
    except Exception:
        d = {"at": 0, "liste": []}
    d["yas"] = int(time.time() - d.get("at", 0))
    try:
        d["ozet"] = _j.load(open(os.path.join(os.path.dirname(os.path.abspath(__file__)), "data", "ucuz_ozet.json")))
    except Exception:
        d["ozet"] = None
    return render_template("ucuz.html", d=d, active_page="ucuz")


@app.route("/acilis")
def acilis_page():
    """06.12 kullanıcı: iddaa maç öncesi son oran -> canlıya geçtiği ilk oran (0–3. dk, 0-0). Sadece canlı maçlar, düşüş % sıralı."""
    try:
        import acilis
        d = acilis.canli_liste(bit_saat=72)
    except Exception as ex:
        d = {"M": [], "B": [], "oz": {}, "mac": 0, "n": 0, "ny": 0, "hata": str(ex)[:200]}
    d["sekme"] = "bitenler" if request.args.get("sekme") == "bitenler" else "canli"
    return render_template("acilis.html", d=d, active_page="acilis")


@app.route("/arb")
def arb_page():
    """07.12 kullanıcı: Betfair para akışı (Arbworld moneyway) — canlı / maç öncesi / bitenler (arb_para.py)"""
    try:
        import arb_para
        d = arb_para.sayfa()
    except Exception as ex:
        d = {"C": [], "O": [], "B": [], "karne": [], "yas": None, "hata": str(ex)[:200]}
    try:
        d["GG"] = arb_para.gelgel_sayfa()
    except Exception as ex:
        d["GG"] = {"hata": str(ex)[:200]}
    try:
        import garanti
        d["GR"] = garanti.sayfa()
    except Exception as ex:
        d["GR"] = {"hata": str(ex)[:200]}
    s = request.args.get("sekme")
    d["sekme"] = s if s in ("oncesi", "bitenler", "gelgel", "garanti", "live") else "canli"
    try:
        import btf_kayit
        d["BL"] = btf_kayit.sayfa()
    except Exception as ex:
        d["BL"] = {"hata": str(ex)[:200]}
    return render_template("arb.html", d=d, active_page="arb")


@app.route("/para-skor")
def para_skor_page():
    """09.12 kullanıcı: İY/MS + doğru skor para akışı (Arbworld) — ayrı SAHA sekmesi, sadece kayıt"""
    try:
        import arb_ek
        d = {"EK": arb_ek.sayfa("cs" if request.args.get("alt") == "cs" else "htft"),
             "g": request.args.get("g") if request.args.get("g") in ("bitti", "canli") else "aktif"}
    except Exception as ex:
        d = {"EK": {"hata": str(ex)[:200]}}
    return render_template("para_skor.html", d=d, active_page="paraskor")


@app.route("/noww")
def noww_page():
    if request.args.get("json"):
        import noww
        return noww.sayfa()
    import noww_ui
    return render_template("noww.html", d=noww_ui.veri(request.args.get("g")), active_page="noww")


@app.route("/uzlasi")
def uzlasi_page():
    """07.12 kullanıcı: 1xBet canlıda 10+ büronun (7M + Volkano) uzlaşısından ayrışınca sinyal (xb_sapma.py)"""
    try:
        import xb_sapma
        d = xb_sapma.sayfa()
    except Exception as ex:
        d = {"M": [], "B": [], "karne": [], "yas": None, "canli": 0, "hata": str(ex)[:200]}
    d["sekme"] = "bitenler" if request.args.get("sekme") == "bitenler" else "canli"
    return render_template("uzlasi.html", d=d, active_page="uzlasi")


@app.route("/iddaa-sinyal")
def iddaa_sinyal_page():
    """08.12 kullanıcı: iddaa bir takımın golünü ucuz verirse (Pinnacle'ın yarısı) 1xBet'te o takımın golü — sadece çalışan parametreler"""
    try:
        import iddaa_sinyal
        d = iddaa_sinyal.sayfa()
    except Exception as ex:
        d = {"aktif": [], "biten": [], "karne": {}, "calisan": [], "hata": str(ex)[:200]}
    s = request.args.get("sekme")
    d["sekme"] = s if s in ("bitenler", "parametre", "zayif", "kupon") else "canli"
    return render_template("iddaa_sinyal.html", d=d, active_page="iddaasinyal")


@app.route("/iddaa-sinyal/bot.json")
def iddaa_sinyal_bot_json():
    """08.12: telefondaki 1xBet botu (xb_bot.py) için — sadece ANA, taze, gol gelmemiş sinyaller"""
    import time as _t
    try:
        import iddaa_sinyal
        d = iddaa_sinyal.sayfa()
    except Exception:
        d = {}
    now = int(_t.time())
    out = []
    for x in d.get("aktif") or []:
        if (x.get("tip") or "ana") != "ana" or x.get("gol_yon") or x.get("kaz") is not None or not x.get("min_oran"):
            continue
        if x.get("simdi") and x["simdi"] != f"{x['g1']}-{x['g2']}":
            continue
        out.append({k: x.get(k) for k in ("key", "mac", "takim", "tno", "cizgi", "g1", "g2", "min_oran", "dk")} | {"yas": now - int(x["t"])})
    return jsonify({"t": now, "sinyal": out})


@app.route("/iddaa-sinyal/bot.py")
def iddaa_sinyal_bot_py():
    from flask import send_file
    return send_file(os.path.join(os.path.dirname(os.path.abspath(__file__)), "xb_bot.py"), mimetype="text/plain", as_attachment=True, download_name="xb_bot.py")


@app.route("/pin-acilis")
def pin_acilis_page():
    """06.12 kullanıcı: Pinnacle maç öncesi son oran -> canlı ilk oran (0–3. dk, 0-0), her oran, düşen + yükselen"""
    try:
        import pin_gecis
        d = pin_gecis.canli_liste(bit_saat=72)
    except Exception as ex:
        d = {"M": [], "B": [], "mac": 0, "n": 0, "ny": 0, "oz": {}, "veri": None, "hata": str(ex)[:200]}
    d["sekme"] = "bitenler" if request.args.get("sekme") == "bitenler" else "canli"
    return render_template("pin_acilis.html", d=d, active_page="pinacilis")


@app.route("/pin_al", methods=["POST"])
def pin_al():
    """03.12 Pinnacle tam oranlar: telefondaki pin_topla.py gönderir (jeton data/pin_token). Son anlık görüntü data/pin_full/<tur>.json"""
    import json as _j, gzip as _gz, hmac as _hm
    kok = os.path.dirname(os.path.abspath(__file__))
    try:
        jeton = open(os.path.join(kok, "data", "pin_token")).read().strip()
    except Exception:
        return "jeton yok", 503
    if not jeton or not _hm.compare_digest(request.headers.get("X-Token", ""), jeton):
        return "yetkisiz", 401
    tur = request.args.get("tur")
    if tur not in ("onu", "canli"):
        return "tur?", 400
    b = request.get_data()
    try:
        if request.headers.get("Content-Encoding") == "gzip":
            b = _gz.decompress(b)
        v = _j.loads(b)
    except Exception:
        return "bozuk", 400
    v["alindi"] = time.time()
    d = os.path.join(kok, "data", "pin_full"); os.makedirs(d, exist_ok=True)
    f = os.path.join(d, f"{tur}.json")
    with open(f + ".tmp", "w") as h:
        _j.dump(v, h)
    os.replace(f + ".tmp", f)
    return "ok", 200


@app.route("/ani")
def ani_page():
    """03.12 iddaa ANİ: aynı anda 3+ seçenek düşüşü (data/iddaa_ani.json, iddaa_ani.py yazar)"""
    import json as _j
    sekme = request.args.get("sekme") if request.args.get("sekme") in ("canli", "onu") else "canli"
    try:
        d = _j.load(open(os.path.join(os.path.dirname(os.path.abspath(__file__)), "data", "iddaa_ani.json")))
    except Exception:
        d = {}
    saat = request.args.get("saat", "")                     # 04.12: maç öncesi — başlamasına kalan süre filtresi
    saat = int(saat) if saat.isdigit() and int(saat) in (1, 2, 3, 6, 12) else 0
    X = (d.get(sekme) or {}) if d else {}
    biten = request.args.get("biten") == "1"                 # 04.12: biten maçlar varsayılan listeden düşer; ✓ Bitenler ile görülür
    L = [x for x in (X.get("L") or []) if bool(x.get("son") or x.get("sonucsuz")) == biten]
    if sekme == "onu" and saat:
        now = time.time()
        L = sorted([x for x in L if x.get("bas_ts") and 0 < x["bas_ts"] - now <= saat * 3600], key=lambda x: x["bas_ts"])
    else:
        L = L[:60]
    sira = request.args.get("sira") if request.args.get("sira") in ("dus", "dus_az") else ""     # 04.12: düşüş yüzdesine göre sıralama
    if sira:
        mx = lambda x: max([y.get("dus") or 0 for y in x.get("d") or []] or [0])
        L = sorted(L, key=mx, reverse=(sira == "dus"))
    for x in L:
        if x.get("bas_ts"):
            z = int(x["bas_ts"] - time.time())
            x["simdi"] = "başladı" if z <= 0 else ((f"{z // 3600} sa " if z >= 3600 else "") + f"{z % 3600 // 60} dk sonra")
    return render_template("ani.html", d=d, sekme=sekme, active_page="ani", saat=saat, LL=L, sira=sira, biten=biten)


@app.route("/pin-ani")
def pin_ani_page():
    """04.12 PİN ANİ: Pinnacle tam oranlarında aynı anda 3+ farklı seçenek düşüşü (data/pin_ani.json, pin_ani.py yazar)"""
    import json as _j
    sekme = request.args.get("sekme") if request.args.get("sekme") in ("canli", "onu", "kupon", "kupon_onu", "simdi", "seckin") else "canli"
    try:
        d = _j.load(open(os.path.join(os.path.dirname(os.path.abspath(__file__)), "data", "pin_ani.json")))
    except Exception:
        d = {}
    if sekme == "simdi":
        # 05.12 kullanıcı: maç öncesi sinyali olan maçlardan ŞU AN canlı olanlar + 30 dk içinde başlayacaklar (maç başına toplu)
        now = time.time()
        M = {}
        for x in (d.get("onu") or {}).get("L") or []:
            b = x.get("bas_ts")
            if not b or x.get("son") or not (-150 * 60 <= b - now <= 30 * 60):
                continue
            m = M.setdefault(x["mac"], {"mac": x["mac"], "lig": x.get("lig"), "bas": x.get("bas"), "bas_ts": b, "sin": []})
            for y in x.get("d") or []:
                kap = y.get("kap")
                ks = x.get("kalan_sa")
                y = dict(y, teyit=bool(kap and kap <= y["oran"] * 0.97), geri=bool(kap and kap > y["oran"] * 1.005),
                         erken=bool(ks is not None and ks >= 12),
                         ust=("Üst" in (y.get("sec") or "") and (y.get("pazar") or "") in ("Alt/Üst", "İY Alt/Üst")), kalan=x.get("kalan"), t=x.get("t"))
                m["sin"].append(y)
        hepsi = request.args.get("f") == "hepsi"           # varsayılan: sadece ✅ TEYİTLİ + ⏰ ERKEN (12+ sa) seçenekler
        if not hepsi:
            for m in M.values():
                m["sin"] = [y for y in m["sin"] if y["teyit"] or y["erken"]]
            M = {k: v for k, v in M.items() if v["sin"]}
        SL = sorted(M.values(), key=lambda m: m["bas_ts"])
        for m in SL:
            z = int(m["bas_ts"] - now)
            m["durum"] = f"🔴 CANLI · {(-z) // 60}. dk civarı" if z <= 0 else f"⏳ {z // 60} dk sonra başlıyor"
            m["nteyit"] = sum(1 for y in m["sin"] if y["teyit"])
            m["nerken"] = sum(1 for y in m["sin"] if y["erken"])
            m["sin"].sort(key=lambda y: (not y["teyit"], -(y.get("dus") or 0)))
        return render_template("pin_ani.html", d=d, sekme=sekme, active_page="pinani", SL=SL, saat=0, LL=[], sira="", biten=False, now_ts=now, hepsi=hepsi)
    saat = request.args.get("saat", "")
    saat = int(saat) if saat.isdigit() and int(saat) in (1, 2, 3, 6, 12) else 0
    X = (d.get(sekme) or {}) if d else {}
    biten = request.args.get("biten") == "1"
    L = [x for x in (X.get("L") or []) if bool(x.get("son") or x.get("sonucsuz")) == biten]
    if sekme == "onu" and saat:
        now = time.time()
        L = sorted([x for x in L if x.get("bas_ts") and 0 < x["bas_ts"] - now <= saat * 3600], key=lambda x: x["bas_ts"])
    else:
        L = L[:60]
    sira = request.args.get("sira") if request.args.get("sira") in ("dus", "dus_az") else ""
    if sira:
        mx = lambda x: max([y.get("dus") or 0 for y in x.get("d") or []] or [0])
        L = sorted(L, key=mx, reverse=(sira == "dus"))
    for x in L:
        if x.get("bas_ts"):
            z = int(x["bas_ts"] - time.time())
            x["simdi"] = "başladı" if z <= 0 else ((f"{z // 3600} sa " if z >= 3600 else "") + f"{z % 3600 // 60} dk sonra")
    return render_template("pin_ani.html", d=d, sekme=sekme, active_page="pinani", saat=saat, LL=L, sira=sira, biten=biten, now_ts=time.time())


@app.route("/joe")
def joe_page():
    return render_template("joe.html", d=joe.get_page_data(), active_page="joe")


@app.route("/skor-1x")
def skor_x_page():
    return render_template("skor_x.html", d=skor_x.get_page_data(request.args.get("gun")), active_page="skor1x")


@app.route("/skor-ortak")
def skor_ortak_page():
    return render_template("skor_ortak.html", d=skor_ortak.get_page_data(request.args.get("gun")), active_page="skorortak")


@app.route("/skor")
def skor_page():
    return render_template("skor.html", d=skor_tab.get_page_data(request.args.get("gun")), active_page="skor")


@app.route("/iyms-kars")
def iyms_kars_page():
    return render_template("iyms_kars.html", d=iyms_kars.get_page_data(request.args.get("gun")), active_page="iymsk")


@app.route("/oto-tahmin/kupon")
def oto_tahmin_kupon_page():
    return render_template("oto_tahmin.html", d=oto_tahmin.get_page_data(request.args.get("gun")), active_page="oto", mod="kupon")


@app.route("/desen")
def desen_page():
    return render_template("desen.html", d=desen_tab.get_page_data(), active_page="desen")


@app.route("/kupon-gunluk")
def kupon_gunluk_page():
    return render_template("kupon_gunluk.html", d=gunluk_kupon.get_page_data(yenile=bool(request.args.get("yenile")), sec=request.args.get("gun")), active_page="kupongunluk")


@app.route("/kelly")
def kelly_page():
    return render_template("kelly.html", d=kelly_tab.get_page_data(), active_page="kelly")


@app.route("/kelly/gec-para")
def kelly_gec_page():
    return render_template("kelly_gec.html", d=gecpara.get_page_data(), active_page="kelly")


@app.route("/kelly/indir")
def kelly_indir():
    import json as _json
    from flask import Response
    body = _json.dumps(kelly_tab.export_json(), ensure_ascii=False, default=str)
    return Response(body, mimetype="application/json", headers={"Content-Disposition": "attachment; filename=kelly_veri.json"})


@app.route("/toto/indir")
def toto_indir():
    import json as _json
    from flask import Response
    body = _json.dumps(toto_tab.export_json(), ensure_ascii=False, default=str)
    return Response(body, mimetype="application/json",
                    headers={"Content-Disposition": "attachment; filename=toto_veri.json"})


@app.route("/iy-ms-v/indir")
def iyv_indir():
    import json as _json
    from flask import Response
    body = _json.dumps(iyv_tab.export_json(), ensure_ascii=False, default=str)
    return Response(body, mimetype="application/json",
                    headers={"Content-Disposition": "attachment; filename=iyms_volkano_veri.json"})


@app.route("/strateji/indir")
def strateji_indir():
    import json as _json
    from flask import Response
    body = _json.dumps(strateji.export_json(), ensure_ascii=False)
    return Response(body, mimetype="application/json",
                    headers={"Content-Disposition": "attachment; filename=strateji_veri.json"})





@app.route("/api/matches")
def api_matches():
    return jsonify(get_analysis())


@app.route("/api/stats")
def api_stats():
    return jsonify(get_stats())


@app.route("/api/oynanabilir")
def api_oynanabilir():
    return jsonify(get_playable_picks(get_analysis()))


def _background_loop():
    last_result_check = 0
    last_oracle_cache = 0
    while True:
        try:
            data = get_analysis()
            record_snapshot(data)
            record_odds_tracking()
            record_dropping_snapshot(get_dropping_odds())
            record_consensus_snapshot(get_consensus_drops())
            record_ozet_snapshot(get_gunun_ozeti())
            record_source_accuracy_cache()
            record_kupon_fill()
            record_surprise_snapshot(get_surprise_candidates())
            record_late_snapshot()
            record_late_drop_snapshot()
        except Exception as e:
            print(f"[background] snapshot hatası: {e}")

        now = time.time()
        if now - last_result_check >= RESULT_CHECK_INTERVAL_SEC:
            try:
                summary = check_pending_results()
                print(f"[background] sonuç kontrolü: {summary}")
            except Exception as e:
                print(f"[background] sonuç kontrolü hatası: {e}")
            last_result_check = now

        if now - last_oracle_cache >= ORACLE_CACHE_INTERVAL_SEC:
            try:
                record_oracle_comparison_cache()
                log_sonuc = record_oracle_log_results()
                record_oracle_cift_tavan_snapshot()
                record_oracle3_comparison_cache()
                record_oracle9_comparison_cache()
                print(f"[background] Oracle karşılaştırması güncellendi | log sonuç kontrolü: {log_sonuc}")
            except Exception as e:
                print(f"[background] Oracle hatası: {e}")
            last_oracle_cache = now

        time.sleep(RECORD_INTERVAL_SEC)


if __name__ == "__main__":
    t = threading.Thread(target=_background_loop, daemon=True)
    t.start()
    nowgoal.start_background()
    sdoran.start_background()
    toto_tab.start_background()
    kelly_tab.start_background()
    m7.start_background()
    gecpara.start_background()
    desen_tab.start_background()
    oto_tahmin.start_background()
    canli_ajan.start_background()
    iyms_kars.start_background()
    iddaa_skor.start_background()
    iyms_vk.start_background()
    skor_tab.start_background()
    skor_x.start_background()
    joe.start_background()
    iyms_av.start_background()
    xbet.start_background()
    kupon_ajan.start_background()
    kupon_temizle.start_background()
    avci.start_background()
    bingo.start_background()
    import tum_veri
    tum_veri.start_background()
    vk_canli_skor.start_background()
    iddaa_soket.start_background()
    monsure_bakim.start_background()
    patron.start_background()
    durum_rapor.start_background()
    toto_iddaa.start_background()
    app.run(host="0.0.0.0", port=8080)
