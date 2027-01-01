-- Data Health 'Drawing only'에서 Spool로 입고된 도면을 제외

CREATE OR REPLACE VIEW public.v_iso_drawing_bom_diff AS
 WITH dw AS (
         SELECT drawing_iso_snapshot.drawing_no,
            drawing_iso_snapshot.revision,
            drawing_iso_snapshot.line_no,
            drawing_iso_snapshot.system,
            drawing_iso_snapshot.bore,
            drawing_iso_snapshot.title,
            drawing_iso_snapshot.issued_date,
            drawing_iso_snapshot.synced_at
           FROM drawing_iso_snapshot
          WHERE COALESCE(drawing_iso_snapshot.revision, ''::text) <> 'VOID'::text
        ), b AS (
         SELECT bom.iso_dwg_no,
            string_agg(DISTINCT bom.category, ', '::text ORDER BY bom.category) AS categories,
            count(*) AS bom_rows
           FROM bom
          WHERE COALESCE(bom.iso_dwg_no, ''::text) <> ''::text
          GROUP BY bom.iso_dwg_no
        UNION ALL
         SELECT support_bom.iso_dwg_no,
            'Support'::text,
            count(*) AS count
           FROM support_bom
          WHERE COALESCE(support_bom.iso_dwg_no, ''::text) <> ''::text
          GROUP BY support_bom.iso_dwg_no
        ), bom_only AS (
         SELECT b.iso_dwg_no,
            b.categories,
            b.bom_rows
           FROM b
          WHERE NOT (EXISTS ( SELECT 1
                   FROM dw
                  WHERE dw.drawing_no = b.iso_dwg_no))
            AND NOT (b.iso_dwg_no LIKE '%(TEMP)' AND EXISTS ( SELECT 1
                   FROM dw
                  WHERE regexp_replace(dw.drawing_no, '-[0-9]+$', '') = replace(b.iso_dwg_no, '(TEMP)', '')
                     OR dw.drawing_no = replace(b.iso_dwg_no, '(TEMP)', '')))
        )
 SELECT 'BOM only'::text AS side,
    o.iso_dwg_no AS iso,
    o.categories AS category,
    o.bom_rows,
    v.revision,
    v.system,
    v.line_no,
        CASE
            WHEN v.drawing_no IS NOT NULL THEN 'VOID in Drawing DB (deleted drawing)'::text
            WHEN cand.list IS NOT NULL THEN 'Missing sheet suffix'::text
            ELSE 'Not in Drawing DB'::text
        END AS cause,
    cand.list AS candidates
   FROM bom_only o
     LEFT JOIN drawing_iso_snapshot v ON v.drawing_no = o.iso_dwg_no AND v.revision = 'VOID'::text
     LEFT JOIN LATERAL ( SELECT string_agg(dw.drawing_no, ', '::text ORDER BY dw.drawing_no) AS list
           FROM dw
          WHERE "left"(dw.drawing_no, length(o.iso_dwg_no) + 1) = (o.iso_dwg_no || '-'::text)
            AND substr(dw.drawing_no, length(o.iso_dwg_no) + 2) ~ '^[0-9]+$'::text) cand ON true
UNION ALL
 SELECT 'Drawing only'::text AS side,
    dw.drawing_no AS iso,
    NULL::text AS category,
    0 AS bom_rows,
    dw.revision,
    dw.system,
    dw.line_no,
        CASE
            WHEN (EXISTS ( SELECT 1
               FROM support_bom s
              WHERE s.iso_dwg_no = dw.drawing_no)) THEN 'Support BOM only (no piping BOM)'::text
            ELSE 'Not in BOM'::text
        END AS cause,
    NULL::text AS candidates
   FROM dw
  WHERE NOT (EXISTS ( SELECT 1
           FROM bom x
          WHERE x.iso_dwg_no = dw.drawing_no))
    -- Spool로 공급된 도면은 배관 자재가 BOM에 없는 것이 정상. 입고 ISO의 '(2OF5)'는 도면의 '-2' 시트
    AND NOT (EXISTS ( SELECT 1
           FROM spool_receiving sp
          WHERE regexp_replace(trim(sp.iso_dwg_no), '\(([0-9]+)OF[0-9]+\)$', '-\1') = dw.drawing_no));
