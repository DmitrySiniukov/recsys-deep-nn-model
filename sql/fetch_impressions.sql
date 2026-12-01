-- Impression/click extraction for the Aftenposten offline dataset.
-- Bindings are Snowflake session variables set by src/collect_interactions.py:
--   $from_date, $to_date, $from_date_history, $to_date_click, $user_history_len
--
-- A row is one impression. num_clicks > 0 is the positive (clicked) label.
-- user_history_recent is clicks in the latest third of the history window;
-- user_history is the older clicks in that window.

WITH impressions AS
(SELECT PAYLOAD:"@id" AS row_id, SPLIT_PART(SPID_ID,':', -1) AS user_id, SPLIT(PAYLOAD:object:"@id", ':')[5]::VARCHAR AS article_id,
 PARSE_JSON(PAYLOAD:object:"spt:custom"):"spt:position" AS impression_position, published_utc
 FROM "SCHIBSTED_MAIN"."RAW_STAGING_AREA"."AFTENPOSTEN_BEHAVIOURAL_RED"
 WHERE
  type='View' AND PAYLOAD:object:"@type"='UIElement' AND published_utc BETWEEN $from_date and $to_date AND
   SPLIT_PART(SPID_ID,':', -2) = 'user' AND SPLIT_PART(SPID_ID,':', -1) != 'undefined' AND LENGTH(article_id) < 11
),

clicks AS
(SELECT PAYLOAD:"@id" AS row_id, SPLIT_PART(t.SPID_ID,':', -1) AS user_id, SPLIT(t.PAYLOAD:object:"@id", ':')[3] AS article_id, t.published_utc AS published_utc
FROM "SCHIBSTED_MAIN"."RAW_STAGING_AREA"."AFTENPOSTEN_BEHAVIOURAL_RED" AS t
WHERE
    t.type='View'
    AND t.PAYLOAD:object:"@type" IN ('Article', 'SalesPoster')
    AND LENGTH(article_id) < 11
    AND t.published_utc BETWEEN $from_date_history and $to_date_click
    AND EXISTS (SELECT 1 FROM impressions WHERE impressions.user_id = SPLIT_PART(t.SPID_ID,':', -1))
)

SELECT
  '',
  MAX(t1.user_id) AS user_id,
  MAX(t1.article_id) AS article_id,
  MAX(t1.impression_position) AS impression_position,
  COUNT(DISTINCT t2.row_id) AS num_clicks,
  MAX(t1.published_utc) AS impress_time,
  MIN(t2.published_utc) AS earliest_click,
  MIN(users.published_utc) AS min_user_click,
  AVG(distinct datediff('second', users.published_utc, t1.published_utc)) AS avg_user_click,
  MAX(users.published_utc) AS max_user_click,
  LISTAGG(distinct CASE WHEN (datediff('second', users.published_utc, t1.published_utc) < ($user_history_len/3)) THEN users.article_id ELSE '' END, ',') AS user_history_recent,
  LISTAGG(distinct CASE WHEN (datediff('second', users.published_utc, t1.published_utc) > ($user_history_len/3)) THEN users.article_id ELSE '' END, ',') AS user_history

FROM impressions AS t1
 LEFT JOIN clicks AS t2
  ON t1.user_id = t2.user_id AND t1.article_id = t2.article_id
 LEFT JOIN clicks AS users
  ON t1.user_id = users.user_id AND datediff('second', users.published_utc, t1.published_utc) BETWEEN 0 and $user_history_len
GROUP BY t1.row_id
ORDER BY impress_time;
