select unit_id, flood_share_rp100, flood_mean_depth_m, flood_method from {{ source('raw_common', 'unit_flood') }}
