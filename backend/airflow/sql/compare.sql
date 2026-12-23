-- Compares two revisions, matching rooms by number.
-- A number used twice in either file cannot be matched, so it is reported as 'ambiguous'.
WITH rows AS (
    SELECT rr.*, r.status, r.required_cfm, lower(rr.room_number) AS key,
           count(*) OVER (PARTITION BY rr.revision_id, lower(rr.room_number)) AS copies
    FROM room_revisions rr JOIN results r ON r.room_revision_id = rr.id
    WHERE rr.revision_id IN (%(old)s, %(new)s)
),
ambiguous AS (SELECT DISTINCT key FROM rows WHERE copies > 1),
old AS (SELECT * FROM rows WHERE revision_id = %(old)s AND key NOT IN (SELECT key FROM ambiguous)),
new AS (SELECT * FROM rows WHERE revision_id = %(new)s AND key NOT IN (SELECT key FROM ambiguous)),
pairs AS (
    SELECT coalesce(new.room_number, old.room_number) AS room_number,
           coalesce(new.floor, old.floor)             AS floor,
           old.id AS old_id, new.id AS new_id,
           old.room_type  AS old_type,     new.room_type  AS new_type,
           old.area_ft2   AS old_area,     new.area_ft2   AS new_area,
           old.people     AS old_people,   new.people     AS new_people,
           old.design_cfm AS old_design,   new.design_cfm AS new_design,
           old.ez         AS old_ez,       new.ez         AS new_ez,
           old.required_cfm AS old_required, new.required_cfm AS new_required,
           old.status AS old_status, new.status AS new_status,
           -- IS DISTINCT FROM treats an empty cell as a value, so filled -> empty counts as a change.
           -- People is the exception: corridors are written as blank or 0, which mean the same.
           -- The tolerance hides rounding, for example ft2 -> m2 -> ft2.
           array_remove(ARRAY[
               CASE WHEN lower(old.room_type) IS DISTINCT FROM lower(new.room_type) THEN 'type' END,
               CASE WHEN (old.area_ft2 IS NULL) <> (new.area_ft2 IS NULL)
                      OR abs(old.area_ft2 - new.area_ft2) > %(tolerance)s THEN 'area' END,
               CASE WHEN coalesce(old.people, 0) <> coalesce(new.people, 0) THEN 'people' END,
               CASE WHEN (old.design_cfm IS NULL) <> (new.design_cfm IS NULL)
                      OR abs(old.design_cfm - new.design_cfm) > %(tolerance)s THEN 'design' END,
               CASE WHEN old.ez IS DISTINCT FROM new.ez THEN 'ez' END
           ], NULL) AS changed_fields
    FROM old FULL OUTER JOIN new USING (key)
)
SELECT CASE WHEN old_id IS NULL THEN 'added'
            WHEN new_id IS NULL THEN 'removed'
            WHEN cardinality(changed_fields) > 0 THEN 'changed'
            ELSE 'same' END AS kind,
       (new_status = 'fail'      AND old_status IS DISTINCT FROM 'fail')      AS newly_failing,
       (new_status = 'cant_tell' AND old_status IS DISTINCT FROM 'cant_tell') AS newly_unclear,
       CASE WHEN old_id IS NULL OR new_id IS NULL THEN '{}' ELSE changed_fields END AS changed_fields,
       room_number, floor, old_id, new_id, old_type, new_type, old_area, new_area, old_people, new_people,
       old_design, new_design, old_ez, new_ez, old_required, new_required, old_status, new_status
FROM pairs
UNION ALL
SELECT 'ambiguous', false, false, '{}', min(room_number), min(floor),
       NULL, NULL, NULL, NULL, NULL, NULL, NULL, NULL, NULL, NULL, NULL, NULL, NULL, NULL, NULL, NULL
FROM rows WHERE key IN (SELECT key FROM ambiguous) GROUP BY key
ORDER BY newly_failing DESC NULLS LAST, newly_unclear DESC NULLS LAST, room_number
