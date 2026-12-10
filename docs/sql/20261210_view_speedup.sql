-- 느린 뷰 3개의 속도 개선(결과는 기존과 동일). 적용: 2026-12-10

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
        ), cand AS (
         SELECT regexp_replace(dw.drawing_no, '-[0-9]+$'::text, ''::text) AS base,
            string_agg(dw.drawing_no, ', '::text ORDER BY dw.drawing_no) AS list
           FROM dw
          WHERE dw.drawing_no ~ '-[0-9]+$'::text
          GROUP BY (regexp_replace(dw.drawing_no, '-[0-9]+$'::text, ''::text))
        ), bom_only AS (
         SELECT b.iso_dwg_no,
            b.categories,
            b.bom_rows
           FROM b
          WHERE NOT (EXISTS ( SELECT 1
                   FROM dw
                  WHERE dw.drawing_no = b.iso_dwg_no))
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
     LEFT JOIN cand ON cand.base = o.iso_dwg_no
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
          WHERE x.iso_dwg_no = dw.drawing_no));

CREATE OR REPLACE VIEW public.v_iso_joint_unmatched AS
 WITH jm AS (
         SELECT DISTINCT joint_master.iso_drawing
           FROM construction.joint_master
          WHERE joint_master.iso_drawing IS NOT NULL
        ), cand AS (
         SELECT regexp_replace(jm.iso_drawing, '-[0-9]+$'::text, ''::text) AS base,
            string_agg(jm.iso_drawing, ', '::text ORDER BY jm.iso_drawing) AS list
           FROM jm
          WHERE jm.iso_drawing ~ '-[0-9]+$'::text
          GROUP BY (regexp_replace(jm.iso_drawing, '-[0-9]+$'::text, ''::text))
        ), b AS (
         SELECT bom.iso_dwg_no,
            string_agg(DISTINCT bom.category, ', '::text ORDER BY bom.category) AS categories,
            count(*) AS bom_rows
           FROM bom
          WHERE COALESCE(bom.iso_dwg_no, ''::text) <> ''::text
          GROUP BY bom.iso_dwg_no
        ), un AS (
         SELECT b.iso_dwg_no,
            b.categories,
            b.bom_rows
           FROM b
          WHERE NOT (EXISTS ( SELECT 1
                   FROM jm
                  WHERE jm.iso_drawing = b.iso_dwg_no))
        )
 SELECT un.iso_dwg_no,
    un.categories,
    un.bom_rows,
        CASE
            WHEN cand.list IS NOT NULL THEN 'Missing sheet suffix'::text
            ELSE 'Not in Joint Master'::text
        END AS cause,
    cand.list AS candidates
   FROM un
     LEFT JOIN cand ON cand.base = un.iso_dwg_no
UNION ALL
 SELECT '(No ISO Drawing)'::text AS iso_dwg_no,
    bom.category AS categories,
    count(*) AS bom_rows,
    'No ISO Drawing in BOM'::text AS cause,
    NULL::text AS candidates
   FROM bom
  WHERE COALESCE(bom.iso_dwg_no, ''::text) = ''::text
  GROUP BY bom.category;

