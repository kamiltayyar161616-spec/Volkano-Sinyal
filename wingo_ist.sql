-- Wingo tahmin istatistikleri (SADECE OKUR). Rastgele beklenen: OU ~%50, renk %12.5, ilk top (8 aday) %16.7,
-- 6 sayıdan 6/6 %13.2 (5/6 %34.4, 4/6 %33.3), 8 sayıdan 8/8 %6.2.
\echo '== GENEL (tüm sonuçlu tahminler) / SON 1000 / SON 200 =='
WITH p AS (SELECT *, row_number() OVER (ORDER BY id DESC) rn FROM predictions WHERE ou_hit >= 0)
SELECT pencere, count(*) n,
  round(100.0*avg(ou_hit),1) ou_pct,
  round(100.0*avg(color_hit) FILTER (WHERE color_hit>=0),1) renk_pct,
  round(100.0*avg(first_hit) FILTER (WHERE first_hit>=0),1) ilk_top_pct,
  round(100.0*avg((certain6_match=6)::int) FILTER (WHERE certain6_match>=0),1) c6a_66,
  round(100.0*avg((certain6b_match=6)::int) FILTER (WHERE certain6b_match>=0),1) c6b_66,
  round(100.0*avg((certain6c_match=6)::int) FILTER (WHERE certain6c_match>=0),1) c6c_66,
  round(100.0*avg((certain6d_match=6)::int) FILTER (WHERE certain6d_match>=0),1) c6d_66,
  round(100.0*avg((certain6e_match=6)::int) FILTER (WHERE certain6e_match>=0),1) c6e_66,
  round(100.0*avg((certain8_match=8)::int) FILTER (WHERE certain8_match>=0),1) c8_88,
  round(100.0*avg((certain7_match=7)::int) FILTER (WHERE certain7_match>=0),1) c7_77
FROM (SELECT 'a tümü' pencere, * FROM p UNION ALL SELECT 'b son 1000', * FROM p WHERE rn<=1000 UNION ALL SELECT 'c son 200', * FROM p WHERE rn<=200) x
GROUP BY pencere ORDER BY pencere;
\echo '== C6A eşleşme dağılımı (rastgele: 6=13.2  5=34.4  4=33.3  3=15.3) =='
SELECT certain6_match eslesme, count(*) n, round(100.0*count(*)/sum(count(*)) OVER (),1) pct FROM predictions WHERE certain6_match>=0 GROUP BY 1 ORDER BY 1 DESC;
\echo '== OU / renk tahmin dağılımı ve tutma =='
SELECT pred_ou, count(*) n, round(100.0*avg(ou_hit),1) tuttu FROM predictions WHERE ou_hit>=0 GROUP BY 1;
SELECT actual_ou, count(*) n, round(100.0*count(*)/sum(count(*)) OVER (),1) pct FROM predictions WHERE ou_hit>=0 GROUP BY 1;
SELECT pred_color, count(*) n, round(100.0*avg(color_hit),1) tuttu FROM predictions WHERE color_hit>=0 GROUP BY 1 ORDER BY 2 DESC;
\echo '== Haftalık C6A 6/6 ve OU =='
SELECT week_number hafta, count(*) n, round(100.0*avg((certain6_match=6)::int),1) c6a_66, round(100.0*avg(ou_hit),1) ou FROM predictions WHERE certain6_match>=0 AND ou_hit>=0 GROUP BY 1 ORDER BY 1 DESC LIMIT 8;