CREATE OR REPLACE VIEW public.v_iso_stage_status AS
 WITH active_rec AS (
         SELECT r.mat_code,
            r.tag,
            r.qty
           FROM receiving r
             LEFT JOIN pl_updates p ON p.pkg_no = r.pkg_no
          WHERE (COALESCE(p.status, ''::text) <> ALL (ARRAY['Preparing'::text, 'Shipping'::text])) AND COALESCE(r.purpose, ''::text) <> 'Temporary'::text
        ), rec_agg AS (
         SELECT upper(TRIM(BOTH FROM active_rec.mat_code)) AS mat_code,
            sum(active_rec.qty) AS total_rec
           FROM active_rec
          WHERE active_rec.mat_code IS NOT NULL AND TRIM(BOTH FROM active_rec.mat_code) <> ''::text
          GROUP BY (upper(TRIM(BOTH FROM active_rec.mat_code)))
        ), rec_tag AS (
         SELECT DISTINCT upper(TRIM(BOTH FROM active_rec.tag)) AS tag
           FROM active_rec
          WHERE (active_rec.mat_code IS NULL OR TRIM(BOTH FROM active_rec.mat_code) = ''::text) AND active_rec.tag IS NOT NULL
        ), bom_ranked AS (
         SELECT b.ctid AS rid,
            b.iso_dwg_no,
            b.system,
            upper(TRIM(BOTH FROM b.mat_code)) AS mk,
            upper(TRIM(BOTH FROM b.tag)) AS tk,
            b.qty,
                CASE upper(TRIM(BOTH FROM b.system))
                    WHEN 'CCW'::text THEN 0
                    WHEN 'RW'::text THEN 1
                    WHEN 'SW'::text THEN 2
                    WHEN 'FG'::text THEN 3
                    WHEN 'HW'::text THEN 4
                    WHEN 'AS'::text THEN 5
                    WHEN 'FO'::text THEN 6
                    ELSE 7
                END AS sys_rank,
            CASE
                    WHEN COALESCE(b.category, ''::text) = ANY (ARRAY['Pipe'::text, 'Fitting'::text]) THEN true
                    WHEN b.mat_code ~~ 'PIS-%'::text OR b.mat_code ~~ 'PIP-%'::text THEN true
                    WHEN b.mat_code ~~ 'ELB-%'::text OR b.mat_code ~~ 'TEE-%'::text OR b.mat_code ~~ 'RED-%'::text OR b.mat_code ~~ 'CAP-%'::text OR b.mat_code ~~ 'FLN-%'::text OR b.mat_code ~~ 'GSKT-%'::text THEN true
                    WHEN upper(COALESCE(b.full_description, ''::text)) ~~ '%PIPE%'::text OR upper(COALESCE(b.full_description, ''::text)) ~~ '%TUBE%'::text THEN true
                    WHEN upper(COALESCE(b.full_description, ''::text)) ~~ '%ELBOW%'::text OR upper(COALESCE(b.full_description, ''::text)) ~~ '%FLANGE%'::text OR upper(COALESCE(b.full_description, ''::text)) ~~ '%REDUCER%'::text OR upper(COALESCE(b.full_description, ''::text)) ~~ '%OLET%'::text OR upper(COALESCE(b.full_description, ''::text)) ~~ '%TEE%'::text THEN true
                    ELSE false
                END AS is_spool_mat
           FROM bom b
          WHERE b.iso_dwg_no IS NOT NULL AND b.iso_dwg_no <> ''::text
        ), bom_alloc AS (
         SELECT br.iso_dwg_no,
            br.system,
            br.mk,
            br.qty,
            br.is_spool_mat,
            COALESCE(sum(br.qty) OVER (PARTITION BY br.mk ORDER BY br.sys_rank, br.iso_dwg_no, br.rid ROWS BETWEEN UNBOUNDED PRECEDING AND 1 PRECEDING), 0::numeric) AS prior_qty
           FROM bom_ranked br
          WHERE br.mk <> ''::text
        ), bom_scored AS (
         SELECT a.iso_dwg_no,
            a.system,
            a.qty,
            a.is_spool_mat,
            GREATEST(0::numeric, LEAST(a.qty, COALESCE(r.total_rec, 0::numeric) - a.prior_qty)) AS rec_qty
           FROM bom_alloc a
             LEFT JOIN rec_agg r ON r.mat_code = a.mk
        UNION ALL
         SELECT br.iso_dwg_no,
            br.system,
            br.qty,
            br.is_spool_mat,
                CASE
                    WHEN t.tag IS NOT NULL THEN br.qty
                    ELSE 0::numeric
                END AS "case"
           FROM bom_ranked br
             LEFT JOIN rec_tag t ON t.tag = br.tk
          WHERE br.mk IS NULL OR br.mk = ''::text
        )
 SELECT iso_dwg_no,
    system,
    sum(qty) AS total_bom_qty,
    sum(rec_qty) AS total_rec_qty,
        CASE
            WHEN sum(
            CASE
                WHEN is_spool_mat THEN qty
                ELSE 0::numeric
            END) > 0::numeric THEN round(sum(
            CASE
                WHEN is_spool_mat THEN rec_qty
                ELSE 0::numeric
            END) / sum(
            CASE
                WHEN is_spool_mat THEN qty
                ELSE 0::numeric
            END) * 100::numeric, 1)
            ELSE 0::numeric
        END AS spool_score,
        CASE
            WHEN sum(qty) > 0::numeric THEN round(sum(rec_qty) / sum(qty) * 100::numeric, 1)
            ELSE 0::numeric
        END AS field_score
   FROM bom_scored
  GROUP BY iso_dwg_no, system;

